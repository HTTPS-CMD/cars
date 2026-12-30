from django.core.cache import cache

from common.audit import log_action

from .models import PlatformSetting

# Defaults are business configuration seeds; all are editable by administrators at runtime.
DEFAULT_SETTINGS = {
    "platform_name": ("general", "نام پلتفرم", "CARS", "str"),
    "support_phone": ("general", "تلفن پشتیبانی", "021-00000000", "str"),
    "support_email": ("general", "ایمیل پشتیبانی", "support@cars.local", "str"),
    "order_commission_bp": ("finance", "کارمزد فروش قطعه (واحد: یک‌صدم درصد)", 500, "int"),
    "repair_commission_bp": ("finance", "کارمزد پرداخت آنلاین تعمیرات (یک‌صدم درصد)", 200, "int"),
    "tax_rate_bp": ("finance", "نرخ مالیات بر ارزش افزوده (یک‌صدم درصد)", 1000, "int"),
    "tax_enabled_for_repairs": ("finance", "اعمال مالیات روی فاکتور تعمیرات", False, "bool"),
    "tax_enabled_for_orders": ("finance", "اعمال مالیات روی فاکتور قطعات", False, "bool"),
    "default_shipping_cost": ("finance", "هزینه ارسال پیش‌فرض (تومان)", 150000, "int"),
    "free_shipping_threshold": ("finance", "حد ارسال رایگان (تومان)", 20000000, "int"),
    "min_settlement_amount": ("finance", "حداقل مبلغ تسویه خودکار (تومان)", 1000000, "int"),
    "loyalty_points_per_100k": ("loyalty", "امتیاز به ازای هر ۱۰۰ هزار تومان خرید", 10, "int"),
    "loyalty_point_value": ("loyalty", "ارزش هر امتیاز (تومان)", 100, "int"),
    "referral_reward_points": ("loyalty", "امتیاز معرفی دوستان", 200, "int"),
    "review_reward_points": ("loyalty", "امتیاز ثبت نظر", 20, "int"),
    "sms_provider": ("providers", "سرویس پیامک فعال", "console", "str"),
    "payment_provider": ("providers", "درگاه پرداخت فعال", "sandbox", "str"),
    "map_provider": ("providers", "سرویس نقشه", "none", "str"),
    "vin_provider": ("providers", "منبع تکمیلی رمزگشایی VIN (local | vincario | nhtsa؛ حالت‌های غیر از local شماره شاسی را به سرویس خارجی می‌فرستند)", "local", "str"),
    "appointment_reminder_hours": ("notifications", "یادآوری نوبت (ساعت قبل)", 24, "int"),
    "warranty_expiry_notice_days": ("notifications", "اطلاع انقضای گارانتی (روز قبل)", 14, "int"),
    "brand_primary_color": ("branding", "رنگ اصلی برند", "#1D4ED8", "str"),
}

CACHE_KEY = "platform-setting:{}"


def get_setting(key: str, default=None):
    cached = cache.get(CACHE_KEY.format(key))
    if cached is not None:
        return cached
    obj = PlatformSetting.objects.filter(key=key).first()
    if obj is not None:
        value = obj.value
    elif key in DEFAULT_SETTINGS:
        value = DEFAULT_SETTINGS[key][2]
    else:
        value = default
    if value is not None:
        cache.set(CACHE_KEY.format(key), value, 300)
    return value


def set_setting(actor, key: str, value):
    from common import runtime_config as rcfg

    if key in rcfg.BY_KEY:
        return set_integration(actor, key, value)
    group, label, default, vtype = DEFAULT_SETTINGS.get(key, ("general", key, None, "str"))
    if vtype == "int":
        value = int(value)
    elif vtype == "bool":
        value = value in (True, "true", "1", 1, "True")
    obj, _ = PlatformSetting.objects.get_or_create(key=key, defaults={"group": group, "label": label, "value": value, "value_type": vtype})
    old = obj.value
    obj.value = value
    obj.updated_by = actor
    obj.save()
    cache.delete(CACHE_KEY.format(key))
    log_action(actor, "settings.updated", obj, {"key": key, "from": old, "to": value})
    return obj


def ensure_default_settings():
    from common import runtime_config as rcfg

    for key, (group, label, value, vtype) in DEFAULT_SETTINGS.items():
        spec = rcfg.BY_KEY.get(key)
        if spec is not None and rcfg.env_default(spec) not in ("", None):
            value = rcfg.env_default(spec)  # first run: start from what the server environment already uses
        PlatformSetting.objects.get_or_create(key=key, defaults={"group": group, "label": label, "value": value, "value_type": vtype})


def set_integration(actor, key: str, value):
    """Save an integration setting. Secrets are encrypted at rest and never written to the audit log; an empty secret clears the panel value."""
    from common import runtime_config as rcfg

    spec = rcfg.BY_KEY[key]
    if spec.kind == "secret":
        value = str(value or "").strip()
        stored = rcfg.encrypt_secret(value) if value else ""
        logged = {"key": key, "changed": True, "cleared": not value}
    else:
        if spec.kind == "bool":
            value = value in (True, "true", "1", 1, "True")
        elif spec.kind == "int":
            value = int(value) if str(value).strip() else int(rcfg.env_default(spec) or 0)
        else:
            value = str(value or "").strip()
            if spec.kind == "select" and value not in {o[0] for o in spec.options}:
                from common.exceptions import BusinessError

                raise BusinessError(f"مقدار نامعتبر برای «{spec.label}».")
        stored = value
        logged = {"key": key, "to": value}
    obj, _ = PlatformSetting.objects.get_or_create(key=key, defaults={"group": "providers", "label": spec.label, "value": stored, "value_type": "secret" if spec.kind == "secret" else ("bool" if spec.kind == "bool" else ("int" if spec.kind == "int" else "str"))})
    obj.value = stored
    obj.updated_by = actor
    obj.save()
    cache.delete(CACHE_KEY.format(key))
    rcfg.invalidate(key)
    log_action(actor, "settings.integration_updated", obj, logged)
    return obj


def integrations_overview() -> list[dict]:
    """Panel view of every integration setting: secrets are reported only as configured/masked-tail, never returned."""
    from common import runtime_config as rcfg

    rows = []
    for spec in rcfg.SPECS:
        eff = rcfg.rc(spec.key)
        item = {"key": spec.key, "label": spec.label, "section": spec.section, "kind": spec.kind, "help": spec.help,
                "options": [{"value": v, "label": lab} for v, lab in spec.options], "source": rcfg.source(spec.key)}
        if spec.kind == "secret":
            item.update(configured=bool(eff), masked=rcfg.mask(eff), value="")
        else:
            item.update(configured=eff not in ("", None, False), value=eff)
        rows.append(item)
    return rows
