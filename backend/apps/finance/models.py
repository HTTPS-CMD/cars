from django.conf import settings
from django.db import models
from django.db.models import Q

from common.models import TimeStampedModel
from common.money import MoneyField


class Invoice(TimeStampedModel):
    class Kind(models.TextChoices):
        REPAIR = "repair", "تعمیرات"
        ORDER = "order", "خرید قطعه"
        SUBSCRIPTION = "subscription", "اشتراک"
        MANUAL = "manual", "دستی"

    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        ISSUED = "issued", "صادر شده"
        PARTIALLY_PAID = "partially_paid", "پرداخت ناقص"
        PAID = "paid", "پرداخت شده"
        VOID = "void", "باطل شده"

    number = models.CharField(max_length=24, unique=True)
    kind = models.CharField(max_length=14, choices=Kind.choices)
    is_preliminary = models.BooleanField(default=False)
    issuer_workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices")
    issuer_supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="invoices")
    repair_order = models.ForeignKey("repairs.RepairOrder", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices")
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices")
    subscription = models.ForeignKey("subscriptions.Subscription", null=True, blank=True, on_delete=models.PROTECT, related_name="invoices")
    subtotal = MoneyField()
    discount = MoneyField()
    shipping = MoneyField()
    tax = MoneyField()
    total = MoneyField()
    paid_amount = MoneyField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ISSUED, db_index=True)
    issued_at = models.DateTimeField(null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["customer", "status"])]

    @property
    def balance_due(self):
        return max(self.total - self.paid_amount, 0)


class InvoiceItem(models.Model):
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=200)
    item_type = models.CharField(max_length=12, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit_price = MoneyField()
    discount = MoneyField()
    total = MoneyField()

    class Meta:
        ordering = ["id"]


class Payment(TimeStampedModel):
    class Method(models.TextChoices):
        GATEWAY = "gateway", "درگاه آنلاین"
        WALLET = "wallet", "کیف پول"
        CASH = "cash", "نقدی"
        CARD_POS = "card_pos", "کارتخوان"
        BANK_TRANSFER = "bank_transfer", "انتقال بانکی"

    class Purpose(models.TextChoices):
        INVOICE = "invoice", "پرداخت فاکتور"
        ORDER = "order", "پرداخت سفارش"
        WALLET_TOPUP = "wallet_topup", "شارژ کیف پول"
        SUBSCRIPTION = "subscription", "خرید اشتراک"

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار پرداخت"
        SUCCEEDED = "succeeded", "موفق"
        FAILED = "failed", "ناموفق"
        CANCELLED = "cancelled", "لغو شده"
        REFUNDED = "refunded", "بازپرداخت شده"
        PARTIALLY_REFUNDED = "partially_refunded", "بازپرداخت جزئی"

    number = models.CharField(max_length=24, unique=True)
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments")
    purpose = models.CharField(max_length=14, choices=Purpose.choices)
    invoice = models.ForeignKey(Invoice, null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    subscription = models.ForeignKey("subscriptions.Subscription", null=True, blank=True, on_delete=models.PROTECT, related_name="payments")
    amount = MoneyField()
    refunded_amount = MoneyField()
    method = models.CharField(max_length=14, choices=Method.choices)
    provider = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING, db_index=True)
    authority = models.CharField(max_length=80, null=True, blank=True, unique=True)
    ref_id = models.CharField(max_length=80, blank=True)
    card_mask = models.CharField(max_length=24, blank=True)
    paid_at = models.DateTimeField(null=True, blank=True)
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="payment_positive")]


class PaymentTransaction(models.Model):
    """Raw gateway interaction log (request / verify / callback)."""

    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="transactions")
    action = models.CharField(max_length=12)
    success = models.BooleanField(default=False)
    payload = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class Refund(TimeStampedModel):
    class Status(models.TextChoices):
        REQUESTED = "requested", "درخواست شده"
        APPROVED = "approved", "تأیید شد"
        REJECTED = "rejected", "رد شد"
        PROCESSED = "processed", "پرداخت شد"

    number = models.CharField(max_length=24, unique=True)
    payment = models.ForeignKey(Payment, on_delete=models.PROTECT, related_name="refunds")
    amount = MoneyField()
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    review_note = models.CharField(max_length=255, blank=True)
    processed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="refund_positive")]


