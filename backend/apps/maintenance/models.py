from django.conf import settings
from django.db import models
from django.db.models import Q

from common.models import SoftDeleteModel, TimeStampedModel
from common.money import MoneyField


class MaintenanceItem(TimeStampedModel):
    """A maintainable component / task (engine oil, brake pads, ...)."""

    code = models.SlugField(max_length=60, unique=True)
    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)
    category = models.ForeignKey("services.ServiceCategory", null=True, blank=True, on_delete=models.SET_NULL, related_name="maintenance_items")
    icon = models.CharField(max_length=40, blank=True)
    sort = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort", "name"]

    def __str__(self):
        return self.name


class MaintenanceRule(TimeStampedModel):
    """
    Editable maintenance interval. Rules may target any combination of brand/model/generation/trim/
    engine and production year range. The most specific active rule wins for a vehicle.
    Intervals are never hardcoded in code.
    """

    class Source(models.TextChoices):
        MANUFACTURER = "manufacturer", "دستورالعمل سازنده"
        ADMIN = "admin", "تعیین‌شده توسط مدیر"

    item = models.ForeignKey(MaintenanceItem, on_delete=models.CASCADE, related_name="rules")
    brand = models.ForeignKey("vehicles.VehicleBrand", null=True, blank=True, on_delete=models.CASCADE, related_name="maintenance_rules")
    model = models.ForeignKey("vehicles.VehicleModel", null=True, blank=True, on_delete=models.CASCADE, related_name="maintenance_rules")
    generation = models.ForeignKey("vehicles.VehicleGeneration", null=True, blank=True, on_delete=models.CASCADE, related_name="maintenance_rules")
    trim = models.ForeignKey("vehicles.VehicleTrim", null=True, blank=True, on_delete=models.CASCADE, related_name="maintenance_rules")
    engine = models.ForeignKey("vehicles.EngineType", null=True, blank=True, on_delete=models.CASCADE, related_name="maintenance_rules")
    year_from = models.PositiveSmallIntegerField(null=True, blank=True)
    year_to = models.PositiveSmallIntegerField(null=True, blank=True)
    mileage_interval_km = models.PositiveIntegerField(null=True, blank=True)
    time_interval_days = models.PositiveIntegerField(null=True, blank=True)
    remind_before_km = models.PositiveIntegerField(default=500)
    remind_before_days = models.PositiveIntegerField(default=14)
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.ADMIN)
    notes = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["item__sort", "-id"]
        constraints = [
            models.CheckConstraint(
                condition=Q(mileage_interval_km__isnull=False) | Q(time_interval_days__isnull=False), name="rule_has_interval"
            )
        ]

    def specificity(self) -> int:
        return (
            (16 if self.trim_id else 0)
            + (8 if self.generation_id else 0)
            + (6 if self.model_id else 0)
            + (4 if self.engine_id else 0)
            + (2 if self.year_from or self.year_to else 0)
            + (1 if self.brand_id else 0)
        )


