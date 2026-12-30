import time

import pytest

from apps.accounts import mfa
from apps.accounts.models import TOTPDevice
from tests.conftest import make_user

pytestmark = pytest.mark.django_db

PW = "Right@pass123"


def _admin(phone="09127770001", roles=("customer", "admin")):
    return make_user(phone, roles=roles, password=PW)


def _login(api, user):
    return api.post("/api/v1/auth/login/", {"phone": user.phone, "password": PW}, format="json")


def _now_code(secret, offset=0):
    return mfa.totp_at(secret, int(time.time() // 30) + offset)


def test_rfc6238_test_vector():
    # RFC 6238 appendix B, SHA-1, T=59s -> 94287082 (8 digits); the 6-digit truncation is 287082.
    assert mfa.totp_at("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59 // 30) == "287082"


def test_ordinary_users_are_not_challenged(api, customer):
    r = _login(api, customer) if False else api.post("/api/v1/auth/login/", {"phone": customer.phone, "password": "Pass@word123"}, format="json")
    assert r.status_code == 200 and "access" in r.data and "mfa_required" not in r.data


def test_staff_without_authenticator_gets_no_tokens_until_enrolled(api):
    admin = _admin()
    r = _login(api, admin)
    assert r.status_code == 200 and r.data["mfa_setup_required"] is True and "access" not in r.data and "refresh" not in r.data
    token = r.data["mfa_token"]
    setup = api.post("/api/v1/auth/mfa/setup/", {"mfa_token": token}, format="json")
    assert setup.status_code == 200 and setup.data["otpauth_uri"].startswith("otpauth://totp/")
    secret = setup.data["secret"]
    # a wrong code does not enrol
    assert api.post("/api/v1/auth/mfa/confirm/", {"mfa_token": token, "code": "000000"}, format="json").status_code == 401
    ok = api.post("/api/v1/auth/mfa/confirm/", {"mfa_token": token, "code": _now_code(secret)}, format="json")
    assert ok.status_code == 201 and ok.data["access"] and len(ok.data["recovery_codes"]) == 8
    assert TOTPDevice.objects.get(user=admin).is_confirmed


def _enrol(api, admin):
    t = _login(api, admin).data["mfa_token"]
    secret = api.post("/api/v1/auth/mfa/setup/", {"mfa_token": t}, format="json").data["secret"]
    codes = api.post("/api/v1/auth/mfa/confirm/", {"mfa_token": t, "code": _now_code(secret)}, format="json").data["recovery_codes"]
    return secret, codes


def test_enrolled_staff_must_pass_second_factor(api):
    admin = _admin()
    secret, _ = _enrol(api, admin)
    r = _login(api, admin)
    assert r.data["mfa_required"] is True and "access" not in r.data
    token = r.data["mfa_token"]
    assert api.post("/api/v1/auth/mfa/verify/", {"mfa_token": token, "code": "123456"}, format="json").status_code == 401
    # the code used while enrolling cannot be replayed; use the next time step
    ok = api.post("/api/v1/auth/mfa/verify/", {"mfa_token": token, "code": _now_code(secret, 1)}, format="json")
    assert ok.status_code == 200 and ok.data["access"]
    again = api.post("/api/v1/auth/mfa/verify/", {"mfa_token": _login(api, admin).data["mfa_token"], "code": _now_code(secret, 1)}, format="json")
    assert again.status_code == 401  # replay of an already-used code


def test_recovery_code_is_single_use(api):
    admin = _admin()
    _, codes = _enrol(api, admin)
    t = _login(api, admin).data["mfa_token"]
    assert api.post("/api/v1/auth/mfa/verify/", {"mfa_token": t, "code": codes[0].lower()}, format="json").status_code == 200
    t2 = _login(api, admin).data["mfa_token"]
    assert api.post("/api/v1/auth/mfa/verify/", {"mfa_token": t2, "code": codes[0]}, format="json").status_code == 401
    assert api.post("/api/v1/auth/mfa/verify/", {"mfa_token": t2, "code": codes[1]}, format="json").status_code == 200


def test_second_factor_is_locked_after_repeated_failures(api, settings):
    settings.LOGIN_MAX_FAILURES = 3
    admin = _admin()
    _enrol(api, admin)
    t = _login(api, admin).data["mfa_token"]
    for _ in range(3):
        assert api.post("/api/v1/auth/mfa/verify/", {"mfa_token": t, "code": "000000"}, format="json").status_code == 401
    r = api.post("/api/v1/auth/mfa/verify/", {"mfa_token": t, "code": "000000"}, format="json")
    assert r.status_code == 429 and r.data["error"]["code"] == "locked_out"


def test_tokens_are_not_interchangeable_and_expire(api, settings):
    admin = _admin()
    setup_token = _login(api, admin).data["mfa_token"]  # purpose: setup
    assert api.post("/api/v1/auth/mfa/verify/", {"mfa_token": setup_token, "code": "123456"}, format="json").status_code == 401
    assert api.post("/api/v1/auth/mfa/setup/", {"mfa_token": "garbage", "code": ""}, format="json").status_code == 401
    settings.MFA_TOKEN_TTL_SECONDS = -1
    assert api.post("/api/v1/auth/mfa/setup/", {"mfa_token": setup_token}, format="json").status_code == 401


def test_secret_is_encrypted_at_rest(api):
    admin = _admin()
    secret, _ = _enrol(api, admin)
    raw = TOTPDevice.objects.get(user=admin).secret_encrypted
    assert secret not in raw and mfa._decrypt(raw) == secret


def test_otp_login_is_also_challenged(api):
    from apps.accounts import services

    admin = _admin("09127770002")
    _, real_code = services.request_otp(phone=admin.phone, purpose="login")
    r = api.post("/api/v1/auth/login/otp/", {"phone": admin.phone, "code": real_code}, format="json")
    assert r.status_code == 200 and r.data.get("mfa_setup_required") is True and "access" not in r.data


def test_refresh_is_refused_for_staff_without_authenticator(api):
    from rest_framework_simplejwt.tokens import RefreshToken

    admin = _admin("09127770003")  # role granted after an old session was issued
    old_refresh = str(RefreshToken.for_user(admin))
    assert api.post("/api/v1/auth/token/refresh/", {"refresh": old_refresh}, format="json").status_code == 401


def test_admin_can_reset_another_admins_mfa_but_not_their_own(api, auth):
    a, b = _admin("09127770004"), _admin("09127770005")
    _enrol(api, b)
    c = auth(a)
    assert c.post(f"/api/v1/admin/users/{a.id}/mfa-reset/").status_code == 400
    assert c.post(f"/api/v1/admin/users/{b.id}/mfa-reset/").status_code == 200
    assert not TOTPDevice.objects.filter(user=b).exists()
    api.credentials()  # drop the admin's token before logging in as b
    assert _login(api, b).data.get("mfa_setup_required") is True


def test_enforcement_can_be_disabled_for_local_smoke_tests(api, settings):
    settings.MFA_ENFORCED = False
    assert "access" in _login(api, _admin("09127770006")).data


def test_status_and_recovery_code_regeneration(api, auth):
    admin = _admin("09127770007")
    secret, old = _enrol(api, admin)
    c = auth(admin)
    st = c.get("/api/v1/auth/mfa/status/").data
    assert st == {"required": True, "enabled": True, "recovery_codes_left": 8}
    assert c.post("/api/v1/auth/mfa/recovery-codes/", {"code": "000000"}, format="json").status_code == 401
    new = c.post("/api/v1/auth/mfa/recovery-codes/", {"code": _now_code(secret, 1)}, format="json")
    assert new.status_code == 200 and set(new.data["recovery_codes"]).isdisjoint(old)
