from datetime import timedelta
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from apps.administration.services import get_setting
from common.audit import log_action
from common.exceptions import BusinessError
from common.money import apply_bp
from common.numbering import generate_number

from .models import Inspection, InspectionItem, RepairEstimate, RepairOrder, RepairOrderItem, RepairStatusHistory

S = RepairOrder.Status
A = RepairOrder.Approval

TRANSITIONS = {
    S.DRAFT: {S.RECEIVED, S.CANCELLED},
    S.RECEIVED: {S.INSPECTION, S.AWAITING_APPROVAL, S.IN_PROGRESS, S.CANCELLED},
    S.INSPECTION: {S.AWAITING_APPROVAL, S.IN_PROGRESS, S.CANCELLED},
    S.AWAITING_APPROVAL: {S.AWAITING_PARTS, S.IN_PROGRESS, S.INSPECTION, S.CANCELLED},
    S.AWAITING_PARTS: {S.PARTS_ORDERED, S.PARTS_RECEIVED, S.IN_PROGRESS, S.CANCELLED},
    S.PARTS_ORDERED: {S.PARTS_RECEIVED, S.CANCELLED},
    S.PARTS_RECEIVED: {S.IN_PROGRESS},
    S.IN_PROGRESS: {S.QUALITY_CHECK, S.AWAITING_PARTS, S.AWAITING_APPROVAL},
    S.QUALITY_CHECK: {S.READY, S.IN_PROGRESS},
    S.READY: {S.DELIVERED},
}
# Work may only proceed once the customer has approved the current scope and cost.
REQUIRES_APPROVAL = {S.AWAITING_PARTS, S.PARTS_ORDERED, S.IN_PROGRESS, S.QUALITY_CHECK, S.READY, S.DELIVERED}

DEFAULT_CHECKLIST = [
    ("موتور", "سطح و کیفیت روغن موتور"), ("موتور", "نشتی روغن و مایعات"), ("موتور", "تسمه‌ها و شیلنگ‌ها"),
    ("خنک‌کاری", "سطح ضدیخ و رادیاتور"), ("ترمز", "لنت‌های جلو"), ("ترمز", "لنت‌های عقب"), ("ترمز", "روغن ترمز"),
    ("تعلیق", "کمک‌فنرها"), ("تعلیق", "طبق و سیبک"), ("لاستیک", "عمق آج و فشار باد"), ("برق", "باتری و دینام"),
    ("برق", "چراغ‌ها و راهنماها"), ("بدنه", "آسیب‌های ظاهری بدنه"), ("داخل کابین", "کولر و تهویه"),
]


def _history(order, old, new, user, note=""):
    RepairStatusHistory.objects.create(order=order, from_status=old, to_status=new, changed_by=user, note=note)


def _notify_customer(order, title, body):
    from apps.notifications.services import notify

    notify(order.customer, "repair", title, body, entity=order, url=f"/customer/repairs/{order.pk}")


@transaction.atomic
def create_repair_order(*, workshop, user, vehicle, customer=None, appointment=None, branch=None, mileage_in=0, reported_issue="",
                        visible_damage="", fuel_level=None, assigned_mechanic=None, promised_at=None):
    from apps.vehicles.services import grant_access, workshop_can_access

    customer = customer or vehicle.owner
    if vehicle.owner_id != customer.id:
        raise BusinessError("خودرو متعلق به این مشتری نیست.")
    if appointment is not None:
        if appointment.workshop_id != workshop.id:
            raise BusinessError("نوبت متعلق به این تعمیرگاه نیست.")
        if RepairOrder.objects.filter(appointment=appointment).exists():
            raise BusinessError("برای این نوبت قبلاً سفارش تعمیر ایجاد شده است.")
    elif not workshop_can_access(workshop, vehicle):
        raise BusinessError("مشتری دسترسی به اطلاعات این خودرو را به تعمیرگاه نداده است.", code="no_vehicle_access", status_code=403)
    if mileage_in and mileage_in < vehicle.current_mileage:
        raise BusinessError("کارکرد ورودی کمتر از آخرین کارکرد ثبت‌شده خودرو است.")
    order = RepairOrder.objects.create(
        number=generate_number(RepairOrder, "RO"), workshop=workshop, branch=branch or (appointment.branch if appointment else workshop.main_branch),
        customer=customer, vehicle=vehicle, appointment=appointment, status=S.RECEIVED, mileage_in=mileage_in or vehicle.current_mileage,
        reported_issue=reported_issue or (appointment.customer_notes if appointment else ""), visible_damage=visible_damage, fuel_level=fuel_level,
        assigned_mechanic=assigned_mechanic, promised_at=promised_at, received_at=timezone.now(), created_by=user,
        tax_rate_bp=int(get_setting("tax_rate_bp", 0)) if get_setting("tax_enabled_for_repairs", False) else 0,
    )
    _history(order, "", S.RECEIVED, user, "پذیرش خودرو")
    grant_access(vehicle, workshop, user, days=90)
    if mileage_in and mileage_in > vehicle.current_mileage:
        from apps.vehicles.services import update_mileage

        update_mileage(vehicle, mileage_in, user, source="workshop")
    if appointment is not None and appointment.status in ("pending", "confirmed"):
        from apps.appointments.services import change_status

        if appointment.status == "pending":
            change_status(appointment, "confirmed", user)
        change_status(appointment, "checked_in", user)
    if appointment is not None and appointment.workshop_service_id:
        ws = appointment.workshop_service
        add_item(order, user, item_type=RepairOrderItem.ItemType.LABOR, description=ws.display_title, unit_price=appointment.estimated_price or ws.labor_price,
                 workshop_service=ws, maintenance_item=ws.service.maintenance_item)
    _notify_customer(order, "خودرو پذیرش شد", f"خودروی {vehicle.display_name} در {workshop.name} پذیرش شد. شماره سفارش: {order.number}")
    log_action(user, "repair.created", order)
    return RepairOrder.objects.get(pk=order.pk)


