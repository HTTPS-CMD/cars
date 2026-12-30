from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class NotificationType(models.TextChoices):
    MAINTENANCE_UPCOMING = "maintenance_upcoming", "سرویس دوره‌ای نزدیک"
    MAINTENANCE_OVERDUE = "maintenance_overdue", "سرویس عقب‌افتاده"
    APPOINTMENT = "appointment", "نوبت‌دهی"
    APPOINTMENT_REMINDER = "appointment_reminder", "یادآوری نوبت"
    REPAIR = "repair", "وضعیت تعمیر"
    ESTIMATE = "estimate", "برآورد هزینه"
    INVOICE = "invoice", "فاکتور"
    PAYMENT = "payment", "پرداخت"
    WARRANTY = "warranty", "گارانتی"
    ORDER = "order", "سفارش قطعه"
    RFQ = "rfq", "استعلام قیمت"
    STOCK = "stock", "موجودی انبار"
    MESSAGE = "message", "پیام جدید"
    SUPPORT = "support", "پشتیبانی"
    ACCOUNT_STATUS = "account_status", "وضعیت حساب"
    VERIFICATION = "verification", "احراز هویت"
    SUBSCRIPTION = "subscription", "اشتراک"
    PROMOTION = "promotion", "پیشنهاد ویژه"
    REVIEW = "review", "نظرات"
    SYSTEM = "system", "سیستمی"


# Types that default to SMS delivery (others are in-app only unless the user opts in).
SMS_DEFAULT_TYPES = {
    NotificationType.MAINTENANCE_UPCOMING,
    NotificationType.MAINTENANCE_OVERDUE,
    NotificationType.APPOINTMENT,
    NotificationType.APPOINTMENT_REMINDER,
    NotificationType.REPAIR,
    NotificationType.ESTIMATE,
    NotificationType.INVOICE,
    NotificationType.WARRANTY,
}


class Notification(models.Model):
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    type = models.CharField(max_length=24, choices=NotificationType.choices, db_index=True)
    title = models.CharField(max_length=160)
    body = models.TextField()
    entity_type = models.CharField(max_length=60, blank=True)
    entity_id = models.CharField(max_length=40, blank=True)
    url = models.CharField(max_length=255, blank=True)
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["recipient", "is_read", "created_at"])]


class NotificationDelivery(models.Model):
    class Channel(models.TextChoices):
        IN_APP = "in_app", "درون‌برنامه"
        SMS = "sms", "پیامک"
        EMAIL = "email", "ایمیل"
        PUSH = "push", "اعلان مرورگر"

    class Status(models.TextChoices):
        PENDING = "pending", "در صف"
        SENT = "sent", "ارسال شد"
        FAILED = "failed", "ناموفق"
        SKIPPED = "skipped", "نادیده"

    notification = models.ForeignKey(Notification, on_delete=models.CASCADE, related_name="deliveries")
    channel = models.CharField(max_length=8, choices=Channel.choices)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.PENDING)
    sms_log = models.ForeignKey("notifications.SMSLog", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    error = models.CharField(max_length=255, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["notification", "channel"], name="uniq_delivery_channel")]


class SMSLog(TimeStampedModel):
    class Status(models.TextChoices):
        QUEUED = "queued", "در صف"
        SENT = "sent", "ارسال شد"
        FAILED = "failed", "ناموفق"
        GAVE_UP = "gave_up", "توقف پس از تلاش‌های مکرر"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="sms_logs")
    phone = models.CharField(max_length=11, db_index=True)
    text = models.TextField(help_text="Sensitive messages (OTP) are stored redacted")
    category = models.CharField(max_length=24, default="notification")
    provider = models.CharField(max_length=20)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.QUEUED, db_index=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    max_attempts = models.PositiveSmallIntegerField(default=4)
    next_retry_at = models.DateTimeField(null=True, blank=True, db_index=True)
    provider_message_id = models.CharField(max_length=60, blank=True)
    error = models.CharField(max_length=500, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class NotificationPreference(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notification_preferences")
    type = models.CharField(max_length=24, choices=NotificationType.choices)
    in_app = models.BooleanField(default=True)
    sms = models.BooleanField(default=True)
    email = models.BooleanField(default=False)
    push = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "type"], name="uniq_notification_pref")]


class NotificationTemplate(TimeStampedModel):
    """Admin-editable templates. Placeholders use Python format syntax, e.g. {vehicle}."""

    code = models.SlugField(max_length=60, unique=True)
    type = models.CharField(max_length=24, choices=NotificationType.choices)
    title = models.CharField(max_length=160)
    body = models.TextField()
    sms_body = models.CharField(max_length=300, blank=True)
    is_active = models.BooleanField(default=True)