class Wallet(TimeStampedModel):
    class OwnerType(models.TextChoices):
        USER = "user", "کاربر"
        WORKSHOP = "workshop", "تعمیرگاه"
        SUPPLIER = "supplier", "تأمین‌کننده"
        PLATFORM = "platform", "پلتفرم"

    owner_type = models.CharField(max_length=10, choices=OwnerType.choices)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="wallet")
    workshop = models.OneToOneField("workshops.Workshop", null=True, blank=True, on_delete=models.PROTECT, related_name="wallet")
    supplier = models.OneToOneField("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="wallet")
    balance = MoneyField(help_text="Cached; always equals the last ledger balance_after")
    is_frozen = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.CheckConstraint(condition=Q(balance__gte=0), name="wallet_nonnegative"),
            models.UniqueConstraint(fields=["owner_type"], condition=Q(owner_type="platform"), name="single_platform_wallet"),
        ]


class WalletTransaction(models.Model):
    """Immutable ledger entry."""

    class Kind(models.TextChoices):
        CREDIT = "credit", "واریز"
        DEBIT = "debit", "برداشت"

    class Reason(models.TextChoices):
        TOPUP = "topup", "شارژ کیف پول"
        PAYMENT = "payment", "پرداخت"
        REFUND = "refund", "بازپرداخت"
        SALE = "sale", "درآمد فروش"
        SERVICE_INCOME = "service_income", "درآمد خدمات"
        COMMISSION = "commission", "کارمزد پلتفرم"
        SETTLEMENT = "settlement", "تسویه حساب"
        ADJUSTMENT = "adjustment", "اصلاحیه"
        REWARD = "reward", "پاداش"

    wallet = models.ForeignKey(Wallet, on_delete=models.PROTECT, related_name="transactions")
    kind = models.CharField(max_length=6, choices=Kind.choices)
    reason = models.CharField(max_length=16, choices=Reason.choices)
    amount = MoneyField()
    balance_after = MoneyField()
    reference_type = models.CharField(max_length=40, blank=True)
    reference_id = models.CharField(max_length=40, blank=True)
    description = models.CharField(max_length=255, blank=True)
    idempotency_key = models.CharField(max_length=100, unique=True, null=True, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="wallet_tx_positive")]

    def save(self, *args, **kwargs):
        if self.pk:
            raise RuntimeError("Ledger entries are immutable")
        return super().save(*args, **kwargs)


class Commission(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار"
        COLLECTED = "collected", "دریافت شد"
        REVERSED = "reversed", "برگشت خورد"

    order = models.OneToOneField("orders.Order", null=True, blank=True, on_delete=models.PROTECT, related_name="commission")
    repair_order = models.OneToOneField("repairs.RepairOrder", null=True, blank=True, on_delete=models.PROTECT, related_name="commission")
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="commissions")
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.PROTECT, related_name="commissions")
    base_amount = MoneyField()
    rate_bp = models.PositiveIntegerField()
    amount = MoneyField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)

    class Meta:
        ordering = ["-created_at"]


class Settlement(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار پرداخت"
        PROCESSING = "processing", "در حال پردازش"
        PAID = "paid", "پرداخت شد"
        FAILED = "failed", "ناموفق"
        CANCELLED = "cancelled", "لغو شد"

    number = models.CharField(max_length=24, unique=True)
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="settlements")
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.PROTECT, related_name="settlements")
    amount = MoneyField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.PENDING, db_index=True)
    iban_masked = models.CharField(max_length=30, blank=True)
    bank_reference = models.CharField(max_length=60, blank=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    processed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    paid_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name="settlement_positive")]
