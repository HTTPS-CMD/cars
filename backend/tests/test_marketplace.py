import threading

import pytest
from django.db import connection

from apps.catalog.services import is_compatible, quote
from apps.finance.models import Commission
from apps.finance.services import credit, get_wallet
from apps.inventory.models import Inventory
from apps.orders import services as ordsvc
from common.exceptions import BusinessError
from tests.conftest import make_user

pytestmark = pytest.mark.django_db


def test_price_tiers(supplier_setup):
    p = supplier_setup["product"]
    assert quote(p, 3).unit_price == 120000
    assert quote(p, 10).unit_price == 110000
    assert quote(p, 30).unit_price == 102000
    with pytest.raises(BusinessError):
        quote(p, 60)


def test_customer_price_and_vip(supplier_setup):
    from apps.catalog.models import CustomerPrice
    from apps.suppliers.models import SupplierCustomer

    buyer = make_user("09124440001")
    SupplierCustomer.objects.create(supplier=supplier_setup["supplier"], buyer=buyer, is_vip=True, discount_bp=1000)
    assert quote(supplier_setup["product"], 2, buyer).unit_price == 108000
    CustomerPrice.objects.create(product=supplier_setup["product"], buyer=buyer, unit_price=95000)
    assert quote(supplier_setup["product"], 2, buyer).unit_price == 95000


def test_compatibility(supplier_setup, vehicle, catalog):
    assert is_compatible(supplier_setup["product"], vehicle)
    from apps.vehicles.models import Vehicle

    corolla = Vehicle.objects.create(owner=vehicle.owner, brand=catalog["other_brand"], model=catalog["other_model"], year=2018)
    assert not is_compatible(supplier_setup["product"], corolla)
    old206 = Vehicle.objects.create(owner=vehicle.owner, brand=catalog["brand"], model=catalog["model"], year=1385)
    assert not is_compatible(supplier_setup["product"], old206)


def test_oversell_prevented(supplier_setup):
    buyer = make_user("09124440002")
    sp, p = supplier_setup["supplier"], supplier_setup["product"]
    ordsvc.place_order(buyer=buyer, supplier=sp, lines=[(p, 25, None)], shipping={"city": "تهران", "address": "x"})
    inv = Inventory.objects.get(product=p)
    assert inv.reserved == 25
    with pytest.raises(BusinessError):
        ordsvc.place_order(buyer=buyer, supplier=sp, lines=[(p, 10, None)], shipping={"city": "تهران", "address": "x"})


@pytest.mark.django_db(transaction=True)
def test_concurrent_reservation_is_safe(catalog):
    from apps.catalog.models import Product, ProductCategory
    from apps.inventory.services import receive
    from apps.suppliers.services import create_supplier_for_owner
    from tests.conftest import supplier_setup as _s  # noqa: F401

    owner = make_user("09123330077", roles=("supplier",))
    sp = create_supplier_for_owner(owner, "همزمانی", city="تهران")
    sp.verification_status = "approved"
    sp.save()
    cat = ProductCategory.objects.create(name="c", slug="c-x")
    p = Product.objects.create(supplier=sp, name="p", slug="p-x", sku="PX", category=cat, base_price=1000)
    receive(p, sp.warehouses.first(), 10)
    buyers = [make_user(f"0912444010{i}") for i in range(4)]
    results = []

    def buy(b):
        try:
            ordsvc.place_order(buyer=b, supplier=sp, lines=[(p, 4, None)], shipping={"city": "تهران", "address": "x"})
            results.append("ok")
        except BusinessError:
            results.append("fail")
        finally:
            connection.close()

    threads = [threading.Thread(target=buy, args=(b,)) for b in buyers]
    [t.start() for t in threads]
    [t.join() for t in threads]
    inv = Inventory.objects.get(product=p)
    assert results.count("ok") == 2 and inv.reserved == 8 and inv.reserved <= inv.quantity


def test_workflow_d_wholesale_purchase(auth, supplier_setup, workshop, vehicle):
    sp, p, sowner = supplier_setup["supplier"], supplier_setup["product"], supplier_setup["owner"]
    mech = workshop["owner"]
    c = auth(mech)
    # search & compatibility
    res = c.get("/api/v1/products/", {"q": "فیلتر"})
    assert res.data["count"] == 1
    from apps.vehicles.services import grant_access

    grant_access(vehicle, workshop["workshop"], vehicle.owner)
    assert c.get(f"/api/v1/products/{p.id}/compatibility/", {"vehicle": vehicle.id}).data["compatible"] is True
    assert c.get("/api/v1/products/compare/", {"ids": str(p.id), "quantity": 10}).data[0]["quote"]["unit_price"] == 110000
    # order via cart
    assert c.post("/api/v1/orders/cart/", {"product": p.id, "quantity": 10}, format="json").status_code == 201
    r = c.post("/api/v1/orders/checkout/", {"shipping": {"city": "تهران", "address": "خیابان آزادی"}, "as_workshop": True}, format="json")
    assert r.status_code == 201, r.data
    order_id = r.data[0]["id"]
    assert r.data[0]["total"] == 1100000 + 150000
    credit(get_wallet(user=mech), 5000000, "topup")
    assert c.post("/api/v1/finance/payments/wallet/", {"order": order_id}, format="json").status_code == 201
    s = auth(sowner)
    assert s.post(f"/api/v1/orders/supplier/{order_id}/transition/", {"status": "confirmed"}, format="json").status_code == 200
    inv = Inventory.objects.get(product=p)
    assert inv.reserved == 10
    assert s.post(f"/api/v1/orders/supplier/{order_id}/ship/", {"carrier": "تیپاکس", "tracking_number": "T1"}, format="json").status_code == 200
    inv.refresh_from_db()
    assert inv.quantity == 20 and inv.reserved == 0
    assert s.post(f"/api/v1/orders/supplier/{order_id}/transition/", {"status": "delivered"}, format="json").status_code == 200
    comm = Commission.objects.get(order_id=order_id)
    assert comm.amount == 1250000 * 500 // 10000 or comm.amount == (1250000 * 500 + 5000) // 10000
    assert get_wallet(supplier=sp).balance == 1250000 - comm.amount
    assert get_wallet(platform=True).balance == comm.amount
    # workshop stock received
    from apps.inventory.models import WorkshopStockItem

    assert WorkshopStockItem.objects.get(workshop=workshop["workshop"], product=p).quantity == 10


def test_cancel_releases_and_refunds(supplier_setup):
    buyer = make_user("09124440003")
    credit(get_wallet(user=buyer), 5000000, "topup")
    order = ordsvc.place_order(buyer=buyer, supplier=supplier_setup["supplier"], lines=[(supplier_setup["product"], 5, None)],
                               shipping={"city": "تهران", "address": "x"})
    from apps.finance.services import pay_with_wallet

    pay_with_wallet(buyer, order=order)
    assert get_wallet(user=buyer).balance == 5000000 - order.total
    ordsvc.buyer_cancel(order, buyer, "انصراف")
    assert Inventory.objects.get(product=supplier_setup["product"]).reserved == 0
    assert get_wallet(user=buyer).balance == 5000000
