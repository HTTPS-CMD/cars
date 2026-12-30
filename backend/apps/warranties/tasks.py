from celery import shared_task


@shared_task
def notify_expiring_warranties():
    from apps.administration.services import get_setting

    from .services import process_expirations

    return process_expirations(int(get_setting("warranty_expiry_notice_days", 14)))
