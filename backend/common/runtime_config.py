"""Integration settings editable from the admin panel (SMS, payment, maps, VIN, e-mail).

Each value is looked up in this order: administrator-saved value (database; secrets are encrypted at rest) -> environment/settings default.
Providers call `rc("kavenegar_api_key")` instead of reading `django.conf.settings` directly, so a change made in the panel applies at once.
"""
from __future__ import annotations

from dataclasses import dataclass

from django.conf import settings
from django.core.cache import cache

CACHE_KEY = "rc:{}"
_MISSING = "__missing__"


@dataclass(frozen=True)
class Spec:
    key: str            # PlatformSetting.key (lowercase)
    attr: str           # django settings attribute used as fallback
    kind: str           # str | int | bool | secret | select
    label: str
    section: str        # sms | payment | map | vin | email
    help: str = ""
    options: tuple = ()  # ((value, label), ...) for select


SECTIONS = {
    "sms": "پیامک (ورود و ثبت‌نام با کد یکبارمصرف)",
    "payment": "درگاه پرداخت",
    "map": "نقشه",
    "vin": "رمزگشایی شماره شاسی (VIN)",
    "email": "ایمیل (SMTP)",
}

SPECS: tuple[Spec, ...] = (
    Spec("sms_provider", "SMS_PROVIDER", "select", "سرویس پیامک فعال", "sms", "تا «کاوه‌نگار» انتخاب و کلید ذخیره نشود، کد تأیید برای کاربران ارسال نمی‌شود.",
         (("console", "غیرفعال (فقط ثبت در لاگ سرور)"), ("kavenegar", "کاوه‌نگار"))),
    Spec("kavenegar_api_key", "KAVENEGAR_API_KEY", "secret", "کلید API کاوه‌نگار", "sms", "از پنل کاوه‌نگار ← تنظیمات حساب ← API"),
    Spec("kavenegar_sender", "KAVENEGAR_SENDER", "str", "شماره ارسال‌کننده (خط اختصاصی)", "sms", "مثلاً 10008663 یا شماره خط خودتان"),
    Spec("payment_provider", "PAYMENT_PROVIDER", "select", "درگاه پرداخت فعال", "payment", "",
         (("sandbox", "آزمایشی (Sandbox)"), ("zarinpal", "زرین‌پال"))),
    Spec("zarinpal_merchant_id", "ZARINPAL_MERCHANT_ID", "secret", "مرچنت‌کد زرین‌پال", "payment", "۳۶ کاراکتر؛ از پنل زرین‌پال"),
    Spec("zarinpal_sandbox", "ZARINPAL_SANDBOX", "bool", "حالت آزمایشی زرین‌پال", "payment", "برای پرداخت واقعی خاموش باشد."),
    Spec("payment_sandbox_allowed", "PAYMENT_SANDBOX_ALLOWED", "bool", "اجازه‌ی درگاه آزمایشی (هشدار)", "payment",
         "فقط برای تست؛ روی سایت واقعی روشن نگذارید، وگرنه پرداخت بدون پول ثبت می‌شود."),
    Spec("map_provider", "MAP_PROVIDER", "select", "سرویس نقشه", "map", "", (("none", "غیرفعال"), ("neshan", "نشان"))),
    Spec("neshan_api_key", "NESHAN_API_KEY", "secret", "کلید API نشان", "map"),
    Spec("vin_provider", "VIN_PROVIDER", "select", "منبع رمزگشایی VIN", "vin", "حالت‌های غیر از «داخلی» شماره شاسی را به سرویس بیرونی می‌فرستند.",
         (("local", "فقط قواعد داخلی"), ("vincario", "Vincario (نیاز به کلید)"), ("nhtsa", "NHTSA (رایگان)"))),
    Spec("vincario_api_key", "VINCARIO_API_KEY", "secret", "کلید API وینکاریو", "vin"),
    Spec("vincario_secret_key", "VINCARIO_SECRET_KEY", "secret", "کلید محرمانه‌ی وینکاریو", "vin"),
    Spec("email_host", "EMAIL_HOST", "str", "سرور SMTP", "email", "خالی = ایمیل ارسال نمی‌شود"),
    Spec("email_port", "EMAIL_PORT", "int", "پورت SMTP", "email"),
    Spec("email_host_user", "EMAIL_HOST_USER", "str", "نام کاربری SMTP", "email"),
    Spec("email_host_password", "EMAIL_HOST_PASSWORD", "secret", "رمز SMTP", "email"),
    Spec("email_use_tls", "EMAIL_USE_TLS", "bool", "استفاده از TLS", "email"),
    Spec("default_from_email", "DEFAULT_FROM_EMAIL", "str", "ایمیل فرستنده", "email", "مثلاً no-reply@example.com"),
)
BY_KEY = {s.key: s for s in SPECS}


def _crypto():
    from apps.accounts import mfa

    return mfa._encrypt, mfa._decrypt  # noqa: SLF001 - shared Fernet key derivation


def encrypt_secret(value: str) -> str:
    return _crypto()[0](value)


def _stored(key: str):
    """(raw stored value, has_row). Cached; invalidated by `set_integration`."""
    hit = cache.get(CACHE_KEY.format(key))
    if hit is not None:
        return (None, False) if hit == _MISSING else (hit, True)
    from apps.administration.models import PlatformSetting

    row = PlatformSetting.objects.filter(key=key).values_list("value", flat=True).first()
    cache.set(CACHE_KEY.format(key), _MISSING if row is None else row, 300)
    return (row, row is not None)


def env_default(spec: Spec):
    value = getattr(settings, spec.attr, "")
    return "" if value is None else value


def rc(key: str):
    """Effective value of an integration setting (db override -> environment default). Secrets are returned decrypted."""
    spec = BY_KEY[key]
    raw, has = _stored(key)
    if has and raw not in (None, ""):
        if spec.kind == "secret":
            try:
                return _crypto()[1](raw)
            except Exception:  # noqa: BLE001 - key rotated: behave as "not set in panel"
                return env_default(spec)
        if spec.kind == "bool":
            return raw in (True, "true", "1", 1)
        if spec.kind == "int":
            try:
                return int(raw)
            except (TypeError, ValueError):
                return env_default(spec)
        return raw
    if has and spec.kind == "bool" and raw is False:
        return False
    return env_default(spec)


def source(key: str) -> str:
    """'panel' | 'env' | 'none' -- where the effective value comes from."""
    spec = BY_KEY[key]
    raw, has = _stored(key)
    if has and raw not in (None, ""):
        return "panel"
    return "env" if env_default(spec) not in ("", None) else "none"


def mask(value: str) -> str:
    return "" if not value else ("•" * 8 + value[-4:] if len(value) > 8 else "•" * len(value))


def invalidate(key: str) -> None:
    cache.delete(CACHE_KEY.format(key))
