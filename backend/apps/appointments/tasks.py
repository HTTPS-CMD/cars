from datetime import timedelta

from celery import shared_task
from django.db import transaction
from django.utils import timezone


@shared_task
def send_appointment_reminders():
    from apps.administration.services import get_setting
    from apps.notifications.services import notify
    from common.jalali import to_jalali

    from .models import Appointment

    hours = int(get_setting("appointment_reminder_hours", 24))
    now = timezone.now()
    sent = 0
    for appt in Appointment.objects.filter(status=Appointment.Status.CONFIRMED, reminder_sent_at__isnull=True, starts_at__gt=now,
                                           starts_at__lte=now + timedelta(hours=hours)).select_related("customer", "workshop"):
        with transaction.atomic():
            locked = Appointment.objects.select_for_update().get(pk=appt.pk)
            if locked.reminder_sent_at:
                continue
            notify(appt.customer, "appointment_reminder", "یادآوری نوبت", f"نوبت شما در {appt.workshop.name} در {to_jalali(appt.starts_at)} است.",
                   entity=appt, url=f"/customer/appointments/{appt.pk}")
            locked.reminder_sent_at = now
            locked.save(update_fields=["reminder_sent_at"])
            sent += 1
    return sent


@shared_task
def mark_overdue_appointments():
    """Pending requests whose time passed are cancelled; confirmed ones become no-shows after a grace period."""
    from .models import Appointment, AppointmentStatusHistory

    now = timezone.now()
    expired = 0
    for appt in Appointment.objects.filter(status=Appointment.Status.PENDING, starts_at__lt=now):
        appt.status, appt.cancel_reason = Appointment.Status.CANCELLED, "عدم تأیید تعمیرگاه تا زمان نوبت"
        appt.save(update_fields=["status", "cancel_reason", "updated_at"])
        AppointmentStatusHistory.objects.create(appointment=appt, from_status="pending", to_status="cancelled", note="لغو خودکار")
        expired += 1
    no_show = 0
    for appt in Appointment.objects.filter(status=Appointment.Status.CONFIRMED, ends_at__lt=now - timedelta(hours=3)):
        appt.status = Appointment.Status.NO_SHOW
        appt.save(update_fields=["status", "updated_at"])
        AppointmentStatusHistory.objects.create(appointment=appt, from_status="confirmed", to_status="no_show", note="ثبت خودکار عدم حضور")
        no_show += 1
    return {"expired": expired, "no_show": no_show}
