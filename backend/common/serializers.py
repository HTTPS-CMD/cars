from rest_framework import serializers


class StatusDisplayMixin(serializers.Serializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)


class ReasonSerializer(serializers.Serializer):
    reason = serializers.CharField(required=False, allow_blank=True, max_length=255)


class UserMiniSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    full_name = serializers.CharField()
    phone = serializers.SerializerMethodField()

    def get_phone(self, obj):
        from .validators import mask_phone

        request = self.context.get("request")
        if self.context.get("reveal_phone") or (request and (request.user.pk == obj.pk or request.user.has_role("admin", "support"))):
            return obj.phone
        return mask_phone(obj.phone)
