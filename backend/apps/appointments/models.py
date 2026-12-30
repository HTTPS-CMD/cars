from django.conf import settings
from django.db import models

from common.models import TimeStampedModel
from common.money import MoneyField


class Appointment(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        CONFIRMED = "confirmed", "تأیید شده"
        REJECTED = "rejected", "رد شده"
        CANCELLED = "cancelled", "لغو شده"
        CHECKED_IN = "checked_in", "پذیرش شده"
        COMPLETED = "completed", "انجام شده"
        NO_SHOW = "no_show", "عدم حضور"

    ACTIVE_STATUSES = (Status.PENDING, Status.CONFIRMED, Status.CHECKED_IN)

    class Source(models.TextChoices):
        ONLINE = "online", "رزرو آنلاین"
        WALK_IN = "walk_in", "مراجعه حضوری"
        PHONE = "phone", "تلفنی"

    number = models.CharField(max_length=20, unique=True)
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="appointments")
    vehicle = models.ForeignKey("vehicles.Vehicle", on_delete=models.PROTECT, related_name="appointments")
    workshop = models.ForeignKey("workshops.Workshop", on_delete=models.PROTECT, related_name="appointments")
    branch = models.ForeignKey("workshops.WorkshopBranch", on_delete=models.PROTECT, related_name="appointments")
    workshop_service = models.ForeignKey("workshops.WorkshopService", null=True, blank=True, on_delete=models.SET_NULL, related_name="appointments")
    starts_at = models.DateTimeField(db_index=True)
    ends_at = models.DateTimeField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.ONLINE)
    at_home = models.BooleanField(default=False)
    service_address = models.CharField(max_length=255, blank=True)
    customer_notes = models.TextField(blank=True)
    internal_notes = models.TextField(blank=True)
    estimated_price = MoneyField()
    rejection_reason = models.CharField(max_length=255, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True)
    cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    confirmed_at = models.DateTimeField(null=True, blank=True)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)
    assigned_staff = models.ForeignKey("workshops.WorkshopStaff", null=True, blank=True, on_delete=models.SET_NULL, related_name="appointments")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-starts_at"]
        indexes = [models.Index(fields=["branch", "starts_at", "status"]), models.Index(fields=["workshop", "status"])]
        constraints = [models.CheckConstraint(condition=models.Q(ends_at__gt=models.F("starts_at")), name="appointment_range")]

    def __str__(self):
        return self.number


class AppointmentStatusHistory(models.Model):
    appointment = models.ForeignKey(Appointment, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=12, blank=True)
    to_status = models.CharField(max_length=12)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
