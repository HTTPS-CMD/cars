from celery import shared_task


@shared_task
def process_pending_settlements():
    """Auto-request settlement for supplier wallets above the threshold with a registered IBAN (one pending at a time)."""
    from apps.administration.services import get_setting

    from .models import Settlement, Wallet
    from .services import request_settlement

    threshold = int(get_setting("min_settlement_amount", 1000000))
    created = 0
    for wallet in Wallet.objects.filter(owner_type=Wallet.OwnerType.SUPPLIER, balance__gte=threshold, is_frozen=False).select_related("supplier"):
        sup = wallet.supplier
        if not sup.iban or Settlement.objects.filter(supplier=sup, status__in=["pending", "processing"]).exists():
            continue
        request_settlement(None, supplier=sup, amount=wallet.balance)
        created += 1
    return created
