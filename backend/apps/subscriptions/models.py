from django.contrib.postgres.fields import ArrayField
from django.db import models
from django.db.models import Q

from common.models import TimeStampedModel
from common.money import MoneyField


class SubscriptionPlan(TimeStampedModel):
    class Audience(models.TextChoices):
        WORKSHOP = "workshop", "تعمیرگاه"
        SUPPLIER = "supplier", "تأمین‌کننده"
        CUSTOMER = "customer", "مشتری"

    code = models.SlugField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    audience = models.CharField(max_length=10, choices=Audience.choices)
    description = models.CharField(max_length=255, blank=True)
    price = MoneyField()
    duration_days = models.PositiveIntegerField(default=30)
    features = ArrayField(models.CharField(max_length=120), default=list, blank=True)
    max_branches = models.PositiveIntegerField(default=1)
    max_staff = models.PositiveIntegerField(default=3)
    max_products = models.PositiveIntegerField(default=100)
    featured_listing = models.BooleanField(default=False)
    commission_discount_bp = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    sort = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["audience", "sort", "price"]

    def __str__(self):
        return self.name


class Subscription(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING_PAYMENT = "pending_payment", "در انتظار پرداخت"
        ACTIVE = "active", "فعال"
        EXPIRED = "expired", "منقضی"
        CANCELLED = "cancelled", "لغو شده"

    plan = models.ForeignKey(SubscriptionPlan, on_delete=models.PROTECT, related_name="subscriptions")
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.CASCADE, related_name="subscriptions")
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.CASCADE, related_name="subscriptions")
    user = models.ForeignKey("accounts.User", null=True, blank=True, on_delete=models.CASCADE, related_name="subscriptions")
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING_PAYMENT, db_index=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True, db_index=True)
    auto_renew = models.BooleanField(default=False)
    reminder_sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=Q(workshop__isnull=False) | Q(supplier__isnull=False) | Q(user__isnull=False), name="subscription_has_owner"
            )
        ]
