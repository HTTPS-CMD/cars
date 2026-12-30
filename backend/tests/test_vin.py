import pytest

from apps.vehicles.models import PartSpec, VehiclePart, VinPattern
from apps.vehicles.vin import check_digit_valid, decode_vin, model_year_from_vin, normalize_vin, sync_parts

pytestmark = pytest.mark.django_db

# Well-known ISO 3779 example with a valid check digit.
VALID_VIN = "1M8GDM9AXKP042788"
DEMO_VIN = "NAA206T50LA000001"


def test_structure_and_year():
    assert normalize_vin(" 1m8g-dm9a xkp042788 ") == VALID_VIN
    assert check_digit_valid(VALID_VIN)
    assert not check_digit_valid(VALID_VIN[:8] + "0" + VALID_VIN[9:])
    assert model_year_from_vin(VALID_VIN) == 2019  # 'K' -> 2019 (1989 only if 2019 were in the future)
    assert model_year_from_vin(DEMO_VIN) == 2020  # 'L'


def test_rejects_bad_vins():
    assert not decode_vin("123")["valid"]
    assert not decode_vin("NAA206T50LA00000I")["valid"]  # contains I


def test_pattern_match_prefers_most_specific(catalog):
    VinPattern.objects.create(wmi="NAA", brand=catalog["brand"])
    VinPattern.objects.create(wmi="NAA", vds="206T5", brand=catalog["brand"], model=catalog["model"], trim=catalog["trim"], engine=catalog["engine"])
    PartSpec.objects.create(model=catalog["model"], name="فیلتر روغن", category="filter")
    d = decode_vin(DEMO_VIN)
    assert d["valid"] and d["match"] == "model"
    assert d["brand"]["id"] == catalog["brand"].id and d["model"]["id"] == catalog["model"].id and d["trim"]["id"] == catalog["trim"].id
    assert d["engine"]["id"] == catalog["engine"].id and d["parts_count"] == 1
    assert d["suggested_year"] is None or isinstance(d["suggested_year"], int)
    # A VIN that only matches the WMI resolves the brand but not the model.
    other = decode_vin("NAA999X90LA000002")
    assert other["match"] == "brand" and other["model"] is None


def test_wildcard_and_unknown(catalog):
    VinPattern.objects.create(wmi="NAA", vds="2??T5", brand=catalog["brand"], model=catalog["model"])
    assert decode_vin("NAA206T50LA000001")["match"] == "model"
    assert decode_vin("ZZZ206T50LA000001")["match"] == "none"


def test_sync_parts_is_idempotent_and_respects_narrowing(vehicle, catalog):
    PartSpec.objects.create(model=catalog["model"], name="شمع", category="electrical", quantity=4)
    PartSpec.objects.create(model=catalog["model"], trim=catalog["trim"], name="فیلتر مخصوص تیپ", category="filter")
    PartSpec.objects.create(model=catalog["other_model"], name="قطعه مدل دیگر")
    assert sync_parts(vehicle) == 2
    assert sync_parts(vehicle) == 0
    assert set(vehicle.parts.values_list("name", flat=True)) == {"شمع", "فیلتر مخصوص تیپ"}
    # A part the owner edited is never overwritten by a re-sync.
    p = vehicle.parts.get(name="شمع")
    p.brand_name = "NGK"
    p.save()
    sync_parts(vehicle)
    assert vehicle.parts.get(name="شمع").brand_name == "NGK"
    vehicle.trim = None
    vehicle.save()
    PartSpec.objects.create(model=catalog["model"], name="قطعه جدید")
    assert sync_parts(vehicle) == 1  # trim-specific spec is not added when trim is unknown, generic one is


def test_endpoints(api, auth, customer, catalog):
    VinPattern.objects.create(wmi="NAA", vds="206T5", brand=catalog["brand"], model=catalog["model"], trim=catalog["trim"], engine=catalog["engine"])
    PartSpec.objects.create(model=catalog["model"], name="فیلتر روغن", category="filter")
    c = auth(customer)
    r = c.post("/api/v1/vehicles/decode-vin/", {"vin": DEMO_VIN}, format="json")
    assert r.status_code == 200 and r.data["match"] == "model" and r.data["parts_count"] == 1
    body = {"brand": catalog["brand"].id, "model": catalog["model"].id, "trim": catalog["trim"].id, "year": 1399, "current_mileage": 1000, "vin": DEMO_VIN}
    v = c.post("/api/v1/vehicles/", body, format="json")
    assert v.status_code == 201, v.data
    parts = c.get(f"/api/v1/vehicles/{v.data['id']}/parts/").data
    assert [p["name"] for p in parts] == ["فیلتر روغن"] and parts[0]["source"] == "factory"
    added = c.post(f"/api/v1/vehicles/{v.data['id']}/parts/", {"name": "باتری", "category": "electrical", "brand_name": "اکتل"}, format="json")
    assert added.status_code == 201 and added.data["source"] == "manual"
    upd = c.patch(f"/api/v1/vehicles/{v.data['id']}/parts/{parts[0]['id']}/", {"status": "replaced", "installed_km": 1000}, format="json")
    assert upd.data["status"] == "replaced"
    assert c.delete(f"/api/v1/vehicles/{v.data['id']}/parts/{added.data['id']}/").status_code == 204
    assert VehiclePart.objects.filter(vehicle_id=v.data["id"]).count() == 1


