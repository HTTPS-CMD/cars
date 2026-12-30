from rest_framework import serializers

from .models import Notification, NotificationPreference, NotificationTemplate, NotificationType, SMSLog


class NotificationSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_type_display", read_only=True)

    class Meta:
        model = Notification
        fields = ["id", "type", "type_display", "title", "body", "entity_type", "entity_id", "url", "is_read", "read_at", "created_at"]


class PreferenceSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_type_display", read_only=True)

    class Meta:
        model = NotificationPreference
        fields = ["type", "type_display", "in_app", "sms", "email", "push"]


class TemplateSerializer(serializers.ModelSerializer):
    class Meta:
        model = NotificationTemplate
        fields = ["id", "code", "type", "title", "body", "sms_body", "is_active", "updated_at"]


class SMSLogSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    phone_masked = serializers.SerializerMethodField()

    class Meta:
        model = SMSLog
        fields = ["id", "phone_masked", "text", "category", "provider", "status", "status_display", "attempts", "max_attempts", "next_retry_at", "error",
                  "sent_at", "created_at"]

    def get_phone_masked(self, obj):
        from common.validators import mask_phone

        return mask_phone(obj.phone)


__all__ = ["NotificationType"]
