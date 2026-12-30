from django.conf import settings
from django.db import models

from common.models import TimeStampedModel
from common.money import MoneyField


class SupportTicket(TimeStampedModel):
    class Category(models.TextChoices):
        GENERAL = "general", "عمومی"
        TECHNICAL = "technical", "فنی"
        FINANCIAL = "financial", "مالی"
        COMPLAINT = "complaint", "شکایت"
        ORDER = "order", "سفارش"
        REPAIR = "repair", "تعمیرات"
        ACCOUNT = "account", "حساب کاربری"

    class Status(models.TextChoices):
        OPEN = "open", "باز"
        IN_PROGRESS = "in_progress", "در حال پیگیری"
        WAITING_USER = "waiting_user", "در انتظار پاسخ کاربر"
        RESOLVED = "resolved", "حل شده"
        CLOSED = "closed", "بسته شده"

    class Priority(models.TextChoices):
        LOW = "low", "کم"
        NORMAL = "normal", "معمولی"
        HIGH = "high", "زیاد"
        URGENT = "urgent", "فوری"

    number = models.CharField(max_length=20, unique=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="tickets")
    category = models.CharField(max_length=10, choices=Category.choices, default=Category.GENERAL)
    subject = models.CharField(max_length=160)
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.OPEN, db_index=True)
    priority = models.CharField(max_length=8, choices=Priority.choices, default=Priority.NORMAL)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_tickets")
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.SET_NULL, related_name="complaints")
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.SET_NULL, related_name="complaints")
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    repair_order = models.ForeignKey("repairs.RepairOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class TicketMessage(models.Model):
    ticket = models.ForeignKey(SupportTicket, on_delete=models.CASCADE, related_name="messages")
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    body = models.TextField()
    attachment = models.FileField(upload_to="private/tickets/", null=True, blank=True)
    is_internal = models.BooleanField(default=False, help_text="Administrative note hidden from the user")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Dispute(TimeStampedModel):
    class Kind(models.TextChoices):
        ORDER = "order", "اختلاف سفارش"
        REPAIR = "repair", "اختلاف تعمیر"
        SUPPLIER = "supplier", "اختلاف با تأمین‌کننده"
        REFUND = "refund", "درخواست بازپرداخت"

    class Status(models.TextChoices):
        OPEN = "open", "باز"
        UNDER_REVIEW = "under_review", "در حال بررسی"
        RESOLVED = "resolved", "حل شده"
        REJECTED = "rejected", "رد شده"

    number = models.CharField(max_length=20, unique=True)
    kind = models.CharField(max_length=10, choices=Kind.choices)
    raised_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="disputes")
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.SET_NULL, related_name="disputes")
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.SET_NULL, related_name="disputes")
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="disputes")
    repair_order = models.ForeignKey("repairs.RepairOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="disputes")
    amount = MoneyField()
    description = models.TextField()
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.OPEN, db_index=True)
    resolution = models.TextField(blank=True)
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="assigned_disputes")
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class DisputeEvent(models.Model):
    dispute = models.ForeignKey(Dispute, on_delete=models.CASCADE, related_name="events")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    action = models.CharField(max_length=40)
    note = models.TextField(blank=True)
    is_internal = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
