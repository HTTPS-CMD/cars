import pytest

from apps.administration.models import PlatformSetting
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


def admin_client(api):

    u = make_user("09120000001", roles=("admin",))
    u.is_staff = True
    u.save()
    api.force_authenticate(u)
    return u


def test_secret_is_encrypted_masked_and_used(api):
    admin_client(api)
    r = api.patch("/api/v1/admin/settings/", {"sms_provider": "kavenegar", "kavenegar_api_key": "ABCDEF123456", "kavenegar_sender": "10008663"}, format="json")
    assert r.status_code == 200, r.content
    row = PlatformSetting.objects.get(key="kavenegar_api_key")
    assert row.value_type == "secret" and "ABCDEF123456" not in str(row.value)  # encrypted at rest
    data = api.get("/api/v1/admin/settings/").json()
    assert "ABCDEF123456" not in str(data)  # never returned
    item = next(i for i in data["integrations"] if i["key"] == "kavenegar_api_key")
    assert item["configured"] and item["masked"].endswith("3456") and item["value"] == ""
    assert "kavenegar_api_key" not in {s["key"] for s in data["settings"]}
    from common.providers.sms import KavenegarSMSProvider, get_sms_provider
    from common.runtime_config import rc

    assert rc("kavenegar_api_key") == "ABCDEF123456" and isinstance(get_sms_provider(), KavenegarSMSProvider)


def test_blank_secret_keeps_value_and_clear_removes_it(api):
    admin_client(api)
    api.patch("/api/v1/admin/settings/", {"neshan_api_key": "KEY-1"}, format="json")
    api.patch("/api/v1/admin/settings/", {"neshan_api_key": ""}, format="json")
    from common.runtime_config import rc

    assert rc("neshan_api_key") == "KEY-1"
    api.patch("/api/v1/admin/settings/", {"clear": ["neshan_api_key"]}, format="json")
    assert rc("neshan_api_key") == ""


def test_cannot_enable_provider_without_its_key(api):
    admin_client(api)
    r = api.patch("/api/v1/admin/settings/", {"sms_provider": "kavenegar"}, format="json")
    assert r.status_code == 400
    assert PlatformSetting.objects.filter(key="sms_provider", value="kavenegar").count() == 0  # rolled back


def test_non_admin_cannot_read_or_change(api):
    api.force_authenticate(make_user("09121111111", roles=("customer",)))
    assert api.get("/api/v1/admin/settings/").status_code == 403
    assert api.patch("/api/v1/admin/settings/", {"kavenegar_api_key": "x"}, format="json").status_code == 403
    assert api.post("/api/v1/admin/demo/", {}, format="json").status_code == 403


def test_audit_log_never_contains_secret(api):
    admin_client(api)
    api.patch("/api/v1/admin/settings/", {"zarinpal_merchant_id": "SUPER-SECRET-MERCHANT"}, format="json")
    from apps.audit_logs.models import AuditLog

    assert "SUPER-SECRET-MERCHANT" not in str(list(AuditLog.objects.values_list("changes", flat=True)))


def test_demo_seed_is_safe_and_removable(api):
    from apps.accounts.models import User
    from apps.workshops.models import Workshop

    admin = admin_client(api)
    r = api.post("/api/v1/admin/demo/", {}, format="json")
    assert r.status_code == 201, r.content
    assert r.json()["workshops"] >= 3 and r.json()["suppliers"] >= 3 and r.json()["products"] > 0
    assert User.objects.filter(roles__role__in=["admin", "support"]).distinct().count() == 1  # only the real admin
    demo_user = User.objects.get(phone="09121111111")
    assert not demo_user.has_usable_password()  # nobody can log in as a demo account unless a password was chosen
    assert Workshop.objects.filter(verification_status="approved").exists()
    assert api.post("/api/v1/admin/demo/", {}, format="json").status_code == 400  # not twice
    assert api.delete("/api/v1/admin/demo/").json()["seeded"] is False
    assert Workshop.objects.count() == 0
    assert User.objects.filter(pk=admin.pk).exists()
    # seeding again after clearing must work (shared catalogue rows from the first run are reused, not duplicated)
    again = api.post("/api/v1/admin/demo/", {}, format="json")
    assert again.status_code == 201, again.content
    assert api.delete("/api/v1/admin/demo/").json()["seeded"] is False
    assert api.post("/api/v1/admin/demo/", {}, format="json").status_code == 201
