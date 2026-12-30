from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class Conversation(TimeStampedModel):
    class Kind(models.TextChoices):
        CUSTOMER_MECHANIC = "customer_mechanic", "مشتری و تعمیرگاه"
        MECHANIC_SUPPLIER = "mechanic_supplier", "تعمیرگاه و تأمین‌کننده"
        CUSTOMER_SUPPORT = "customer_support", "مشتری و پشتیبانی"
        SUPPLIER_SUPPORT = "supplier_support", "تأمین‌کننده و پشتیبانی"
        WORKSHOP_SUPPORT = "workshop_support", "تعمیرگاه و پشتیبانی"

    kind = models.CharField(max_length=20, choices=Kind.choices)
    subject = models.CharField(max_length=160, blank=True)
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.CASCADE, related_name="conversations")
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.CASCADE, related_name="conversations")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    last_message_at = models.DateTimeField(null=True, blank=True, db_index=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        ordering = ["-last_message_at", "-created_at"]


class ConversationParticipant(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="participants")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversation_memberships")
    last_read_at = models.DateTimeField(null=True, blank=True)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["conversation", "user"], name="uniq_participant")]


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="sent_messages")
    body = models.TextField(blank=True)
    attachment = models.FileField(upload_to="private/messages/", null=True, blank=True)
    is_system = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["created_at"]


class MessageReport(TimeStampedModel):
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="reports")
    reporter = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=10, default="open")

    class Meta:
        constraints = [models.UniqueConstraint(fields=["message", "reporter"], name="uniq_message_report")]
