import secrets

from django.conf import settings
from django.db import models
from django.db.models import Q

from common.models import SoftDeleteModel, TimeStampedModel


class FuelType(models.TextChoices):
    GASOLINE = "gasoline", "بنزین"
    DIESEL = "diesel", "دیزل"
    CNG = "cng", "دوگانه‌سوز (CNG)"
    HYBRID = "hybrid", "هیبرید"
    ELECTRIC = "electric", "برقی"
    LPG = "lpg", "گاز مایع"


class Transmission(models.TextChoices):
    MANUAL = "manual", "دستی"
    AUTOMATIC = "automatic", "اتوماتیک"
    CVT = "cvt", "CVT"
    DCT = "dct", "دوکلاچه"


class VehicleBrand(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    name_en = models.CharField(max_length=80, blank=True)
    slug = models.SlugField(max_length=90, unique=True, allow_unicode=True)
    country = models.CharField(max_length=60, blank=True)
    logo = models.ImageField(upload_to="brands/", null=True, blank=True)
    is_active = models.BooleanField(default=True)
    sort = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["sort", "name"]

    def __str__(self):
        return self.name


class VehicleModel(TimeStampedModel):
    brand = models.ForeignKey(VehicleBrand, on_delete=models.PROTECT, related_name="models")
    name = models.CharField(max_length=80)
    name_en = models.CharField(max_length=80, blank=True)
    body_type = models.CharField(max_length=40, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["brand__name", "name"]
        constraints = [models.UniqueConstraint(fields=["brand", "name"], name="uniq_model_per_brand")]

    def __str__(self):
        return f"{self.brand.name} {self.name}"


class VehicleGeneration(TimeStampedModel):
    model = models.ForeignKey(VehicleModel, on_delete=models.CASCADE, related_name="generations")
    name = models.CharField(max_length=80)
    year_from = models.PositiveSmallIntegerField()
    year_to = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["model", "year_from"]
        constraints = [models.UniqueConstraint(fields=["model", "name"], name="uniq_generation")]

    def __str__(self):
        return f"{self.model} {self.name}"


class EngineType(TimeStampedModel):
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=80)
    fuel_type = models.CharField(max_length=16, choices=FuelType.choices, default=FuelType.GASOLINE)
    capacity_cc = models.PositiveIntegerField(null=True, blank=True)
    cylinders = models.PositiveSmallIntegerField(null=True, blank=True)
    turbo = models.BooleanField(default=False)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class VehicleTrim(TimeStampedModel):
    model = models.ForeignKey(VehicleModel, on_delete=models.CASCADE, related_name="trims")
    generation = models.ForeignKey(VehicleGeneration, null=True, blank=True, on_delete=models.SET_NULL, related_name="trims")
    name = models.CharField(max_length=80)
    engine = models.ForeignKey(EngineType, null=True, blank=True, on_delete=models.SET_NULL, related_name="trims")
    transmission = models.CharField(max_length=16, choices=Transmission.choices, blank=True)
    year_from = models.PositiveSmallIntegerField(null=True, blank=True)
    year_to = models.PositiveSmallIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["model", "name"]
        constraints = [models.UniqueConstraint(fields=["model", "name"], name="uniq_trim")]

    def __str__(self):
        return f"{self.model} {self.name}"


class VehicleSpecification(TimeStampedModel):
    """Extensible technical specifications attached to a model or a specific trim."""

    model = models.ForeignKey(VehicleModel, on_delete=models.CASCADE, related_name="specifications")
    trim = models.ForeignKey(VehicleTrim, null=True, blank=True, on_delete=models.CASCADE, related_name="specifications")
    name = models.CharField(max_length=80)
    value = models.CharField(max_length=160)
    unit = models.CharField(max_length=20, blank=True)

    class Meta:
        ordering = ["name"]


class Vehicle(SoftDeleteModel, TimeStampedModel):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="vehicles")
    brand = models.ForeignKey(VehicleBrand, on_delete=models.PROTECT, related_name="vehicles")
    model = models.ForeignKey(VehicleModel, on_delete=models.PROTECT, related_name="vehicles")
    generation = models.ForeignKey(VehicleGeneration, null=True, blank=True, on_delete=models.SET_NULL, related_name="vehicles")
    trim = models.ForeignKey(VehicleTrim, null=True, blank=True, on_delete=models.SET_NULL, related_name="vehicles")
    engine = models.ForeignKey(EngineType, null=True, blank=True, on_delete=models.SET_NULL, related_name="vehicles")
    year = models.PositiveSmallIntegerField("سال تولید")
    fuel_type = models.CharField(max_length=16, choices=FuelType.choices, default=FuelType.GASOLINE)
    transmission = models.CharField(max_length=16, choices=Transmission.choices, default=Transmission.MANUAL)
    engine_capacity_cc = models.PositiveIntegerField(null=True, blank=True)
    vin = models.CharField("شماره شاسی (VIN)", max_length=20, blank=True)
    engine_number = models.CharField(max_length=30, blank=True)
    plate = models.CharField("پلاک", max_length=20, blank=True)
    color = models.CharField(max_length=30, blank=True)
    nickname = models.CharField(max_length=60, blank=True)
    current_mileage = models.PositiveIntegerField(default=0)
    initial_mileage = models.PositiveIntegerField(default=0)
    mileage_updated_at = models.DateTimeField(null=True, blank=True)
    purchase_date = models.DateField(null=True, blank=True)
    image = models.ImageField(upload_to="vehicles/", null=True, blank=True)
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["owner", "deleted_at"])]
        constraints = [
            models.UniqueConstraint(fields=["vin"], condition=Q(deleted_at__isnull=True) & ~Q(vin=""), name="uniq_active_vin"),
            models.UniqueConstraint(fields=["plate"], condition=Q(deleted_at__isnull=True) & ~Q(plate=""), name="uniq_active_plate"),
        ]

    def __str__(self):
        return f"{self.brand.name} {self.model.name} {self.year}"

    @property
    def display_name(self):
        return self.nickname or f"{self.brand.name} {self.model.name} {self.year}"


