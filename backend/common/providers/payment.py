"""Payment gateway adapters. Amounts are passed in Toman and converted to Rial here."""
import json
import secrets
import urllib.request
from dataclasses import dataclass, field

from django.conf import settings

from common.money import toman_to_rial
from common.runtime_config import rc


class GatewayError(Exception):
    pass


@dataclass
class GatewayRequest:
    authority: str
    redirect_url: str
    raw: dict = field(default_factory=dict)


@dataclass
class GatewayVerify:
    success: bool
    ref_id: str = ""
    card_mask: str = ""
    raw: dict = field(default_factory=dict)
    error: str = ""


class PaymentGateway:
    name = "base"

    def request(self, *, amount: int, description: str, callback_url: str, mobile: str = "") -> GatewayRequest:  # pragma: no cover
        raise NotImplementedError

    def verify(self, *, amount: int, authority: str, params: dict) -> GatewayVerify:  # pragma: no cover
        raise NotImplementedError


class SandboxGateway(PaymentGateway):
    """Test-mode gateway. Never available when PAYMENT_SANDBOX_ALLOWED is false (production)."""

    name = "sandbox"

    def _guard(self):
        if not rc("payment_sandbox_allowed"):
            raise GatewayError("درگاه آزمایشی در محیط عملیاتی غیرفعال است.")

    def request(self, *, amount, description, callback_url, mobile=""):
        self._guard()
        authority = "SBX-" + secrets.token_hex(12)
        redirect = f"{settings.FRONTEND_URL}/payment/sandbox?authority={authority}&amount={amount}"
        return GatewayRequest(authority=authority, redirect_url=redirect, raw={"sandbox": True})

    def verify(self, *, amount, authority, params):
        self._guard()
        if params.get("status") == "OK" and authority.startswith("SBX-"):
            return GatewayVerify(success=True, ref_id="SBXREF" + secrets.token_hex(4).upper(), card_mask="6037********0000", raw={"sandbox": True})
        return GatewayVerify(success=False, error="پرداخت توسط کاربر لغو شد.", raw={"sandbox": True})


class ZarinpalGateway(PaymentGateway):
    """ZarinPal v4 adapter. Requires ZARINPAL_MERCHANT_ID."""

    name = "zarinpal"

    @property
    def base(self):
        return "https://sandbox.zarinpal.com" if rc("zarinpal_sandbox") else "https://payment.zarinpal.com"

    def _post(self, path, payload):
        req = urllib.request.Request(
            self.base + path, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json", "Accept": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=15) as resp:
            return json.loads(resp.read().decode())

    def request(self, *, amount, description, callback_url, mobile=""):
        if not rc("zarinpal_merchant_id"):
            raise GatewayError("مرچنت‌کد زرین‌پال در تنظیمات ثبت نشده است.")
        body = self._post(
            "/pg/v4/payment/request.json",
            {"merchant_id": rc("zarinpal_merchant_id"), "amount": toman_to_rial(amount), "currency": "IRR",
             "description": description, "callback_url": callback_url, "metadata": {"mobile": mobile} if mobile else {}},
        )
        data = body.get("data") or {}
        if data.get("code") != 100:
            raise GatewayError(str(body.get("errors") or body))
        return GatewayRequest(authority=data["authority"], redirect_url=f"{self.base}/pg/StartPay/{data['authority']}", raw=body)

    def verify(self, *, amount, authority, params):
        if params.get("Status", params.get("status")) not in ("OK",):
            return GatewayVerify(success=False, error="پرداخت ناموفق یا لغو شده است.")
        body = self._post(
            "/pg/v4/payment/verify.json",
            {"merchant_id": rc("zarinpal_merchant_id"), "amount": toman_to_rial(amount), "authority": authority},
        )
        data = body.get("data") or {}
        if data.get("code") in (100, 101):
            return GatewayVerify(success=True, ref_id=str(data.get("ref_id")), card_mask=data.get("card_pan", ""), raw=body)
        return GatewayVerify(success=False, error=str(body.get("errors") or body), raw=body)


GATEWAYS = {g.name: g for g in (SandboxGateway, ZarinpalGateway)}


def get_payment_gateway(name: str | None = None) -> PaymentGateway:
    name = name or rc("payment_provider")
    if name not in GATEWAYS:
        raise GatewayError(f"درگاه پرداخت نامعتبر: {name}")
    return GATEWAYS[name]()
