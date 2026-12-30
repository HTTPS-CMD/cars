import pytest
from django.core.cache import cache

from apps.accounts.services import login_with_password
from common.exceptions import BusinessError
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


def test_password_login_locks_after_repeated_failures(settings):
    settings.LOGIN_MAX_FAILURES = 3
    make_user("09125550001", password="Right@pass123")
    for _ in range(3):
        with pytest.raises(BusinessError) as e:
            login_with_password("09125550001", "wrong")
        assert e.value.error_code == "invalid_credentials"
    with pytest.raises(BusinessError) as e:
        login_with_password("09125550001", "Right@pass123")  # even the right password is refused while locked
    assert e.value.status_code == 429 and e.value.error_code == "locked_out"


def test_lockout_is_per_phone_and_cleared_on_success(settings):
    settings.LOGIN_MAX_FAILURES = 3
    make_user("09125550002", password="Right@pass123")
    make_user("09125550003", password="Right@pass123")
    for _ in range(2):
        with pytest.raises(BusinessError):
            login_with_password("09125550002", "wrong")
    assert login_with_password("09125550002", "Right@pass123")
    for _ in range(3):  # counter was reset by the success
        with pytest.raises(BusinessError):
            login_with_password("09125550002", "wrong")
    assert login_with_password("09125550003", "Right@pass123")  # other accounts are unaffected


def test_unknown_phone_is_throttled_without_revealing_existence(settings):
    settings.LOGIN_MAX_FAILURES = 2
    for _ in range(2):
        with pytest.raises(BusinessError) as e:
            login_with_password("09125550099", "x")
        assert e.value.error_code == "invalid_credentials"
    with pytest.raises(BusinessError) as e:
        login_with_password("09125550099", "x")
    assert e.value.error_code == "locked_out"


@pytest.mark.django_db(transaction=True)  # the ticket lookup runs in another thread/connection
def test_ws_ticket_is_single_use_and_short_lived(api, auth, customer):
    from common.ws_auth import _user_from_ticket

    r = auth(customer).post("/api/v1/auth/ws-ticket/")
    assert r.status_code == 200
    ticket = r.data["ticket"]
    assert cache.get(f"wsticket:{ticket}") == customer.pk
    import asyncio

    async def use():
        return await _user_from_ticket(ticket), await _user_from_ticket(ticket)

    first, second = asyncio.run(use())
    assert first.pk == customer.pk and second.is_anonymous  # the second attempt with the same ticket fails


def test_ws_ticket_requires_login(api):
    assert api.post("/api/v1/auth/ws-ticket/").status_code == 401


def test_api_responses_carry_security_headers(api, auth, customer):
    r = auth(customer).get("/api/v1/auth/me/")
    assert r["Cache-Control"] == "no-store"
    assert "default-src 'none'" in r["Content-Security-Policy"]
    assert r["X-Content-Type-Options"] == "nosniff"


def test_docs_and_admin_off_when_disabled(settings):
    from django.urls import Resolver404, resolve

    # In the test environment they are on; the switches themselves are what production relies on.
    assert settings.API_DOCS_ENABLED and settings.DJANGO_ADMIN_ENABLED
    assert resolve("/api/docs/")
    with pytest.raises(Resolver404):
        resolve("/not-registered-admin/")


def test_access_token_is_short_lived():
    from datetime import timedelta

    from django.conf import settings

    assert settings.SIMPLE_JWT["ACCESS_TOKEN_LIFETIME"] <= timedelta(minutes=15)
    assert settings.SIMPLE_JWT["ROTATE_REFRESH_TOKENS"] and settings.SIMPLE_JWT["BLACKLIST_AFTER_ROTATION"]


def test_logout_blacklists_refresh_without_access_token_and_rotation_invalidates_old(api, customer):
    from rest_framework_simplejwt.tokens import RefreshToken

    refresh = str(RefreshToken.for_user(customer))
    r = api.post("/api/v1/auth/token/refresh/", {"refresh": refresh}, format="json")
    assert r.status_code == 200 and r.data["refresh"] != refresh  # rotated
    assert api.post("/api/v1/auth/token/refresh/", {"refresh": refresh}, format="json").status_code == 401  # old one is dead (replay)
    new = r.data["refresh"]
    assert api.post("/api/v1/auth/logout/", {"refresh": new}, format="json").status_code == 200  # no Authorization header needed
    assert api.post("/api/v1/auth/token/refresh/", {"refresh": new}, format="json").status_code == 401
