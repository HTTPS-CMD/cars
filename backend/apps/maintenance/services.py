"""
Maintenance scheduling engine.

For every active maintenance item the most specific matching MaintenanceRule is selected for the
vehicle (trim > generation > model > engine > year range > brand > generic). The next due point is
`last service (or vehicle baseline) + interval`, separately for mileage and time. Reminders are keyed
by the due cycle so the periodic job can run any number of times without duplicates.
"""
from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from common.audit import log_action
from common.exceptions import BusinessError

from .models import (
    MaintenanceItem,
    MaintenanceReminder,
    MaintenanceRule,
    MaintenanceSchedule,
    ServiceRecordCorrection,
    ServiceRecordItem,
    VehicleServiceRecord,
)


def matching_rules_q(vehicle):
    engine_id = vehicle.engine_id or (vehicle.trim.engine_id if vehicle.trim_id else None)
    return (
        Q(is_active=True)
        & (Q(brand__isnull=True) | Q(brand_id=vehicle.brand_id))
        & (Q(model__isnull=True) | Q(model_id=vehicle.model_id))
        & (Q(generation__isnull=True) | Q(generation_id=vehicle.generation_id))
        & (Q(trim__isnull=True) | Q(trim_id=vehicle.trim_id))
        & (Q(engine__isnull=True) | Q(engine_id=engine_id))
        & (Q(year_from__isnull=True) | Q(year_from__lte=vehicle.year))
        & (Q(year_to__isnull=True) | Q(year_to__gte=vehicle.year))
    )


def applicable_rules(vehicle) -> dict[int, MaintenanceRule]:
    best: dict[int, MaintenanceRule] = {}
    for rule in MaintenanceRule.objects.filter(matching_rules_q(vehicle), item__is_active=True).select_related("item"):
        current = best.get(rule.item_id)
        if current is None or rule.specificity() > current.specificity() or (
            rule.specificity() == current.specificity() and rule.source == MaintenanceRule.Source.MANUFACTURER and current.source != rule.source
        ):
            best[rule.item_id] = rule
    return best


def compute_status(vehicle, rule, next_km, next_date, today=None):
    today = today or timezone.localdate()
    km_over = next_km is not None and vehicle.current_mileage >= next_km
    date_over = next_date is not None and today >= next_date
    if km_over or date_over:
        return MaintenanceSchedule.Status.OVERDUE, ("mileage" if km_over else "date")
    km_soon = next_km is not None and vehicle.current_mileage >= next_km - rule.remind_before_km
    date_soon = next_date is not None and today >= next_date - timedelta(days=rule.remind_before_days)
    if km_soon or date_soon:
        return MaintenanceSchedule.Status.UPCOMING, ("mileage" if km_soon else "date")
    return MaintenanceSchedule.Status.OK, ""


@transaction.atomic
def recompute_vehicle_schedules(vehicle):
    rules = applicable_rules(vehicle)
    baseline_date = vehicle.purchase_date or timezone.localdate(vehicle.created_at)
    touched = []
    for item_id, rule in rules.items():
        last_item = (
            ServiceRecordItem.objects.filter(record__vehicle=vehicle, record__deleted_at__isnull=True, maintenance_item_id=item_id)
            .select_related("record").order_by("-record__service_date", "-record__mileage").first()
        )
        last_km = last_item.record.mileage if last_item else None
        last_date = last_item.record.service_date if last_item else None
        base_km = last_km if last_km is not None else vehicle.initial_mileage
        base_date = last_date or baseline_date
        next_km = base_km + rule.mileage_interval_km if rule.mileage_interval_km else None
        next_date = base_date + timedelta(days=rule.time_interval_days) if rule.time_interval_days else None
        status, _ = compute_status(vehicle, rule, next_km, next_date)
        schedule, _ = MaintenanceSchedule.objects.update_or_create(
            vehicle=vehicle, item_id=item_id,
            defaults={"rule": rule, "last_service_km": last_km, "last_service_date": last_date, "last_record": last_item.record if last_item else None,
                      "next_due_km": next_km, "next_due_date": next_date, "status": status},
        )
        touched.append(schedule.pk)
    MaintenanceSchedule.objects.filter(vehicle=vehicle).exclude(pk__in=touched).delete()
    return MaintenanceSchedule.objects.filter(vehicle=vehicle).select_related("item", "rule")