class MileageLog(models.Model):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="mileage_logs")
    mileage = models.PositiveIntegerField()
    source = models.CharField(max_length=16, default="customer")  # customer | workshop | admin
    recorded_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class VehicleDocument(TimeStampedModel):
    class Kind(models.TextChoices):
        INSURANCE = "insurance", "بیمه‌نامه"
        INSPECTION = "inspection", "معاینه فنی"
        CARD = "card", "کارت خودرو"
        DEED = "deed", "سند"
        OTHER = "other", "سایر"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=16, choices=Kind.choices, default=Kind.OTHER)
    title = models.CharField(max_length=120)
    file = models.FileField(upload_to="private/vehicle-docs/")
    expires_on = models.DateField(null=True, blank=True)


class VehicleAccessGrant(TimeStampedModel):
    """Customer consent letting a workshop see a vehicle's information and history."""

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="access_grants")
    workshop = models.ForeignKey("workshops.Workshop", on_delete=models.CASCADE, related_name="vehicle_grants")
    granted_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="+")
    can_write_history = models.BooleanField(default=True)
    expires_at = models.DateTimeField(null=True, blank=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["workshop", "vehicle"])]


class OwnershipTransfer(TimeStampedModel):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید گیرنده"
        ACCEPTED = "accepted", "انجام شد"
        REJECTED = "rejected", "رد شد"
        CANCELLED = "cancelled", "لغو شد"
        EXPIRED = "expired", "منقضی شد"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="transfers")
    from_user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="outgoing_transfers")
    to_phone = models.CharField(max_length=11)
    to_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.PROTECT, related_name="incoming_transfers")
    include_history = models.BooleanField(default=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING, db_index=True)
    expires_at = models.DateTimeField()
    decided_at = models.DateTimeField(null=True, blank=True)


def share_token():
    return secrets.token_urlsafe(24)


class VehicleShareLink(TimeStampedModel):
    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="share_links")
    token = models.CharField(max_length=64, unique=True, default=share_token)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    views = models.PositiveIntegerField(default=0)


class PartCategory(models.TextChoices):
    ENGINE = "engine", "موتور"
    TRANSMISSION = "transmission", "گیربکس و انتقال قدرت"
    BRAKE = "brake", "ترمز"
    SUSPENSION = "suspension", "جلوبندی و تعلیق"
    STEERING = "steering", "فرمان"
    COOLING = "cooling", "خنک‌کاری و تهویه"
    ELECTRICAL = "electrical", "برق و جرقه"
    FUEL = "fuel", "سوخت‌رسانی"
    EXHAUST = "exhaust", "اگزوز"
    FILTER = "filter", "فیلترها"
    FLUID = "fluid", "روغن‌ها و مایعات"
    WHEEL = "wheel", "چرخ و لاستیک"
    BODY = "body", "بدنه و شیشه"
    OTHER = "other", "سایر"


