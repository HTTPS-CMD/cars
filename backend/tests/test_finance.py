import pytest

from apps.finance import services as fin
from apps.finance.models import Payment, WalletTransaction
from apps.notifications.models import NotificationDelivery, SMSLog
from common.exceptions import BusinessError
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


def test_wallet_ledger_and_no_negative():
    u = make_user("09126660001")
    w = fin.get_wallet(user=u)
    fin.credit(w, 100000, "topup", idempotency_key="k1")
    fin.credit(w, 100000, "topup", idempotency_key="k1")  # idempotent
    w.refresh_from_db()
    assert w.balance == 100000
    with pytest.raises(BusinessError):
        fin.debit(w, 200000, "payment")
    tx = WalletTransaction.objects.get(idempotency_key="k1")
    with pytest.raises(RuntimeError):
        tx.save()


def test_sandbox_gateway_topup(auth):
    u = make_user("09126660002")
    c = auth(u)
    r = c.post("/api/v1/finance/payments/start/", {"topup_amount": 200000}, format="json")
    assert r.status_code == 201
    authority = r.data["payment"]["number"] and Payment.objects.get(pk=r.data["payment"]["id"]).authority
    v = c.post("/api/v1/finance/payments/verify/", {"authority": authority, "status": "OK"}, format="json")
    assert v.data["status"] == "succeeded"
    c.post("/api/v1/finance/payments/verify/", {"authority": authority, "status": "OK"}, format="json")  # replayed callback
    assert fin.get_wallet(user=u).balance == 200000


def test_sandbox_disabled_in_production(settings):
    settings.PAYMENT_SANDBOX_ALLOWED = False
    u = make_user("09126660003")
    with pytest.raises(BusinessError):
        fin.start_gateway_payment(u, topup_amount=50000, callback_url="http://x")


def test_refund_flow():
    u = make_user("09126660004")
    admin = make_user("09126660005", roles=("admin",))
    fin.credit(fin.get_wallet(user=u), 1000000, "topup")
    inv = fin.create_invoice(kind="manual", customer=u, items=[{"description": "x", "quantity": 1, "unit_price": 400000}])
    pay = fin.pay_with_wallet(u, invoice=inv)
    inv.refresh_from_db()
    assert inv.status == "paid"
    refund = fin.request_refund(u, pay, 150000, "مبلغ اضافه")
    with pytest.raises(BusinessError):
        fin.request_refund(u, pay, 300000, "بیش از حد")
    fin.review_refund(admin, refund, True)
    pay.refresh_from_db()
    assert pay.status == "partially_refunded" and fin.get_wallet(user=u).balance == 750000


def test_commission_and_tax_basis_points():
    from common.money import apply_bp

    assert apply_bp(1250000, 500) == 62500
    assert apply_bp(999, 1000) == 100


def test_settlement_and_failure_reversal():
    owner = make_user("09126660006", roles=("supplier",))
    admin = make_user("09126660007", roles=("admin",))
    from apps.suppliers.services import create_supplier_for_owner

    sp = create_supplier_for_owner(owner, "s", city="تهران")
    fin.credit(fin.get_wallet(supplier=sp), 3000000, "sale")
    st = fin.request_settlement(owner, supplier=sp, amount=2000000)
    assert fin.get_wallet(supplier=sp).balance == 1000000
    fin.mark_settlement(admin, st, "failed", note="شبا نامعتبر")
    assert fin.get_wallet(supplier=sp).balance == 3000000


def test_sms_retry_and_delivery_log(settings):
    from apps.notifications.services import notify
    from apps.notifications.tasks import retry_failed_sms

    settings.SMS_PROVIDER = "failing"
    u = make_user("09126660008")
    n = notify(u, "maintenance_upcoming", "t", "b")
    log = SMSLog.objects.get(user=u)
    assert log.status == "failed" and log.attempts == 1 and log.next_retry_at
    assert NotificationDelivery.objects.get(notification=n, channel="sms").status == "pending"
    settings.SMS_PROVIDER = "console"
    SMSLog.objects.filter(pk=log.pk).update(provider="console", next_retry_at=log.created_at)
    assert retry_failed_sms() == 1
    log.refresh_from_db()
    assert log.status == "sent"
    assert NotificationDelivery.objects.get(notification=n, channel="sms").status == "sent"


def test_warranty_expiration():
    from datetime import timedelta

    from django.utils import timezone

    from apps.warranties.models import Warranty
    from apps.warranties.services import process_expirations

    u = make_user("09126660009")
    today = timezone.localdate()
    Warranty.objects.create(number="W1", warranty_type="part", customer=u, covered_item="x", starts_on=today - timedelta(days=100),
                            expires_on=today - timedelta(days=1))
    Warranty.objects.create(number="W2", warranty_type="part", customer=u, covered_item="y", starts_on=today, expires_on=today + timedelta(days=5))
    r = process_expirations(14)
    assert r == {"expired": 1, "notified": 1}
    assert process_expirations(14)["notified"] == 0


def test_coupon_single_use():
    from apps.promotions.models import Coupon
    from apps.promotions.services import apply_coupon

    u = make_user("09126660010")
    Coupon.objects.create(code="T10", title="t", discount_type="percent", value=10, max_discount=50000, applies_to="all")
    assert apply_coupon("t10", u, 1000000) == 50000
    with pytest.raises(BusinessError):
        apply_coupon("T10", u, 1000000)


def test_loyalty_points_not_duplicated():
    from apps.promotions.services import add_points, get_loyalty

    u = make_user("09126660011")
    add_points(u, 10, "purchase", "payment", 1)
    add_points(u, 10, "purchase", "payment", 1)
    assert get_loyalty(u).points == 10


def test_review_eligibility_and_uniqueness(customer, vehicle, workshop):
    from apps.repairs import services as rep
    from apps.reviews.services import create_review
    from apps.vehicles.services import grant_access

    grant_access(vehicle, workshop["workshop"], customer)
    order = rep.create_repair_order(workshop=workshop["workshop"], user=workshop["owner"], vehicle=vehicle)
    with pytest.raises(BusinessError):
        create_review(customer, rating=5, repair_order=order)
    rep.transition(order, "in_progress", workshop["owner"])
    rep.transition(order, "quality_check", workshop["owner"])
    rep.transition(order, "ready", workshop["owner"])
    order.refresh_from_db()
    create_review(customer, rating=4, repair_order=order)
    with pytest.raises(BusinessError):
        create_review(customer, rating=5, repair_order=order)
    workshop["workshop"].refresh_from_db()
    assert float(workshop["workshop"].rating_avg) == 4.0
