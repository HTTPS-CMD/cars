from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from apps.workshops.models import BlockedSlot, Holiday, WorkingHour, WorkshopBranch
from common.audit import log_action
from common.exceptions import BusinessError, ConflictError
from common.jalali import to_jalali
from common.numbering import generate_number

from .models import Appointment, AppointmentStatusHistory

ACTIVE = list(Appointment.ACTIVE_STATUSES)


def _aware(d, t):
    return timezone.make_aware(datetime.combine(d, t), timezone.get_current_timezone())


def overlapping(branch, start, end, exclude_id=None):
    qs = Appointment.objects.filter(branch=branch, status__in=ACTIVE, starts_at__lt=end, ends_at__gt=start)
    if exclude_id:
        qs = qs.exclude(pk=exclude_id)
    return qs


def _peak_overlap(branch, start, end, exclude_id=None) -> int:
    """Maximum number of simultaneous active appointments inside [start, end)."""
    appts = list(overlapping(branch, start, end, exclude_id).values_list("starts_at", "ends_at"))
    if not appts:
        return 0
    events = []
    for s, e in appts:
        events.append((max(s, start), 1))
        events.append((min(e, end), -1))
    events.sort(key=lambda x: (x[0], x[1]))
    peak = cur = 0
    for _, delta in events:
        cur += delta
        peak = max(peak, cur)
    return peak


def branch_window(branch, day):
    if Holiday.objects.filter(branch=branch, date=day).exists():
        return None
    wh = WorkingHour.objects.filter(branch=branch, weekday=day.weekday()).first()
    if not wh or wh.is_closed or not wh.opens_at or not wh.closes_at:
        return None
    return _aware(day, wh.opens_at), _aware(day, wh.closes_at)


def available_slots(branch: WorkshopBranch, day, duration_minutes: int) -> list[dict]:
    window = branch_window(branch, day)
    if not window:
        return []
    opens, closes = window
    step = timedelta(minutes=branch.slot_minutes or 30)
    duration = timedelta(minutes=duration_minutes)
    now = timezone.now()
    blocks = list(BlockedSlot.objects.filter(branch=branch, starts_at__lt=closes, ends_at__gt=opens).values_list("starts_at", "ends_at"))
    slots = []
    cursor = opens
    while cursor + duration <= closes:
        end = cursor + duration
        blocked = any(bs < end and be > cursor for bs, be in blocks)
        used = _peak_overlap(branch, cursor, end) if not blocked else branch.service_bays
        free = max(branch.service_bays - used, 0)
        slots.append({"starts_at": cursor.isoformat(), "ends_at": end.isoformat(), "available": (not blocked) and free > 0 and cursor > now,
                      "remaining_capacity": 0 if blocked else free})
        cursor += step
    return slots


def validate_slot(branch, start, end, exclude_id=None):
    if start <= timezone.now():
        raise BusinessError("زمان انتخاب‌شده گذشته است.", code="slot_in_past")
    local_start = timezone.localtime(start)
    window = branch_window(branch, local_start.date())
    if not window:
        raise BusinessError("تعمیرگاه در این روز تعطیل است.", code="branch_closed")
    if start < window[0] or end > window[1]:
        raise BusinessError("زمان انتخاب‌شده خارج از ساعات کاری تعمیرگاه است.", code="outside_hours")
    step = branch.slot_minutes or 30
    if (local_start.hour * 60 + local_start.minute - (timezone.localtime(window[0]).hour * 60 + timezone.localtime(window[0]).minute)) % step:
        raise BusinessError("زمان باید با بازه‌های نوبت‌دهی تعمیرگاه هم‌خوان باشد.", code="slot_misaligned")
    if BlockedSlot.objects.filter(branch=branch, starts_at__lt=end, ends_at__gt=start).exists():
        raise ConflictError("این بازه زمانی توسط تعمیرگاه مسدود شده است.", code="slot_blocked")
    if _peak_overlap(branch, start, end, exclude_id) >= branch.service_bays:
        raise ConflictError("ظرفیت این بازه زمانی تکمیل شده است. زمان دیگری انتخاب کنید.", code="slot_full")