class VinPattern(TimeStampedModel):
    """Admin-managed rule mapping a VIN prefix to a catalog vehicle.

    `wmi` is the 3-character World Manufacturer Identifier (VIN positions 1-3). `vds` optionally narrows the rule using
    VIN positions 4-8 (up to 5 characters; `?` matches any character). The longest matching rule wins.
    Manufacturer-specific model codes are *data*, so they live here and can be corrected without a deployment.
    """

    wmi = models.CharField("WMI (سه نویسه‌ی اول)", max_length=3, db_index=True)
    vds = models.CharField("الگوی نویسه‌های ۴ تا ۸", max_length=5, blank=True, help_text="؟ یا ? به معنی هر نویسه")
    brand = models.ForeignKey(VehicleBrand, on_delete=models.CASCADE, related_name="vin_patterns")
    model = models.ForeignKey(VehicleModel, null=True, blank=True, on_delete=models.CASCADE, related_name="vin_patterns")
    generation = models.ForeignKey(VehicleGeneration, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    trim = models.ForeignKey(VehicleTrim, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    engine = models.ForeignKey(EngineType, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    fuel_type = models.CharField(max_length=16, choices=FuelType.choices, blank=True)
    transmission = models.CharField(max_length=16, choices=Transmission.choices, blank=True)
    notes = models.CharField(max_length=200, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["wmi", "-vds"]
        constraints = [models.UniqueConstraint(fields=["wmi", "vds"], name="uniq_vin_pattern")]

    def __str__(self):
        return f"{self.wmi}{self.vds} → {self.brand.name}"


class PartSpec(TimeStampedModel):
    """Factory parts list (bill of materials) for a model, optionally narrowed to a generation/trim/engine/year range."""

    model = models.ForeignKey(VehicleModel, on_delete=models.CASCADE, related_name="part_specs")
    generation = models.ForeignKey(VehicleGeneration, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    trim = models.ForeignKey(VehicleTrim, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    engine = models.ForeignKey(EngineType, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    year_from = models.PositiveSmallIntegerField(null=True, blank=True)
    year_to = models.PositiveSmallIntegerField(null=True, blank=True)
    category = models.CharField(max_length=16, choices=PartCategory.choices, default=PartCategory.OTHER)
    name = models.CharField(max_length=160)
    oem_number = models.CharField("کد OEM", max_length=60, blank=True)
    quantity = models.PositiveSmallIntegerField(default=1)
    spec = models.CharField("مشخصات", max_length=200, blank=True)
    maintenance_item = models.ForeignKey("maintenance.MaintenanceItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    is_sample = models.BooleanField("داده‌ی نمونه", default=False, help_text="داده‌ی آزمایشی؛ برای کاربر نهایی علامت‌گذاری می‌شود.")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "name"]
        indexes = [models.Index(fields=["model", "is_active"])]

    def __str__(self):
        return f"{self.model} — {self.name}"


class VehiclePart(TimeStampedModel):
    """A part registered on a specific vehicle (copied from the factory list, or added by the owner/workshop)."""

    class Source(models.TextChoices):
        FACTORY = "factory", "لیست کارخانه"
        MANUAL = "manual", "ثبت دستی"
        SERVICE = "service", "از سابقه سرویس"

    class Status(models.TextChoices):
        ORIGINAL = "original", "اصلی خودرو"
        REPLACED = "replaced", "تعویض‌شده"

    vehicle = models.ForeignKey(Vehicle, on_delete=models.CASCADE, related_name="parts")
    spec = models.ForeignKey(PartSpec, null=True, blank=True, on_delete=models.SET_NULL, related_name="vehicle_parts")
    category = models.CharField(max_length=16, choices=PartCategory.choices, default=PartCategory.OTHER)
    name = models.CharField(max_length=160)
    oem_number = models.CharField(max_length=60, blank=True)
    quantity = models.PositiveSmallIntegerField(default=1)
    attributes = models.CharField(max_length=200, blank=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.FACTORY)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ORIGINAL)
    installed_km = models.PositiveIntegerField(null=True, blank=True)
    replaced_at = models.DateField(null=True, blank=True)
    brand_name = models.CharField("برند قطعه فعلی", max_length=80, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    is_sample = models.BooleanField(default=False)

    class Meta:
        ordering = ["category", "name"]
        constraints = [models.UniqueConstraint(fields=["vehicle", "spec"], condition=Q(spec__isnull=False), name="uniq_vehicle_part_spec")]
