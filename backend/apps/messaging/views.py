from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from common.exceptions import BusinessError
from common.permissions import IsActiveAccount, Roles

from . import services
from .models import Conversation, Message, MessageReport
from .serializers import ConversationSerializer, MessageSerializer


class ConversationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = ConversationSerializer
    filterset_fields = ["kind"]

    def get_queryset(self):
        return services.user_conversations(self.request.user).select_related("workshop", "supplier").prefetch_related("participants__user")

    def create(self, request):
        """Start a conversation with a workshop, supplier or support."""
        from apps.accounts.models import User
        from apps.suppliers.models import SupplierProfile
        from apps.workshops.models import Workshop

        target = request.data.get("target")
        body = request.data.get("message", "")
        subject = request.data.get("subject", "")
        if target == "workshop":
            ws = get_object_or_404(Workshop, pk=request.data.get("id"), verification_status="approved")
            conv = services.start_conversation(request.user, kind="customer_mechanic", participants=[ws.owner], workshop=ws, subject=subject,
                                               first_message=body)
        elif target == "supplier":
            sp = get_object_or_404(SupplierProfile, pk=request.data.get("id"), verification_status="approved")
            conv = services.start_conversation(request.user, kind="mechanic_supplier", participants=[sp.owner], supplier=sp, subject=subject,
                                               first_message=body)
        elif target == "customer":
            from apps.workshops.services import get_user_workshop

            ws = get_user_workshop(request.user)
            customer = get_object_or_404(User, pk=request.data.get("id"))
            if not ws or not (customer.repair_orders.filter(workshop=ws).exists() or customer.appointments.filter(workshop=ws).exists()):
                raise BusinessError("فقط با مشتریان تعمیرگاه خود می‌توانید گفتگو کنید.", status_code=403)
            conv = services.start_conversation(request.user, kind="customer_mechanic", participants=[customer], workshop=ws, subject=subject,
                                               first_message=body)
        elif target == "support":
            agents = list(User.objects.filter(roles__role=Roles.SUPPORT, status="active").distinct()[:3]) or list(
                User.objects.filter(roles__role=Roles.ADMIN).distinct()[:1])
            kind = "supplier_support" if request.user.has_role(*Roles.SUPPLIER_ROLES) else (
                "workshop_support" if request.user.has_role(*Roles.WORKSHOP_ROLES) else "customer_support")
            conv = services.start_conversation(request.user, kind=kind, participants=agents, subject=subject or "پشتیبانی", first_message=body)
        else:
            raise BusinessError("مخاطب گفتگو نامعتبر است.")
        return Response(ConversationSerializer(self.get_queryset().get(pk=conv.pk), context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"])
    def messages(self, request, pk=None):
        conv = self.get_object()
        if request.method == "POST":
            ser = MessageSerializer(data=request.data, context={"request": request})
            ser.is_valid(raise_exception=True)
            msg = services.send_message(conv, request.user, ser.validated_data.get("body", ""), ser.validated_data.get("attachment"))
            return Response(MessageSerializer(msg, context={"request": request}).data, status=status.HTTP_201_CREATED)
        services.mark_read(conv, request.user)
        qs = conv.messages.select_related("sender")
        after = request.query_params.get("after")
        if after:
            qs = qs.filter(pk__gt=after)
        return Response(MessageSerializer(qs.order_by("-created_at")[:200][::-1], many=True, context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def read(self, request, pk=None):
        services.mark_read(self.get_object(), request.user)
        return Response({"ok": True})

    @action(detail=True, methods=["post"], url_path=r"messages/(?P<mid>\d+)/report")
    def report(self, request, pk=None, mid=None):
        msg = get_object_or_404(Message, pk=mid, conversation=self.get_object())
        MessageReport.objects.get_or_create(message=msg, reporter=request.user, defaults={"reason": request.data.get("reason", "")[:255]})
        return Response({"reported": True}, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"], url_path="unread-count")
    def unread_count(self, request):
        return Response({"count": sum(c.unread for c in self.get_queryset())})


__all__ = ["Conversation"]
