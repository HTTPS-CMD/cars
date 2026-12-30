from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.db import models
from django.db.models import Q
from django.utils import timezone

from common.models import SoftDeleteModel, TimeStampedModel
from common.money import MoneyField


class ProductCategory(TimeStampedModel):
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    name = models.CharField(max_length=100)
    slug = models.SlugField(max_length=120, unique=True, allow_unicode=True)
    icon = models.CharField(max_length=40, blank=True)
    sort = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort", "name"]

    def __str__(self):
        return self.name


class ProductBrand(TimeStampedModel):
    name = models.CharField(max_length=100, unique=True)
    name_en = models.CharField(max_length=100, blank=True)
    slug = models.SlugField(max_length=120, unique=True, allow_unicode=True)
    country = models.CharField(max_length=60, blank=True)
    logo = models.ImageField(upload_to="product-brands/", null=True, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Product(SoftDeleteModel, TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", "پیش‌نویس"
        PENDING_REVIEW = "pending_review", "در انتظار بررسی"
        ACTIVE = "active", "فعال"
        INACTIVE = "inactive", "غیرفعال"
        REJECTED = "rejected", "رد شده"

    class Condition(models.TextChoices):
        NEW = "new", "نو"
        USED = "used", "کارکرده"
        REFURBISHED = "refurbished", "بازسازی‌شده"

    class Unit(models.TextChoices):
        PIECE = "piece", "عدد"
        SET = "set", "دست"
        LITER = "liter", "لیتر"
        BOX = "box", "کارتن"

    supplier = models.ForeignKey("suppliers.SupplierProfile", on_delete=models.PROTECT, related_name="products")
    name = models.CharField(max_length=200)
    slug = models.SlugField(max_length=230, allow_unicode=True)
    sku = models.CharField(max_length=60)
    manufacturer_part_number = models.CharField(max_length=60, blank=True, db_index=True)
    oem_code = models.CharField(max_length=60, blank=True, db_index=True)
    barcode = models.CharField(max_length=40, blank=True)
    brand = models.ForeignKey(ProductBrand, null=True, blank=True, on_delete=models.SET_NULL, related_name="products")
    manufacturer = models.CharField(max_length=100, blank=True)
    category = models.ForeignKey(ProductCategory, on_delete=models.PROTECT, related_name="products")
    description = models.TextField(blank=True)
    condition = models.CharField(max_length=12, choices=Condition.choices, default=Condition.NEW)
    country_of_origin = models.CharField(max_length=60, blank=True)
    warranty_months = models.PositiveSmallIntegerField(default=0)
    warranty_terms = models.CharField(max_length=255, blank=True)
    unit = models.CharField(max_length=8, choices=Unit.choices, default=Unit.PIECE)
    base_price = MoneyField(help_text="Wholesale unit price (Toman) when no tier applies")
    promo_price = MoneyField(help_text="Time-limited promotional unit price; 0 = none")
    promo_starts_at = models.DateTimeField(null=True, blank=True)
    promo_ends_at = models.DateTimeField(null=True, blank=True)
    min_order_qty = models.PositiveIntegerField(default=1)
    weight_grams = models.PositiveIntegerField(null=True, blank=True)
    shipping_info = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    moderation_note = models.CharField(max_length=255, blank=True)
    is_featured = models.BooleanField(default=False)
    rating_avg = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    rating_count = models.PositiveIntegerField(default=0)
    sales_count = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["-is_featured", "-created_at"]
        constraints = [models.UniqueConstraint(fields=["supplier", "sku"], condition=Q(deleted_at__isnull=True), name="uniq_supplier_sku")]
        indexes = [
            models.Index(fields=["status", "category"]),
            GinIndex(name="product_name_trgm", fields=["name"], opclasses=["gin_trgm_ops"]),
        ]

    def __str__(self):
        return self.name

    @property
    def promo_active(self):
        now = timezone.now()
        return bool(
            self.promo_price
            and (self.promo_starts_at is None or self.promo_starts_at <= now)
            and (self.promo_ends_at is None or self.promo_ends_at > now)
        )


class ProductVariant(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="variants")
    name = models.CharField(max_length=120)
    sku = models.CharField(max_length=60)
    price = MoneyField(help_text="0 = use product price")
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "sku"], name="uniq_variant_sku")]


class ProductSpecification(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="specifications")
    name = models.CharField(max_length=80)
    value = models.CharField(max_length=160)

    class Meta:
        ordering = ["id"]


class ProductImage(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="images")
    image = models.ImageField(upload_to="products/")
    sort = models.PositiveIntegerField(default=0)
    is_primary = models.BooleanField(default=False)

    class Meta:
        ordering = ["-is_primary", "sort"]


class ProductOEMNumber(models.Model):
    """Cross-reference numbers (OEM / other manufacturers) used for structured matching."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="oem_numbers")
    number = models.CharField(max_length=60, db_index=True)
    brand_name = models.CharField(max_length=80, blank=True)


class PriceTier(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="price_tiers")
    min_quantity = models.PositiveIntegerField()
    max_quantity = models.PositiveIntegerField(null=True, blank=True)
    unit_price = MoneyField()
    is_negotiable = models.BooleanField(default=False)

    class Meta:
        ordering = ["min_quantity"]
        constraints = [
            models.UniqueConstraint(fields=["product", "min_quantity"], name="uniq_tier_min"),
            models.CheckConstraint(condition=Q(max_quantity__isnull=True) | Q(max_quantity__gte=models.F("min_quantity")), name="tier_range"),
        ]


class CustomerPrice(TimeStampedModel):
    """Negotiated price for a specific buyer."""

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="customer_prices")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    unit_price = MoneyField()
    valid_until = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=160, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["product", "buyer"], name="uniq_customer_price")]


class ProductCompatibility(TimeStampedModel):
    """Structured fitment: brand → model → generation → trim/engine with year range."""

    class Source(models.TextChoices):
        SUPPLIER = "supplier", "تأمین‌کننده"
        ADMIN = "admin", "مدیر سیستم"
        OEM = "oem", "داده سازنده"

    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="compatibilities")
    brand = models.ForeignKey("vehicles.VehicleBrand", on_delete=models.CASCADE, related_name="+")
    model = models.ForeignKey("vehicles.VehicleModel", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    generation = models.ForeignKey("vehicles.VehicleGeneration", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    trim = models.ForeignKey("vehicles.VehicleTrim", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    engine = models.ForeignKey("vehicles.EngineType", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    year_from = models.PositiveSmallIntegerField(null=True, blank=True)
    year_to = models.PositiveSmallIntegerField(null=True, blank=True)
    notes = models.CharField(max_length=160, blank=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.SUPPLIER)
    is_verified = models.BooleanField(default=False)
    flagged = models.BooleanField(default=False)

    class Meta:
        indexes = [models.Index(fields=["brand", "model"])]


class ProductReport(TimeStampedModel):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField(max_length=30)  # wrong_compatibility | inappropriate | duplicate | counterfeit | other
    description = models.CharField(max_length=255, blank=True)
    status = models.CharField(max_length=10, default="open")  # open | resolved | dismissed
    resolved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
