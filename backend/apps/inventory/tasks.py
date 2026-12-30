from celery import shared_task
from django.utils import timezone


@shared_task
def low_stock_alerts():
    """Alert once per low-stock episode (flag resets when stock is received)."""
    from apps.notifications.services import notify

    from .services import low_stock_supplier_qs, low_stock_workshop_qs

    count = 0
    for inv in low_stock_supplier_qs().filter(low_stock_alerted_at__isnull=True).select_related("product", "warehouse", "product__supplier__owner"):
        notify(inv.product.supplier.owner, "stock", "هشدار کمبود موجودی",
               f"موجودی «{inv.product.name}» در {inv.warehouse.name} به {inv.quantity - inv.reserved} رسیده است.", entity=inv.product, url="/supplier/inventory")
        inv.low_stock_alerted_at = timezone.now()
        inv.save(update_fields=["low_stock_alerted_at"])
        count += 1
    for item in low_stock_workshop_qs().filter(low_stock_alerted_at__isnull=True).select_related("workshop__owner"):
        notify(item.workshop.owner, "stock", "هشدار کمبود انبار", f"موجودی «{item.name}» به {item.quantity} رسیده است.", entity=item, url="/mechanic/inventory")
        item.low_stock_alerted_at = timezone.now()
        item.save(update_fields=["low_stock_alerted_at"])
        count += 1
    return count
