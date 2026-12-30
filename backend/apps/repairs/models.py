from django.conf import settings
from django.db import models

from common.models import TimeStampedModel
from common.money import MoneyField


class RepairOrder(TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        RECEIVED = "received", "خودرو پذیرش شد"
        INSPECTION = "inspection", "در حال بازدید فنی"
        AWAITING_APPROVAL = "awaiting_approval", "در انتظار تأیید مشتری"
        AWAITING_PARTS = "awaiting_parts", "در انتظار قطعه"
        PARTS_ORDERED = "parts_ordered", "قطعه سفارش داده شد"
        PARTS_RECEIVED = "parts_received", "قطعه دریافت شد"
        IN_PROGRESS = "in_progress", "در حال تعمیر"
        QUALITY_CHECK = "quality_check", "کنترل کیفیت"
        READY = "ready", "آماده تحویل"
        DELIVERED = "delivered", "تحویل شد"
        CANCELLED = "cancelled", "لغو شد"

    class Approval(models.TextChoices):
        NOT_REQUESTED = "not_requested", "ارسال نشده"
        PENDING = "pending", "در انتظار تأیید"
        APPROVED = "approved", "تأیید شد"
        REJECTED = "rejected", "رد شد"

    number = models.CharField(max_length=20, unique=True)
    workshop = models.ForeignKey("workshops.Workshop", on_delete=models.PROTECT, related_name="repair_orders")
    branch = models.ForeignKey("workshops.WorkshopBranch", null=True, blank=True, on_delete=models.SET_NULL, related_name="repair_orders")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="repair_orders")
    vehicle = models.ForeignKey("vehicles.Vehicle", on_delete=models.PROTECT, related_name="repair_orders")
    appointment = models.OneToOneField("appointments.Appointment", null=True, blank=True, on_delete=models.SET_NULL, related_name="repair_order")
    assigned_mechanic = models.ForeignKey("workshops.WorkshopStaff", null=True, blank=True, on_delete=models.SET_NULL, related_name="repair_orders")
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT, db_index=True)
    mileage_in = models.PositiveIntegerField(default=0)
    fuel_level = models.PositiveSmallIntegerField(null=True, blank=True, help_text="0-100 percent")
    reported_issue = models.TextField(blank=True)
    visible_damage = models.TextField(blank=True)
    customer_notes = models.TextField(blank=True, help_text="Visible to the customer")
    internal_notes = models.TextField(blank=True, help_text="Workshop only")
    labor_total = MoneyField()
    parts_total = MoneyField()
    other_total = MoneyField()
    discount_total = MoneyField()
    tax_rate_bp = models.PositiveIntegerField(default=0)
    tax_amount = MoneyField()
    total = MoneyField()
    approval_status = models.CharField(max_length=16, choices=Approval.choices, default=Approval.NOT_REQUESTED)
    approved_total = MoneyField()
    approved_at = models.DateTimeField(null=True, blank=True)
    estimate_version = models.PositiveIntegerField(default=0)
    requires_reapproval = models.BooleanField(default=False)
    warranty_days = models.PositiveIntegerField(default=0)
    warranty_terms = models.TextField(blank=True)
    promised_at = models.DateTimeField(null=True, blank=True)
    received_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True)
    final_invoice = models.OneToOneField("finance.Invoice", null=True, blank=True, on_delete=models.SET_NULL, related_name="final_for_repair")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["workshop", "status"]), models.Index(fields=["customer", "status"])]

    def __str__(self):
        return self.number


class RepairOrderItem(TimeStampedModel):
    class ItemType(models.TextChoices):
        LABOR = "labor", "دستمزد"
        PART = "part", "قطعه"
        OTHER = "other", "سایر هزینه‌ها"

    order = models.ForeignKey(RepairOrder, on_delete=models.CASCADE, related_name="items")
    item_type = models.CharField(max_length=8, choices=ItemType.choices)
    description = models.CharField(max_length=200)
    workshop_service = models.ForeignKey("workshops.WorkshopService", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    stock_item = models.ForeignKey("inventory.WorkshopStockItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    maintenance_item = models.ForeignKey("maintenance.MaintenanceItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    part_brand = models.CharField(max_length=80, blank=True)
    part_number = models.CharField(max_length=60, blank=True)
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit_price = MoneyField()
    discount = MoneyField()
    total = MoneyField()
    warranty_days = models.PositiveIntegerField(default=0)
    added_after_approval = models.BooleanField(default=False)
    stock_issued = models.BooleanField(default=False)
    assigned_to = models.ForeignKey("workshops.WorkshopStaff", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["id"]


class RepairEstimate(TimeStampedModel):
    """Immutable snapshot of an estimate sent to the customer for approval."""

    order = models.ForeignKey(RepairOrder, on_delete=models.CASCADE, related_name="estimates")
    version = models.PositiveIntegerField()
    total = MoneyField()
    snapshot = models.JSONField(help_text="Line items as sent to the customer (immutable document)")
    decision = models.CharField(max_length=10, default="pending")  # pending | approved | rejected | superseded
    decided_at = models.DateTimeField(null=True, blank=True)
    customer_note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["-version"]
        constraints = [models.UniqueConstraint(fields=["order", "version"], name="uniq_estimate_version")]


class Inspection(TimeStampedModel):
    order = models.ForeignKey(RepairOrder, on_delete=models.CASCADE, related_name="inspections")
    inspector = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    diagnostic_results = models.TextField(blank=True)
    recommendations = models.TextField(blank=True)
    estimated_cost = MoneyField()
    is_completed = models.BooleanField(default=False)


class InspectionItem(models.Model):
    class Result(models.TextChoices):
        OK = "ok", "سالم"
        ATTENTION = "attention", "نیازمند توجه"
        URGENT = "urgent", "فوری"
        NA = "na", "بررسی نشد"

    inspection = models.ForeignKey(Inspection, on_delete=models.CASCADE, related_name="items")
    section = models.CharField(max_length=60)
    label = models.CharField(max_length=120)
    result = models.CharField(max_length=10, choices=Result.choices, default=Result.NA)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]


class RepairPhoto(TimeStampedModel):
    class Stage(models.TextChoices):
        RECEPTION = "reception", "پذیرش"
        INSPECTION = "inspection", "بازدید"
        REPAIR = "repair", "تعمیر"
        DELIVERY = "delivery", "تحویل"

    order = models.ForeignKey(RepairOrder, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="private/repairs/")
    stage = models.CharField(max_length=12, choices=Stage.choices, default=Stage.RECEPTION)
    caption = models.CharField(max_length=160, blank=True)
    customer_visible = models.BooleanField(default=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")


class RepairStatusHistory(models.Model):
    order = models.ForeignKey(RepairOrder, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=20, blank=True)
    to_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