def _history(appt, old, new, user, note=""):
    AppointmentStatusHistory.objects.create(appointment=appt, from_status=old, to_status=new, changed_by=user, note=note)


@transaction.atomic
def book_appointment(*, customer, vehicle, branch, workshop_service=None, starts_at, customer_notes="", at_home=False,
                     service_address="", source=Appointment.Source.ONLINE, created_by=None):
    # Serialize bookings per branch: concurrent requests wait here, so capacity checks are race-free.
    branch = WorkshopBranch.objects.select_for_update().select_related("workshop").get(pk=branch.pk)
    workshop = branch.workshop
    if source == Appointment.Source.ONLINE:
        if not workshop.is_verified:
            raise BusinessError("این تعمیرگاه هنوز تأیید نشده و نوبت آنلاین نمی‌پذیرد.", code="workshop_not_verified")
        if vehicle.owner_id != customer.id:
            raise BusinessError("این خودرو متعلق به شما نیست.", status_code=403)
    if not branch.is_active:
        raise BusinessError("این شعبه فعال نیست.")
    if workshop_service is not None and (workshop_service.workshop_id != workshop.id or not workshop_service.is_active):
        raise BusinessError("خدمت انتخاب‌شده در این تعمیرگاه ارائه نمی‌شود.")
    if at_home and not (workshop.home_service and (workshop_service is None or workshop_service.at_home_available)):
        raise BusinessError("خدمات در محل برای این مورد ارائه نمی‌شود.")
    duration = workshop_service.duration_minutes if workshop_service else (branch.slot_minutes or 30)
    end = starts_at + timedelta(minutes=duration)
    validate_slot(branch, starts_at, end)
    if Appointment.objects.filter(vehicle=vehicle, status__in=ACTIVE, starts_at__lt=end, ends_at__gt=starts_at).exists():
        raise ConflictError("این خودرو در این بازه زمانی نوبت دیگری دارد.", code="vehicle_double_booked")

    from apps.workshops.services import service_price_for

    auto = workshop.auto_confirm_bookings and source == Appointment.Source.ONLINE
    status = Appointment.Status.CONFIRMED if (auto or source != Appointment.Source.ONLINE) else Appointment.Status.PENDING
    appt = Appointment.objects.create(
        number=generate_number(Appointment, "APT"), customer=customer, vehicle=vehicle, workshop=workshop, branch=branch,
        workshop_service=workshop_service, starts_at=starts_at, ends_at=end, status=status, source=source, at_home=at_home,
        service_address=service_address, customer_notes=customer_notes, created_by=created_by or customer,
        estimated_price=service_price_for(workshop_service, vehicle) if workshop_service else 0,
        confirmed_at=timezone.now() if status == Appointment.Status.CONFIRMED else None,
    )
    _history(appt, "", status, created_by or customer, "ثبت نوبت")
    from apps.vehicles.services import grant_access

    grant_access(vehicle, workshop, customer, days=60)
    from apps.notifications.services import notify

    when = timezone.localtime(starts_at)
    if status == Appointment.Status.CONFIRMED:
        notify(customer, "appointment", "نوبت شما تأیید شد", f"نوبت {appt.number} در {workshop.name} ثبت و تأیید شد.", entity=appt,
               url=f"/customer/appointments/{appt.pk}")
    else:
        notify(customer, "appointment", "درخواست نوبت ثبت شد", f"درخواست نوبت {appt.number} برای {workshop.name} ثبت شد و در انتظار تأیید است.",
               entity=appt, url=f"/customer/appointments/{appt.pk}")
    notify(workshop.owner, "appointment", "درخواست نوبت جدید", f"نوبت جدید {appt.number} برای {to_jalali(when)} ثبت شد.", entity=appt,
           url="/mechanic/booking-requests")
    return appt


TRANSITIONS = {
    Appointment.Status.PENDING: {Appointment.Status.CONFIRMED, Appointment.Status.REJECTED, Appointment.Status.CANCELLED},
    Appointment.Status.CONFIRMED: {Appointment.Status.CHECKED_IN, Appointment.Status.CANCELLED, Appointment.Status.NO_SHOW, Appointment.Status.COMPLETED},
    Appointment.Status.CHECKED_IN: {Appointment.Status.COMPLETED, Appointment.Status.CANCELLED},
}

