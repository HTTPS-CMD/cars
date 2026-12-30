import pytest

from apps.accounts.models import User
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


def test_register_with_otp_and_role(api):
    r = api.post("/api/v1/auth/otp/request/", {"phone": "۰۹۱۲۵۵۵۰۰۰۱", "purpose": "register"}, format="json")
    assert r.status_code == 201
    code = r.data["debug_code"]
    r = api.post("/api/v1/auth/register/", {"phone": "09125550001", "code": code, "first_name": "علی", "last_name": "تست", "account_type": "mechanic",
                                            "password": "Strong@Pass1", "business_name": "تعمیرگاه من"}, format="json")
    assert r.status_code == 201, r.data
    assert "access" in r.data and "refresh" in r.data
    roles = r.data["user"]["roles"]
    assert "mechanic" in roles and "workshop_owner" in roles and "customer" in roles
    assert r.data["user"]["workshop"]["verification_status"] == "pending"


def test_wrong_otp_rejected_and_attempts_limited(api):
    api.post("/api/v1/auth/otp/request/", {"phone": "09125550002", "purpose": "register"}, format="json")
    for _ in range(5):
        r = api.post("/api/v1/auth/register/", {"phone": "09125550002", "code": "000000", "first_name": "a", "last_name": "b", "account_type": "customer"},
                     format="json")
        assert r.status_code == 400
    assert r.data["error"]["code"] in ("otp_invalid", "otp_locked")


def test_admin_role_cannot_be_self_registered(api):
    r = api.post("/api/v1/auth/otp/request/", {"phone": "09125550003", "purpose": "register"}, format="json")
    r = api.post("/api/v1/auth/register/", {"phone": "09125550003", "code": r.data["debug_code"], "first_name": "a", "last_name": "b",
                                            "account_type": "admin"}, format="json")
    assert r.status_code == 400
    assert not User.objects.filter(phone="09125550003").exists()


def test_password_login_refresh_logout(api):
    make_user("09125550004", password="Strong@Pass1")
    r = api.post("/api/v1/auth/login/", {"phone": "09125550004", "password": "Strong@Pass1"}, format="json")
    assert r.status_code == 200
    refresh = r.data["refresh"]
    r2 = api.post("/api/v1/auth/token/refresh/", {"refresh": refresh}, format="json")
    assert r2.status_code == 200
    # rotation: old refresh token is blacklisted
    r3 = api.post("/api/v1/auth/token/refresh/", {"refresh": refresh}, format="json")
    assert r3.status_code == 401
    bad = api.post("/api/v1/auth/login/", {"phone": "09125550004", "password": "nope"}, format="json")
    assert bad.status_code == 401


def test_suspended_user_cannot_login(api):
    u = make_user("09125550005", password="Strong@Pass1")
    u.status = "suspended"
    u.save()
    r = api.post("/api/v1/auth/login/", {"phone": "09125550005", "password": "Strong@Pass1"}, format="json")
    assert r.status_code == 403


def test_password_reset(api):
    make_user("09125550006", password="Strong@Pass1")
    r = api.post("/api/v1/auth/otp/request/", {"phone": "09125550006", "purpose": "reset"}, format="json")
    r = api.post("/api/v1/auth/password/reset/", {"phone": "09125550006", "code": r.data["debug_code"], "new_password": "Another@Pass2"}, format="json")
    assert r.status_code == 200
    assert api.post("/api/v1/auth/login/", {"phone": "09125550006", "password": "Another@Pass2"}, format="json").status_code == 200


def test_otp_sms_is_stored_redacted(api):
    from apps.notifications.models import SMSLog

    r = api.post("/api/v1/auth/otp/request/", {"phone": "09125550007", "purpose": "register"}, format="json")
    log = SMSLog.objects.filter(phone="09125550007").latest("created_at")
    assert r.data["debug_code"] not in log.text
