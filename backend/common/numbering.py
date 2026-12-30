import secrets

import jdatetime
from django.utils import timezone


def generate_number(model, prefix: str, field: str = "number") -> str:
    """Human-friendly unique number: PREFIX-YYMMDD-NNNNN (Jalali date)."""
    today = jdatetime.date.fromgregorian(date=timezone.localdate()).strftime("%y%m%d")
    for _ in range(20):
        candidate = f"{prefix}-{today}-{secrets.randbelow(90000) + 10000}"
        if not model._default_manager.filter(**{field: candidate}).exists():
            return candidate
    return f"{prefix}-{today}-{secrets.token_hex(4).upper()}"


def unique_slug(model, base: str, field: str = "slug") -> str:
    from django.utils.text import slugify

    root = slugify(base, allow_unicode=True)[:150] or "item"
    slug, i = root, 2
    manager = getattr(model, "all_objects", model._default_manager)
    while manager.filter(**{field: slug}).exists():
        slug = f"{root}-{i}"
        i += 1
    return slug
