from django.utils import timezone
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from common.permissions import IsActiveAccount

from .models import SMS_DEFAULT_TYPES, Notification, NotificationPreference, NotificationType
from .serializers import NotificationSerializer, PreferenceSerializer


class NotificationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = NotificationSerializer
    filterset_fields = ["is_read", "type"]

    def get_queryset(self):
        return Notification.objects.filter(recipient=self.request.user)

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        latest = self.get_queryset().filter(is_read=False).order_by("-created_at").values("id", "title", "body", "url", "created_at")[:5]
        return Response({"count": self.get_queryset().filter(is_read=False).count(), "latest": list(latest)})

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        n = self.get_object()
        if not n.is_read:
            n.is_read, n.read_at = True, timezone.now()
            n.save(update_fields=["is_read", "read_at"])
        return Response(self.get_serializer(n).data)

    @action(detail=False, methods=["post"], url_path="read-all")
    def read_all(self, request):
        updated = self.get_queryset().filter(is_read=False).update(is_read=True, read_at=timezone.now())
        return Response({"updated": updated})

    @action(detail=False, methods=["get", "put"])
    def preferences(self, request):
        if request.method == "PUT":
            rows = request.data if isinstance(request.data, list) else request.data.get("preferences", [])
            for row in rows:
                if row.get("type") in NotificationType.values:
                    NotificationPreference.objects.update_or_create(user=request.user, type=row["type"], defaults={
                        "in_app": bool(row.get("in_app", True)), "sms": bool(row.get("sms", False)), "email": bool(row.get("email", False)),
                        "push": bool(row.get("push", True))})
        existing = {p.type: p for p in NotificationPreference.objects.filter(user=request.user)}
        data = []
        for code, label in NotificationType.choices:
            p = existing.get(code)
            data.append({"type": code, "type_display": label, "in_app": p.in_app if p else True, "sms": p.sms if p else code in SMS_DEFAULT_TYPES,
                         "email": p.email if p else False, "push": p.push if p else True})
        return Response(data)


__all__ = ["PreferenceSerializer"]
