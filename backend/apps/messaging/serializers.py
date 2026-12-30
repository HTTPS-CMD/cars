from rest_framework import serializers

from common.validators import validate_upload

from .models import Conversation, Message


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True)
    attachment_url = serializers.SerializerMethodField()
    attachment = serializers.FileField(write_only=True, required=False, validators=[validate_upload])
    is_mine = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "sender", "sender_name", "body", "attachment", "attachment_url", "is_system", "is_mine", "created_at"]
        read_only_fields = ["sender", "is_system"]

    def get_attachment_url(self, obj):
        from common.providers.storage import signed_file_url

        return signed_file_url(obj.attachment) if obj.attachment else None

    def get_is_mine(self, obj):
        req = self.context.get("request")
        return bool(req and req.user.id == obj.sender_id)


class ConversationSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    unread = serializers.IntegerField(read_only=True, default=0)
    participants = serializers.SerializerMethodField()
    last_message = serializers.SerializerMethodField()
    title = serializers.SerializerMethodField()
    read_receipts = serializers.SerializerMethodField()

    class Meta:
        model = Conversation
        fields = ["id", "kind", "kind_display", "subject", "title", "workshop", "supplier", "participants", "unread", "last_message", "last_message_at",
                  "is_closed", "read_receipts", "created_at"]

    def get_participants(self, obj):
        return [{"id": p.user_id, "name": p.user.full_name or "کاربر"} for p in obj.participants.select_related("user")]

    def get_last_message(self, obj):
        m = obj.messages.order_by("-created_at").first()
        return {"body": m.body[:120], "created_at": m.created_at, "sender_id": m.sender_id} if m else None

    def get_title(self, obj):
        req = self.context.get("request")
        if obj.subject:
            return obj.subject
        if obj.workshop_id:
            return obj.workshop.name
        if obj.supplier_id:
            return obj.supplier.company_name
        others = [p.user.full_name for p in obj.participants.select_related("user") if not req or p.user_id != req.user.id]
        return "، ".join(o for o in others if o) or "گفتگو"

    def get_read_receipts(self, obj):
        return {str(p.user_id): p.last_read_at for p in obj.participants.all()}
