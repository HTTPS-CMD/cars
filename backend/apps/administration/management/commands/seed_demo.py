"""
Development seed data. Every record is clearly demo data (DEMO- SKUs, 0912xxxxxxx demo phones).
Coordinates are approximate public neighbourhood centre points in Tehran/Karaj — not real businesses.
Never run in production.
"""
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

DEMO_PASSWORD = "Demo@12345"


def goc(model, lookup: dict, **defaults):
    """Shared catalogue rows (brands, engines, categories, plans ...) survive "clear demo data", so seeding must be repeatable."""
    return model.objects.get_or_create(**lookup, defaults=defaults)[0]


class Command(BaseCommand):
    help = "Seed realistic demo data for local development (refuses to run in production)."

    # Set by apps.administration.demo when an administrator seeds demo data from the panel:
    #   actor    -> that admin is used instead of creating a demo admin/support account
    #   password -> optional password for the demo accounts (None = unusable password, nobody can log in as them)
    actor = None
    password = DEMO_PASSWORD

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="Seed even if demo data already exists")

    def handle(self, *args, **opts):
        if settings.ENVIRONMENT == "production":
            raise CommandError("seed_demo در محیط عملیاتی مجاز نیست.")
        from apps.accounts.models import User

        if User.objects.filter(phone="09120000001").exists() and not opts["force"]:
            self.stdout.write(self.style.WARNING("داده‌های نمایشی قبلاً ایجاد شده‌اند (برای ایجاد مجدد ابتدا پایگاه داده را خالی کنید)."))
            return
        settings.CELERY_TASK_ALWAYS_EAGER = True
        with transaction.atomic():
            self.seed()
        self.stdout.write(self.style.SUCCESS("داده‌های نمایشی با موفقیت ایجاد شد. رمز همه حساب‌ها: " + DEMO_PASSWORD))

    # ------------------------------------------------------------------
    def user(self, phone, first, last, roles, city="تهران"):
        from apps.accounts.models import User, UserRole
        from apps.customers.models import CustomerProfile

        u = User.objects.create_user(phone=phone, password=self.password, first_name=first, last_name=last, city=city, phone_verified=True)
        for r in roles:
            UserRole.objects.get_or_create(user=u, role=r)
        CustomerProfile.objects.get_or_create(user=u)
        return u

    def seed(self):
        from apps.administration.services import ensure_default_settings

        ensure_default_settings()
        self.catalog()
        self.services_catalog()
        self.maintenance_rules()
        self.users()
        self.workshops()
        self.suppliers()
        self.products()
        self.plans()
        self.customer_vehicles()
        self.workflows()

    # ------------------------------------------------------------------ vehicles
    def catalog(self):
        from apps.vehicles.models import EngineType, VehicleBrand, VehicleGeneration, VehicleModel, VehicleSpecification, VehicleTrim

        E = {}
        for code, name, fuel, cc in [
            ("TU3", "TU3 (۱.۴ لیتر)", "gasoline", 1360), ("TU5", "TU5 (۱.۶ لیتر)", "gasoline", 1587), ("XU7", "XU7 (۱.۸ لیتر)", "gasoline", 1761),
            ("EF7", "EF7 ملی (۱.۷ لیتر)", "cng", 1648), ("EF7TC", "EF7 توربو", "gasoline", 1648), ("M13", "M13 سایپا (۱.۳ لیتر)", "gasoline", 1342),
            ("M15", "M15 سایپا (۱.۵ لیتر)", "gasoline", 1497), ("K4M", "K4M رنو (۱.۶ لیتر)", "gasoline", 1598),
            ("2ZR", "2ZR-FE تویوتا (۱.۸ لیتر)", "gasoline", 1798), ("G4FG", "G4FG هیوندای (۱.۶ لیتر)", "gasoline", 1591),
            ("G4NA", "G4NA هیوندای/کیا (۲.۰ لیتر)", "gasoline", 1999), ("SQRE4", "SQRE4T15 (۱.۵ توربو)", "gasoline", 1498),
        ]:
            E[code] = goc(EngineType, {"code": code}, name=name, fuel_type=fuel, capacity_cc=cc, cylinders=4, turbo="T" in code[-3:])
        self.E = E
        data = {
            ("ایران خودرو", "Iran Khodro", "ایران"): [("پژو ۲۰۶", "Peugeot 206", ["TU3", "TU5"]), ("پژو ۴۰۵", "Peugeot 405", ["XU7"]),
                                                       ("پژو پارس", "Peugeot Pars", ["XU7", "TU5"]), ("دنا", "Dena", ["EF7", "EF7TC"]),
                                                       ("سمند", "Samand", ["EF7", "XU7"]), ("رانا", "Runna", ["TU5"])],
            ("سایپا", "SAIPA", "ایران"): [("تیبا", "Tiba", ["M13", "M15"]), ("ساینا", "Saina", ["M15"]), ("کوییک", "Quick", ["M15"]),
                                           ("شاهین", "Shahin", ["M15"])],
            ("رنو", "Renault", "فرانسه"): [("تندر ۹۰", "Logan L90", ["K4M"]), ("ساندرو", "Sandero", ["K4M"])],
            ("تویوتا", "Toyota", "ژاپن"): [("کرولا", "Corolla", ["2ZR"]), ("کمری", "Camry", ["G4NA"])],
            ("هیوندای", "Hyundai", "کره جنوبی"): [("النترا", "Elantra", ["G4FG"]), ("توسان", "Tucson", ["G4NA"])],
            ("کیا", "Kia", "کره جنوبی"): [("سراتو", "Cerato", ["G4FG"]), ("اسپورتیج", "Sportage", ["G4NA"])],
            ("ام‌وی‌ام", "MVM", "ایران/چین"): [("X22", "X22", ["SQRE4"]), ("X55", "X55", ["SQRE4"])],
        }
        self.models = {}
        for i, ((bname, ben, country), models) in enumerate(data.items()):
            brand = goc(VehicleBrand, {"slug": ben.lower().replace(" ", "-")}, name=bname, name_en=ben, country=country, sort=i)
            for mname, men, engines in models:
                m = goc(VehicleModel, {"brand": brand, "name_en": men}, name=mname, body_type="سدان" if "X" not in men and "Tucson" not in men and "Sportage" not in men else "شاسی‌بلند")
                gen = goc(VehicleGeneration, {"model": m, "name": "نسل فعلی"}, year_from=1385, year_to=None)
                for eng in engines:
                    goc(VehicleTrim, {"model": m, "generation": gen, "name": f"تیپ {E[eng].code}"}, engine=E[eng],
                                               transmission="automatic" if eng in ("2ZR", "G4NA", "SQRE4") else "manual")
                goc(VehicleSpecification, {"model": m, "name": "حجم مخزن سوخت"}, value="50", unit="لیتر")
                goc(VehicleSpecification, {"model": m, "name": "ظرفیت روغن موتور"}, value="4.2" if engines[0] != "G4NA" else "4.8", unit="لیتر")
                self.models[men] = m
        self.vin_and_parts()

    def vin_and_parts(self):
        from apps.vehicles.sample_data import load_sample_vin_and_parts

        load_sample_vin_and_parts()

    def services_catalog(self):
        from apps.maintenance.models import MaintenanceItem
        from apps.services.models import Service, ServiceCategory

        cats = [("تعویض روغن", "oil-change", "droplet"), ("مکانیکی", "mechanical", "wrench"), ("برق خودرو", "electrical", "zap"),
                ("صافکاری", "bodywork", "car"), ("نقاشی", "painting", "paint-bucket"), ("ترمز", "brakes", "disc"), ("جلوبندی و تعلیق", "suspension", "move-vertical"),
                ("گیربکس", "transmission", "cog"), ("لاستیک", "tires", "circle-dot"), ("باتری", "battery", "battery-charging"),
                ("عیب‌یابی", "diagnostics", "scan-line"), ("کولر خودرو", "air-conditioning", "snowflake")]
        self.cats = {}
        for i, (name, slug, icon) in enumerate(cats):
            self.cats[slug] = goc(ServiceCategory, {"slug": slug}, name=name, icon=icon, sort=i, description=f"خدمات {name} توسط متخصصان تأییدشده")
        items = [("engine_oil", "تعویض روغن موتور", "oil-change", "droplet"), ("oil_filter", "تعویض فیلتر روغن", "oil-change", "filter"),
                 ("air_filter", "تعویض فیلتر هوا", "mechanical", "wind"), ("cabin_filter", "تعویض فیلتر کابین", "air-conditioning", "fan"),
                 ("spark_plugs", "تعویض شمع", "electrical", "zap"), ("brake_pads", "تعویض لنت ترمز", "brakes", "disc"),
                 ("brake_fluid", "تعویض روغن ترمز", "brakes", "droplets"), ("coolant", "تعویض ضدیخ", "mechanical", "thermometer"),
                 ("transmission_oil", "تعویض روغن گیربکس", "transmission", "cog"), ("timing_belt", "تعویض تسمه تایم", "mechanical", "repeat"),
                 ("battery_check", "بازدید باتری", "battery", "battery"), ("tire_check", "بازدید و تنظیم باد لاستیک", "tires", "circle-dot"),
                 ("suspension_check", "بازدید جلوبندی و تعلیق", "suspension", "move-vertical")]
        self.items = {}
        for i, (code, name, cat, icon) in enumerate(items):
            self.items[code] = goc(MaintenanceItem, {"code": code}, name=name, category=self.cats[cat], icon=icon, sort=i)
        svc = [("oil-change", "تعویض روغن و فیلتر", 45, "engine_oil"), ("oil-change", "تعویض فیلتر هوا", 20, "air_filter"),
               ("air-conditioning", "تعویض فیلتر کابین", 20, "cabin_filter"), ("electrical", "تعویض شمع موتور", 40, "spark_plugs"),
               ("brakes", "تعویض لنت جلو", 60, "brake_pads"), ("brakes", "تعویض روغن ترمز", 45, "brake_fluid"), ("mechanical", "تعویض ضدیخ", 40, "coolant"),
               ("transmission", "تعویض روغن گیربکس", 60, "transmission_oil"), ("mechanical", "تعویض تسمه تایم", 180, "timing_belt"),
               ("battery", "تست و تعویض باتری", 30, "battery_check"), ("tires", "تنظیم باد و بالانس", 45, "tire_check"),
               ("suspension", "بازدید و تعمیر جلوبندی", 90, "suspension_check"), ("diagnostics", "عیب‌یابی با دستگاه دیاگ", 45, None),
               ("electrical", "تعمیر سیم‌کشی و برق", 120, None), ("bodywork", "صافکاری بدنه", 240, None), ("painting", "نقاشی موضعی", 300, None),
               ("air-conditioning", "شارژ گاز کولر", 60, None), ("mechanical", "تعمیر موتور", 480, None)]
        self.services = {}
        for cat, name, dur, item in svc:
            self.services[name] = goc(Service, {"slug": f"svc-{len(self.services) + 1}"}, category=self.cats[cat], name=name, default_duration_minutes=dur,
                                                         maintenance_item=self.items.get(item) if item else None, description=f"{name} با قطعات اصلی و ضمانت")

    def maintenance_rules(self):
        from apps.maintenance.models import MaintenanceRule
        from apps.vehicles.models import VehicleBrand

        def R(**kw):
            lookup = {k: kw.pop(k, None) for k in ("item", "brand", "engine", "model")}
            return goc(MaintenanceRule, lookup, **kw)

        generic = [("engine_oil", 5000, 180), ("oil_filter", 5000, 180), ("air_filter", 15000, 365), ("cabin_filter", 15000, 365),
                   ("spark_plugs", 20000, None), ("brake_pads", 30000, None), ("brake_fluid", 40000, 730), ("coolant", 40000, 730),
                   ("transmission_oil", 60000, None), ("timing_belt", 60000, 1460), ("battery_check", None, 365), ("tire_check", 10000, 180),
                   ("suspension_check", 20000, 365)]
        for code, km, days in generic:
            R(item=self.items[code], mileage_interval_km=km, time_interval_days=days, remind_before_km=500 if km else 0, remind_before_days=14,
              notes="قاعده عمومی نمونه (قابل ویرایش توسط مدیر)")
        toyota = VehicleBrand.objects.get(name_en="Toyota")
        hyundai = VehicleBrand.objects.get(name_en="Hyundai")
        for brand in (toyota, hyundai):
            R(item=self.items["engine_oil"], brand=brand, mileage_interval_km=10000, time_interval_days=365, remind_before_km=800, source="manufacturer",
              notes="روغن تمام‌سنتتیک — نمونه دستورالعمل سازنده")
            R(item=self.items["oil_filter"], brand=brand, mileage_interval_km=10000, time_interval_days=365, remind_before_km=800, source="manufacturer")
        R(item=self.items["spark_plugs"], engine=self.E["EF7"], mileage_interval_km=30000, source="manufacturer", notes="شمع ایریدیوم موتور ملی")
        R(item=self.items["timing_belt"], model=self.models["Peugeot 206"], brand=self.models["Peugeot 206"].brand, mileage_interval_km=60000,
          time_interval_days=1095, source="manufacturer")

    # ------------------------------------------------------------------ users
    def users(self):
        from common.permissions import Roles as R

        if self.actor is not None:  # seeded from the admin panel: never create privileged demo accounts
            self.admin = self.support = self.actor
        else:
            self.admin = self.user("09120000001", "مدیر", "سامانه", [R.ADMIN])
            self.admin.is_staff = True
            self.admin.save(update_fields=["is_staff"])
            self.support = self.user("09120000002", "مریم", "پشتیبان", [R.SUPPORT])
        self.customer = self.user("09121111111", "علی", "رضایی", [R.CUSTOMER])
        self.customer2 = self.user("09121111112", "سارا", "محمدی", [R.CUSTOMER])
        self.mech1 = self.user("09122222221", "حسین", "کریمی", [R.CUSTOMER, R.MECHANIC, R.WORKSHOP_OWNER])
        self.mech2 = self.user("09122222222", "رضا", "احمدی", [R.CUSTOMER, R.MECHANIC, R.WORKSHOP_OWNER])
        self.mech3 = self.user("09122222223", "مهدی", "نوری", [R.CUSTOMER, R.MECHANIC, R.WORKSHOP_OWNER], city="کرج")
        self.mech_staff = self.user("09122222231", "امیر", "حسینی", [R.MECHANIC, R.WORKSHOP_STAFF])
        self.sup1 = self.user("09123333331", "محمد", "جعفری", [R.CUSTOMER, R.SUPPLIER])
        self.sup2 = self.user("09123333332", "نرگس", "قاسمی", [R.CUSTOMER, R.SUPPLIER])
        self.sup3 = self.user("09123333333", "کامران", "صادقی", [R.CUSTOMER, R.SUPPLIER], city="مشهد")
        self.sup_staff = self.user("09123333341", "پویا", "رحیمی", [R.SUPPLIER_STAFF])

    def workshops(self):
        from apps.workshops.models import WorkshopService
        from apps.workshops.services import add_staff, create_workshop_for_owner

        specs = [
            (self.mech1, "تعمیرگاه تخصصی پارس‌موتور", "general", "تهران", "تهران، سعادت‌آباد، خیابان سرو غربی", 35.7797, 51.3730, True, True),
            (self.mech2, "مرکز سرویس و تعویض روغن نارمک", "oil_change", "تهران", "تهران، نارمک، میدان ۳۲", 35.7461, 51.5068, True, False),
            (self.mech3, "برق و عیب‌یابی خودرو نوری", "electric", "کرج", "کرج، عظیمیه، بلوار استقلال", 35.8327, 50.9915, False, False),
        ]
        self.ws = []
        for owner, name, wtype, city, addr, lat, lng, approved, auto in specs:
            ws = create_workshop_for_owner(owner, name, city=city, workshop_type=wtype, address=addr, lat=lat, lng=lng, phone="021-88000000",
                                           description=f"{name} با بیش از ۱۵ سال سابقه، تجهیزات عیب‌یابی به‌روز و ضمانت کتبی خدمات.",
                                           license_number=f"DEMO-LIC-{owner.phone[-4:]}", established_year=1388, auto_confirm_bookings=auto,
                                           home_service=wtype == "oil_change")
            branch = ws.main_branch
            branch.address, branch.lat, branch.lng, branch.service_bays = addr, lat, lng, 3
            branch.save()
            if approved:
                ws.verification_status, ws.verified_at, ws.verified_by = "approved", timezone.now(), self.admin
            ws.is_featured = approved and wtype == "general"
            ws.save()
            ws.specializations.set([self.cats["oil-change"], self.cats["mechanical"], self.cats["brakes"], self.cats["diagnostics"]] if wtype == "general"
                                   else [self.cats["oil-change"]] if wtype == "oil_change" else [self.cats["electrical"], self.cats["diagnostics"]])
            for sname, svc in self.services.items():
                if (wtype == "oil_change" and svc.category.slug not in ("oil-change", "air-conditioning", "tires", "battery")) or (
                        wtype == "electric" and svc.category.slug not in ("electrical", "diagnostics", "battery")):
                    continue
                base = {"تعویض روغن و فیلتر": 350000, "تعویض لنت جلو": 600000, "تعویض تسمه تایم": 2500000, "عیب‌یابی با دستگاه دیاگ": 400000}.get(sname, 500000)
                WorkshopService.objects.create(workshop=ws, service=svc, labor_price=base, duration_minutes=svc.default_duration_minutes,
                                               at_home_available=wtype == "oil_change" and svc.category.slug == "oil-change")
            self.ws.append(ws)
        add_staff(self.mech1, self.ws[0], phone=self.mech_staff.phone, role="mechanic", title="سرپرست تعمیرات", monthly_salary=180000000)
        from apps.workshops.models import WorkshopExpense

        today = timezone.localdate()
        for cat, amount, desc in [("rent", 450000000, "اجاره ماهانه"), ("utilities", 38000000, "قبض برق و گاز"), ("tools", 120000000, "خرید دستگاه دیاگ")]:
            WorkshopExpense.objects.create(workshop=self.ws[0], branch=self.ws[0].main_branch, category=cat, amount=amount, date=today.replace(day=1),
                                           description=desc, created_by=self.mech1)

    def suppliers(self):
        from apps.catalog.models import ProductBrand, ProductCategory
        from apps.suppliers.models import SupplierWarehouse
        from apps.suppliers.services import add_staff, create_supplier_for_owner

        cats = [("روغن و روانکار", "oils"), ("فیلتر", "filters"), ("ترمز", "brake-parts"), ("برق و جرقه‌زنی", "ignition"), ("باتری", "batteries"),
                ("جلوبندی و تعلیق", "suspension-parts"), ("قطعات موتور", "engine-parts"), ("لاستیک", "tires-parts")]
        self.pcat = {slug: goc(ProductCategory, {"slug": slug}, name=n, sort=i) for i, (n, slug) in enumerate(cats)}
        brands = [("بهران", "Behran", "ایران"), ("ایرانول", "Iranol", "ایران"), ("بوش", "Bosch", "آلمان"), ("ان‌جی‌کا", "NGK", "ژاپن"),
                  ("مان فیلتر", "MANN-FILTER", "آلمان"), ("سکو", "Sakoo", "ایران"), ("اطلس", "Atlas BX", "کره جنوبی"), ("صبا باتری", "Saba Battery", "ایران"),
                  ("ایساکو", "ISACO", "ایران"), ("ساکس", "SACHS", "آلمان"), ("تی‌آر‌دبلیو", "TRW", "آلمان")]
        self.pbrand = {en: goc(ProductBrand, {"slug": en.lower().replace(" ", "-")}, name=n, name_en=en, country=c) for n, en, c in brands}
        specs = [
            (self.sup1, "بازرگانی قطعات یدکی آریا (نمونه)", "distributor", "تهران", "تهران، خیابان امین حضور", 35.6869, 51.4232, True),
            (self.sup2, "پخش روغن و فیلتر پارسیان (نمونه)", "wholesaler", "تهران", "تهران، خیابان ملت", 35.6905, 51.4188, True),
            (self.sup3, "انبار قطعات خراسان (نمونه)", "regional", "مشهد", "مشهد، بلوار توس", 36.2970, 59.6062, False),
        ]
        self.sp = []
        for owner, name, btype, city, addr, lat, lng, approved in specs:
            sp = create_supplier_for_owner(owner, name, city=city, business_type=btype, address=addr, lat=lat, lng=lng, phone="021-33000000",
                                           description=f"{name}؛ تأمین عمده قطعات اصلی و یدکی با ضمانت اصالت کالا.", sales_contact_name=owner.full_name,
                                           sales_phone=owner.phone, return_policy="امکان مرجوعی تا ۷ روز در صورت سالم بودن بسته‌بندی.",
                                           warranty_policy="ضمانت اصالت و سلامت فیزیکی کالا.", delivery_methods=["پیک", "باربری", "تیپاکس"],
                                           service_regions=["تهران", "البرز", "قم"] if city == "تهران" else ["خراسان رضوی"],
                                           iban="IR000000000000000000000000" if approved else "")
            if approved:
                sp.verification_status, sp.verified_at, sp.verified_by = "approved", timezone.now(), self.admin
                sp.save()
            SupplierWarehouse.objects.create(supplier=sp, name="انبار شماره ۲", code="W2", city="کرج" if city == "تهران" else city, is_main=False)
            sp.categories.set(list(self.pcat.values())[:6] if btype == "distributor" else [self.pcat["oils"], self.pcat["filters"]])
            self.sp.append(sp)
        add_staff(self.sup1, self.sp[0], phone=self.sup_staff.phone, role="sales_rep")

    def products(self):
        from apps.catalog.models import PriceTier, Product, ProductCompatibility, ProductOEMNumber, ProductSpecification
        from apps.inventory.services import receive

        M = self.models
        rows = [
            # supplier idx, name, category, brand, sku, oem, price, warranty months, compat [(model, from, to)]
            (0, "فیلتر روغن پژو ۲۰۶ / رانا", "filters", "Sakoo", "DEMO-OF-206", "DEMO-OEM-1109", 120000, 3, [("Peugeot 206", 1385, None), ("Runna", 1390, None)]),
            (0, "فیلتر هوای پژو ۴۰۵ / پارس", "filters", "Sakoo", "DEMO-AF-405", "DEMO-OEM-1444", 210000, 3, [("Peugeot 405", 1385, None), ("Peugeot Pars", 1385, None)]),
            (0, "لنت ترمز جلو پژو ۲۰۶", "brake-parts", "ISACO", "DEMO-BP-206F", "DEMO-OEM-4252", 1450000, 6, [("Peugeot 206", 1385, None)]),
            (0, "لنت ترمز جلو تیبا / ساینا", "brake-parts", "TRW", "DEMO-BP-TIBA", "DEMO-OEM-TB01", 1250000, 6, [("Tiba", 1389, None), ("Saina", 1395, None), ("Quick", 1396, None)]),
            (0, "شمع موتور ایریدیوم EF7", "ignition", "NGK", "DEMO-SP-EF7", "DEMO-OEM-SP77", 480000, 12, [("Dena", 1390, None), ("Samand", 1390, None)]),
            (0, "شمع موتور پایه TU5", "ignition", "Bosch", "DEMO-SP-TU5", "DEMO-OEM-SP55", 320000, 6, [("Peugeot 206", 1385, None), ("Peugeot Pars", 1390, None), ("Runna", 1390, None)]),
            (0, "کمک فنر جلو پژو ۴۰۵", "suspension-parts", "SACHS", "DEMO-SH-405", "DEMO-OEM-5202", 3900000, 12, [("Peugeot 405", 1385, None), ("Peugeot Pars", 1385, None)]),
            (0, "تسمه تایم پژو ۲۰۶ تیپ ۵", "engine-parts", "Bosch", "DEMO-TB-206", "DEMO-OEM-0816", 1650000, 6, [("Peugeot 206", 1385, None)]),
            (0, "باتری ۶۰ آمپر اطلس", "batteries", "Atlas BX", "DEMO-BAT-60", "", 5800000, 18, [("Peugeot 206", None, None), ("Peugeot 405", None, None), ("Tiba", None, None), ("Dena", None, None)]),
            (0, "فیلتر روغن تویوتا کرولا", "filters", "MANN-FILTER", "DEMO-OF-COR", "DEMO-OEM-90915", 390000, 3, [("Corolla", 2010, None)]),
            (0, "لنت ترمز جلو هیوندای النترا", "brake-parts", "TRW", "DEMO-BP-ELN", "DEMO-OEM-58101", 2900000, 6, [("Elantra", 2012, None)]),
            (1, "روغن موتور ۱۰W-40 بهران ۴ لیتری", "oils", "Behran", "DEMO-OIL-B4", "", 980000, 0, []),
            (1, "روغن موتور ۵W-30 تمام‌سنتتیک ایرانول ۴ لیتری", "oils", "Iranol", "DEMO-OIL-I5", "", 1850000, 0, []),
            (1, "روغن گیربکس ۷۵W-90 بهران ۱ لیتری", "oils", "Behran", "DEMO-GO-75", "", 420000, 0, []),
            (1, "فیلتر روغن پژو ۲۰۶ / رانا", "filters", "MANN-FILTER", "DEMO-MF-206", "DEMO-OEM-1109", 165000, 6, [("Peugeot 206", 1385, None), ("Runna", 1390, None)]),
            (1, "فیلتر کابین پژو ۲۰۶", "filters", "Sakoo", "DEMO-CF-206", "DEMO-OEM-6447", 140000, 3, [("Peugeot 206", 1385, None)]),
            (1, "ضدیخ ۴ لیتری بهران", "oils", "Behran", "DEMO-CL-4", "", 690000, 0, []),
            (2, "روغن موتور ۱۰W-40 بهران ۴ لیتری", "oils", "Behran", "DEMO-OIL-KH", "", 940000, 0, []),
        ]
        self.prod = {}
        for sidx, name, cat, brand, sku, oem, price, warranty, compat in rows:
            sp = self.sp[sidx]
            p = Product.objects.create(supplier=sp, name=name, slug=f"{sku.lower()}", sku=sku, oem_code=oem, manufacturer_part_number=oem.replace("OEM", "MPN") if oem else "",
                                       brand=self.pbrand[brand], manufacturer=self.pbrand[brand].name, category=self.pcat[cat], base_price=price,
                                       warranty_months=warranty, country_of_origin=self.pbrand[brand].country, min_order_qty=1,
                                       description=f"{name} — کالای نمونه برای محیط توسعه.", shipping_info="ارسال ۱ تا ۳ روز کاری",
                                       is_featured=sku in ("DEMO-OIL-I5", "DEMO-BP-206F", "DEMO-BAT-60"), status="active" if sidx < 2 else "active")
            # wholesale tiers (sample values)
            PriceTier.objects.create(product=p, min_quantity=1, max_quantity=5, unit_price=price)
            PriceTier.objects.create(product=p, min_quantity=6, max_quantity=20, unit_price=int(price * 0.92 // 1000 * 1000))
            PriceTier.objects.create(product=p, min_quantity=21, max_quantity=50, unit_price=int(price * 0.85 // 1000 * 1000))
            PriceTier.objects.create(product=p, min_quantity=51, max_quantity=None, unit_price=0, is_negotiable=True)
            if oem:
                ProductOEMNumber.objects.create(product=p, number=oem, brand_name="OEM")
            ProductSpecification.objects.create(product=p, name="کشور سازنده", value=self.pbrand[brand].country)
            for model_en, yf, yt in compat:
                m = M[model_en]
                ProductCompatibility.objects.create(product=p, brand=m.brand, model=m, year_from=yf, year_to=yt, is_verified=sidx == 0, source="supplier")
            if cat == "oils":
                for brand_en in ("Peugeot 206", "Peugeot 405", "Tiba", "Dena", "Corolla", "Elantra"):
                    m = M[brand_en]
                    ProductCompatibility.objects.create(product=p, brand=m.brand, model=m, notes="مناسب موتورهای بنزینی", source="supplier")
            for wh in sp.warehouses.all():
                receive(p, wh, 40 if wh.is_main else 15, int(price * 0.75), user=sp.owner, note="موجودی اولیه نمونه")
            self.prod[sku] = p

    def plans(self):
        from apps.subscriptions.models import SubscriptionPlan

        for code, name, aud, price, branches, staff, products, featured, disc, feats in [
            ("ws-basic", "پایه تعمیرگاه", "workshop", 0, 1, 3, 0, False, 0, ["نوبت‌دهی آنلاین", "مدیریت سفارش تعمیر", "تا ۳ کارمند"]),
            ("ws-pro", "حرفه‌ای تعمیرگاه", "workshop", 4900000, 3, 15, 0, True, 0, ["تا ۳ شعبه", "تا ۱۵ کارمند", "نمایش ویژه در جستجو", "گزارش مالی پیشرفته"]),
            ("ws-enterprise", "سازمانی تعمیرگاه", "workshop", 14900000, 20, 100, 0, True, 0, ["شعب نامحدود عملی", "پشتیبانی اختصاصی", "کمپین پیامکی"]),
            ("sp-basic", "پایه تأمین‌کننده", "supplier", 0, 1, 3, 200, False, 0, ["تا ۲۰۰ کالا", "پاسخ به استعلام"]),
            ("sp-pro", "حرفه‌ای تأمین‌کننده", "supplier", 9900000, 1, 20, 5000, True, 100, ["تا ۵۰۰۰ کالا", "کاهش ۱٪ کارمزد", "آگهی ویژه"]),
        ]:
            goc(SubscriptionPlan, {"code": code}, name=name, audience=aud, price=price, duration_days=30, max_branches=branches, max_staff=staff,
                                            max_products=products or 100, featured_listing=featured, commission_discount_bp=disc, features=feats)

    # ------------------------------------------------------------------ customer data
    def customer_vehicles(self):
        from apps.maintenance.services import create_service_record, generate_reminders, recompute_vehicle_schedules
        from apps.vehicles.models import Vehicle, VehicleTrim

        M = self.models
        trim206 = VehicleTrim.objects.filter(model=M["Peugeot 206"], engine__code="TU5").first()
        self.v1 = Vehicle.objects.create(owner=self.customer, brand=M["Peugeot 206"].brand, model=M["Peugeot 206"], trim=trim206, engine=trim206.engine,
                                         year=1398, fuel_type="gasoline", transmission="manual", plate="۱۲ ب ۳۴۵ ایران ۷۷", color="سفید",
                                         nickname="۲۰۶ سفید", current_mileage=38000, initial_mileage=38000, vin="DEMO206VIN0000001",
                                         purchase_date=date.today() - timedelta(days=700))
        trimc = VehicleTrim.objects.filter(model=M["Corolla"]).first()
        self.v2 = Vehicle.objects.create(owner=self.customer, brand=M["Corolla"].brand, model=M["Corolla"], trim=trimc, engine=trimc.engine, year=2018,
                                         fuel_type="gasoline", transmission="automatic", plate="۴۵ ج ۶۷۸ ایران ۱۰", color="نقره‌ای", current_mileage=92000,
                                         initial_mileage=92000, purchase_date=date.today() - timedelta(days=1200))
        trimt = VehicleTrim.objects.filter(model=M["Tiba"]).first()
        self.v3 = Vehicle.objects.create(owner=self.customer2, brand=M["Tiba"].brand, model=M["Tiba"], trim=trimt, engine=trimt.engine, year=1400,
                                         plate="۷۸ د ۹۱۲ ایران ۲۰", current_mileage=61000, initial_mileage=61000)
        from apps.vehicles.vin import sync_parts

        for v in (self.v1, self.v2, self.v3):
            sync_parts(v)
        # Workflow A example: oil changed at 40,000 km (interval 5,000) → next at 45,000; current 44,700 → upcoming reminder.
        create_service_record(vehicle=self.v1, user=self.customer, data={"service_date": date.today() - timedelta(days=95), "mileage": 40000,
                                                                          "title": "تعویض روغن و فیلتر", "workshop_name": "سرویس قبلی (خارج از پلتفرم)"},
                              items=[{"name": "روغن موتور ۱۰W-40", "maintenance_item": self.items["engine_oil"], "specification": "10W-40 API SL",
                                      "quantity": 4, "unit_price": 245000, "manufacturer": "بهران"},
                                     {"name": "فیلتر روغن", "maintenance_item": self.items["oil_filter"], "unit_price": 120000, "manufacturer": "سکو"},
                                     {"name": "دستمزد", "item_type": "labor", "unit_price": 300000}])
        create_service_record(vehicle=self.v1, user=self.customer, data={"service_date": date.today() - timedelta(days=400), "mileage": 22000,
                                                                          "title": "تعویض لنت جلو", "workshop_name": "تعمیرگاه محلی"},
                              items=[{"name": "لنت جلو", "maintenance_item": self.items["brake_pads"], "unit_price": 1300000}])
        from apps.vehicles.services import update_mileage

        update_mileage(self.v1, 44700, self.customer)
        for v in (self.v2, self.v3):
            recompute_vehicle_schedules(v)
        generate_reminders()

    def _next_workday(self, offset):
        d = timezone.localdate() + timedelta(days=offset)
        while d.weekday() == 4:  # Friday closed
            d += timedelta(days=1)
        return d

    def workflows(self):
        from apps.appointments.services import book_appointment, change_status
        from apps.finance import services as fin
        from apps.orders import services as ordsvc
        from apps.procurement import services as proc
        from apps.repairs import services as rep
        from apps.reviews.services import create_review
        from apps.support.services import open_ticket

        ws = self.ws[0]
        tz = timezone.get_current_timezone()
        oil = ws.services.get(service__name="تعویض روغن و فیلتر")
        brake = ws.services.get(service__name="تعویض لنت جلو")
        diag = ws.services.get(service__name="عیب‌یابی با دستگاه دیاگ")
        d1, d2 = self._next_workday(1), self._next_workday(2)
        # upcoming appointments
        a1 = book_appointment(customer=self.customer, vehicle=self.v1, branch=ws.main_branch, workshop_service=oil,
                              starts_at=timezone.make_aware(datetime.combine(d1, time(10, 0)), tz), customer_notes="لطفاً روغن ۱۰W-40 استفاده شود.")
        book_appointment(customer=self.customer2, vehicle=self.v3, branch=ws.main_branch, workshop_service=diag,
                         starts_at=timezone.make_aware(datetime.combine(d2, time(11, 0)), tz), customer_notes="چراغ چک روشن است.")
        book_appointment(customer=self.customer, vehicle=self.v2, branch=self.ws[1].main_branch, workshop_service=self.ws[1].services.first(),
                         starts_at=timezone.make_aware(datetime.combine(d2, time(9, 0)), tz))
        if a1.status == "pending":
            change_status(a1, "confirmed", self.mech1)

        # completed repair (walk-in today → delivered) for Corolla at workshop 1
        timezone.now() + timedelta(hours=1)
        from apps.vehicles.services import grant_access

        grant_access(self.v2, ws, self.customer, days=60)
        ro = rep.create_repair_order(workshop=ws, user=self.mech1, vehicle=self.v2, mileage_in=92400, reported_issue="صدای ترمز جلو و موعد تعویض روغن",
                                     assigned_mechanic=ws.staff.get(user=self.mech_staff))
        rep.start_inspection(ro, self.mech1)
        rep.add_item(ro, self.mech1, item_type="labor", description="تعویض لنت جلو", unit_price=600000, workshop_service=brake,
                     maintenance_item=self.items["brake_pads"])
        rep.add_item(ro, self.mech1, item_type="part", description="لنت ترمز جلو TRW", unit_price=2900000, part_brand="TRW", warranty_days=180,
                     maintenance_item=self.items["brake_pads"], product=self.prod["DEMO-BP-ELN"])
        rep.add_item(ro, self.mech1, item_type="labor", description="تعویض روغن و فیلتر", unit_price=350000, maintenance_item=self.items["engine_oil"])
        rep.add_item(ro, self.mech1, item_type="part", description="فیلتر روغن", unit_price=390000, part_brand="MANN", maintenance_item=self.items["oil_filter"])
        ro.warranty_days, ro.warranty_terms = 90, "ضمانت ۳ ماهه دستمزد؛ ضمانت قطعات طبق شرایط سازنده."
        ro.save()
        rep.send_estimate(ro, self.mech1)
        rep.decide_estimate(ro, self.customer, True, "تأیید می‌کنم")
        for st in ("in_progress", "quality_check", "ready"):
            rep.transition(ro, st, self.mech1)
        ro.refresh_from_db()
        fin.credit(fin.get_wallet(user=self.customer), 30000000, "topup", description="شارژ اولیه نمونه", idempotency_key="demo-topup-1")
        fin.pay_with_wallet(self.customer, invoice=ro.final_invoice)
        rep.transition(ro, "delivered", self.mech1)
        create_review(self.customer, rating=5, comment="کار تمیز و سریع، توضیحات کامل درباره قطعات داده شد.", repair_order=ro)

        # in-progress repair awaiting approval for 206
        a_today = None
        ro2 = rep.create_repair_order(workshop=ws, user=self.mech1, vehicle=self.v1, mileage_in=44700, reported_issue="لرزش فرمان در سرعت بالا", appointment=a_today)
        rep.add_item(ro2, self.mech1, item_type="labor", description="بازدید و تنظیم جلوبندی", unit_price=900000)
        rep.add_item(ro2, self.mech1, item_type="part", description="کمک فنر جلو (جفت)", unit_price=7800000, part_brand="SACHS", warranty_days=365)
        rep.send_estimate(ro2, self.mech1, "پیشنهاد تعویض کمک فنرها به دلیل نشتی")
        rep.create_purchase_request(ro2, self.mech1, note="کمک فنر جلو برای پژو ۲۰۶")

        # wholesale orders: workshop buys from supplier 1 (paid & delivered) and supplier 2 (pending)
        fin.credit(fin.get_wallet(user=self.mech1), 50000000, "topup", description="شارژ اولیه نمونه", idempotency_key="demo-topup-2")
        shipping = {"city": "تهران", "address": ws.address}
        o1 = ordsvc.place_order(buyer=self.mech1, supplier=self.sp[0], lines=[(self.prod["DEMO-OF-206"], 10, None), (self.prod["DEMO-BP-206F"], 4, None)],
                                shipping=shipping, buyer_workshop=ws)
        fin.pay_with_wallet(self.mech1, order=o1)
        ordsvc.supplier_transition(o1, "confirmed", self.sup1)
        ordsvc.supplier_transition(o1, "preparing", self.sup1)
        ordsvc.create_shipment(o1, self.sup1, carrier="تیپاکس", tracking_number="DEMO-TPX-1001", cost=0)
        ordsvc.supplier_transition(o1, "delivered", self.sup1)
        ordsvc.place_order(buyer=self.mech1, supplier=self.sp[1], lines=[(self.prod["DEMO-OIL-B4"], 12, None)], shipping=shipping, buyer_workshop=ws)
        ordsvc.place_order(buyer=self.customer, supplier=self.sp[1], lines=[(self.prod["DEMO-OIL-I5"], 1, None)], shipping={"city": "تهران", "address": "تهران، ونک"})

        # RFQ with two quotations
        rfq = proc.create_rfq(ws, self.mech1, title="کمک فنر جلو پژو ۲۰۶ (۲ عدد)", delivery_city="تهران", delivery_address=ws.address,
                              response_deadline=timezone.now() + timedelta(days=3), vehicle_brand=self.v1.brand, vehicle_model=self.v1.model, vehicle_year=1398,
                              items=[{"description": "کمک فنر جلو پژو ۲۰۶", "quantity": 2, "category": self.pcat["suspension-parts"]},
                                     {"description": "فیلتر روغن پژو ۲۰۶", "quantity": 20, "product": self.prod["DEMO-OF-206"]}],
                              supplier_ids=[self.sp[0].id, self.sp[1].id])
        items = list(rfq.items.all())
        proc.submit_quotation(self.sp[0], self.sup1, rfq, valid_until=timezone.now() + timedelta(days=5), delivery_cost=150000, delivery_days=1,
                              warranty_terms="۱۲ ماه ضمانت", payment_terms="نقدی",
                              items=[{"rfq_item_id": items[0].id, "unit_price": 3700000, "available_quantity": 2, "product": self.prod["DEMO-SH-405"], "brand_name": "SACHS"},
                                     {"rfq_item_id": items[1].id, "unit_price": 112000, "available_quantity": 20, "product": self.prod["DEMO-OF-206"]}])
        proc.submit_quotation(self.sp[1], self.sup2, rfq, valid_until=timezone.now() + timedelta(days=4), delivery_cost=0, delivery_days=2,
                              items=[{"rfq_item_id": items[1].id, "unit_price": 150000, "available_quantity": 20, "product": self.prod["DEMO-MF-206"]}])

        open_ticket(self.customer, subject="سؤال درباره گارانتی لنت", body="گارانتی لنت تعویض‌شده از چه زمانی شروع می‌شود؟", category="repair")
        from apps.promotions.models import Coupon

        goc(Coupon, {"code": "WELCOME10"}, title="۱۰٪ تخفیف اولین خرید", discount_type="percent", value=10, max_discount=500000,
            min_purchase=500000, applies_to="orders", ends_at=timezone.now() + timedelta(days=60), created_by=self.admin)
        Coupon.objects.create(code="PARS50", title="۵۰ هزار تومان تخفیف خدمات پارس‌موتور", issuer_type="workshop", workshop=ws, discount_type="fixed",
                              value=50000, min_purchase=300000, applies_to="repairs", created_by=self.mech1)
