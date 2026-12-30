"""Two-factor authentication (TOTP, RFC 6238) for staff roles.

Flow: password/OTP login succeeds -> for staff, NO tokens are issued yet; the client gets a short-lived signed `mfa_token`
and must either verify a TOTP/recovery code (enrolled users) or enrol an authenticator first (users who have none).
"""
import base64
import hashlib
import hmac
import secrets
import struct
import time
from urllib.parse import quote

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings
from django.core import signing
from django.utils import timezone

from common import lockout
from common.exceptions import BusinessError

from .models import TOTPDevice

PERIOD = 30
DIGITS = 6
RECOVERY_CODES = 8
TOKEN_SALT = "accounts.mfa-token"
_PERSIAN = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


# ---------------------------------------------------------------- policy
def required_for(user) -> bool:
    return bool(settings.MFA_ENFORCED and user and user.has_role(*settings.MFA_REQUIRED_ROLES))


def get_device(user) -> TOTPDevice | None:
    return TOTPDevice.objects.filter(user=user).first()


def is_enrolled(user) -> bool:
    d = get_device(user)
    return bool(d and d.is_confirmed)


# ---------------------------------------------------------------- crypto helpers
def _fernet() -> Fernet:
    seed = (settings.MFA_ENCRYPTION_KEY or settings.SECRET_KEY).encode()
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"cars-mfa|" + seed).digest()))


def _encrypt(secret: str) -> str:
    return _fernet().encrypt(secret.encode()).decode()


def _decrypt(blob: str) -> str:
    try:
        return _fernet().decrypt(blob.encode()).decode()
    except InvalidToken as exc:  # key rotated or data tampered with
        raise BusinessError("اطلاعات تأیید دومرحله‌ای قابل خواندن نیست؛ با مدیر سیستم تماس بگیرید.", code="mfa_unreadable", status_code=500) from exc


def _hash_recovery(code: str) -> str:
    return hashlib.sha256((settings.SECRET_KEY + "|recovery|" + code.replace("-", "").upper()).encode()).hexdigest()


# ---------------------------------------------------------------- TOTP (RFC 6238 / RFC 4226)
def _hotp(secret_b32: str, counter: int) -> str:
    key = base64.b32decode(secret_b32, casefold=True)
    digest = hmac.new(key, struct.pack(">Q", counter), hashlib.sha1).digest()  # noqa: S324 - SHA-1 is what authenticator apps implement
    offset = digest[-1] & 0x0F
    value = (struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF) % (10 ** DIGITS)
    return str(value).zfill(DIGITS)


def totp_at(secret_b32: str, step: int) -> str:
    return _hotp(secret_b32, step)


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def otpauth_uri(user, secret: str) -> str:
    label = quote(f"{settings.MFA_ISSUER}:{user.phone}")
    return f"otpauth://totp/{label}?secret={secret}&issuer={quote(settings.MFA_ISSUER)}&algorithm=SHA1&digits={DIGITS}&period={PERIOD}"


def normalize_code(code: str) -> str:
    return (code or "").translate(_PERSIAN).replace(" ", "").replace("-", "").strip()


