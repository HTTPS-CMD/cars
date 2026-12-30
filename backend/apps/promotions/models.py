from django.conf import settings
from django.db import models
from django.db.models import Q

from common.models import TimeStampedModel
from common.money import MoneyField


class Coupon(TimeStampedModel):
    class IssuerType(models.TextChoices):
        PLATFORM = "platform", "پلتفرم"
        WORKSHOP = "workshop", "تعمیرگاه"
        SUPPLIER = "supplier", "تأمین‌کننده"

    class DiscountType(models.TextChoices):
        PERCENT = "percent", "درصدی"
        FIXED = "fixed", "مبلغ ثابت"

    class AppliesTo(models.TextChoices):
        ALL = "all", "همه"
        ORDERS = "orders", "خرید قطعه"
        REPAIRS = "repairs", "تعمیرات و خدمات"
        SUBSCRIPTIONS = "subscriptions", "اشتراک"

    code = models.CharField(max_length=30, unique=True)
    title = models.CharField(max_length=120)
    issuer_type = models.CharField(max_length=10, choices=IssuerType.choices, default=IssuerType.PLATFORM)
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.CASCADE, related_name="coupons")
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.CASCADE, related_name="coupons")
    discount_type = models.CharField(max_length=8, choices=DiscountType.choices)
    value = models.PositiveIntegerField(help_text="Percent (1-100) or fixed Toman amount")
    max_discount = MoneyField(help_text="Cap for percent coupons; 0 = no cap")
    min_purchase = MoneyField()
    applies_to = models.CharField(max_length=14, choices=AppliesTo.choices, default=AppliesTo.ALL)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    usage_limit = models.PositiveIntegerField(null=True, blank=True)
    per_user_limit = models.PositiveIntegerField(default=1)
    used_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=~Q(discount_type="percent") | Q(value__lte=100), name="coupon_percent_range")]


class CouponRedemption(TimeStampedModel):
    coupon = models.ForeignKey(Coupon, on_delete=models.PROTECT, related_name="redemptions")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="coupon_redemptions")
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    invoice = models.ForeignKey("finance.Invoice", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    amount = MoneyField()

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["coupon", "order"], condition=Q(order__isnull=False), name="uniq_coupon_order"),
            models.UniqueConstraint(fields=["coupon", "invoice"], condition=Q(invoice__isnull=False), name="uniq_coupon_invoice"),
        ]


class LoyaltyAccount(TimeStampedModel):
    class Tier(models.TextChoices):
        BRONZE = "bronze", "برنزی"
        SILVER = "silver", "نقره‌ای"
        GOLD = "gold", "طلایی"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="loyalty")
    points = models.IntegerField(default=0)
    lifetime_points = models.PositiveIntegerField(default=0)
    tier = models.CharField(max_length=8, choices=Tier.choices, default=Tier.BRONZE)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(points__gte=0), name="loyalty_nonnegative")]


class LoyaltyTransaction(models.Model):
    account = models.ForeignKey(LoyaltyAccount, on_delete=models.CASCADE, related_name="transactions")
    points = models.IntegerField()
    reason = models.CharField(max_length=24)  # purchase | repair | referral | redeem | adjustment | review
    source_type = models.CharField(max_length=40)
    source_id = models.CharField(max_length=40)
    description = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["account", "reason", "source_type", "source_id"], name="uniq_loyalty_source")]


class Referral(TimeStampedModel):
    referrer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="referrals_made")
    referred = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="referral")
    status = models.CharField(max_length=10, default="pending")  # pending | rewarded
    rewarded_at = models.DateTimeField(null=True, blank=True)


class Campaign(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        SCHEDULED = "scheduled", "زمان‌بندی شده"
        SENT = "sent", "ارسال شد"
        ACTIVE = "active", "فعال"
        ENDED = "ended", "پایان یافته"
        CANCELLED = "cancelled", "لغو شد"

    class Audience(models.TextChoices):
        ALL_CUSTOMERS = "all_customers", "همه مشتریان"
        VIP = "vip", "مشتریان ویژه"
        INACTIVE = "inactive", "مشتریان غیرفعال (۹۰ روز)"

    title = models.CharField(max_length=140)
    message = models.TextField()
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.CASCADE, related_name="campaigns")
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.CASCADE, related_name="campaigns")
    coupon = models.ForeignKey(Coupon, null=True, blank=True, on_delete=models.SET_NULL, related_name="campaigns")
    audience = models.CharField(max_length=14, choices=Audience.choices, default=Audience.ALL_CUSTOMERS)
    send_sms = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.DRAFT, db_index=True)
    starts_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    recipients_count = models.PositiveIntegerField(default=0)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]
