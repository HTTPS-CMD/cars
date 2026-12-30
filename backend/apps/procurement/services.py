from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.suppliers.models import SupplierProfile
from apps.workshops.models import VerificationStatus
from common.audit import log_action
from common.exceptions import BusinessError
from common.numbering import generate_number

from .models import RFQ, NegotiationMessage, PurchaseRequest, QuotationItem, RFQItem, RFQRecipient, SupplierQuotation

Q_ = SupplierQuotation.Status


def eligible_suppliers(rfq: RFQ):
    """Verified suppliers matching requested categories/brands or serving the delivery region."""
    qs = SupplierProfile.objects.filter(verification_status=VerificationStatus.APPROVED)
    cat_ids = {i.category_id for i in rfq.items.all() if i.category_id} | {i.product.category_id for i in rfq.items.all() if i.product_id}
    product_suppliers = {i.product.supplier_id for i in rfq.items.all() if i.product_id}
    if cat_ids:
        qs = qs.filter(Q(categories__in=cat_ids) | Q(products__category_id__in=cat_ids) | Q(pk__in=product_suppliers))
    return qs.distinct()


@transaction.atomic
def create_rfq(workshop, user, *, items, title, delivery_city, response_deadline, delivery_address="", delivery_deadline=None, notes="",
               vehicle_brand=None, vehicle_model=None, vehicle_year=None, purchase_request=None, supplier_ids=None):
    if not workshop.is_verified:
        raise BusinessError("ارسال استعلام پس از تأیید تعمیرگاه امکان‌پذیر است.", code="workshop_not_verified")
    if response_deadline <= timezone.now():
        raise BusinessError("مهلت پاسخ باید در آینده باشد.")
    if not items:
        raise BusinessError("حداقل یک قلم کالا برای استعلام لازم است.")
    rfq = RFQ.objects.create(
        number=generate_number(RFQ, "RFQ"), workshop=workshop, requested_by=user, title=title, delivery_city=delivery_city,
        delivery_address=delivery_address, delivery_deadline=delivery_deadline, response_deadline=response_deadline, notes=notes,
        vehicle_brand=vehicle_brand, vehicle_model=vehicle_model, vehicle_year=vehicle_year, purchase_request=purchase_request,
    )
    for it in items:
        RFQItem.objects.create(rfq=rfq, product=it.get("product"), category=it.get("category") or (it["product"].category if it.get("product") else None),
                               description=it["description"], part_number=it.get("part_number", ""), quantity=int(it.get("quantity", 1)),
                               specifications=it.get("specifications", ""))
    suppliers = eligible_suppliers(rfq)
    if supplier_ids:
        suppliers = SupplierProfile.objects.filter(pk__in=supplier_ids, verification_status=VerificationStatus.APPROVED)
    from apps.notifications.services import notify

    count = 0
    for sup in suppliers:
        RFQRecipient.objects.get_or_create(rfq=rfq, supplier=sup)
        notify(sup.owner, "rfq", "استعلام قیمت جدید", f"استعلام {rfq.number} «{title}» از {workshop.name} دریافت شد.", entity=rfq, url=f"/supplier/rfqs/{rfq.pk}")
        count += 1
    if purchase_request:
        purchase_request.status = PurchaseRequest.Status.RFQ_SENT
        purchase_request.save(update_fields=["status", "updated_at"])
    log_action(user, "rfq.created", rfq, {"recipients": count})
    return rfq