MESSAGES = {
    Appointment.Status.CONFIRMED: ("نوبت شما تأیید شد", "نوبت {n} در {w} تأیید شد."),
    Appointment.Status.REJECTED: ("نوبت شما رد شد", "متأسفانه نوبت {n} در {w} رد شد. {r}"),
    Appointment.Status.CANCELLED: ("نوبت لغو شد", "نوبت {n} در {w} لغو شد. {r}"),
    Appointment.Status.CHECKED_IN: ("خودرو پذیرش شد", "خودروی شما برای نوبت {n} پذیرش شد."),
    Appointment.Status.COMPLETED: ("خدمت انجام شد", "خدمت نوبت {n} در {w} انجام شد."),
    Appointment.Status.NO_SHOW: ("عدم حضور", "برای نوبت {n} حضور شما ثبت نشد."),
}


@transaction.atomic
def change_status(appt: Appointment, new_status: str, user, reason: str = ""):
    appt = Appointment.objects.select_for_update().get(pk=appt.pk)
    if new_status not in TRANSITIONS.get(appt.status, set()):
        raise BusinessError(f"تغییر وضعیت از «{appt.get_status_display()}» به وضعیت درخواستی مجاز نیست.", code="invalid_transition")
    if new_status in (Appointment.Status.REJECTED,) and not reason:
        raise BusinessError("ذکر دلیل رد نوبت الزامی است.")
    old = appt.status
    appt.status = new_status
    if new_status == Appointment.Status.CONFIRMED:
        appt.confirmed_at = timezone.now()
    if new_status == Appointment.Status.REJECTED:
        appt.rejection_reason = reason
    if new_status == Appointment.Status.CANCELLED:
        appt.cancel_reason, appt.cancelled_by = reason, user
    appt.save()
    _history(appt, old, new_status, user, reason)
    title, body = MESSAGES[new_status]
    from apps.notifications.services import notify

    target = appt.workshop.owner if user.id == appt.customer_id else appt.customer
    notify(target, "appointment", title, body.format(n=appt.number, w=appt.workshop.name, r=reason).strip(), entity=appt,
           url=f"/customer/appointments/{appt.pk}" if target == appt.customer else "/mechanic/appointments")
    log_action(user, "appointment.status", appt, {"from": old, "to": new_status, "reason": reason})
    return appt


@transaction.atomic
def reschedule(appt: Appointment, new_start, user):
    appt = Appointment.objects.select_for_update().get(pk=appt.pk)
    if appt.status not in (Appointment.Status.PENDING, Appointment.Status.CONFIRMED):
        raise BusinessError("فقط نوبت‌های فعال قابل جابه‌جایی هستند.")
    WorkshopBranch.objects.select_for_update().get(pk=appt.branch_id)
    duration = appt.ends_at - appt.starts_at
    new_end = new_start + duration
    validate_slot(appt.branch, new_start, new_end, exclude_id=appt.pk)
    if Appointment.objects.filter(vehicle=appt.vehicle, status__in=ACTIVE, starts_at__lt=new_end, ends_at__gt=new_start).exclude(pk=appt.pk).exists():
        raise ConflictError("این خودرو در بازه جدید نوبت دیگری دارد.", code="vehicle_double_booked")
    old = appt.starts_at
    appt.starts_at, appt.ends_at, appt.reminder_sent_at = new_start, new_end, None
    if user.id == appt.customer_id and not appt.workshop.auto_confirm_bookings:
        appt.status = Appointment.Status.PENDING
    appt.save()
    _history(appt, appt.status, appt.status, user, f"جابه‌جایی از {to_jalali(old)}")
    from apps.notifications.services import notify

    target = appt.workshop.owner if user.id == appt.customer_id else appt.customer
    notify(target, "appointment", "تغییر زمان نوبت", f"زمان نوبت {appt.number} به {to_jalali(new_start)} تغییر کرد.", entity=appt)
    return appt