def recalculate(order: RepairOrder):
    labor = parts = other = discount = 0
    for it in order.items.all():
        gross = int((Decimal(it.quantity) * it.unit_price).to_integral_value())
        if it.item_type == RepairOrderItem.ItemType.LABOR:
            labor += gross
        elif it.item_type == RepairOrderItem.ItemType.PART:
            parts += gross
        else:
            other += gross
        discount += it.discount
    order.labor_total, order.parts_total, order.other_total, order.discount_total = labor, parts, other, discount
    taxable = max(labor + parts + other - discount, 0)
    order.tax_amount = apply_bp(taxable, order.tax_rate_bp) if order.tax_rate_bp else 0
    order.total = taxable + order.tax_amount
    if order.approval_status == A.APPROVED and order.total > order.approved_total:
        order.requires_reapproval = True
    order.save(update_fields=["labor_total", "parts_total", "other_total", "discount_total", "tax_amount", "total", "requires_reapproval", "updated_at"])
    return order


def _ensure_editable(order):
    if order.status in (S.READY, S.DELIVERED, S.CANCELLED):
        raise BusinessError("اقلام سفارش تعمیرِ تکمیل‌شده یا لغوشده قابل تغییر نیست.")


@transaction.atomic
def add_item(order, user, *, item_type, description, unit_price, quantity=1, discount=0, **extra):
    order = RepairOrder.objects.select_for_update().get(pk=order.pk)
    _ensure_editable(order)
    quantity = Decimal(str(quantity))
    if quantity <= 0 or int(unit_price) < 0:
        raise BusinessError("مقدار یا قیمت نامعتبر است.")
    gross = int((quantity * int(unit_price)).to_integral_value())
    if int(discount) > gross:
        raise BusinessError("تخفیف ردیف بیشتر از مبلغ آن است.")
    stock_item = extra.get("stock_item")
    if stock_item is not None and stock_item.workshop_id != order.workshop_id:
        raise BusinessError("کالای انبار متعلق به این تعمیرگاه نیست.")
    item = RepairOrderItem.objects.create(
        order=order, item_type=item_type, description=description, unit_price=int(unit_price), quantity=quantity, discount=int(discount),
        total=gross - int(discount), added_after_approval=order.approval_status == A.APPROVED, **extra,
    )
    recalculate(order)
    return item


@transaction.atomic
def update_item(item: RepairOrderItem, user, **fields):
    order = RepairOrder.objects.select_for_update().get(pk=item.order_id)
    _ensure_editable(order)
    for key in ("description", "unit_price", "quantity", "discount", "warranty_days", "part_brand", "part_number", "assigned_to"):
        if key in fields:
            setattr(item, key, fields[key])
    gross = int((Decimal(item.quantity) * int(item.unit_price)).to_integral_value())
    if item.discount > gross:
        raise BusinessError("تخفیف ردیف بیشتر از مبلغ آن است.")
    item.total = gross - item.discount
    item.save()
    recalculate(order)
    return item


@transaction.atomic
def remove_item(item, user):
    order = RepairOrder.objects.select_for_update().get(pk=item.order_id)
    _ensure_editable(order)
    item.delete()
    recalculate(order)
    log_action(user, "repair.item_removed", order, {"item": item.description})


