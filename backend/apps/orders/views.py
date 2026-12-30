from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Product
from common.context import SupplierContextMixin
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from . import serializers as s
from . import services
from .models import CartItem, Order, ReturnRequest, Shipment


def _qs():
    return Order.objects.select_related("supplier", "buyer", "buyer_workshop", "repair_order").prefetch_related(
        "items__product__images", "shipments__items__order_item", "history__changed_by", "returns__order_item", "invoices")


class CartView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        return Response(services.cart_summary(request.user))

    def post(self, request):
        product = get_object_or_404(Product, pk=request.data.get("product"))
        services.add_to_cart(request.user, product, int(request.data.get("quantity") or 1))
        return Response(services.cart_summary(request.user), status=status.HTTP_201_CREATED)

    def delete(self, request):
        services.get_cart(request.user).items.all().delete()
        return Response(services.cart_summary(request.user))


class CartItemView(APIView):
    permission_classes = [IsActiveAccount]

    def patch(self, request, item_id):
        item = get_object_or_404(CartItem, pk=item_id, cart__user=request.user)
        qty = int(request.data.get("quantity") or 0)
        if qty <= 0:
            item.delete()
        else:
            item.quantity = qty
            item.save(update_fields=["quantity"])
        return Response(services.cart_summary(request.user))

    def delete(self, request, item_id):
        get_object_or_404(CartItem, pk=item_id, cart__user=request.user).delete()
        return Response(services.cart_summary(request.user))


class CheckoutView(APIView):
    permission_classes = [IsActiveAccount]

    def post(self, request):
        ser = s.CheckoutSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        from apps.workshops.services import get_user_workshop

        workshop = get_user_workshop(request.user) if request.data.get("as_workshop") else None
        repair_order = None
        if d.get("repair_order") and workshop:
            repair_order = get_object_or_404(workshop.repair_orders, pk=d["repair_order"])
        orders = services.checkout(request.user, shipping=d["shipping"], coupon_code=d.get("coupon_code", ""), buyer_workshop=workshop,
                                   note=d.get("note", ""), repair_order=repair_order)
        return Response(s.OrderListSerializer(orders, many=True).data, status=status.HTTP_201_CREATED)


class BuyerOrderViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    filterset_fields = ["status", "payment_status", "supplier", "buyer_workshop"]
    search_fields = ["number", "supplier__company_name"]

    def get_serializer_class(self):
        return s.OrderListSerializer if self.action == "list" else s.OrderSerializer

    def get_queryset(self):
        return _qs().filter(buyer=self.request.user)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        return Response(s.OrderSerializer(services.buyer_cancel(self.get_object(), request.user, request.data.get("reason", ""))).data)

    @action(detail=True, methods=["post"], url_path="confirm-received")
    def confirm_received(self, request, pk=None):
        return Response(s.OrderSerializer(services.confirm_received(self.get_object(), request.user)).data)

    @action(detail=True, methods=["post"])
    def reorder(self, request, pk=None):
        from apps.workshops.services import get_user_workshop

        order = services.reorder(request.user, self.get_object(), get_user_workshop(request.user) if request.data.get("as_workshop") else None)
        return Response(s.OrderSerializer(order).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path="return")
    def request_return(self, request, pk=None):
        rr = services.request_return(self.get_object(), request.user, request.data.get("order_item"), request.data.get("quantity", 1),
                                     request.data.get("reason", ""))
        return Response(s.ReturnSerializer(rr).data, status=status.HTTP_201_CREATED)


class SupplierOrderViewSet(SupplierContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    supplier_permission = "orders.manage"
    filterset_fields = ["status", "payment_status", "source"]
    search_fields = ["number", "buyer__first_name", "buyer__last_name", "buyer_workshop__name"]
    ordering_fields = ["created_at", "total"]

    def get_serializer_class(self):
        return s.OrderListSerializer if self.action == "list" else s.OrderSerializer

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "reveal_phone": True}

    def get_queryset(self):
        return _qs().filter(supplier=self.supplier)

    def _out(self, order):
        return Response(s.OrderSerializer(_qs().get(pk=order.pk), context=self.get_serializer_context()).data)

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        return self._out(services.supplier_transition(self.get_object(), request.data.get("status"), request.user, request.data.get("reason", "")))

    @action(detail=True, methods=["post"])
    def ship(self, request, pk=None):
        ser = s.ShipmentCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.create_shipment(self.get_object(), request.user, **ser.validated_data)
        return self._out(self.get_object())

    @action(detail=True, methods=["post"], url_path=r"shipments/(?P<sid>\d+)/status")
    def shipment_status(self, request, pk=None, sid=None):
        order = self.get_object()
        sh = get_object_or_404(Shipment, pk=sid, order=order)
        new = request.data.get("status")
        if new not in ("in_transit", "delivered", "failed"):
            raise BusinessError("وضعیت نامعتبر است.")
        sh.status = new
        if new == "delivered":
            from django.utils import timezone

            sh.delivered_at = timezone.now()
        sh.save()
        if new == "in_transit" and order.status == Order.Status.SHIPPED:
            services.supplier_transition(order, Order.Status.IN_TRANSIT, request.user)
        if new == "delivered" and not order.shipments.exclude(status="delivered").exists() and all(
                it.shipped_quantity >= it.quantity for it in order.items.all()):
            services.supplier_transition(order, Order.Status.DELIVERED, request.user)
        return self._out(order)

    @action(detail=True, methods=["post"], url_path="cancel-remaining")
    def cancel_remaining(self, request, pk=None):
        return self._out(services.cancel_remaining(self.get_object(), request.user, request.data.get("reason", "عدم موجودی")))

    @action(detail=True, methods=["patch"])
    def note(self, request, pk=None):
        order = self.get_object()
        order.supplier_note = request.data.get("supplier_note", "")[:2000]
        order.save(update_fields=["supplier_note"])
        return self._out(order)


class SupplierReturnViewSet(SupplierContextMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.ReturnSerializer
    supplier_permission = "orders.manage"
    filterset_fields = ["status"]

    def get_queryset(self):
        return ReturnRequest.objects.filter(order__supplier=self.supplier).select_related("order", "order_item", "requested_by")

    @action(detail=True, methods=["post"])
    def process(self, request, pk=None):
        rr = services.process_return(self.get_object(), request.user, request.data.get("action"), request.data.get("note", ""))
        return Response(s.ReturnSerializer(rr).data)


class BuyerReturnViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.ReturnSerializer

    def get_queryset(self):
        return ReturnRequest.objects.filter(requested_by=self.request.user).select_related("order", "order_item", "requested_by")
