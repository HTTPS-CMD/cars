"""Failed-attempt lockout, keyed by an identifier (e.g. a phone number), independent of the client IP.

Per-IP throttling stops a single machine; this stops a distributed attack against one account. It is intentionally scoped to
password login only: OTP login stays available, so a victim cannot be locked out of their own account by an attacker.
"""
from django.conf import settings
from django.core.cache import cache

from common.exceptions import BusinessError


def _key(scope: str, ident: str) -> str:
    return f"lockout:{scope}:{ident}"


def assert_not_locked(scope: str, ident: str) -> None:
    if (cache.get(_key(scope, ident)) or 0) >= settings.LOGIN_MAX_FAILURES:
        minutes = max(settings.LOGIN_LOCKOUT_SECONDS // 60, 1)
        raise BusinessError(f"به‌دلیل تلاش‌های ناموفق زیاد، ورود با رمز عبور تا {minutes} دقیقه دیگر مسدود است. می‌توانید با کد پیامکی وارد شوید.",
                            code="locked_out", status_code=429)


def register_failure(scope: str, ident: str) -> None:
    key = _key(scope, ident)
    if cache.add(key, 1, timeout=settings.LOGIN_LOCKOUT_SECONDS):
        return
    try:
        cache.incr(key)
    except ValueError:  # expired between add() and incr()
        cache.set(key, 1, timeout=settings.LOGIN_LOCKOUT_SECONDS)


def clear(scope: str, ident: str) -> None:
    cache.delete(_key(scope, ident))
