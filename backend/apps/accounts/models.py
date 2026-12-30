import secrets

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from common.models import TimeStampedModel
from common.permissions import Roles
from common.validators import normalize_phone


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, phone, password, **extra):
        phone = normalize_phone(phone)
        user = self.model(phone=phone, **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_user(self, phone, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(phone, password, **extra)

    def create_superuser(self, phone, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, status=User.Status.ACTIVE, phone_verified=True)
        user = self._create_user(phone, password, **extra)
        UserRole.objects.get_or_create(user=user, role=Roles.ADMIN)
        return user


def generate_referral_code():
    return "CR" + secrets.token_hex(3).upper()


class User(AbstractBaseUser, PermissionsMixin):
    class Status(models.TextChoices):
        PENDING = "pending", "در انتظار تأیید"
        ACTIVE = "active", "فعال"
        SUSPENDED = "suspended", "تعلیق‌شده"
        DEACTIVATED = "deactivated", "غیرفعال"

    phone = models.CharField("شماره موبایل", max_length=11, unique=True)
    first_name = models.CharField("نام", max_length=80, blank=True)
    last_name = models.CharField("نام خانوادگی", max_length=80, blank=True)
    email = models.EmailField("ایمیل", blank=True)
    national_code = models.CharField("کد ملی", max_length=10, blank=True)
    avatar = models.ImageField(upload_to="avatars/", null=True, blank=True)
    city = models.CharField(max_length=80, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    status_reason = models.CharField(max_length=255, blank=True)
    phone_verified = models.BooleanField(default=False)
    referral_code = models.CharField(max_length=12, unique=True, default=generate_referral_code)
    referred_by = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="referrals")
    is_staff = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    date_joined = models.DateTimeField(default=timezone.now)
    last_seen_at = models.DateTimeField(null=True, blank=True)

    objects = UserManager()

    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["-date_joined"]
        indexes = [models.Index(fields=["status", "date_joined"])]

    def __str__(self):
        return self.full_name or self.phone

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip()

    @property
    def is_active_account(self) -> bool:
        return self.is_active and self.status == self.Status.ACTIVE

    @property
    def role_codes(self) -> list[str]:
        if not hasattr(self, "_role_cache"):
            self._role_cache = list(self.roles.values_list("role", flat=True))
            if self.is_superuser and Roles.ADMIN not in self._role_cache:
                self._role_cache.append(Roles.ADMIN)
        return self._role_cache

    def has_role(self, *roles) -> bool:
        return any(r in self.role_codes for r in roles)

    def add_role(self, role: str):
        UserRole.objects.get_or_create(user=self, role=role)
        if hasattr(self, "_role_cache"):
            del self._role_cache

    @property
    def profile_completed(self) -> bool:
        return bool(self.first_name and self.last_name and self.phone_verified)


class UserRole(TimeStampedModel):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="roles")
    role = models.CharField(max_length=32, choices=Roles.CHOICES, db_index=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "role"], name="uniq_user_role")]

    def __str__(self):
        return f"{self.user_id}:{self.role}"


class OTPCode(models.Model):
    class Purpose(models.TextChoices):
        REGISTER = "register", "ثبت‌نام"
        LOGIN = "login", "ورود"
        RESET = "reset", "بازیابی رمز"
        TRANSFER = "transfer", "انتقال مالکیت"
        CONSENT = "consent", "رضایت دسترسی تعمیرگاه"

    phone = models.CharField(max_length=11, db_index=True)
    purpose = models.CharField(max_length=16, choices=Purpose.choices)
    code_hash = models.CharField(max_length=128)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["phone", "purpose", "created_at"])]
        ordering = ["-created_at"]

    @property
    def is_valid(self):
        return self.consumed_at is None and self.expires_at > timezone.now()


class LoginHistory(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="login_history", null=True, blank=True)
    phone = models.CharField(max_length=11, blank=True)
    method = models.CharField(max_length=16, default="password")
    success = models.BooleanField(default=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]


class TOTPDevice(TimeStampedModel):
    """Time-based one-time password (RFC 6238) authenticator for staff accounts. The secret is encrypted at rest."""

    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="totp_device")
    secret_encrypted = models.TextField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    last_used_step = models.BigIntegerField(default=0)  # a code can only be used once: steps <= this value are rejected
    recovery_hashes = models.JSONField(default=list)  # SHA-256 of unused one-time recovery codes

    @property
    def is_confirmed(self) -> bool:
        return self.confirmed_at is not None