def schedule_summary(schedule: MaintenanceSchedule, vehicle) -> dict:
    remaining_km = schedule.next_due_km - vehicle.current_mileage if schedule.next_due_km is not None else None
    remaining_days = (schedule.next_due_date - timezone.localdate()).days if schedule.next_due_date else None
    progress = None
    if schedule.rule and schedule.rule.mileage_interval_km and remaining_km is not None:
        used = schedule.rule.mileage_interval_km - remaining_km
        progress = max(0, min(100, round(used * 100 / schedule.rule.mileage_interval_km)))
    elif schedule.rule and schedule.rule.time_interval_days and remaining_days is not None:
        used = schedule.rule.time_interval_days - remaining_days
        progress = max(0, min(100, round(used * 100 / schedule.rule.time_interval_days)))
    return {"remaining_km": remaining_km, "remaining_days": remaining_days, "progress": progress}


def vehicle_health_score(vehicle) -> int:
    schedules = list(vehicle.maintenance_schedules.all())
    if not schedules:
        return 100
    penalty = sum(25 if s.status == MaintenanceSchedule.Status.OVERDUE else 8 if s.status == MaintenanceSchedule.Status.UPCOMING else 0 for s in schedules)
    return max(0, 100 - penalty)


def generate_reminders(vehicle=None) -> int:
    """Idempotent: one reminder per (schedule, kind, due cycle)."""
    from apps.notifications.services import notify

    qs = MaintenanceSchedule.objects.filter(status__in=[MaintenanceSchedule.Status.UPCOMING, MaintenanceSchedule.Status.OVERDUE],
                                            vehicle__deleted_at__isnull=True).select_related("vehicle", "vehicle__owner", "vehicle__brand", "vehicle__model", "item", "rule")
    if vehicle is not None:
        qs = qs.filter(vehicle=vehicle)
    created = 0
    for schedule in qs:
        v = schedule.vehicle
        status, trigger = compute_status(v, schedule.rule, schedule.next_due_km, schedule.next_due_date) if schedule.rule else (schedule.status, "mileage")
        kind = MaintenanceReminder.Kind.OVERDUE if status == MaintenanceSchedule.Status.OVERDUE else MaintenanceReminder.Kind.UPCOMING
        cycle_key = f"{schedule.next_due_km or '-'}|{schedule.next_due_date or '-'}"
        summary = schedule_summary(schedule, v)
        if kind == MaintenanceReminder.Kind.OVERDUE:
            message = f"زمان {schedule.item.name} خودروی {v.display_name} گذشته است. لطفاً هرچه زودتر اقدام کنید."
        elif trigger == "mileage" and summary["remaining_km"] is not None:
            message = f"حدود {summary['remaining_km']:,} کیلومتر تا {schedule.item.name} خودروی {v.display_name} باقی مانده است."
        else:
            message = f"{summary['remaining_days']} روز تا موعد {schedule.item.name} خودروی {v.display_name} باقی مانده است."
        try:
            with transaction.atomic():
                reminder = MaintenanceReminder.objects.create(
                    schedule=schedule, vehicle=v, user=v.owner, kind=kind, trigger=trigger, cycle_key=cycle_key, message=message
                )
        except IntegrityError:
            continue
        ntype = "maintenance_overdue" if kind == MaintenanceReminder.Kind.OVERDUE else "maintenance_upcoming"
        notification = notify(v.owner, ntype, "یادآوری سرویس دوره‌ای" if kind == "upcoming" else "سرویس عقب‌افتاده", message,
                              entity=schedule, url=f"/customer/vehicles/{v.pk}/maintenance")
        reminder.notification = notification
        reminder.save(update_fields=["notification"])
        created += 1
    return created