@transaction.atomic
def submit_quotation(supplier, user, rfq: RFQ, *, items, delivery_cost=0, delivery_days=1, valid_until, warranty_terms="", payment_terms="", notes=""):
    rfq = RFQ.objects.select_for_update().get(pk=rfq.pk)
    if rfq.status != RFQ.Status.OPEN or rfq.response_deadline <= timezone.now():
        raise BusinessError("مهلت پاسخ به این استعلام به پایان رسیده است.", code="rfq_closed")
    if not RFQRecipient.objects.filter(rfq=rfq, supplier=supplier).exists():
        raise BusinessError("این استعلام برای شما ارسال نشده است.", status_code=403)
    if valid_until <= timezone.now():
        raise BusinessError("اعتبار پیشنهاد باید در آینده باشد.")
    quotation = SupplierQuotation.objects.filter(rfq=rfq, supplier=supplier).first()
    if quotation and quotation.status in (Q_.ACCEPTED, Q_.REJECTED):
        raise BusinessError("پیشنهاد شما قبلاً بررسی شده است.")
    if quotation:
        quotation.items.all().delete()
        quotation.revision += 1
        quotation.status = Q_.SUBMITTED
    else:
        quotation = SupplierQuotation(rfq=rfq, supplier=supplier)
    quotation.submitted_by, quotation.delivery_cost, quotation.delivery_days = user, int(delivery_cost), int(delivery_days)
    quotation.valid_until, quotation.warranty_terms, quotation.payment_terms, quotation.notes = valid_until, warranty_terms, payment_terms, notes
    quotation.save()
    rfq_items = {i.pk: i for i in rfq.items.all()}
    total = 0
    for it in items:
        rfq_item = rfq_items.get(int(it["rfq_item_id"]))
        if rfq_item is None:
            raise BusinessError("قلم استعلام نامعتبر است.")
        product = it.get("product")
        if product is not None and product.supplier_id != supplier.id:
            raise BusinessError("کالای انتخاب‌شده متعلق به شما نیست.")
        unit = int(it["unit_price"])
        if unit <= 0:
            raise BusinessError("قیمت واحد باید مثبت باشد.")
        QuotationItem.objects.create(quotation=quotation, rfq_item=rfq_item, product=product, unit_price=unit,
                                     available_quantity=int(it.get("available_quantity", rfq_item.quantity)), min_order_qty=int(it.get("min_order_qty", 1)),
                                     warranty_months=int(it.get("warranty_months", 0)), brand_name=it.get("brand_name", ""), notes=it.get("notes", ""))
        total += unit * min(rfq_item.quantity, int(it.get("available_quantity", rfq_item.quantity)))
    quotation.items_total = total
    quotation.total = total + quotation.delivery_cost
    quotation.save(update_fields=["items_total", "total"])
    from apps.notifications.services import notify

    notify(rfq.requested_by, "rfq", "پیشنهاد قیمت جدید", f"{supplier.company_name} برای استعلام {rfq.number} پیشنهاد {quotation.total:,} تومان ارسال کرد.",
           entity=rfq, url=f"/mechanic/rfqs/{rfq.pk}")
    return quotation


def compare_quotations(rfq: RFQ):
    rows = []
    for q in rfq.quotations.exclude(status__in=[Q_.WITHDRAWN]).select_related("supplier").prefetch_related("items"):
        covered = {i.rfq_item_id for i in q.items.all() if i.available_quantity > 0}
        rows.append({"id": q.id, "supplier": q.supplier.company_name, "supplier_id": q.supplier_id, "rating": float(q.supplier.rating_avg),
                     "city": q.supplier.city, "total": q.total, "delivery_cost": q.delivery_cost, "delivery_days": q.delivery_days,
                     "valid_until": q.valid_until, "status": q.status, "coverage": round(len(covered) * 100 / max(rfq.items.count(), 1)),
                     "warranty_terms": q.warranty_terms, "payment_terms": q.payment_terms})
    if rows:
        best_price = min(r["total"] for r in rows)
        fastest = min(r["delivery_days"] for r in rows)
        for r in rows:
            r["best_price"] = r["total"] == best_price
            r["fastest"] = r["delivery_days"] == fastest
    return sorted(rows, key=lambda r: (-r["coverage"], r["total"]))


@transaction.atomic
def counter_offer(quotation, user, proposed_total: int, message: str):
    quotation = SupplierQuotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status not in (Q_.SUBMITTED, Q_.COUNTERED):
        raise BusinessError("امکان ارسال پیشنهاد متقابل وجود ندارد.")
    if int(proposed_total) <= 0:
        raise BusinessError("مبلغ پیشنهادی نامعتبر است.")
    quotation.counter_total, quotation.status = int(proposed_total), Q_.COUNTERED
    quotation.save(update_fields=["counter_total", "status", "updated_at"])
    msg = NegotiationMessage.objects.create(quotation=quotation, sender=user, body=message, proposed_total=int(proposed_total))
    from apps.notifications.services import notify

    notify(quotation.supplier.owner, "rfq", "پیشنهاد متقابل", f"برای استعلام {quotation.rfq.number} مبلغ {int(proposed_total):,} تومان پیشنهاد شد.",
           entity=quotation.rfq, url=f"/supplier/rfqs/{quotation.rfq_id}")
    return msg


def negotiation_message(quotation, user, body, proposed_total=0):
    msg = NegotiationMessage.objects.create(quotation=quotation, sender=user, body=body, proposed_total=int(proposed_total or 0))
    from apps.notifications.services import notify

    other = quotation.supplier.owner if user.id == quotation.rfq.requested_by_id else quotation.rfq.requested_by
    notify(other, "rfq", "پیام مذاکره", f"پیام جدید درباره استعلام {quotation.rfq.number}", entity=quotation.rfq)
    return msg


@transaction.atomic
def supplier_accept_counter(quotation, user):
    quotation = SupplierQuotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status != Q_.COUNTERED or not quotation.counter_total:
        raise BusinessError("پیشنهاد متقابلی برای پذیرش وجود ندارد.")
    quotation.total = quotation.counter_total
    quotation.status = Q_.SUBMITTED
    quotation.save(update_fields=["total", "status", "updated_at"])
    NegotiationMessage.objects.create(quotation=quotation, sender=user, body="پیشنهاد متقابل پذیرفته شد.", proposed_total=quotation.total)
    return quotation


