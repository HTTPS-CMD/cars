import pytest

from apps.finance.models import Invoice
from apps.maintenance.models import VehicleServiceRecord
from apps.repairs import services as rep
from apps.warranties.models import Warranty
from common.exceptions import BusinessError
from tests.conftest import next_open_slot

pytestmark = pytest.mark.django_db


def test_workflow_c_repair_order(auth, customer, vehicle, workshop, catalog):
    from apps.appointments.services import book_appointment

    appt = book_appointment(customer=customer, vehicle=vehicle, branch=workshop["branch"], workshop_service=workshop["offering"], starts_at=next_open_slot(10))
    o = auth(workshop["owner"])
    # receive vehicle
    r = o.post(f"/api/v1/appointments/workshop/{appt.id}/check-in/", {"mileage_in": 40000, "reported_issue": "صدای ترمز"}, format="json")
    assert r.status_code == 201, r.data
    rid = r.data["id"]
    assert r.data["status"] == "received" and r.data["total"] == 300000
    # inspection
    assert o.post(f"/api/v1/repairs/workshop/{rid}/inspection/").status_code == 201
    # estimate
    o.post(f"/api/v1/repairs/workshop/{rid}/items/", {"item_type": "part", "description": "لنت جلو", "unit_price": 1500000, "warranty_days": 180,
                                                      "maintenance_item": catalog["oil"].id}, format="json")
    # cannot start without approval
    bad = o.post(f"/api/v1/repairs/workshop/{rid}/transition/", {"status": "in_progress"}, format="json")
    assert bad.status_code == 400 and bad.data["error"]["code"] in ("approval_required", "invalid_transition")
    assert o.post(f"/api/v1/repairs/workshop/{rid}/estimate/").status_code == 200
    # customer approves
    c = auth(customer)
    assert c.post(f"/api/v1/repairs/{rid}/approve-estimate/").status_code == 200
    # parts request
    o = auth(workshop["owner"])
    pr = o.post(f"/api/v1/repairs/workshop/{rid}/purchase-request/", {}, format="json")
    assert pr.status_code == 201
    for st in ("in_progress", "quality_check", "ready"):
        resp = o.post(f"/api/v1/repairs/workshop/{rid}/transition/", {"status": st}, format="json")
        assert resp.status_code == 200, (st, resp.data)
    inv = Invoice.objects.get(repair_order_id=rid)
    assert inv.total == 1800000
    rec = VehicleServiceRecord.objects.get(repair_order_id=rid)
    assert rec.is_verified and rec.total == 1800000
    assert Warranty.objects.filter(repair_order_id=rid, warranty_type="component").exists()


def test_scope_increase_requires_reapproval(customer, vehicle, workshop):
    from apps.vehicles.services import grant_access

    grant_access(vehicle, workshop["workshop"], customer)
    order = rep.create_repair_order(workshop=workshop["workshop"], user=workshop["owner"], vehicle=vehicle)
    rep.add_item(order, workshop["owner"], item_type="labor", description="کار", unit_price=100000)
    rep.send_estimate(order, workshop["owner"])
    rep.decide_estimate(order, customer, True)
    rep.transition(order, "in_progress", workshop["owner"])
    rep.add_item(order, workshop["owner"], item_type="part", description="قطعه اضافه", unit_price=500000)
    order.refresh_from_db()
    assert order.requires_reapproval
    with pytest.raises(BusinessError):
        rep.transition(order, "quality_check", workshop["owner"])


def test_no_access_without_consent(vehicle, workshop):
    with pytest.raises(BusinessError):
        rep.create_repair_order(workshop=workshop["workshop"], user=workshop["owner"], vehicle=vehicle)


def test_invalid_transition(customer, vehicle, workshop):
    from apps.vehicles.services import grant_access

    grant_access(vehicle, workshop["workshop"], customer)
    order = rep.create_repair_order(workshop=workshop["workshop"], user=workshop["owner"], vehicle=vehicle)
    with pytest.raises(BusinessError):
        rep.transition(order, "delivered", workshop["owner"])