def test_parts_are_private_to_the_owner(api, auth, vehicle, catalog):
    from tests.conftest import make_user

    PartSpec.objects.create(model=catalog["model"], name="فیلتر روغن")
    sync_parts(vehicle)
    stranger = make_user("09121110099")
    assert auth(stranger).get(f"/api/v1/vehicles/{vehicle.id}/parts/").status_code == 404


def test_vin_rules_admin_only(api, auth, customer, catalog):
    assert auth(customer).get("/api/v1/vehicles/vin-patterns/").status_code in (401, 403)


# ---------------------------------------------------------------- external providers (network mocked)
import hashlib  # noqa: E402
import urllib.error  # noqa: E402

from apps.administration.services import set_setting  # noqa: E402
from apps.vehicles import vin as vin_mod  # noqa: E402

VINCARIO_PAYLOAD = {"decode": [{"label": "Make", "value": "Peugeot"}, {"label": "Model", "value": "206"}, {"label": "Model Year", "value": 2008},
                               {"label": "Fuel Type - Primary", "value": "Gasoline"}, {"label": "Engine Displacement (ccm)", "value": 1587},
                               {"label": "Transmission", "value": "Manual"}, {"label": "Plant Country", "value": "IRAN"}]}


@pytest.fixture
def vincario(settings, catalog, customer, monkeypatch):
    settings.VINCARIO_API_KEY, settings.VINCARIO_SECRET_KEY = "KEY123", "SECRET456"
    catalog["brand"].name_en = "Peugeot"
    catalog["brand"].save()
    catalog["model"].name_en = "206"
    catalog["model"].save()
    catalog["engine"].capacity_cc = 1587
    catalog["engine"].save()
    set_setting(customer, "vin_provider", "vincario")
    calls = []

    def fake(url):
        calls.append(url)
        return VINCARIO_PAYLOAD

    monkeypatch.setattr(vin_mod, "_http_json", fake)
    return calls


def test_vincario_signing_url_and_mapping(vincario, catalog):
    d = decode_vin("ZZZ206T50LA000001")
    expected = hashlib.sha1(b"ZZZ206T50LA000001|decode|KEY123|SECRET456").hexdigest()[:10]
    assert vincario == [f"https://api.vincario.com/3.2/KEY123/{expected}/decode/ZZZ206T50LA000001.json"]
    assert d["source"] == "vincario" and d["match"] == "model"
    assert d["brand"]["id"] == catalog["brand"].id and d["model"]["id"] == catalog["model"].id
    assert d["trim"]["id"] == catalog["trim"].id  # the only trim whose engine is ~1587 cc
    assert d["engine_capacity_cc"] == 1587 and d["fuel_type"] == "gasoline" and d["transmission"] == "manual" and d["model_year"] == 2008
    assert d["external"]["make"] == "Peugeot"


def test_external_result_is_cached_per_vin(vincario):
    decode_vin("ZZZ206T50LA000001")
    decode_vin("ZZZ206T50LA000001")
    assert len(vincario) == 1  # a paid lookup is made once per VIN


def test_unmapped_external_vehicle_still_reports_make_and_model(vincario, catalog):
    catalog["model"].name_en = "Other"
    catalog["model"].save()
    d = decode_vin("ZZZ206T50LB000002")
    assert d["match"] == "brand" and d["model"] is None and d["external"]["model"] == "206"


def test_local_pattern_beats_external_and_no_call_is_made(vincario, catalog):
    VinPattern.objects.create(wmi="NAA", vds="206T5", brand=catalog["brand"], model=catalog["model"])
    assert decode_vin(DEMO_VIN)["source"] == "pattern"
    assert vincario == []


def test_provider_failure_degrades_gracefully(settings, catalog, customer, monkeypatch):
    settings.VINCARIO_API_KEY, settings.VINCARIO_SECRET_KEY = "K", "S"
    set_setting(customer, "vin_provider", "vincario")

    def boom(url):
        raise urllib.error.URLError("down")

    monkeypatch.setattr(vin_mod, "_http_json", boom)
    d = decode_vin("ZZZ206T50LA000009")
    assert d["valid"] and d["match"] == "none" and d["external"] is None
    monkeypatch.setattr(vin_mod, "_http_json", lambda url: VINCARIO_PAYLOAD)
    assert decode_vin("ZZZ206T50LA000009")["external"]["make"] == "Peugeot"  # failures are not cached


def test_no_credentials_means_no_call(settings, customer, monkeypatch):
    settings.VINCARIO_API_KEY = settings.VINCARIO_SECRET_KEY = ""
    set_setting(customer, "vin_provider", "vincario")
    monkeypatch.setattr(vin_mod, "_http_json", lambda url: pytest.fail("must not call the provider"))
    assert decode_vin("ZZZ206T50LA000003")["external"] is None


def test_keyed_object_response_is_accepted():
    m = vin_mod._label_map({"decode": {"Make": "Peugeot", "Model Year": 2008}})
    assert m["make"] == "Peugeot" and m["model year"] == 2008