class VehicleServiceRecord(SoftDeleteModel, TimeStampedModel):
    class Source(models.TextChoices):
        WORKSHOP = "workshop", "ثبت توسط تعمیرگاه"
        CUSTOMER = "customer", "ثبت توسط مالک"
        IMPORT = "import", "انتقال سوابق"

    vehicle = models.ForeignKey("vehicles.Vehicle", on_delete=models.PROTECT, related_name="service_records")
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.SET_NULL, related_name="service_records")
    workshop_name = models.CharField(max_length=150, blank=True, help_text="For services performed outside the platform")
    mechanic = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="performed_services")
    repair_order = models.OneToOneField("repairs.RepairOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="service_record")
    invoice = models.ForeignKey("finance.Invoice", null=True, blank=True, on_delete=models.SET_NULL, related_name="service_records")
    category = models.ForeignKey("services.ServiceCategory", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    service_date = models.DateField(db_index=True)
    mileage = models.PositiveIntegerField()
    title = models.CharField(max_length=160)
    work_performed = models.TextField(blank=True)
    technician_notes = models.TextField(blank=True)
    labor_cost = MoneyField()
    parts_cost = MoneyField()
    discount = MoneyField()
    total = MoneyField()
    source = models.CharField(max_length=16, choices=Source.choices, default=Source.CUSTOMER)
    is_verified = models.BooleanField(default=False, help_text="Verified records are created by a workshop and locked")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-service_date", "-id"]
        indexes = [models.Index(fields=["vehicle", "service_date"])]


class ServiceRecordItem(models.Model):
    class ItemType(models.TextChoices):
        PART = "part", "قطعه"
        MATERIAL = "material", "مواد مصرفی"
        LABOR = "labor", "دستمزد"

    record = models.ForeignKey(VehicleServiceRecord, on_delete=models.CASCADE, related_name="items")
    maintenance_item = models.ForeignKey(MaintenanceItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="record_items")
    item_type = models.CharField(max_length=10, choices=ItemType.choices, default=ItemType.PART)
    name = models.CharField(max_length=160)
    manufacturer = models.CharField(max_length=100, blank=True)
    part_number = models.CharField(max_length=60, blank=True)
    serial_number = models.CharField(max_length=60, blank=True)
    specification = models.CharField(max_length=100, blank=True, help_text="e.g. oil grade 5W-30 API SN")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=1)
    unit_price = MoneyField()
    total = MoneyField()
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")


class ServiceRecordAttachment(TimeStampedModel):
    record = models.ForeignKey(VehicleServiceRecord, on_delete=models.CASCADE, related_name="attachments")
    file = models.FileField(upload_to="private/service-records/")
    caption = models.CharField(max_length=120, blank=True)
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")


class ServiceRecordCorrection(TimeStampedModel):
    """Corrections to verified history are requested, reviewed and audited — never silently edited."""

    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار بررسی"
        APPROVED = "approved", "تأیید و اعمال شد"
        REJECTED = "rejected", "رد شد"

    record = models.ForeignKey(VehicleServiceRecord, on_delete=models.CASCADE, related_name="corrections")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    proposed_changes = models.JSONField(help_text="{field: new_value} limited to whitelisted fields")
    previous_values = models.JSONField(default=dict, blank=True)
    reason = models.TextField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING, db_index=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    review_note = models.CharField(max_length=255, blank=True)


class MaintenanceSchedule(TimeStampedModel):
    class Status(models.TextChoices):
        OK = "ok", "در وضعیت مناسب"
        UPCOMING = "upcoming", "نزدیک به موعد"
        OVERDUE = "overdue", "گذشته از موعد"
        UNKNOWN = "unknown", "نامشخص"

    vehicle = models.ForeignKey("vehicles.Vehicle", on_delete=models.CASCADE, related_name="maintenance_schedules")
    item = models.ForeignKey(MaintenanceItem, on_delete=models.CASCADE, related_name="schedules")
    rule = models.ForeignKey(MaintenanceRule, null=True, on_delete=models.SET_NULL, related_name="schedules")
    last_service_km = models.PositiveIntegerField(null=True, blank=True)
    last_service_date = models.DateField(null=True, blank=True)
    last_record = models.ForeignKey(VehicleServiceRecord, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    next_due_km = models.PositiveIntegerField(null=True, blank=True)
    next_due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.UNKNOWN, db_index=True)

    class Meta:
        ordering = ["status", "next_due_km"]
        constraints = [models.UniqueConstraint(fields=["vehicle", "item"], name="uniq_schedule_vehicle_item")]


class MaintenanceReminder(TimeStampedModel):
    class Kind(models.TextChoices):
        UPCOMING = "upcoming", "یادآوری نزدیک به موعد"
        OVERDUE = "overdue", "هشدار گذشت از موعد"

    schedule = models.ForeignKey(MaintenanceSchedule, on_delete=models.CASCADE, related_name="reminders")
    vehicle = models.ForeignKey("vehicles.Vehicle", on_delete=models.CASCADE, related_name="maintenance_reminders")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="maintenance_reminders")
    kind = models.CharField(max_length=10, choices=Kind.choices)
    trigger = models.CharField(max_length=10, default="mileage")  # mileage | date
    cycle_key = models.CharField(max_length=60, help_text="Identifies the due cycle; guarantees idempotency")
    message = models.CharField(max_length=255)
    notification = models.ForeignKey("notifications.Notification", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    dismissed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["schedule", "kind", "cycle_key"], name="uniq_reminder_cycle")]
