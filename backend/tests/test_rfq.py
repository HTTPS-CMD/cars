from datetime import timedelta

import pytest
from django.utils import timezone

from apps.notifications.models import Notification
from apps.procurement.models import RFQ, SupplierQuotation
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


def test_workflow_e_rfq(auth, workshop, supplier_setup):
    from apps.suppliers.services import create_supplier_for_owner

    owner2 = make_user("09123330002", roles=("supplier",))
    sp2 = create_supplier_for_owner(owner2, "تأمین‌کننده دوم", city="تهران")
    sp2.verification_status = "approved"
    sp2.save()
    sp2.categories.add(supplier_setup["category"])
    from apps.catalog.models import Product
    from apps.inventory.services import receive

    p2 = Product.objects.create(supplier=sp2, name="فیلتر ۲", slug="f2", sku="F2", category=supplier_setup["category"], base_price=100000)
    receive(p2, sp2.warehouses.first(), 50)
    m = auth(workshop["owner"])
    r = m.post("/api/v1/rfqs/", {"title": "فیلتر روغن", "delivery_city": "تهران", "response_deadline": (timezone.now() + timedelta(days=2)).isoformat(),
                                 "items": [{"description": "فیلتر روغن ۲۰۶", "quantity": 10, "category": supplier_setup["category"].id}]}, format="json")
    assert r.status_code == 201, r.data
    rfq = RFQ.objects.get(pk=r.data["id"])
    assert rfq.recipients.count() == 2
    assert Notification.objects.filter(recipient=owner2, type="rfq").exists()
    item = rfq.items.first()
    valid = (timezone.now() + timedelta(days=3)).isoformat()
    s1 = auth(supplier_setup["owner"]).post(f"/api/v1/rfqs/supplier/{rfq.id}/quote/", {"valid_until": valid, "delivery_cost": 50000, "items": [
        {"rfq_item_id": item.id, "product": supplier_setup["product"].id, "unit_price": 115000, "available_quantity": 10}]}, format="json")
    assert s1.status_code == 201, s1.data
    s2 = auth(owner2).post(f"/api/v1/rfqs/supplier/{rfq.id}/quote/", {"valid_until": valid, "items": [
        {"rfq_item_id": item.id, "product": p2.id, "unit_price": 105000, "available_quantity": 10}]}, format="json")
    assert s2.status_code == 201
    m = auth(workshop["owner"])
    comp = m.get(f"/api/v1/rfqs/{rfq.id}/quotations/").data["comparison"]
    best = next(c for c in comp if c["best_price"])
    assert best["supplier_id"] == sp2.id
    # counteroffer on the first
    q1 = SupplierQuotation.objects.get(rfq=rfq, supplier=supplier_setup["supplier"])
    assert m.post(f"/api/v1/rfqs/{rfq.id}/quotations/{q1.id}/counter/", {"proposed_total": 1000000, "message": "تخفیف بیشتر"}, format="json").status_code == 200
    q2 = SupplierQuotation.objects.get(rfq=rfq, supplier=sp2)
    acc = m.post(f"/api/v1/rfqs/{rfq.id}/quotations/{q2.id}/accept/", {}, format="json")
    assert acc.status_code == 201, acc.data
    assert acc.data["total"] == 1050000 + 0
    rfq.refresh_from_db()
    q1.refresh_from_db()
    assert rfq.status == "awarded" and q1.status == "rejected"
    # fulfilment
    order_id = acc.data["id"]
    s = auth(owner2)
    assert s.post(f"/api/v1/orders/supplier/{order_id}/transition/", {"status": "confirmed"}, format="json").status_code == 200
    assert s.post(f"/api/v1/orders/supplier/{order_id}/ship/", {"carrier": "پیک"}, format="json").status_code == 200
    assert auth(workshop["owner"]).post(f"/api/v1/orders/{order_id}/confirm-received/").status_code == 200


def test_expired_quotation_cannot_be_accepted(workshop, supplier_setup):
    from apps.procurement import services as proc
    from common.exceptions import BusinessError

    rfq = proc.create_rfq(workshop["workshop"], workshop["owner"], title="t", delivery_city="تهران", response_deadline=timezone.now() + timedelta(days=1),
                          items=[{"description": "x", "quantity": 1, "product": supplier_setup["product"]}])
    q = proc.submit_quotation(supplier_setup["supplier"], supplier_setup["owner"], rfq, valid_until=timezone.now() + timedelta(hours=1),
                              items=[{"rfq_item_id": rfq.items.first().id, "unit_price": 100, "available_quantity": 1, "product": supplier_setup["product"]}])
    SupplierQuotation.objects.filter(pk=q.pk).update(valid_until=timezone.now() - timedelta(minutes=1))
    assert proc.expire_due()["quotations"] == 1
    q.refresh_from_db()
    with pytest.raises(BusinessError):
        proc.accept_quotation(q, workshop["owner"])
