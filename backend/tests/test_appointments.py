import pytest

from apps.appointments.models import Appointment
from apps.notifications.models import Notification
from common.exceptions import BusinessError, ConflictError
from tests.conftest import make_user, next_open_slot

pytestmark = pytest.mark.django_db


def test_workflow_b_booking(auth, api, customer, vehicle, workshop):
    ws = workshop["workshop"]
    # customer searches nearby workshops
    res = api.get("/api/v1/workshops/", {"lat": 35.701, "lng": 51.401, "radius_km": 5})
    assert res.status_code == 200 and res.data["results"][0]["id"] == ws.id
    assert res.data["results"][0]["distance_km"] < 1
    start = next_open_slot(10)
    sr = api.get(f"/api/v1/workshops/{ws.slug}/slots/", {"date": start.date().isoformat(), "service": workshop["offering"].id})
    assert sr.status_code == 200, sr.data
    slots = sr.data["slots"]
    assert any(s["available"] for s in slots)
    c = auth(customer)
    r = c.post("/api/v1/appointments/", {"vehicle": vehicle.id, "branch": workshop["branch"].id, "workshop_service": workshop["offering"].id,
                                         "starts_at": start.isoformat()}, format="json")
    assert r.status_code == 201, r.data
    assert r.data["status"] == "pending"
    appt_id = r.data["id"]
    # workshop confirms
    o = auth(workshop["owner"])
    assert o.post(f"/api/v1/appointments/workshop/{appt_id}/confirm/").status_code == 200
    assert Notification.objects.filter(recipient=customer, type="appointment", title__contains="تأیید").exists()
    # double booking rejected (capacity 1)
    other = make_user("09121110002")
    from apps.vehicles.models import Vehicle

    v2 = Vehicle.objects.create(owner=other, brand=vehicle.brand, model=vehicle.model, year=1400, current_mileage=1000)
    r2 = auth(other).post("/api/v1/appointments/", {"vehicle": v2.id, "branch": workshop["branch"].id, "workshop_service": workshop["offering"].id,
                                                    "starts_at": start.isoformat()}, format="json")
    assert r2.status_code == 409


def test_auto_confirm(customer, vehicle, workshop):
    from apps.appointments.services import book_appointment

    ws = workshop["workshop"]
    ws.auto_confirm_bookings = True
    ws.save()
    a = book_appointment(customer=customer, vehicle=vehicle, branch=workshop["branch"], workshop_service=workshop["offering"], starts_at=next_open_slot(11))
    assert a.status == Appointment.Status.CONFIRMED


def test_closed_day_and_outside_hours(customer, vehicle, workshop):
    from datetime import datetime, time, timedelta

    from django.utils import timezone

    from apps.appointments.services import book_appointment

    d = timezone.localdate() + timedelta(days=1)
    while d.weekday() != 4:
        d += timedelta(days=1)
    tz = timezone.get_current_timezone()
    with pytest.raises(BusinessError):
        book_appointment(customer=customer, vehicle=vehicle, branch=workshop["branch"], starts_at=timezone.make_aware(datetime.combine(d, time(10)), tz))
    with pytest.raises(BusinessError):
        book_appointment(customer=customer, vehicle=vehicle, branch=workshop["branch"], starts_at=next_open_slot(22))


def test_same_vehicle_overlap_rejected(customer, vehicle, workshop):
    from apps.appointments.services import book_appointment

    workshop["branch"].service_bays = 3
    workshop["branch"].save()
    start = next_open_slot(10)
    book_appointment(customer=customer, vehicle=vehicle, branch=workshop["branch"], workshop_service=workshop["offering"], starts_at=start)
    with pytest.raises(ConflictError):
        book_appointment(customer=customer, vehicle=vehicle, branch=workshop["branch"], workshop_service=workshop["offering"], starts_at=start)


def test_unverified_workshop_rejects_online(customer, vehicle, workshop):
    from apps.appointments.services import book_appointment

    workshop["workshop"].verification_status = "pending"
    workshop["workshop"].save()
    with pytest.raises(BusinessError):
        book_appointment(customer=customer, vehicle=vehicle, branch=workshop["branch"], starts_at=next_open_slot(10))


def test_reminder_task_idempotent(customer, vehicle, workshop):
    from datetime import timedelta

    from django.utils import timezone

    from apps.appointments.tasks import send_appointment_reminders

    a = Appointment.objects.create(number="T1", customer=customer, vehicle=vehicle, workshop=workshop["workshop"], branch=workshop["branch"],
                                   starts_at=timezone.now() + timedelta(hours=5), ends_at=timezone.now() + timedelta(hours=6), status="confirmed")
    assert send_appointment_reminders() == 1
    assert send_appointment_reminders() == 0
    a.refresh_from_db()
    assert a.reminder_sent_at
