import logging
from datetime import timedelta

from django.conf import settings
from django.core.mail import send_mail
from django.db import transaction
from django.utils import timezone

from common.providers.sms import get_sms_provider
from common.runtime_config import rc

from .models import (
    SMS_DEFAULT_TYPES,
    Notification,
    NotificationDelivery,
    NotificationPreference,
    NotificationTemplate,
    SMSLog,
)

logger = logging.getLogger("cars")


def _preference(user, ntype):
    pref = NotificationPreference.objects.filter(user=user, type=ntype).first()
    if pref:
        return pref
    return NotificationPreference(user=user, type=ntype, in_app=True, sms=ntype in SMS_DEFAULT_TYPES, email=False, push=True)


def render_template(code: str, context: dict, fallback_title: str, fallback_body: str):
    tpl = NotificationTemplate.objects.filter(code=code, is_active=True).first()
    if not tpl:
        return fallback_title, fallback_body, None
    try:
        return tpl.title.format(**context), tpl.body.format(**context), (tpl.sms_body.format(**context) if tpl.sms_body else None)
    except (KeyError, IndexError, ValueError):
        logger.warning("Template %s has invalid placeholders", code)
        return fallback_title, fallback_body, None


def _entity_info(entity):
    if entity is None:
        return "", ""
    return f"{entity._meta.app_label}.{entity._meta.model_name}", str(entity.pk)


def notify(user, ntype: str, title: str, body: str, entity=None, url: str = "", sms_text: str | None = None, force_sms: bool = False):
    """Central notification entry point: in-app + websocket push + SMS/email per user preferences."""
    if user is None:
        return None
    entity_type, entity_id = _entity_info(entity)
    pref = _preference(user, ntype)
    notification = Notification.objects.create(
        recipient=user, type=ntype, title=title, body=body, entity_type=entity_type, entity_id=entity_id, url=url
    )
    NotificationDelivery.objects.create(
        notification=notification, channel=NotificationDelivery.Channel.IN_APP,
        status=NotificationDelivery.Status.SENT if pref.in_app else NotificationDelivery.Status.SKIPPED, sent_at=timezone.now(),
    )
    transaction.on_commit(lambda: _push_realtime(user.id, notification))

    if (pref.sms or force_sms) and user.phone:
        log = send_sms(user.phone, sms_text or f"{title}\n{body}\nCARS", category=ntype, user=user)
        NotificationDelivery.objects.create(
            notification=notification, channel=NotificationDelivery.Channel.SMS, sms_log=log,
            status=NotificationDelivery.Status.SENT if log.status == SMSLog.Status.SENT else NotificationDelivery.Status.PENDING,
        )
    if pref.email and user.email:
        try:
            send_mail(title, body, rc("default_from_email"), [user.email], fail_silently=False)
            NotificationDelivery.objects.create(notification=notification, channel="email", status="sent", sent_at=timezone.now())
        except Exception as exc:  # noqa: BLE001
            NotificationDelivery.objects.create(notification=notification, channel="email", status="failed", error=str(exc)[:255])
    return notification


def _push_realtime(user_id, notification):
    try:
        from asgiref.sync import async_to_sync
        from channels.layers import get_channel_layer

        layer = get_channel_layer()
        if layer is None:
            return
        async_to_sync(layer.group_send)(
            f"user-{user_id}",
            {"type": "notify", "payload": {"id": notification.id, "type": notification.type, "title": notification.title,
                                            "body": notification.body, "url": notification.url, "created_at": notification.created_at.isoformat()}},
        )
    except Exception:  # realtime is best-effort; in-app record already persisted
        logger.debug("Realtime push unavailable", exc_info=True)


def send_sms(phone: str, text: str, category: str = "notification", user=None, sensitive: bool = False) -> SMSLog:
    """
    Queue an SMS. Sensitive messages (OTP) are sent synchronously and stored redacted, so the
    secret never sits in the database; normal messages go through the retrying task queue.
    """
    provider = get_sms_provider()
    if sensitive:
        log = SMSLog.objects.create(user=user, phone=phone, text=_redact(text), category=category, provider=provider.name, max_attempts=1)
        result = provider.send(phone, text)
        _apply_result(log, result)
        return log
    log = SMSLog.objects.create(user=user, phone=phone, text=text, category=category, provider=provider.name)
    from .tasks import deliver_sms

    if settings.CELERY_TASK_ALWAYS_EAGER:
        deliver_sms(log.id)
        log.refresh_from_db()
    else:
        transaction.on_commit(lambda: deliver_sms.delay(log.id))
    return log


def _redact(text):
    import re

    return re.sub(r"\d{4,8}", "******", text)


def _apply_result(log: SMSLog, result):
    log.attempts += 1
    if result.success:
        log.status = SMSLog.Status.SENT
        log.provider_message_id = result.message_id
        log.sent_at = timezone.now()
        log.next_retry_at = None
        log.error = ""
    else:
        log.error = result.error[:500]
        if log.attempts >= log.max_attempts:
            log.status = SMSLog.Status.GAVE_UP
            log.next_retry_at = None
        else:
            log.status = SMSLog.Status.FAILED
            log.next_retry_at = timezone.now() + timedelta(minutes=2 ** log.attempts)
    log.save(update_fields=["attempts", "status", "provider_message_id", "sent_at", "next_retry_at", "error", "updated_at"])
    NotificationDelivery.objects.filter(sms_log=log).update(
        status=NotificationDelivery.Status.SENT if log.status == SMSLog.Status.SENT else (
            NotificationDelivery.Status.FAILED if log.status == SMSLog.Status.GAVE_UP else NotificationDelivery.Status.PENDING
        ),
        sent_at=log.sent_at,
    )


def attempt_sms_delivery(log_id: int):
    with transaction.atomic():
        log = SMSLog.objects.select_for_update().get(pk=log_id)
        if log.status in (SMSLog.Status.SENT, SMSLog.Status.GAVE_UP):
            return log  # idempotent
        provider = get_sms_provider(log.provider)
        result = provider.send(log.phone, log.text)
        _apply_result(log, result)
        return log


def notify_many(users, ntype, title, body, **kwargs):
    return [notify(u, ntype, title, body, **kwargs) for u in users]
