from datetime import timedelta

import pytest
from django.utils import timezone

from apps.maintenance.models import MaintenanceReminder, MaintenanceRule, MaintenanceSchedule
from apps.maintenance.services import applicable_rules, create_service_record, generate_reminders, recompute_vehicle_schedules, schedule_summary
from apps.vehicles.services import update_mileage

pytestmark = pytest.mark.django_db


def _oil_service(vehicle, catalog, km, days_ago=10):
    return create_service_record(vehicle=vehicle, user=vehicle.owner, data={"mileage": km, "title": "تعویض روغن",
                                                                          "service_date": timezone.localdate() - timedelta(days=days_ago)},
                                 items=[{"name": "روغن", "maintenance_item": catalog["oil"], "unit_price": 100000}])


def test_next_due_and_remaining(vehicle, catalog):
    _oil_service(vehicle, catalog, 40000)
    vehicle.refresh_from_db()
    s = MaintenanceSchedule.objects.get(vehicle=vehicle, item=catalog["oil"])
    assert s.next_due_km == 45000
    vehicle = update_mileage(vehicle, 43000, vehicle.owner)
    s.refresh_from_db()
    assert schedule_summary(s, vehicle)["remaining_km"] == 2000
    assert s.status == "ok"


def test_most_specific_rule_wins(vehicle, catalog):
    MaintenanceRule.objects.create(item=catalog["oil"], brand=catalog["brand"], model=catalog["model"], mileage_interval_km=7000)
    MaintenanceRule.objects.create(item=catalog["oil"], brand=catalog["other_brand"], mileage_interval_km=10000)
    rule = applicable_rules(vehicle)[catalog["oil"].id]
    assert rule.mileage_interval_km == 7000


def test_reminder_generated_once(vehicle, catalog):
    _oil_service(vehicle, catalog, 40000)
    update_mileage(vehicle, 44700, vehicle.owner)
    assert MaintenanceReminder.objects.filter(vehicle=vehicle, kind="upcoming").count() == 1
    generate_reminders()
    generate_reminders()
    assert MaintenanceReminder.objects.filter(vehicle=vehicle).count() == 1


def test_date_based_overdue(vehicle, catalog):
    _oil_service(vehicle, catalog, 38000, days_ago=200)
    recompute_vehicle_schedules(vehicle)
    s = MaintenanceSchedule.objects.get(vehicle=vehicle, item=catalog["oil"])
    assert s.status == "overdue"
    generate_reminders(vehicle=vehicle)
    r = MaintenanceReminder.objects.get(vehicle=vehicle)
    assert r.kind == "overdue" and r.trigger == "date"


def test_mileage_cannot_decrease(vehicle):
    from common.exceptions import BusinessError

    with pytest.raises(BusinessError):
        update_mileage(vehicle, 1000, vehicle.owner)


def test_verified_record_locked(auth, vehicle, catalog, workshop):
    rec = create_service_record(vehicle=vehicle, user=workshop["owner"], workshop=workshop["workshop"], verified=True,
                                data={"mileage": 39000, "title": "تعمیر"}, items=[])
    c = auth(vehicle.owner)
    assert c.patch(f"/api/v1/maintenance/records/{rec.pk}/", {"title": "تغییر"}, format="json").status_code == 403
    r = c.post(f"/api/v1/maintenance/records/{rec.pk}/correction/", {"changes": {"title": "عنوان درست"}, "reason": "اشتباه تایپی"}, format="json")
    assert r.status_code == 201


def test_workflow_a_customer_maintenance(api, catalog):
    # 1. register
    code = api.post("/api/v1/auth/otp/request/", {"phone": "09127770001", "purpose": "register"}, format="json").data["debug_code"]
    reg = api.post("/api/v1/auth/register/", {"phone": "09127770001", "code": code, "first_name": "مینا", "last_name": "تست",
                                              "account_type": "customer"}, format="json")
    api.credentials(HTTP_AUTHORIZATION=f"Bearer {reg.data['access']}")
    # 2-3. vehicle with mileage
    v = api.post("/api/v1/vehicles/", {"brand": catalog["brand"].id, "model": catalog["model"].id, "year": 1399, "current_mileage": 38000}, format="json")
    assert v.status_code == 201, v.data
    vid = v.data["id"]
    # 4. completed service
    r = api.post("/api/v1/maintenance/records/", {"vehicle": vid, "service_date": str(timezone.localdate()), "mileage": 40000, "title": "تعویض روغن",
                                                   "items": [{"name": "روغن", "maintenance_item": catalog["oil"].id, "unit_price": 900000}]}, format="json")
    assert r.status_code == 201, r.data
    # 5. schedule
    sched = api.get(f"/api/v1/maintenance/schedules/?vehicle={vid}").data
    oil = next(s for s in sched if s["item_code"] == "engine_oil")
    assert oil["next_due_km"] == 45000
    # 6-7. mileage update triggers reminder
    assert api.post(f"/api/v1/vehicles/{vid}/mileage/", {"mileage": 44600}, format="json").status_code == 200
    # 8. dashboard
    dash = api.get("/api/v1/customers/dashboard/").data
    assert any(m["vehicle_id"] == vid for m in dash["upcoming_maintenance"])
    assert dash["unread_notifications"] >= 1
