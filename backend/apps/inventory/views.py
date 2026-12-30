from django.db.models import F, Sum
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.catalog.models import Product
from apps.suppliers.models import SupplierWarehouse
from common.context import SupplierContextMixin, WorkshopContextMixin
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from . import serializers as s
from . import services
from .models import Inventory, StockMovement, WorkshopStockItem, WorkshopStockMovement


class SupplierInventoryViewSet(SupplierContextMixin, mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.InventorySerializer
    supplier_permission = {"list": None, "*": "inventory.manage"}
    filterset_fields = ["warehouse", "product"]
    search_fields = ["product__name", "product__sku"]
    http_method_names = ["get", "post", "patch"]

    def get_queryset(self):
        qs = Inventory.objects.filter(product__supplier=self.supplier).select_related("product", "warehouse")
        if self.request.query_params.get("low") == "1":
            qs = qs.filter(quantity__lte=F("low_stock_threshold") + F("reserved"))
        return qs

    def _resolve(self, d):
        product = get_object_or_404(Product, pk=d["product"], supplier=self.supplier)
        warehouse = get_object_or_404(SupplierWarehouse, pk=d["warehouse"], supplier=self.supplier)
        return product, warehouse

    @action(detail=False, methods=["post"])
    def receive(self, request):
        ser = s.StockOperationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        p, w = self._resolve(ser.validated_data)
        mv = services.receive(p, w, ser.validated_data["quantity"], ser.validated_data.get("unit_cost", 0), request.user,
                              ser.validated_data.get("reference", ""), ser.validated_data.get("note", ""))
        return Response(s.MovementSerializer(mv).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def issue(self, request):
        ser = s.StockOperationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        p, w = self._resolve(ser.validated_data)
        mv = services.issue(p, w, ser.validated_data["quantity"], request.user, ser.validated_data.get("note", ""))
        return Response(s.MovementSerializer(mv).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def adjust(self, request):
        ser = s.StockOperationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        p, w = self._resolve(ser.validated_data)
        mv = services.adjust(p, w, ser.validated_data["quantity"], request.user, ser.validated_data.get("note", ""))
        return Response(s.MovementSerializer(mv).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def transfer(self, request):
        ser = s.StockOperationSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        p, w = self._resolve(ser.validated_data)
        if not ser.validated_data.get("to_warehouse"):
            raise BusinessError("انبار مقصد را انتخاب کنید.")
        to = get_object_or_404(SupplierWarehouse, pk=ser.validated_data["to_warehouse"], supplier=self.supplier)
        mv = services.transfer(p, w, to, ser.validated_data["quantity"], request.user, ser.validated_data.get("note", ""))
        return Response(s.MovementSerializer(mv).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def valuation(self, request):
        qs = Inventory.objects.filter(product__supplier=self.supplier)
        rows = qs.values(name=F("warehouse__name")).annotate(units=Sum("quantity"), reserved=Sum("reserved"), value=Sum(F("quantity") * F("avg_cost")))
        return Response({"warehouses": list(rows), "total_value": sum(r["value"] or 0 for r in rows), "total_units": sum(r["units"] or 0 for r in rows)})


class SupplierMovementViewSet(SupplierContextMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.MovementSerializer
    filterset_fields = ["kind", "inventory__warehouse", "inventory__product"]
    search_fields = ["reference", "note", "inventory__product__name"]

    def get_queryset(self):
        return StockMovement.objects.filter(inventory__product__supplier=self.supplier).select_related("inventory__product", "inventory__warehouse", "created_by")


class WorkshopStockViewSet(WorkshopContextMixin, viewsets.ModelViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.WorkshopStockSerializer
    workshop_permission = {"list": None, "retrieve": None, "*": "inventory.manage"}
    filterset_fields = ["branch", "supplier", "is_active"]
    search_fields = ["name", "sku", "brand"]

    def get_queryset(self):
        qs = WorkshopStockItem.objects.filter(workshop=self.workshop).select_related("branch", "supplier")
        if self.request.query_params.get("low") == "1":
            qs = qs.filter(quantity__lte=F("min_quantity"))
        return qs

    def perform_create(self, serializer):
        branch = serializer.validated_data.get("branch")
        if branch and branch.workshop_id != self.workshop.id:
            raise BusinessError("شعبه نامعتبر است.")
        item = serializer.save(workshop=self.workshop, branch=branch or self.workshop.main_branch)
        qty = self.request.data.get("initial_quantity")
        if qty and float(qty) > 0:
            services.ws_receive(item, qty, int(self.request.data.get("unit_cost") or 0), self.request.user, "موجودی اولیه")

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])

    def _op(self, request, fn, *args):
        item = self.get_object()
        mv = fn(item, *args)
        return Response(s.WorkshopMovementSerializer(mv).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def receive(self, request, pk=None):
        return self._op(request, services.ws_receive, request.data.get("quantity"), int(request.data.get("unit_cost") or 0), request.user,
                        request.data.get("note", ""))

    @action(detail=True, methods=["post"])
    def issue(self, request, pk=None):
        return self._op(request, services.ws_issue, request.data.get("quantity"), request.user, request.data.get("note", ""))

    @action(detail=True, methods=["post"])
    def adjust(self, request, pk=None):
        return self._op(request, services.ws_adjust, request.data.get("quantity"), request.user, request.data.get("note", ""))

    @action(detail=True, methods=["post"])
    def transfer(self, request, pk=None):
        branch = get_object_or_404(self.workshop.branches, pk=request.data.get("to_branch"))
        return self._op(request, services.ws_transfer, branch, request.data.get("quantity"), request.user, request.data.get("note", ""))

    @action(detail=False, methods=["get"])
    def movements(self, request):
        qs = WorkshopStockMovement.objects.filter(item__workshop=self.workshop).select_related("item", "repair_order", "purchase_order")
        if request.query_params.get("item"):
            qs = qs.filter(item_id=request.query_params["item"])
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(s.WorkshopMovementSerializer(page, many=True).data)

    @action(detail=False, methods=["get"])
    def valuation(self, request):
        items = WorkshopStockItem.objects.filter(workshop=self.workshop, is_active=True)
        total = sum(int(i.quantity * i.avg_cost) for i in items)
        return Response({"total_value": total, "items": items.count(), "low_stock": items.filter(quantity__lte=F("min_quantity")).count()})