@transaction.atomic
def accept_quotation(quotation, user, shipping: dict | None = None):
    from apps.orders.services import place_order

    quotation = SupplierQuotation.objects.select_for_update().select_related("rfq", "supplier").get(pk=quotation.pk)
    rfq = RFQ.objects.select_for_update().get(pk=quotation.rfq_id)
    if rfq.requested_by_id != user.id and rfq.workshop.owner_id != user.id:
        raise BusinessError("دسترسی غیرمجاز.", status_code=403)
    if rfq.status != RFQ.Status.OPEN:
        raise BusinessError("این استعلام دیگر باز نیست.")
    if quotation.status not in (Q_.SUBMITTED, Q_.COUNTERED):
        raise BusinessError("این پیشنهاد قابل پذیرش نیست.")
    if quotation.valid_until <= timezone.now():
        quotation.status = Q_.EXPIRED
        quotation.save(update_fields=["status"])
        raise BusinessError("اعتبار این پیشنهاد به پایان رسیده است.", code="quotation_expired")
    lines = []
    for qi in quotation.items.select_related("rfq_item", "product"):
        if qi.product is None:
            raise BusinessError("برای تبدیل به سفارش، تأمین‌کننده باید کالای هر ردیف را مشخص کرده باشد.", code="quotation_missing_product")
        qty = min(qi.rfq_item.quantity, qi.available_quantity)
        if qty > 0:
            lines.append((qi.product, qty, qi.unit_price))
    # Negotiated total (counteroffer accepted by supplier) is applied as an order-level discount.
    items_total = sum(q * p for _, q, p in lines)
    order = place_order(
        buyer=user, supplier=quotation.supplier, lines=lines, source="rfq", buyer_workshop=rfq.workshop, purchase_request=rfq.purchase_request,
        shipping=shipping or {"city": rfq.delivery_city, "address": rfq.delivery_address}, shipping_cost=quotation.delivery_cost,
        repair_order=rfq.purchase_request.repair_order if rfq.purchase_request_id else None, note=f"بر اساس استعلام {rfq.number}",
    )
    negotiated_discount = max(items_total + quotation.delivery_cost - quotation.total, 0)
    if negotiated_discount:
        order.discount += negotiated_discount
        order.total -= negotiated_discount
        order.save(update_fields=["discount", "total"])
    quotation.status, quotation.order = Q_.ACCEPTED, order
    quotation.save(update_fields=["status", "order", "updated_at"])
    rfq.quotations.exclude(pk=quotation.pk).filter(status__in=[Q_.SUBMITTED, Q_.COUNTERED]).update(status=Q_.REJECTED)
    rfq.status, rfq.awarded_quotation = RFQ.Status.AWARDED, quotation
    rfq.save(update_fields=["status", "awarded_quotation", "updated_at"])
    if rfq.purchase_request_id:
        PurchaseRequest.objects.filter(pk=rfq.purchase_request_id).update(status=PurchaseRequest.Status.ORDERED)
        ro = rfq.purchase_request.repair_order
        if ro and ro.status == "awaiting_parts":
            from apps.repairs.services import transition

            transition(ro, "parts_ordered", user, f"سفارش {order.number}")
    from apps.notifications.services import notify

    notify(quotation.supplier.owner, "rfq", "پیشنهاد شما پذیرفته شد", f"پیشنهاد شما برای استعلام {rfq.number} پذیرفته و سفارش {order.number} ایجاد شد.",
           entity=order, url=f"/supplier/orders/{order.pk}")
    for other in rfq.quotations.filter(status=Q_.REJECTED).select_related("supplier"):
        notify(other.supplier.owner, "rfq", "نتیجه استعلام", f"استعلام {rfq.number} به تأمین‌کننده دیگری واگذار شد.", entity=rfq)
    log_action(user, "rfq.awarded", rfq, {"quotation": quotation.pk, "order": order.number})
    return order


@transaction.atomic
def reject_quotation(quotation, user, reason=""):
    quotation = SupplierQuotation.objects.select_for_update().get(pk=quotation.pk)
    if quotation.status not in (Q_.SUBMITTED, Q_.COUNTERED):
        raise BusinessError("این پیشنهاد قابل رد نیست.")
    quotation.status = Q_.REJECTED
    quotation.save(update_fields=["status", "updated_at"])
    if reason:
        NegotiationMessage.objects.create(quotation=quotation, sender=user, body=f"رد پیشنهاد: {reason}")
    return quotation


def expire_due() -> dict:
    now = timezone.now()
    q = SupplierQuotation.objects.filter(status__in=[Q_.SUBMITTED, Q_.COUNTERED], valid_until__lte=now).update(status=Q_.EXPIRED)
    r = RFQ.objects.filter(status=RFQ.Status.OPEN, response_deadline__lte=now - timedelta(days=7)).update(status=RFQ.Status.EXPIRED)
    return {"quotations": q, "rfqs": r}
