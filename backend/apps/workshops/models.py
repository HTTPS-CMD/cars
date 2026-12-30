from django.conf import settings
from django.contrib.postgres.fields import ArrayField
from django.db import models

from common.models import SoftDeleteModel, TimeStampedModel
from common.money import MoneyField


class VerificationStatus(models.TextChoices):
    DRAFT = "draft", "تکمیل نشده"
    PENDING = "pending", "در انتظار بررسی"
    NEEDS_DOCUMENTS = "needs_documents", "نیازمند مدارک تکمیلی"
    APPROVED = "approved", "تأیید شده"
    REJECTED = "rejected", "رد شده"
    SUSPENDED = "suspended", "تعلیق شده"


class WorkshopType(models.TextChoices):
    GENERAL = "general", "تعمیرگاه عمومی"
    OIL_CHANGE = "oil_change", "مرکز تعویض روغن"
    ELECTRIC = "electric", "برق خودرو"
    BODY = "body", "صافکاری و نقاشی"
    TIRE = "tire", "خدمات لاستیک"
    BATTERY = "battery", "خدمات باتری"
    TRANSMISSION = "transmission", "متخصص گیربکس"
    DIAGNOSTIC = "diagnostic", "عیب‌یابی تخصصی"
    AC = "ac", "کولر خودرو"
    SERVICE_CENTER = "service_center", "نمایندگی مجاز"


class Workshop(SoftDeleteModel, TimeStampedModel):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="owned_workshops")
    name = models.CharField(max_length=150)
    slug = models.SlugField(max_length=170, unique=True, allow_unicode=True)
    workshop_type = models.CharField(max_length=20, choices=WorkshopType.choices, default=WorkshopType.GENERAL, db_index=True)
    description = models.TextField(blank=True)
    phone = models.CharField(max_length=20, blank=True)
    email = models.EmailField(blank=True)
    website = models.URLField(blank=True)
    logo = models.ImageField(upload_to="workshops/logos/", null=True, blank=True)
    cover = models.ImageField(upload_to="workshops/covers/", null=True, blank=True)
    city = models.CharField(max_length=80, blank=True, db_index=True)
    address = models.CharField(max_length=255, blank=True)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    license_number = models.CharField(max_length=60, blank=True)
    established_year = models.PositiveSmallIntegerField(null=True, blank=True)
    verification_status = models.CharField(max_length=20, choices=VerificationStatus.choices, default=VerificationStatus.PENDING, db_index=True)
    verification_note = models.CharField(max_length=255, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    verified_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    auto_confirm_bookings = models.BooleanField(default=False)
    home_service = models.BooleanField(default=False)
    is_featured = models.BooleanField(default=False)
    rating_avg = models.DecimalField(max_digits=3, decimal_places=2, default=0)
    rating_count = models.PositiveIntegerField(default=0)
    supported_brands = models.ManyToManyField("vehicles.VehicleBrand", blank=True, related_name="workshops")
    supported_models = models.ManyToManyField("vehicles.VehicleModel", blank=True, related_name="workshops")
    specializations = models.ManyToManyField("services.ServiceCategory", blank=True, related_name="workshops")

    class Meta:
        ordering = ["-is_featured", "-rating_avg", "name"]
        indexes = [models.Index(fields=["verification_status", "city"]), models.Index(fields=["lat", "lng"])]

    def __str__(self):
        return self.name

    @property
    def is_verified(self):
        return self.verification_status == VerificationStatus.APPROVED

    @property
    def main_branch(self):
        return self.branches.filter(is_main=True).first() or self.branches.first()


class WorkshopBranch(SoftDeleteModel, TimeStampedModel):
    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="branches")
    name = models.CharField(max_length=120)
    is_main = models.BooleanField(default=False)
    phone = models.CharField(max_length=20, blank=True)
    city = models.CharField(max_length=80, blank=True)
    address = models.CharField(max_length=255, blank=True)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    service_bays = models.PositiveSmallIntegerField(default=2, help_text="Parallel appointment capacity")
    slot_minutes = models.PositiveSmallIntegerField(default=30)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-is_main", "name"]

    def __str__(self):
        return f"{self.workshop.name} - {self.name}"


