from rest_framework import serializers

from common.validators import validate_upload

from .models import Dispute, DisputeEvent, SupportTicket, TicketMessage


class TicketMessageSerializer(serializers.ModelSerializer):
    author_name = serializers.CharField(source="author.full_name", read_only=True)
    is_staff = serializers.SerializerMethodField()
    attachment = serializers.FileField(write_only=True, required=False, validators=[validate_upload])
    attachment_url = serializers.SerializerMethodField()

    class Meta:
        model = TicketMessage
        fields = ["id", "author_name", "is_staff", "body", "attachment", "attachment_url", "is_internal", "created_at"]

    def get_is_staff(self, obj):
        return obj.author.has_role("support", "admin")

    def get_attachment_url(self, obj):
        from common.providers.storage import signed_file_url

        return signed_file_url(obj.attachment) if obj.attachment else None


class TicketSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    priority_display = serializers.CharField(source="get_priority_display", read_only=True)
    user_name = serializers.CharField(source="user.full_name", read_only=True)
    assigned_to_name = serializers.CharField(source="assigned_to.full_name", read_only=True, default="")
    messages = serializers.SerializerMethodField()
    body = serializers.CharField(write_only=True)

    class Meta:
        model = SupportTicket
        fields = ["id", "number", "user_name", "category", "category_display", "subject", "body", "status", "status_display", "priority",
                  "priority_display", "assigned_to", "assigned_to_name", "workshop", "supplier", "order", "repair_order", "resolved_at", "messages",
                  "created_at", "updated_at"]
        read_only_fields = ["status", "assigned_to", "resolved_at"]

    def get_messages(self, obj):
        qs = obj.messages.select_related("author")
        if not self.context.get("staff_view"):
            qs = qs.filter(is_internal=False)
        return TicketMessageSerializer(qs, many=True).data


class DisputeEventSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.full_name", read_only=True, default="")

    class Meta:
        model = DisputeEvent
        fields = ["id", "actor_name", "action", "note", "is_internal", "created_at"]


class DisputeSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    raised_by_name = serializers.CharField(source="raised_by.full_name", read_only=True)
    order_number = serializers.CharField(source="order.number", read_only=True, default="")
    repair_number = serializers.CharField(source="repair_order.number", read_only=True, default="")
    against = serializers.SerializerMethodField()
    events = serializers.SerializerMethodField()

    class Meta:
        model = Dispute
        fields = ["id", "number", "kind", "kind_display", "raised_by_name", "against", "order", "order_number", "repair_order", "repair_number", "amount",
                  "description", "status", "status_display", "resolution", "assigned_to", "resolved_at", "events", "created_at"]
        read_only_fields = ["status", "resolution", "assigned_to", "resolved_at"]

    def get_against(self, obj):
        return obj.supplier.company_name if obj.supplier_id else obj.workshop.name if obj.workshop_id else ""

    def get_events(self, obj):
        qs = obj.events.select_related("actor")
        if not self.context.get("staff_view"):
            qs = qs.filter(is_internal=False)
        return DisputeEventSerializer(qs, many=True).data