def _verify_totp(device: TOTPDevice, code: str, now: float | None = None) -> int | None:
    """Returns the matched time step, or None. Accepts +-1 step for clock skew; a step is never accepted twice (replay)."""
    code = normalize_code(code)
    if not (code.isdigit() and len(code) == DIGITS):
        return None
    secret = _decrypt(device.secret_encrypted)
    current = int((now if now is not None else time.time()) // PERIOD)
    for step in (current, current - 1, current + 1):
        if step > device.last_used_step and hmac.compare_digest(totp_at(secret, step), code):
            return step
    return None


# ---------------------------------------------------------------- enrolment
def start_setup(user) -> dict:
    if is_enrolled(user):
        raise BusinessError("تأیید دومرحله‌ای برای این حساب قبلاً فعال شده است.", code="mfa_already_enabled")
    secret = new_secret()
    TOTPDevice.objects.update_or_create(user=user, defaults={"secret_encrypted": _encrypt(secret), "confirmed_at": None, "last_used_step": 0, "recovery_hashes": []})
    return {"secret": secret, "otpauth_uri": otpauth_uri(user, secret)}


def _generate_recovery_codes() -> list[str]:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no look-alikes (0/O, 1/I)
    return ["".join(secrets.choice(alphabet) for _ in range(5)) + "-" + "".join(secrets.choice(alphabet) for _ in range(5)) for _ in range(RECOVERY_CODES)]


def confirm_setup(user, code: str) -> list[str]:
    device = get_device(user)
    if not device or device.is_confirmed:
        raise BusinessError("ابتدا راه‌اندازی تأیید دومرحله‌ای را آغاز کنید.", code="mfa_no_setup")
    step = _verify_totp(device, code)
    if step is None:
        raise BusinessError("کد نادرست است. ساعت گوشی را بررسی و کد جدید را وارد کنید.", code="mfa_invalid_code", status_code=401)
    codes = _generate_recovery_codes()
    device.confirmed_at, device.last_used_step = timezone.now(), step
    device.recovery_hashes = [_hash_recovery(c) for c in codes]
    device.save()
    return codes


def regenerate_recovery_codes(user, code: str) -> list[str]:
    device = get_device(user)
    if not device or not device.is_confirmed:
        raise BusinessError("تأیید دومرحله‌ای فعال نیست.", code="mfa_not_enabled")
    step = _verify_totp(device, code)
    if step is None:
        raise BusinessError("کد نادرست است.", code="mfa_invalid_code", status_code=401)
    codes = _generate_recovery_codes()
    device.last_used_step, device.recovery_hashes = step, [_hash_recovery(c) for c in codes]
    device.save()
    return codes


# ---------------------------------------------------------------- login challenge
def issue_token(user, purpose: str) -> str:
    """Signed, short-lived (MFA_TOKEN_TTL_SECONDS) proof that the first factor succeeded. It carries no access by itself."""
    return signing.dumps({"u": user.pk, "p": purpose}, salt=TOKEN_SALT)


def read_token(token: str, purposes: tuple[str, ...]):
    from .models import User

    try:
        data = signing.loads(token or "", salt=TOKEN_SALT, max_age=settings.MFA_TOKEN_TTL_SECONDS)
    except signing.BadSignature as exc:
        raise BusinessError("نشست ورود منقضی شده است؛ دوباره وارد شوید.", code="mfa_token_invalid", status_code=401) from exc
    if data.get("p") not in purposes:
        raise BusinessError("درخواست نامعتبر است.", code="mfa_token_invalid", status_code=401)
    user = User.objects.filter(pk=data["u"], is_active=True).first()
    if not user:
        raise BusinessError("درخواست نامعتبر است.", code="mfa_token_invalid", status_code=401)
    return user


def challenge(user) -> dict | None:
    """None when the user needs no second factor, else the response the login endpoint must return instead of tokens."""
    if not required_for(user):
        return None
    if is_enrolled(user):
        return {"mfa_required": True, "mfa_token": issue_token(user, "verify")}
    return {"mfa_setup_required": True, "mfa_token": issue_token(user, "setup")}


def verify_login(user, code: str) -> str:
    """Checks a TOTP or a recovery code. Returns which was used. Repeated failures lock the second step for a while."""
    lockout.assert_not_locked("mfa", str(user.pk))
    device = get_device(user)
    if not device or not device.is_confirmed:
        raise BusinessError("تأیید دومرحله‌ای فعال نیست.", code="mfa_not_enabled")
    step = _verify_totp(device, code)
    if step is not None:
        device.last_used_step = step
        device.save(update_fields=["last_used_step", "updated_at"])
        lockout.clear("mfa", str(user.pk))
        return "totp"
    h = _hash_recovery(normalize_code(code))
    if h in device.recovery_hashes:
        device.recovery_hashes = [x for x in device.recovery_hashes if x != h]
        device.save(update_fields=["recovery_hashes", "updated_at"])
        lockout.clear("mfa", str(user.pk))
        return "recovery"
    lockout.register_failure("mfa", str(user.pk))
    raise BusinessError("کد نادرست است.", code="mfa_invalid_code", status_code=401)


def reset(user) -> None:
    """Admin recovery path: removes the authenticator and revokes every refresh token, forcing a fresh login + re-enrolment."""
    from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

    TOTPDevice.objects.filter(user=user).delete()
    for t in OutstandingToken.objects.filter(user=user):
        BlacklistedToken.objects.get_or_create(token=t)