@transaction.atomic
def create_service_record(*, vehicle, user, data: dict, items: list[dict], workshop=None, repair_order=None, invoice=None, verified=False):
    from apps.vehicles.services import update_mileage

    mileage = int(data["mileage"])
    service_date = data.get("service_date") or timezone.localdate()
    if service_date > timezone.localdate():
        raise BusinessError("تاریخ سرویس نمی‌تواند در آینده باشد.")
    record = VehicleServiceRecord.objects.create(
        vehicle=vehicle, workshop=workshop, workshop_name=data.get("workshop_name", "") or (workshop.name if workshop else ""),
        mechanic=data.get("mechanic"), repair_order=repair_order, invoice=invoice, category=data.get("category"),
        service_date=service_date, mileage=mileage, title=data["title"], work_performed=data.get("work_performed", ""),
        technician_notes=data.get("technician_notes", ""), source=VehicleServiceRecord.Source.WORKSHOP if workshop else VehicleServiceRecord.Source.CUSTOMER,
        is_verified=verified, created_by=user,
    )
    labor = parts = 0
    for it in items:
        qty = Decimal(str(it.get("quantity", 1)))
        unit = int(it.get("unit_price", 0))
        total = int((qty * unit).to_integral_value())
        item_type = it.get("item_type", ServiceRecordItem.ItemType.PART)
        ServiceRecordItem.objects.create(
            record=record, maintenance_item=it.get("maintenance_item"), item_type=item_type, name=it["name"],
            manufacturer=it.get("manufacturer", ""), part_number=it.get("part_number", ""), serial_number=it.get("serial_number", ""),
            specification=it.get("specification", ""), quantity=qty, unit_price=unit, total=total, product=it.get("product"),
        )
        if item_type == ServiceRecordItem.ItemType.LABOR:
            labor += total
        else:
            parts += total
    record.labor_cost = int(data.get("labor_cost") or labor)
    record.parts_cost = int(data.get("parts_cost") or parts)
    record.discount = int(data.get("discount") or 0)
    record.total = int(data.get("total") or max(record.labor_cost + record.parts_cost - record.discount, 0))
    record.save(update_fields=["labor_cost", "parts_cost", "discount", "total"])
    if mileage > vehicle.current_mileage:
        update_mileage(vehicle, mileage, user, source="workshop" if workshop else "customer")
    else:
        recompute_vehicle_schedules(vehicle)
        generate_reminders(vehicle=vehicle)
    log_action(user, "service_record.created", record, {"vehicle": vehicle.pk, "verified": verified})
    return record


CORRECTABLE_FIELDS = {"service_date", "mileage", "title", "work_performed", "technician_notes", "labor_cost", "parts_cost", "discount", "total"}


def request_correction(user, record, changes: dict, reason: str):
    bad = set(changes) - CORRECTABLE_FIELDS
    if bad:
        raise BusinessError(f"فیلدهای غیرقابل اصلاح: {', '.join(sorted(bad))}")
    if not reason:
        raise BusinessError("ذکر دلیل اصلاح الزامی است.")
    previous = {k: str(getattr(record, k)) for k in changes}
    corr = ServiceRecordCorrection.objects.create(record=record, requested_by=user, proposed_changes={k: str(v) for k, v in changes.items()},
                                                  previous_values=previous, reason=reason)
    log_action(user, "service_record.correction_requested", record, {"changes": corr.proposed_changes})
    return corr


@transaction.atomic
def review_correction(actor, correction, approve: bool, note: str = ""):
    correction = ServiceRecordCorrection.objects.select_for_update().get(pk=correction.pk)
    if correction.status != ServiceRecordCorrection.Status.PENDING:
        raise BusinessError("این درخواست قبلاً بررسی شده است.")
    record = correction.record
    if approve:
        for field, value in correction.proposed_changes.items():
            model_field = record._meta.get_field(field)
            setattr(record, field, model_field.to_python(value))
        record.save()
        recompute_vehicle_schedules(record.vehicle)
    correction.status = ServiceRecordCorrection.Status.APPROVED if approve else ServiceRecordCorrection.Status.REJECTED
    correction.reviewed_by, correction.reviewed_at, correction.review_note = actor, timezone.now(), note
    correction.save()
    log_action(actor, "service_record.correction_reviewed", record, {"approved": approve, "changes": correction.proposed_changes, "previous": correction.previous_values})
    return correction


def can_edit_record(user, record) -> bool:
    """Verified records are locked; unverified customer records may be edited by the owner."""
    if record.is_verified:
        return False
    return record.vehicle.owner_id == user.id and record.source == VehicleServiceRecord.Source.CUSTOMER


def items_for_vehicle(vehicle):
    return MaintenanceItem.objects.filter(pk__in=applicable_rules(vehicle).keys())
