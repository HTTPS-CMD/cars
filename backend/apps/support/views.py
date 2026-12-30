from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from common.permissions import IsActiveAccount

from . import services
from .models import Dispute, SupportTicket
from .serializers import DisputeSerializer, TicketMessageSerializer, TicketSerializer


class TicketViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = TicketSerializer
    filterset_fields = ["status", "category"]

    def get_queryset(self):
        return SupportTicket.objects.filter(user=self.request.user).select_related("user", "assigned_to")

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        body = d.pop("body")
        ticket = services.open_ticket(request.user, subject=d.pop("subject"), body=body, **{k: v for k, v in d.items() if v is not None})
        return Response(TicketSerializer(ticket).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def reply(self, request, pk=None):
        ser = TicketMessageSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        msg = services.reply(self.get_object(), request.user, ser.validated_data["body"], attachment=ser.validated_data.get("attachment"))
        return Response(TicketMessageSerializer(msg).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        return Response(TicketSerializer(services.update_ticket(self.get_object(), request.user, status="closed")).data)


class DisputeViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = DisputeSerializer

    def get_queryset(self):
        return Dispute.objects.filter(raised_by=self.request.user).select_related("order", "repair_order", "supplier", "workshop")

    def create(self, request, *args, **kwargs):
        from apps.orders.models import Order
        from apps.repairs.models import RepairOrder

        d = request.data
        dispute = services.open_dispute(request.user, kind=d.get("kind", "order"), description=d.get("description", ""), amount=d.get("amount", 0),
                                        order=get_object_or_404(Order, pk=d["order"]) if d.get("order") else None,
                                        repair_order=get_object_or_404(RepairOrder, pk=d["repair_order"]) if d.get("repair_order") else None)
        return Response(DisputeSerializer(dispute).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def comment(self, request, pk=None):
        services.dispute_action(self.get_object(), request.user, "note", request.data.get("note", ""))
        return Response(DisputeSerializer(self.get_object()).data)
