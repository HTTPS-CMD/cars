"""Idempotent sample VIN rules and a generic factory parts list for demos. Real OEM data must be loaded by the operator."""
from .models import PartSpec, VehicleBrand, VehicleModel, VehicleTrim, VinPattern
from .vin import sync_parts

SAMPLE_NOTE = "نمونه — پیش از استفاده‌ی واقعی با داده‌ی رسمی تأیید شود"
GENERIC_PARTS = [
    ("filter", "فیلتر روغن موتور"), ("filter", "فیلتر هوا"), ("filter", "فیلتر بنزین"), ("filter", "فیلتر کابین"),
    ("fluid", "روغن موتور"), ("fluid", "روغن ترمز"), ("fluid", "ضدیخ / مایع خنک‌کاری"), ("electrical", "شمع‌ها"), ("electrical", "باتری"),
    ("brake", "لنت ترمز جلو"), ("brake", "لنت ترمز عقب"), ("brake", "دیسک ترمز جلو"), ("engine", "تسمه تایم و بلبرینگ‌ها"),
    ("engine", "تسمه دینام / تسمه سفت‌کن"), ("cooling", "واترپمپ"), ("cooling", "ترموستات"), ("suspension", "کمک‌فنر جلو"),
    ("suspension", "کمک‌فنر عقب"), ("suspension", "سیبک و طبق"), ("body", "تیغه برف‌پاک‌کن"), ("wheel", "لاستیک"),
]
WMI_BRANDS = [("NAA", "Iran Khodro"), ("NAS", "SAIPA"), ("VF1", "Renault"), ("JTD", "Toyota"), ("KMH", "Hyundai"), ("KNA", "Kia")]


def load_sample_vin_and_parts() -> dict:
    brands = {b.name_en: b for b in VehicleBrand.objects.all()}
    rules = 0
    for wmi, ben in WMI_BRANDS:
        if ben in brands:
            _, c = VinPattern.objects.get_or_create(wmi=wmi, vds="", defaults={"brand": brands[ben], "notes": SAMPLE_NOTE})
            rules += c
    m206 = VehicleModel.objects.filter(name_en="Peugeot 206").first()
    if m206 and "Iran Khodro" in brands:
        t = VehicleTrim.objects.filter(model=m206, engine__code="TU5").first()
        _, c = VinPattern.objects.get_or_create(wmi="NAA", vds="206T5", defaults={
            "brand": brands["Iran Khodro"], "model": m206, "trim": t, "engine": t.engine if t else None,
            "notes": "نمونه‌ی آزمایشی برای نمایش قابلیت (VIN نمونه: NAA206T50LA000001)"})
        rules += c
    specs = 0
    for model in VehicleModel.objects.all():
        for cat, name in GENERIC_PARTS:
            _, c = PartSpec.objects.get_or_create(model=model, name=name, defaults={
                "category": cat, "quantity": 4 if "شمع" in name else 1, "is_sample": True, "spec": "طبق دفترچه‌ی خودرو" if cat in ("fluid", "filter") else ""})
            specs += c
    from .models import Vehicle

    registered = sum(sync_parts(v) for v in Vehicle.objects.all())
    return {"rules": rules, "specs": specs, "vehicle_parts": registered}
