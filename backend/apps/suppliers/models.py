from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models

from apps.workshops.models import VerificationStatus
from common.models import SoftDeleteModel, TimeStampedModel
from common.money import MoneyField


class SupplierProfile(SoftDeleteModel, TimeStampedModel):
    class BusinessType(models.TextChoices):
        WAREHOUSE = "warehouse", "انبار بزرگ قطعات"
        DISTRIBUTOR = "distributor", "پخش‌کننده عمده"
        IMPORTER = "importer", "واردکننده"
        MANUFACTURER = "manufacturer", "تولیدکننده"
        REGIONAL = "regional", "پخش منطقه‌ای"
        WHOLESALER = "wholesaler", "عمده‌فروش"

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_suppliers")
    company_name = models.CharField(max_length=150)
    legal_name = models.CharField(max_length=150, blank=True)
    slug = models.SlugField(max_length=170, unique=True, allow_unicode=True)
    business_type = models.CharField(max_length=16, choices=BusinessType.choices, default=BusinessType.WHOLESALER)
    description = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    sales_contact_name = models.CharField(max_length=100, blank=True)
    sales_phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    city = models.CharField(max_length=80, blank=True, db_index=True)
    address = models.CharField(max_length=255, blank=True)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    logo = models.ImageField(upload_to="suppliers/logos/", null=True, blank=True)
    economic_code = models.CharField(max_length=20, blank=True)
    national_id = models.CharField(max_length=20, blank=True)
    iban = models.CharField(max_length=26, blank=True)
    return_policy = models.TextField(blank=True)
    warranty_policy = models.TextField(blank=True)
    delivery_methods = ArrayField(models.CharField(max_length=40), default=list, blank=True)
    service_regions = ArrayField(models.CharField(max_length=60), default=list, blank=True)
    min_order_amount = MoneyField()
    commission_rate_bp = models.PositiveIntegerField(null=True, blank=True, help_text="Override platform commission")
    verification_status = models.CharField(max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING, db_index=True)
    verification_note = models.CharField(max_length=255, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    is_featured = models.BooleanField(default=False)
    rating_avg = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    rating_count = models.PositiveIntegerField(default=0)
    brands = models.ManyToManyField("catalog.ProductBrand", blank=True, related_name="suppliers")
    categories = models.ManyToManyField("catalog.ProductCategory", blank=True, related_name="suppliers")

    class Meta:
        ordering = ["-is_featured", "-rating_avg", "company_name"]

    def __str__(self):
        return self.company_name

    @property
    def is_verified(self):
        return self.verification_status == VerificationStatus.APPROVED


class SupplierWarehouse(SoftDeleteModel, TimeStampedModel):
    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name="warehouses")
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=20)
    city = models.CharField(max_length=80, blank=True)
    address = models.CharField(max_length=255, blank=True)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    manager_phone = models.CharField(max_length=20, blank=True)
    is_main = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_main", "name"]
        constraints = [models.UniqueConstraint(fields=["supplier", "code"], name="uniq_warehouse_code")]

    def __str__(self):
        return f"{self.supplier.company_name} - {self.name}"


SUPPLIER_PERMISSIONS = [
    ("profile.manage", "مدیریت پروفایل"),
    ("products.manage", "مدیریت کالا"),
    ("pricing.manage", "قیمت‌گذاری"),
    ("inventory.manage", "مدیریت موجودی"),
    ("orders.manage", "مدیریت سفارش"),
    ("rfq.manage", "پاسخ به استعلام"),
    ("finance.view", "گزارش مالی"),
    ("customers.manage", "مدیریت مشتریان"),
    ("staff.manage", "مدیریت کارکنان"),
]


class SupplierStaff(TimeStampedModel):
    class Role(models.TextChoices):
        MANAGER = "manager", "مدیر"
        SALES_REP = "sales_rep", "نماینده فروش"
        WAREHOUSE = "warehouse", "انباردار"
        ACCOUNTANT = "accountant", "حسابدار"

    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name="staff")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="supplier_memberships")
    role = models.CharField(max_length=12, choices=Role.choices, default=Role.SALES_REP)
    permissions = ArrayField(models.CharField(max_length=40), default=list, blank=True)
    warehouse = models.ForeignKey(SupplierWarehouse, null=True, blank=True, on_delete=models.SET_NULL, related_name="staff")
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["supplier", "user"], name="uniq_supplier_staff")]


class SupplierDocument(TimeStampedModel):
    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=20)  # license | registration | tax | identity | other
    title = models.CharField(max_length=120, blank=True)
    file = models.FileField(upload_to="private/supplier-docs/")
    status = models.CharField(max_length=10, default="pending")
    review_note = models.CharField(max_length=255, blank=True)


class SupplierPhoto(TimeStampedModel):
    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="suppliers/photos/")
    caption = models.CharField(max_length=120, blank=True)


class SupplierCustomer(TimeStampedModel):
    """B2B relationship: VIP flag, credit limit and default discount for a buyer."""

    supplier = models.ForeignKey(SupplierProfile, on_delete=models.CASCADE, related_name="customers")
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="supplier_relations")
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    is_vip = models.BooleanField(default=False)
    discount_bp = models.PositiveIntegerField(default=0)
    credit_limit = MoneyField()
    notes = models.CharField(max_length=255, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["supplier", "buyer"], name="uniq_supplier_customer")]
