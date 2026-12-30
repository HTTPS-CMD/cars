import os
from datetime import datetime, time, timedelta

import pytest
from django.utils import timezone

os.environ.setdefault("CELERY_TASK_ALWAYS_EAGER", "true")


@pytest.fixture(autouse=True)
def _settings(settings):
    settings.CELERY_TASK_ALWAYS_EAGER = True
    settings.CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}
    settings.CHANNEL_LAYERS = {"default": {"BACKEND": "channels.layers.InMemoryChannelLayer"}}
    settings.SMS_PROVIDER = "console"
    settings.OTP_DEBUG_RETURN = True
    settings.OTP_RESEND_COOLDOWN_SECONDS = 0
    settings.PAYMENT_SANDBOX_ALLOWED = True
    settings.REST_FRAMEWORK = {**settings.REST_FRAMEWORK, "DEFAULT_THROTTLE_CLASSES": ()}
    from django.core.cache import cache

    cache.clear()


@pytest.fixture
def api():
    from rest_framework.test import APIClient

    return APIClient()


def make_user(phone, roles=("customer",), password="Pass@word123", **kw):
    from apps.accounts.models import User, UserRole

    u = User.objects.create_user(phone=phone, password=password, first_name=kw.pop("first_name", "کاربر"), last_name=kw.pop("last_name", "تست"),
                                 phone_verified=True, **kw)
    for r in roles:
        UserRole.objects.get_or_create(user=u, role=r)
    return u


@pytest.fixture
def auth(api):
    def _auth(user):
        from rest_framework_simplejwt.tokens import RefreshToken

        api.credentials(HTTP_AUTHORIZATION=f"Bearer {RefreshToken.for_user(user).access_token}")
        return api

    return _auth


@pytest.fixture
def catalog(db):
    from apps.maintenance.models import MaintenanceItem, MaintenanceRule
    from apps.services.models import Service, ServiceCategory
    from apps.vehicles.models import EngineType, VehicleBrand, VehicleModel, VehicleTrim

    brand = VehicleBrand.objects.create(name="ایران خودرو", slug="ik")
    model = VehicleModel.objects.create(brand=brand, name="پژو ۲۰۶")
    engine = EngineType.objects.create(code="TU5", name="TU5")
    trim = VehicleTrim.objects.create(model=model, name="تیپ ۵", engine=engine)
    other_brand = VehicleBrand.objects.create(name="تویوتا", slug="toyota")
    other_model = VehicleModel.objects.create(brand=other_brand, name="کرولا")
    cat = ServiceCategory.objects.create(name="تعویض روغن", slug="oil")
    oil = MaintenanceItem.objects.create(code="engine_oil", name="روغن موتور", category=cat)
    MaintenanceRule.objects.create(item=oil, mileage_interval_km=5000, time_interval_days=180, remind_before_km=500, remind_before_days=14)
    service = Service.objects.create(category=cat, name="تعویض روغن", slug="oil-change", default_duration_minutes=60, maintenance_item=oil)
    return {"brand": brand, "model": model, "trim": trim, "engine": engine, "other_brand": other_brand, "other_model": other_model,
            "category": cat, "oil": oil, "service": service}


@pytest.fixture
def customer(db):
    return make_user("09121110001")


@pytest.fixture
def vehicle(customer, catalog):
    from apps.vehicles.models import Vehicle

    return Vehicle.objects.create(owner=customer, brand=catalog["brand"], model=catalog["model"], trim=catalog["trim"], engine=catalog["engine"],
                                  year=1398, current_mileage=38000, initial_mileage=38000)


@pytest.fixture
def workshop(db, catalog):
    from apps.workshops.models import WorkshopService
    from apps.workshops.services import create_workshop_for_owner

    owner = make_user("09122220001", roles=("customer", "mechanic", "workshop_owner"))
    ws = create_workshop_for_owner(owner, "تعمیرگاه تست", city="تهران", lat=35.70, lng=51.40)
    ws.verification_status = "approved"
    ws.save()
    branch = ws.main_branch
    branch.service_bays = 1
    branch.lat, branch.lng = 35.70, 51.40
    branch.save()
    offering = WorkshopService.objects.create(workshop=ws, service=catalog["service"], labor_price=300000, duration_minutes=60)
    return {"workshop": ws, "owner": owner, "branch": branch, "offering": offering}


def next_open_slot(hour=10):
    d = timezone.localdate() + timedelta(days=1)
    while d.weekday() == 4:
        d += timedelta(days=1)
    return timezone.make_aware(datetime.combine(d, time(hour, 0)), timezone.get_current_timezone())


@pytest.fixture
def supplier_setup(db, catalog):
    from apps.catalog.models import PriceTier, Product, ProductCategory, ProductCompatibility
    from apps.inventory.services import receive
    from apps.suppliers.services import create_supplier_for_owner

    owner = make_user("09123330001", roles=("customer", "supplier"))
    sp = create_supplier_for_owner(owner, "تأمین‌کننده تست", city="تهران")
    sp.verification_status = "approved"
    sp.save()
    cat = ProductCategory.objects.create(name="فیلتر", slug="filters")
    product = Product.objects.create(supplier=sp, name="فیلتر روغن ۲۰۶", slug="f206", sku="F-206", oem_code="OEM-1", category=cat, base_price=120000,
                                     warranty_months=3)
    PriceTier.objects.create(product=product, min_quantity=1, max_quantity=5, unit_price=120000)
    PriceTier.objects.create(product=product, min_quantity=6, max_quantity=20, unit_price=110000)
    PriceTier.objects.create(product=product, min_quantity=21, max_quantity=50, unit_price=102000)
    PriceTier.objects.create(product=product, min_quantity=51, max_quantity=None, unit_price=0, is_negotiable=True)
    ProductCompatibility.objects.create(product=product, brand=catalog["brand"], model=catalog["model"], year_from=1390)
    wh = sp.warehouses.first()
    receive(product, wh, 30, 90000, user=owner)
    return {"supplier": sp, "owner": owner, "product": product, "warehouse": wh, "category": cat}
