import hashlib
import hmac
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password
from django.contrib.auth.password_validation import validate_password
from django.db import transaction
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from common import lockout
from common.audit import log_action
from common.exceptions import BusinessError
from common.middleware import get_client_ip, get_current_request
from common.permissions import Roles
from common.validators import normalize_phone

from .models import LoginHistory, OTPCode, User, UserRole


def _hash(phone: str, code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


def request_otp(phone: str, purpose: str, message: str | None = None) -> tuple[OTPCode, str]:
    phone = normalize_phone(phone)
    now = timezone.now()
    last = OTPCode.objects.filter(phone=phone, purpose=purpose).order_by("-created_at").first()
    if last and (now - last.created_at).total_seconds() < settings.OTP_RESEND_COOLDOWN_SECONDS:
        wait = int(settings.OTP_RESEND_COOLDOWN_SECONDS - (now - last.created_at).total_seconds())
        raise BusinessError(f"لطفاً {wait} ثانیه دیگر دوباره تلاش کنید.", code="otp_cooldown", status_code=429)
    hourly = OTPCode.objects.filter(phone=phone, created_at__gte=now - timedelta(hours=1)).count()
    if hourly >= 8:
        raise BusinessError("تعداد درخواست کد تأیید بیش از حد مجاز است. یک ساعت بعد تلاش کنید.", code="otp_rate_limited", status_code=429)

    exists = User.objects.filter(phone=phone).exists()
    if purpose == OTPCode.Purpose.REGISTER and exists:
        raise BusinessError("این شماره قبلاً ثبت‌نام کرده است. لطفاً وارد شوید.", code="phone_exists")
    if purpose in (OTPCode.Purpose.LOGIN, OTPCode.Purpose.RESET) and not exists:
        raise BusinessError("حساب کاربری با این شماره یافت نشد.", code="user_not_found", status_code=404)

    code = "".join(secrets.choice("0123456789") for _ in range(settings.OTP_LENGTH))
    OTPCode.objects.filter(phone=phone, purpose=purpose, consumed_at__isnull=True).update(consumed_at=now)
    otp = OTPCode.objects.create(
        phone=phone, purpose=purpose, code_hash=_hash(phone, code), expires_at=now + timedelta(seconds=settings.OTP_TTL_SECONDS)
    )
    from apps.notifications.services import send_sms

    text = message.format(code=code) if message else f"کد تأیید CARS: {code}\nاین کد را در اختیار دیگران قرار ندهید."
    send_sms(phone, text, category="otp", sensitive=True)
    return otp, code


def verify_otp(phone: str, purpose: str, code: str) -> OTPCode:
    phone = normalize_phone(phone)
    otp = OTPCode.objects.filter(phone=phone, purpose=purpose, consumed_at__isnull=True).order_by("-created_at").first()
    if not otp or otp.expires_at <= timezone.now():
        raise BusinessError("کد تأیید منقضی شده است. کد جدید دریافت کنید.", code="otp_expired")
    if otp.attempts >= settings.OTP_MAX_ATTEMPTS:
        raise BusinessError("تعداد تلاش‌های ناموفق بیش از حد مجاز است. کد جدید دریافت کنید.", code="otp_locked")
    if not hmac.compare_digest(otp.code_hash, _hash(phone, (code or "").strip())):
        OTPCode.objects.filter(pk=otp.pk).update(attempts=otp.attempts + 1)
        raise BusinessError("کد تأیید نادرست است.", code="otp_invalid")
    otp.consumed_at = timezone.now()
    otp.save(update_fields=["consumed_at"])
    return otp


def issue_tokens(user: User) -> dict:
    refresh = RefreshToken.for_user(user)
    return {"access": str(refresh.access_token), "refresh": str(refresh)}


def record_login(user, phone, method, success):
    request = get_current_request()
    LoginHistory.objects.create(
        user=user,
        phone=phone,
        method=method,
        success=success,
        ip_address=get_client_ip(request),
        user_agent=(request.META.get("HTTP_USER_AGENT", "")[:255] if request else ""),
    )
    if success and user:
        User.objects.filter(pk=user.pk).update(last_login=timezone.now(), last_seen_at=timezone.now())


ACCOUNT_TYPE_ROLES = {
    Roles.CUSTOMER: [Roles.CUSTOMER],
    Roles.MECHANIC: [Roles.MECHANIC, Roles.WORKSHOP_OWNER],
    Roles.WORKSHOP_OWNER: [Roles.WORKSHOP_OWNER, Roles.MECHANIC],
    Roles.SUPPLIER: [Roles.SUPPLIER],
}


@transaction.atomic
def register_user(*, phone, code, first_name, last_name, account_type, password=None, business_name="", city="", referral_code=""):
    phone = normalize_phone(phone)
    if account_type not in Roles.SELF_REGISTERABLE:
        raise BusinessError("نوع حساب انتخاب‌شده معتبر نیست.", code="invalid_account_type")
    if User.objects.filter(phone=phone).exists():
        raise BusinessError("این شماره قبلاً ثبت‌نام کرده است.", code="phone_exists")
    verify_otp(phone, OTPCode.Purpose.REGISTER, code)
    if password:
        validate_password(password)
    referrer = User.objects.filter(referral_code=referral_code.strip().upper()).first() if referral_code else None
    user = User.objects.create_user(
        phone=phone, password=password, first_name=first_name, last_name=last_name, city=city, phone_verified=True, referred_by=referrer
    )
    for role in ACCOUNT_TYPE_ROLES[account_type]:
        UserRole.objects.create(user=user, role=role)
    # Every user can act as a customer for their own vehicles.
    UserRole.objects.get_or_create(user=user, role=Roles.CUSTOMER)

    from apps.customers.models import CustomerProfile

    CustomerProfile.objects.get_or_create(user=user)
    if account_type in (Roles.MECHANIC, Roles.WORKSHOP_OWNER):
        from apps.workshops.services import create_workshop_for_owner

        create_workshop_for_owner(user, name=business_name or f"تعمیرگاه {user.full_name}", city=city)
    elif account_type == Roles.SUPPLIER:
        from apps.suppliers.services import create_supplier_for_owner

        create_supplier_for_owner(user, company_name=business_name or f"شرکت {user.full_name}", city=city)
    if referrer:
        from apps.promotions.services import register_referral

        register_referral(referrer, user)
    log_action(user, "account.registered", user, {"account_type": account_type})
    return user


_DUMMY_HASH = make_password(secrets.token_urlsafe(16))


def login_with_password(phone, password) -> User:
    phone = normalize_phone(phone)
    lockout.assert_not_locked("password", phone)  # before any credential check: a locked account reveals nothing
    user = User.objects.filter(phone=phone).first()
    if user is None:
        check_password(password, _DUMMY_HASH)  # equalise response time so unknown numbers cannot be told apart by timing
    if not user or not user.has_usable_password() or not user.check_password(password):
        lockout.register_failure("password", phone)
        record_login(user, phone, "password", False)
        raise BusinessError("شماره موبایل یا رمز عبور نادرست است.", code="invalid_credentials", status_code=401)
    ensure_can_login(user)
    lockout.clear("password", phone)
    record_login(user, phone, "password", True)
    return user


def login_with_otp(phone, code) -> User:
    phone = normalize_phone(phone)
    verify_otp(phone, OTPCode.Purpose.LOGIN, code)
    user = User.objects.get(phone=phone)
    ensure_can_login(user)
    record_login(user, phone, "otp", True)
    return user


def ensure_can_login(user: User):
    if not user.is_active or user.status in (User.Status.SUSPENDED, User.Status.DEACTIVATED):
        record_login(user, user.phone, "blocked", False)
        raise BusinessError("حساب کاربری شما مسدود یا غیرفعال است. با پشتیبانی تماس بگیرید.", code="account_blocked", status_code=403)


@transaction.atomic
def reset_password(phone, code, new_password):
    phone = normalize_phone(phone)
    verify_otp(phone, OTPCode.Purpose.RESET, code)
    user = User.objects.select_for_update().get(phone=phone)
    validate_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    _blacklist_all(user)
    log_action(user, "account.password_reset", user)
    return user


def _blacklist_all(user):
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    for token in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=token)


@transaction.atomic
def change_account_status(actor, user: User, status: str, reason: str = ""):
    if status not in User.Status.values:
        raise BusinessError("وضعیت نامعتبر است.")
    old = user.status
    user.status = status
    user.status_reason = reason
    user.save(update_fields=["status", "status_reason"])
    if status in (User.Status.SUSPENDED, User.Status.DEACTIVATED):
        _blacklist_all(user)
    log_action(actor, "account.status_changed", user, {"from": old, "to": status, "reason": reason})
    from apps.notifications.services import notify

    notify(user, "account_status", "تغییر وضعیت حساب", f"وضعیت حساب شما به «{user.get_status_display()}» تغییر کرد. {reason}".strip(), entity=user)
    return user