@transaction.atomic
def start_inspection(order, user, checklist=None):
    order = RepairOrder.objects.select_for_update().get(pk=order.pk)
    if order.status in (S.RECEIVED,):
        transition(order, S.INSPECTION, user)
    inspection = Inspection.objects.create(order=order, inspector=user)
    for section, label in (checklist or DEFAULT_CHECKLIST):
        InspectionItem.objects.create(inspection=inspection, section=section, label=label)
    return inspection


@transaction.atomic
def send_estimate(order, user, note=""):
    order = RepairOrder.objects.select_for_update().get(pk=order.pk)
    _ensure_editable(order)
    if not order.items.exists():
        raise BusinessError("برای ارسال برآورد، حداقل یک قلم هزینه ثبت کنید.")
    order.estimate_version += 1
    order.estimates.filter(decision="pending").update(decision="superseded")
    snapshot = [{"type": it.item_type, "description": it.description, "quantity": str(it.quantity), "unit_price": it.unit_price,
                 "discount": it.discount, "total": it.total} for it in order.items.all()]
    RepairEstimate.objects.create(order=order, version=order.estimate_version, total=order.total, snapshot=snapshot, customer_note=note)
    order.approval_status = A.PENDING
    order.save(update_fields=["estimate_version", "approval_status", "updated_at"])
    if order.status != S.AWAITING_APPROVAL:
        old = order.status
        order.status = S.AWAITING_APPROVAL
        order.save(update_fields=["status"])
        _history(order, old, S.AWAITING_APPROVAL, user, f"ارسال برآورد نسخه {order.estimate_version}")
    from apps.notifications.services import notify

    notify(order.customer, "estimate", "برآورد هزینه تعمیر", f"برآورد هزینه سفارش {order.number}: {order.total:,} تومان. لطفاً بررسی و تأیید کنید.",
           entity=order, url=f"/customer/repairs/{order.pk}", force_sms=True)
    log_action(user, "repair.estimate_sent", order, {"version": order.estimate_version, "total": order.total})
    return order


@transaction.atomic
def decide_estimate(order, user, approve: bool, note=""):
    order = RepairOrder.objects.select_for_update().get(pk=order.pk)
    if order.customer_id != user.id:
        raise BusinessError("فقط مالک خودرو می‌تواند برآورد را تأیید کند.", status_code=403)
    if order.approval_status != A.PENDING:
        raise BusinessError("برآوردی در انتظار تأیید وجود ندارد.")
    estimate = order.estimates.filter(decision="pending").first()
    if estimate and estimate.total != order.total:
        raise BusinessError("مبلغ سفارش پس از ارسال برآورد تغییر کرده است؛ منتظر برآورد جدید بمانید.", code="estimate_outdated")
    if estimate:
        estimate.decision, estimate.decided_at, estimate.customer_note = ("approved" if approve else "rejected"), timezone.now(), note
        estimate.save()
    order.approval_status = A.APPROVED if approve else A.REJECTED
    if approve:
        order.approved_total, order.approved_at, order.requires_reapproval = order.total, timezone.now(), False
        order.items.update(added_after_approval=False)
    order.save()
    _history(order, order.status, order.status, user, f"{'تأیید' if approve else 'رد'} برآورد توسط مشتری. {note}".strip())
    from apps.notifications.services import notify

    notify(order.workshop.owner, "estimate", "پاسخ مشتری به برآورد", f"برآورد سفارش {order.number} {'تأیید' if approve else 'رد'} شد. {note}".strip(),
           entity=order, url=f"/mechanic/repairs/{order.pk}")
    log_action(user, "repair.estimate_decided", order, {"approved": approve})
    return order


@transaction.atomic
def transition(order, new_status, user, note=""):
    order = RepairOrder.objects.select_for_update().get(pk=order.pk)
    if new_status not in TRANSITIONS.get(order.status, set()):
        raise BusinessError("تغییر وضعیت سفارش تعمیر به این مرحله مجاز نیست.", code="invalid_transition")
    if new_status in REQUIRES_APPROVAL and order.total > 0:
        if order.approval_status != A.APPROVED or order.requires_reapproval:
            raise BusinessError("ادامه کار نیازمند تأیید برآورد هزینه توسط مشتری است.", code="approval_required")
    if new_status == S.CANCELLED and not note:
        raise BusinessError("ذکر دلیل لغو الزامی است.")
    if new_status == S.READY:
        return complete(order, user, note)
    old = order.status
    order.status = new_status
    if new_status == S.CANCELLED:
        order.cancel_reason = note
    if new_status == S.DELIVERED:
        order.delivered_at = timezone.now()
    order.save()
    _history(order, old, new_status, user, note)
    if new_status == S.DELIVERED:
        if order.appointment_id and order.appointment.status == "checked_in":
            from apps.appointments.services import change_status

            change_status(order.appointment, "completed", user)
    _notify_customer(order, "وضعیت تعمیر خودرو", f"وضعیت سفارش {order.number}: {order.get_status_display()}")
    log_action(user, "repair.status", order, {"from": old, "to": new_status})
    return order