class WorkingHour(models.Model):
    """weekday uses Python convention: Monday=0 ... Sunday=6 (Saturday=5)."""

    branch = models.ForeignKey(WorkshopBranch, on_delete=models.CASCADE, related_name="working_hours")
    weekday = models.PositiveSmallIntegerField()
    opens_at = models.TimeField(null=True, blank=True)
    closes_at = models.TimeField(null=True, blank=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        ordering = ["weekday"]
        constraints = [
            models.UniqueConstraint(fields=["branch", "weekday"], name="uniq_branch_weekday"),
            models.CheckConstraint(condition=models.Q(weekday__lte=6), name="weekday_range"),
        ]


class Holiday(models.Model):
    branch = models.ForeignKey(WorkshopBranch, on_delete=models.CASCADE, related_name="holidays")
    date = models.DateField()
    title = models.CharField(max_length=120, blank=True)

    class Meta:
        ordering = ["date"]
        constraints = [models.UniqueConstraint(fields=["branch", "date"], name="uniq_branch_holiday")]


class BlockedSlot(TimeStampedModel):
    branch = models.ForeignKey(WorkshopBranch, on_delete=models.CASCADE, related_name="blocked_slots")
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    reason = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["starts_at"]
        constraints = [models.CheckConstraint(condition=models.Q(ends_at__gt=models.F("starts_at")), name="blocked_slot_range")]


class StaffRole(models.TextChoices):
    MANAGER = "manager", "مدیر"
    MECHANIC = "mechanic", "مکانیک"
    RECEPTIONIST = "receptionist", "پذیرش"
    ACCOUNTANT = "accountant", "حسابدار"
    PURCHASER = "purchaser", "کارپرداز"


WORKSHOP_PERMISSIONS = [
    ("profile.manage", "مدیریت پروفایل و شعب"),
    ("appointments.manage", "مدیریت نوبت‌ها"),
    ("repairs.manage", "مدیریت سفارش‌های تعمیر"),
    ("customers.view", "مشاهده مشتریان"),
    ("inventory.manage", "مدیریت انبار"),
    ("procurement.manage", "خرید قطعه و استعلام"),
    ("finance.view", "مشاهده گزارش مالی"),
    ("finance.manage", "ثبت هزینه و تراکنش"),
    ("staff.manage", "مدیریت کارکنان"),
    ("marketing.manage", "کمپین و تخفیف"),
]
ROLE_DEFAULT_PERMISSIONS = {
    StaffRole.MANAGER: [p for p, _ in WORKSHOP_PERMISSIONS],
    StaffRole.MECHANIC: ["repairs.manage", "customers.view", "appointments.manage"],
    StaffRole.RECEPTIONIST: ["appointments.manage", "customers.view", "repairs.manage"],
    StaffRole.ACCOUNTANT: ["finance.view", "finance.manage", "customers.view"],
    StaffRole.PURCHASER: ["procurement.manage", "inventory.manage"],
}


class WorkshopStaff(TimeStampedModel):
    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="staff")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="workshop_memberships")
    branch = models.ForeignKey(WorkshopBranch, null=True, blank=True, on_delete=models.SET_NULL, related_name="staff")
    role = models.CharField(max_length=16, choices=StaffRole.choices, default=StaffRole.MECHANIC)
    title = models.CharField(max_length=80, blank=True)
    permissions = ArrayField(models.CharField(max_length=40), default=list, blank=True)
    monthly_salary = MoneyField()
    commission_bp = models.PositiveIntegerField(default=0, help_text="Share of labor revenue in basis points")
    is_active = models.BooleanField(default=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["workshop", "user"], name="uniq_workshop_staff")]

    def __str__(self):
        return f"{self.user} @ {self.workshop}"


