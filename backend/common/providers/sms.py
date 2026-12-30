"""SMS provider adapters. Business code calls `get_sms_provider().send(...)` only."""
import contextlib
import json
import logging
import threading
import urllib.parse
import urllib.request
from dataclasses import dataclass

logger = logging.getLogger("cars")


@dataclass
class SMSResult:
    success: bool
    message_id: str = ""
    error: str = ""


class SMSProvider:
    name = "base"

    def send(self, phone: str, text: str) -> SMSResult:  # pragma: no cover - interface
        raise NotImplementedError


class ConsoleSMSProvider(SMSProvider):
    """Development provider: logs the message instead of sending it."""

    name = "console"

    def send(self, phone, text):
        logger.info("[DEV-SMS] to=%s text=%s", phone, text)
        return SMSResult(success=True, message_id="dev-console")


class FailingSMSProvider(SMSProvider):
    """Used in tests to exercise retry logic."""

    name = "failing"

    def send(self, phone, text):
        return SMSResult(success=False, error="simulated failure")


class KavenegarSMSProvider(SMSProvider):
    """Kavenegar REST adapter. Requires KAVENEGAR_API_KEY and KAVENEGAR_SENDER."""

    name = "kavenegar"

    def send(self, phone, text):
        from common.runtime_config import rc

        key = rc("kavenegar_api_key")
        if not key:
            return SMSResult(success=False, error="کلید API کاوه‌نگار در تنظیمات ثبت نشده است.")
        url = f"https://api.kavenegar.com/v1/{key}/sms/send.json"
        data = urllib.parse.urlencode({"receptor": phone, "message": text, "sender": rc("kavenegar_sender")}).encode()
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data), timeout=10) as resp:
                body = json.loads(resp.read().decode())
            if body.get("return", {}).get("status") == 200:
                entries = body.get("entries") or [{}]
                return SMSResult(success=True, message_id=str(entries[0].get("messageid", "")))
            return SMSResult(success=False, error=str(body.get("return")))
        except Exception as exc:  # network/provider failure → retried by task
            return SMSResult(success=False, error=str(exc)[:500])


PROVIDERS = {p.name: p for p in (ConsoleSMSProvider, KavenegarSMSProvider, FailingSMSProvider)}


_suppress = threading.local()


@contextlib.contextmanager
def suppress_outbound_sms():
    """Inside this block no real SMS is sent (used while generating demo data, whose phone numbers are fake)."""
    _suppress.on = True
    try:
        yield
    finally:
        _suppress.on = False


def get_sms_provider(name: str | None = None) -> SMSProvider:
    if getattr(_suppress, "on", False):
        return ConsoleSMSProvider()
    from common.runtime_config import rc

    return PROVIDERS.get(name or rc("sms_provider"), ConsoleSMSProvider)()
