from celery import shared_task
from django.utils import timezone


@shared_task(bind=True, max_retries=0)
def deliver_sms(self, log_id: int):
    from .services import attempt_sms_delivery

    log = attempt_sms_delivery(log_id)
    return log.status


@shared_task
def retry_failed_sms():
    from .models import SMSLog
    from .services import attempt_sms_delivery

    ids = list(SMSLog.objects.filter(status=SMSLog.Status.FAILED, next_retry_at__lte=timezone.now()).values_list("id", flat=True)[:500])
    for log_id in ids:
        attempt_sms_delivery(log_id)
    return len(ids)
