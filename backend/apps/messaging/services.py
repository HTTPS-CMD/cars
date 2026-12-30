from django.db import transaction
from django.db.models import Count, F, OuterRef, Q, Subquery
from django.utils import timezone

from common.exceptions import BusinessError

from .models import Conversation, ConversationParticipant, Message


def user_conversations(user):
    last_read = ConversationParticipant.objects.filter(conversation=OuterRef("pk"), user=user).values("last_read_at")[:1]
    return (
        Conversation.objects.filter(participants__user=user)
        .annotate(my_last_read=Subquery(last_read))
        .annotate(unread=Count("messages", filter=~Q(messages__sender=user) & (Q(my_last_read__isnull=True) | Q(messages__created_at__gt=F("my_last_read")))))
        .distinct()
    )


@transaction.atomic
def start_conversation(user, *, kind, participants, subject="", workshop=None, supplier=None, first_message=""):
    member_ids = {user.id, *[p.id for p in participants]}
    existing = None
    if workshop or supplier:
        existing = Conversation.objects.filter(kind=kind, workshop=workshop, supplier=supplier, participants__user=user).first()
    conv = existing or Conversation.objects.create(kind=kind, subject=subject, workshop=workshop, supplier=supplier, created_by=user)
    for uid in member_ids:
        ConversationParticipant.objects.get_or_create(conversation=conv, user_id=uid)
    if first_message:
        send_message(conv, user, first_message)
    return conv


def ensure_participant(conv, user):
    if not ConversationParticipant.objects.filter(conversation=conv, user=user).exists():
        raise BusinessError("شما عضو این گفتگو نیستید.", status_code=403)


@transaction.atomic
def send_message(conv, user, body="", attachment=None):
    ensure_participant(conv, user)
    if not body and not attachment:
        raise BusinessError("متن پیام یا پیوست الزامی است.")
    if conv.is_closed:
        raise BusinessError("این گفتگو بسته شده است.")
    msg = Message.objects.create(conversation=conv, sender=user, body=body[:4000], attachment=attachment)
    conv.last_message_at = msg.created_at
    conv.save(update_fields=["last_message_at", "updated_at"])
    ConversationParticipant.objects.filter(conversation=conv, user=user).update(last_read_at=msg.created_at)
    transaction.on_commit(lambda: _broadcast(conv.id, msg))
    from apps.notifications.services import notify

    for p in conv.participants.exclude(user=user).select_related("user"):
        notify(p.user, "message", f"پیام جدید از {user.full_name or 'کاربر'}", (body or "پیوست")[:120], entity=conv, url=f"/messages?c={conv.pk}")
    return msg


def mark_read(conv, user):
    ConversationParticipant.objects.filter(conversation=conv, user=user).update(last_read_at=timezone.now())


def _broadcast(conv_id, msg):
    try:
        from asgiref.sync import async_to_sync
        from channels.layers import get_channel_layer

        layer = get_channel_layer()
        if layer:
            async_to_sync(layer.group_send)(f"conv-{conv_id}", {"type": "chat.message", "payload": {
                "id": msg.id, "body": msg.body, "sender_id": msg.sender_id, "created_at": msg.created_at.isoformat(), "has_attachment": bool(msg.attachment)}})
    except Exception:
        pass
