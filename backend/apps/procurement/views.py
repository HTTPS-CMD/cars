from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.catalog.models import Product, ProductCategory
from apps.vehicles.models import VehicleBrand, VehicleModel
from common.context import SupplierContextMixin, WorkshopContextMixin
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from . import serializers as s
from . import services
from .models import RFQ, PurchaseRequest, RFQRecipient, SupplierQuotation


class PurchaseRequestViewSet(WorkshopContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.PurchaseRequestSerializer
    workshop_permission = "procurement.manage"
    filterset_fields = ["status", "repair_order"]

    def get_queryset(self):
        return PurchaseRequest.objects.filter(workshop=self.workshop).select_related("repair_order", "requested_by").prefetch_related("items")

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        pr = self.get_object()
        pr.status = PurchaseRequest.Status.CANCELLED
        pr.save(update_fields=["status"])
        return Response(self.get_serializer(pr).data)

    @action(detail=True, methods=["post"], url_path="to-cart")
    def to_cart(self, request, pk=None):
        from apps.orders.services import add_to_cart

        pr = self.get_object()
        added = 0
        for it in pr.items.filter(product__isnull=False).select_related("product"):
            add_to_cart(request.user, it.product, it.quantity)
            added += 1
        if not added:
            raise BusinessError("هیچ کالای مشخصی در این درخواست نیست؛ استعلام قیمت ارسال کنید.")
        return Response({"added": added})


class WorkshopRFQViewSet(WorkshopContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.RFQSerializer
    workshop_permission = "procurement.manage"
    filterset_fields = ["status"]
    search_fields = ["number", "title"]

    def get_queryset(self):
        return RFQ.objects.filter(workshop=self.workshop).select_related("workshop", "vehicle_brand", "vehicle_model").prefetch_related("items")

    def create(self, request, *args, **kwargs):
        ser = s.RFQCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        items = []
        for it in d.pop("items"):
            items.append({**it, "product": get_object_or_404(Product, pk=it["product"]) if it.get("product") else None,
                          "category": get_object_or_404(ProductCategory, pk=it["category"]) if it.get("category") else None})
        pr = get_object_or_404(PurchaseRequest, pk=d.pop("purchase_request"), workshop=self.workshop) if d.get("purchase_request") else None
        d.pop("purchase_request", None)
        brand = get_object_or_404(VehicleBrand, pk=d.pop("vehicle_brand")) if d.get("vehicle_brand") else None
        d.pop("vehicle_brand", None)
        model = get_object_or_404(VehicleModel, pk=d.pop("vehicle_model")) if d.get("vehicle_model") else None
        d.pop("vehicle_model", None)
        rfq = services.create_rfq(self.workshop, request.user, items=items, purchase_request=pr, vehicle_brand=brand, vehicle_model=model, **d)
        return Response(s.RFQSerializer(rfq).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def quotations(self, request, pk=None):
        rfq = self.get_object()
        qs = rfq.quotations.select_related("supplier", "order").prefetch_related("items__rfq_item", "items__product", "messages__sender")
        return Response({"comparison": services.compare_quotations(rfq), "quotations": s.QuotationSerializer(qs, many=True).data})

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        rfq = self.get_object()
        if rfq.status != RFQ.Status.OPEN:
            raise BusinessError("فقط استعلام باز قابل لغو است.")
        rfq.status = RFQ.Status.CANCELLED
        rfq.save(update_fields=["status"])
        return Response(self.get_serializer(rfq).data)

    def _quotation(self, pk, qid):
        return get_object_or_404(SupplierQuotation, pk=qid, rfq=self.get_object())

    @action(detail=True, methods=["post"], url_path=r"quotations/(?P<qid>\d+)/accept")
    def accept(self, request, pk=None, qid=None):
        from apps.orders.serializers import OrderSerializer

        order = services.accept_quotation(self._quotation(pk, qid), request.user, request.data.get("shipping"))
        return Response(OrderSerializer(order, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], url_path=r"quotations/(?P<qid>\d+)/reject")
    def reject(self, request, pk=None, qid=None):
        return Response(s.QuotationSerializer(services.reject_quotation(self._quotation(pk, qid), request.user, request.data.get("reason", ""))).data)

    @action(detail=True, methods=["post"], url_path=r"quotations/(?P<qid>\d+)/counter")
    def counter(self, request, pk=None, qid=None):
        services.counter_offer(self._quotation(pk, qid), request.user, int(request.data.get("proposed_total") or 0), request.data.get("message", ""))
        return Response(s.QuotationSerializer(self._quotation(pk, qid)).data)

    @action(detail=True, methods=["post"], url_path=r"quotations/(?P<qid>\d+)/message")
    def message(self, request, pk=None, qid=None):
        msg = services.negotiation_message(self._quotation(pk, qid), request.user, request.data.get("body", ""))
        return Response(s.MessageSerializer(msg).data, status=status.HTTP_201_CREATED)


class SupplierRFQViewSet(SupplierContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.RFQSerializer
    supplier_permission = "rfq.manage"
    filterset_fields = ["status"]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "supplier": self.supplier}

    def get_queryset(self):
        qs = RFQ.objects.filter(recipients__supplier=self.supplier, recipients__declined=False).select_related("workshop", "vehicle_brand", "vehicle_model").prefetch_related("items")
        if self.request.query_params.get("open") == "1":
            qs = qs.filter(status=RFQ.Status.OPEN, response_deadline__gt=timezone.now())
        return qs.distinct()

    def retrieve(self, request, *args, **kwargs):
        rfq = self.get_object()
        RFQRecipient.objects.filter(rfq=rfq, supplier=self.supplier, viewed_at__isnull=True).update(viewed_at=timezone.now())
        return Response(self.get_serializer(rfq).data)

    @action(detail=True, methods=["post"])
    def quote(self, request, pk=None):
        ser = s.QuoteSubmitSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        items = [{**it, "product": get_object_or_404(Product, pk=it["product"], supplier=self.supplier) if it.get("product") else None}
                 for it in d.pop("items")]
        q = services.submit_quotation(self.supplier, request.user, self.get_object(), items=items, **d)
        return Response(s.QuotationSerializer(q).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def decline(self, request, pk=None):
        RFQRecipient.objects.filter(rfq=self.get_object(), supplier=self.supplier).update(declined=True)
        return Response({"declined": True})


class SupplierQuotationViewSet(SupplierContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.QuotationSerializer
    supplier_permission = "rfq.manage"
    filterset_fields = ["status"]

    def get_queryset(self):
        return SupplierQuotation.objects.filter(supplier=self.supplier).select_related("rfq", "supplier", "order").prefetch_related(
            "items__rfq_item", "items__product", "messages__sender")

    @action(detail=True, methods=["post"])
    def withdraw(self, request, pk=None):
        q = self.get_object()
        if q.status not in (SupplierQuotation.Status.SUBMITTED, SupplierQuotation.Status.COUNTERED):
            raise BusinessError("این پیشنهاد قابل پس‌گرفتن نیست.")
        q.status = SupplierQuotation.Status.WITHDRAWN
        q.save(update_fields=["status"])
        return Response(self.get_serializer(q).data)

    @action(detail=True, methods=["post"], url_path="accept-counter")
    def accept_counter(self, request, pk=None):
        return Response(self.get_serializer(services.supplier_accept_counter(self.get_object(), request.user)).data)

    @action(detail=True, methods=["post"])
    def message(self, request, pk=None):
        msg = services.negotiation_message(self.get_object(), request.user, request.data.get("body", ""), request.data.get("proposed_total", 0))
        return Response(s.MessageSerializer(msg).data, status=status.HTTP_201_CREATED)
