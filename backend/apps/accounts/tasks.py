from datetime import timedelta

from celery import shared_task
from django.utils import timezone


@shared_task
def cleanup_expired_data():
    """Remove expired OTPs, stale blacklisted tokens and old search history (idempotent)."""
    from rest_framework_simplejwt.token_blacklist.models import OutstandingToken

    from apps.search.models import SearchQuery

    from .models import OTPCode

    now = timezone.now()
    otp_deleted, _ = OTPCode.objects.filter(expires_at__lt=now - timedelta(days=1)).delete()
    tokens_deleted, _ = OutstandingToken.objects.filter(expires_at__lt=now).delete()
    search_deleted, _ = SearchQuery.objects.filter(created_at__lt=now - timedelta(days=90)).delete()
    return {"otp": otp_deleted, "tokens": tokens_deleted, "search": search_deleted}
