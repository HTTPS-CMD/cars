"""One-click demo data for the admin panel (workshops, suppliers, products, customers, orders ...).

Safety rules: demo accounts are never privileged, have an unusable password unless the admin chooses one, and no SMS is sent to the
(fake) demo phone numbers while the data is generated.
"""
from django.db import transaction
from django.test.utils import override_settings

DEMO_CUSTOMER_PHONES = ("09121111111", "09121111112")
DEMO_PHONES = DEMO_CUSTOMER_PHONES + ("09122222221", "09122222222", "09122222223", "09122222231", "09123333331", "09123333332", "09123333333", "09123333341")


def demo_status() -> dict:
    from apps.accounts.models import User
    from apps.catalog.models import Product
    from apps.suppliers.models import SupplierProfile
    from apps.workshops.models import Workshop

    return {
        "seeded": User.objects.filter(phone__in=DEMO_PHONES).exists(),
        "users": User.objects.filter(phone__in=DEMO_PHONES).count(),
        "workshops": Workshop.objects.filter(owner__phone__in=DEMO_PHONES).count(),
        "suppliers": SupplierProfile.objects.filter(owner__phone__in=DEMO_PHONES).count(),
        "products": Product.objects.filter(supplier__owner__phone__in=DEMO_PHONES).count(),
    }


def seed_demo_data(actor, password: str | None = None) -> dict:
    from apps.accounts.models import User
    from apps.administration.management.commands.seed_demo import Command
    from common.exceptions import BusinessError
    from common.providers.sms import suppress_outbound_sms

    if User.objects.filter(phone__in=DEMO_PHONES).exists():
        raise BusinessError("داده‌ی نمایشی قبلاً ایجاد شده است. برای ساخت دوباره، ابتدا آن را پاک کنید.", code="demo_exists")
    cmd = Command()
    cmd.actor, cmd.password = actor, (password or None)
    try:
        with override_settings(CELERY_TASK_ALWAYS_EAGER=True), suppress_outbound_sms(), transaction.atomic():
            cmd.seed()
    except Exception as exc:  # noqa: BLE001 - surfaced to the admin; the transaction is rolled back
        raise BusinessError(f"ساخت داده‌ی نمایشی ناموفق بود (تغییری اعمال نشد): {str(exc)[:200]}", code="demo_failed", status_code=500) from exc
    return demo_status()


def _purge(obj, depth: int = 0) -> None:
    """Hard-delete `obj` (business records are normally soft-deleted); anything that PROTECTs it is purged first."""
    from django.db.models.deletion import ProtectedError, RestrictedError

    for _ in range(40):
        try:
            obj.hard_delete() if hasattr(obj, "hard_delete") else obj.delete()
            return
        except (ProtectedError, RestrictedError) as exc:
            blockers = list(getattr(exc, "protected_objects", None) or getattr(exc, "restricted_objects", []))
            if depth > 8 or not blockers:
                raise
            for blocker in blockers:
                _purge(blocker, depth + 1)


def clear_demo_data() -> dict:
    """Remove the demo accounts and everything they own (workshops, suppliers, products, orders). Shared catalogue data is kept."""
    from apps.accounts.models import User
    from common.exceptions import BusinessError

    try:
        with transaction.atomic():
            for user in User.objects.filter(phone__in=DEMO_PHONES):
                _purge(user)
    except Exception as exc:  # noqa: BLE001
        raise BusinessError(f"پاک‌سازی ناموفق بود (تغییری اعمال نشد): {str(exc)[:200]}", code="demo_clear_failed", status_code=500) from exc
    return demo_status()
