import pytest

from tests.conftest import make_user

pytestmark = pytest.mark.django_db


def test_anonymous_cannot_access_private(api):
    assert api.get("/api/v1/vehicles/").status_code == 401


def test_customer_cannot_access_admin_or_panels(auth, customer):
    c = auth(customer)
    assert c.get("/api/v1/admin/dashboard/").status_code == 403
    assert c.get("/api/v1/workshops/me/").status_code == 403
    assert c.get("/api/v1/suppliers/me/").status_code == 403


def test_vehicle_object_level_isolation(auth, vehicle):
    other = make_user("09121110099")
    c = auth(other)
    assert c.get(f"/api/v1/vehicles/{vehicle.pk}/").status_code == 404
    assert c.post(f"/api/v1/vehicles/{vehicle.pk}/mileage/", {"mileage": 50000}, format="json").status_code == 404


def test_workshop_staff_permission_enforced(auth, workshop):
    from apps.workshops.services import add_staff

    staff = add_staff(workshop["owner"], workshop["workshop"], phone="09122220099", role="mechanic")
    c = auth(staff.user)
    assert c.get("/api/v1/repairs/workshop/").status_code == 200
    assert c.get("/api/v1/workshops/me/financials/").status_code == 403
    assert c.post("/api/v1/workshops/me/expenses/", {"category": "rent", "amount": 1000, "date": "2026-01-01"}, format="json").status_code == 403


def test_admin_dashboard_access(auth, db):
    admin = make_user("09120000099", roles=("admin",))
    assert auth(admin).get("/api/v1/admin/dashboard/").status_code == 200


def test_vin_not_exposed(auth, customer, vehicle):
    vehicle.vin = "ABCDEFGHJ12345678"
    vehicle.save()
    data = auth(customer).get(f"/api/v1/vehicles/{vehicle.pk}/").data
    assert "vin" not in data
    assert data["vin_masked"].endswith("5678") and "ABCD" not in data["vin_masked"]