class StaffShift(TimeStampedModel):
    staff = models.ForeignKey(WorkshopStaff, on_delete=models.CASCADE, related_name="shifts")
    date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField()
    note = models.CharField(max_length=160, blank=True)

    class Meta:
        ordering = ["date", "start_time"]


class WorkshopService(TimeStampedModel):
    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="services")
    service = models.ForeignKey("services.Service", on_delete=models.PROTECT, related_name="workshop_offerings")
    title = models.CharField(max_length=140, blank=True)
    description = models.TextField(blank=True)
    labor_price = MoneyField(help_text="Base labor price (Toman)")
    price_max = MoneyField(help_text="Upper bound when price varies; 0 = fixed")
    duration_minutes = models.PositiveIntegerField(default=60)
    is_active = models.BooleanField(default=True)
    at_home_available = models.BooleanField(default=False)

    class Meta:
        ordering = ["service__name"]
        constraints = [models.UniqueConstraint(fields=["workshop", "service"], name="uniq_workshop_service")]

    @property
    def display_title(self):
        return self.title or self.service.name


class ServicePriceRule(TimeStampedModel):
    """Vehicle-specific, seasonal or special-offer price overrides for a workshop service."""

    workshop_service = models.ForeignKey(WorkshopService, on_delete=models.CASCADE, related_name="price_rules")
    label = models.CharField(max_length=100, blank=True)
    brand = models.ForeignKey("vehicles.VehicleBrand", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    model = models.ForeignKey("vehicles.VehicleModel", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    price = MoneyField()
    valid_from = models.DateField(null=True, blank=True)
    valid_to = models.DateField(null=True, blank=True)
    is_offer = models.BooleanField(default=False)


class WorkshopPhoto(TimeStampedModel):
    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="photos")
    image = models.ImageField(upload_to="workshops/photos/")
    caption = models.CharField(max_length=120, blank=True)
    sort = models.PositiveIntegerField(default=0)


class WorkshopDocument(TimeStampedModel):
    class Kind(models.TextChoices):
        LICENSE = "license", "پروانه کسب"
        IDENTITY = "identity", "مدرک هویتی"
        CERTIFICATE = "certificate", "گواهی فنی"
        OTHER = "other", "سایر"

    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="documents")
    kind = models.CharField(max_length=16, choices=Kind.choices)
    title = models.CharField(max_length=120, blank=True)
    file = models.FileField(upload_to="private/workshop-docs/")
    status = models.CharField(max_length=10, default="pending")  # pending | accepted | rejected
    review_note = models.CharField(max_length=255, blank=True)


class WorkshopExpense(TimeStampedModel):
    class Category(models.TextChoices):
        RENT = "rent", "اجاره"
        SALARY = "salary", "حقوق و دستمزد"
        UTILITIES = "utilities", "قبوض"
        PARTS = "parts", "خرید قطعه"
        TOOLS = "tools", "ابزار و تجهیزات"
        MARKETING = "marketing", "تبلیغات"
        TAX = "tax", "مالیات و عوارض"
        OTHER = "other", "سایر"

    class Method(models.TextChoices):
        CASH = "cash", "نقدی"
        CARD = "card", "کارتخوان"
        TRANSFER = "transfer", "انتقال بانکی"
        ONLINE = "online", "آنلاین"

    workshop = models.ForeignKey(Workshop, on_delete=models.CASCADE, related_name="expenses")
    branch = models.ForeignKey(WorkshopBranch, null=True, blank=True, on_delete=models.SET_NULL, related_name="expenses")
    staff = models.ForeignKey(WorkshopStaff, null=True, blank=True, on_delete=models.SET_NULL, related_name="payments")
    category = models.CharField(max_length=16, choices=Category.choices)
    method = models.CharField(max_length=10, choices=Method.choices, default=Method.CASH)
    amount = MoneyField()
    date = models.DateField(db_index=True)
    description = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-date", "-id"]