@transaction.atomic
def complete(order, user, note=""):
    """Quality check passed → issue final invoice, update service history, register warranties, consume stock."""
    from apps.finance.services import create_invoice
    from apps.inventory.services import ws_issue
    from apps.maintenance.services import create_service_record
    from apps.warranties.services import register_repair_warranties

    order = RepairOrder.objects.select_for_update().get(pk=order.pk)
    if order.final_invoice_id:
        raise BusinessError("فاکتور نهایی قبلاً صادر شده است.")
    for it in order.items.filter(stock_item__isnull=False, stock_issued=False):
        ws_issue(it.stock_item, it.quantity, user, note=f"مصرف در {order.number}", repair_order=order, kind="used")
        it.stock_issued = True
        it.save(update_fields=["stock_issued"])
    items = [{"description": it.description, "quantity": it.quantity, "unit_price": it.unit_price, "discount": it.discount, "item_type": it.item_type}
             for it in order.items.all()]
    invoice = create_invoice(kind="repair", customer=order.customer, items=items, issuer_workshop=order.workshop, repair_order=order,
                             tax_rate_bp=order.tax_rate_bp, due_date=timezone.localdate() + timedelta(days=7))
    order.final_invoice = invoice
    old = order.status
    order.status = S.READY
    order.completed_at = timezone.now()
    order.save()
    _history(order, old, S.READY, user, note or "تکمیل تعمیر و صدور فاکتور")
    record_items = []
    for it in order.items.all():
        record_items.append({"name": it.description, "item_type": "labor" if it.item_type == "labor" else ("part" if it.item_type == "part" else "material"),
                             "quantity": it.quantity, "unit_price": it.unit_price, "maintenance_item": it.maintenance_item,
                             "manufacturer": it.part_brand, "part_number": it.part_number, "product": it.product})
    mechanic_user = order.assigned_mechanic.user if order.assigned_mechanic_id else user
    create_service_record(
        vehicle=order.vehicle, user=user, workshop=order.workshop, repair_order=order, invoice=invoice, verified=True, items=record_items,
        data={"mileage": order.mileage_in, "service_date": timezone.localdate(), "title": f"سفارش تعمیر {order.number}",
              "work_performed": "\n".join(i.description for i in order.items.all()), "technician_notes": order.customer_notes,
              "mechanic": mechanic_user, "labor_cost": order.labor_total, "parts_cost": order.parts_total + order.other_total,
              "discount": order.discount_total, "total": invoice.total},
    )
    register_repair_warranties(order)
    _notify_customer(order, "خودروی شما آماده تحویل است", f"تعمیر سفارش {order.number} تکمیل شد. مبلغ فاکتور: {invoice.total:,} تومان.")
    from apps.notifications.services import notify

    notify(order.customer, "invoice", "صدور فاکتور", f"فاکتور {invoice.number} به مبلغ {invoice.total:,} تومان صادر شد.", entity=invoice,
           url="/customer/invoices")
    log_action(user, "repair.completed", order, {"invoice": invoice.number, "total": invoice.total})
    return order


@transaction.atomic
def create_purchase_request(order, user, item_ids=None, note=""):
    from apps.procurement.models import PurchaseRequest, PurchaseRequestItem

    items = order.items.filter(item_type=RepairOrderItem.ItemType.PART, stock_item__isnull=True)
    if item_ids:
        items = items.filter(pk__in=item_ids)
    if not items.exists():
        raise BusinessError("قطعه‌ای برای درخواست خرید وجود ندارد.")
    pr = PurchaseRequest.objects.create(workshop=order.workshop, repair_order=order, requested_by=user,
                                        note=note or f"قطعات مورد نیاز سفارش {order.number} - {order.vehicle.display_name}")
    for it in items:
        PurchaseRequestItem.objects.create(request=pr, product=it.product, repair_item=it, description=it.description,
                                           quantity=max(int(it.quantity), 1))
    if order.status in TRANSITIONS and S.AWAITING_PARTS in TRANSITIONS[order.status]:
        try:
            transition(order, S.AWAITING_PARTS, user, "ثبت درخواست خرید قطعه")
        except BusinessError:
            pass
    return pr
