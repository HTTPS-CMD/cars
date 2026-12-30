from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from common.audit import log_action
from common.context import SupplierContextMixin
from common.exceptions import BusinessError
from common.geo import bounding_box, haversine_km
from common.permissions import IsActiveAccount

from . import serializers as s
from . import services
from .models import SUPPLIER_PERMISSIONS, SupplierCustomer, SupplierDocument, SupplierPhoto, SupplierProfile, SupplierStaff, SupplierWarehouse


class PublicSupplierViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    serializer_class = s.SupplierPublicSerializer
    lookup_field = "slug"
    lookup_value_regex = "[^/]+"
    search_fields = ["company_name", "description", "city"]

    def get_queryset(self):
        p = self.request.query_params
        qs = SupplierProfile.objects.filter(verification_status="approved").prefetch_related("categories", "brands").annotate(
            products_count=Count("products", filter=Q(products__status="active", products__deleted_at__isnull=True), distinct=True))
        if self.action != "list":
            return qs
        if p.get("city"):
            qs = qs.filter(city=p["city"])
        if p.get("type"):
            qs = qs.filter(business_type=p["type"])
        if p.get("category"):
            qs = qs.filter(categories__id=p["category"])
        if p.get("brand"):
            qs = qs.filter(brands__id=p["brand"])
        if p.get("region"):
            qs = qs.filter(service_regions__contains=[p["region"]])
        return qs.distinct()

    def list(self, request, *args, **kwargs):
        lat, lng = request.query_params.get("lat"), request.query_params.get("lng")
        if lat and lng:
            lat, lng, radius = float(lat), float(lng), float(request.query_params.get("radius_km", 100))
            a, b, c, d = bounding_box(lat, lng, radius)
            items = list(self.filter_queryset(self.get_queryset()).filter(lat__range=(a, b), lng__range=(c, d)))
            for x in items:
                x.distance_km = round(haversine_km(lat, lng, x.lat, x.lng), 1)
            items = sorted([x for x in items if x.distance_km <= radius], key=lambda x: x.distance_km)
            page = self.paginate_queryset(items)
            data = self.get_serializer(page, many=True).data
            for row, obj in zip(data, page):
                row["distance_km"] = obj.distance_km
            return self.get_paginated_response(data)
        return super().list(request, *args, **kwargs)


class MySupplierView(SupplierContextMixin, generics.RetrieveUpdateAPIView):
    permission_classes = [IsActiveAccount]
    serializer_class = s.SupplierProfileSerializer
    supplier_permission = {"put": "profile.manage", "patch": "profile.manage"}

    def get_object(self):
        return self.supplier

    def perform_update(self, serializer):
        obj = serializer.save()
        log_action(self.request.user, "supplier.profile_updated", obj, {"fields": [k for k in self.request.data.keys() if k != "iban"]})


class SupplierScopedViewSet(SupplierContextMixin, viewsets.ModelViewSet):
    permission_classes = [IsActiveAccount]
    model = None

    def get_queryset(self):
        return self.model.objects.filter(supplier=self.supplier)

    def perform_create(self, serializer):
        serializer.save(supplier=self.supplier)


class WarehouseViewSet(SupplierScopedViewSet):
    model = SupplierWarehouse
    serializer_class = s.WarehouseSerializer
    supplier_permission = {"list": None, "retrieve": None, "*": "inventory.manage"}
    pagination_class = None

    def perform_create(self, serializer):
        if SupplierWarehouse.all_objects.filter(supplier=self.supplier, code=serializer.validated_data["code"]).exists():
            raise BusinessError("کد انبار تکراری است.")
        serializer.save(supplier=self.supplier)

    def perform_destroy(self, instance):
        if instance.is_main:
            raise BusinessError("انبار اصلی قابل حذف نیست.")
        if instance.inventories.filter(Q(quantity__gt=0) | Q(reserved__gt=0)).exists():
            raise BusinessError("انبار دارای موجودی است؛ ابتدا کالاها را منتقل کنید.")
        instance.delete()


class StaffViewSet(SupplierScopedViewSet):
    model = SupplierStaff
    serializer_class = s.StaffSerializer
    supplier_permission = {"list": None, "*": "staff.manage"}

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "reveal_phone": True}

    def get_queryset(self):
        return super().get_queryset().select_related("user")

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if not d.get("phone"):
            raise ValidationError({"phone": "شماره موبایل الزامی است."})
        staff = services.add_staff(request.user, self.supplier, phone=d["phone"], first_name=d.get("first_name", ""), last_name=d.get("last_name", ""),
                                   role=d.get("role", "sales_rep"), permissions=d.get("permissions"), warehouse=d.get("warehouse"))
        return Response(s.StaffSerializer(staff, context={"reveal_phone": True}).data, status=status.HTTP_201_CREATED)

    def perform_destroy(self, instance):
        if instance.user_id == self.supplier.owner_id:
            raise BusinessError("مالک قابل حذف نیست.")
        instance.is_active = False
        instance.save(update_fields=["is_active"])


class CustomerViewSet(SupplierScopedViewSet):
    model = SupplierCustomer
    serializer_class = s.SupplierCustomerSerializer
    supplier_permission = "customers.manage"
    filterset_fields = ["is_vip"]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "reveal_phone": True}

    def get_queryset(self):
        return super().get_queryset().select_related("buyer", "workshop").annotate(
            orders_count=Count("buyer__orders", filter=Q(buyer__orders__supplier=self.supplier), distinct=True),
            total_spent=Sum("buyer__orders__total", filter=Q(buyer__orders__supplier=self.supplier, buyer__orders__status="delivered")))

    def perform_create(self, serializer):
        from apps.accounts.models import User
        from common.validators import normalize_phone

        phone = serializer.validated_data.pop("buyer_phone", "")
        buyer = get_object_or_404(User, phone=normalize_phone(phone))
        if SupplierCustomer.objects.filter(supplier=self.supplier, buyer=buyer).exists():
            raise BusinessError("این مشتری قبلاً ثبت شده است.")
        from apps.workshops.services import get_user_workshop

        serializer.save(supplier=self.supplier, buyer=buyer, workshop=get_user_workshop(buyer))

    @action(detail=False, methods=["get"])
    def buyers(self, request):
        """All buyers who ordered from this supplier (to promote to VIP)."""
        from apps.accounts.models import User

        rows = User.objects.filter(orders__supplier=self.supplier).distinct().annotate(
            orders_count=Count("orders", filter=Q(orders__supplier=self.supplier)),
            total=Sum("orders__total", filter=Q(orders__supplier=self.supplier, orders__status="delivered")))
        return Response([{"id": u.id, "full_name": u.full_name, "phone": u.phone, "orders_count": u.orders_count, "total": u.total or 0} for u in rows[:200]])


class DocumentViewSet(SupplierScopedViewSet):
    model = SupplierDocument
    serializer_class = s.DocumentSerializer
    supplier_permission = "profile.manage"
    pagination_class = None
    http_method_names = ["get", "post", "delete"]

    def perform_create(self, serializer):
        serializer.save(supplier=self.supplier)
        if self.supplier.verification_status in ("needs_documents", "rejected", "draft"):
            self.supplier.verification_status = "pending"
            self.supplier.save(update_fields=["verification_status"])


class PhotoViewSet(SupplierScopedViewSet):
    model = SupplierPhoto
    serializer_class = s.PhotoSerializer
    supplier_permission = "profile.manage"
    pagination_class = None


class DashboardView(SupplierContextMixin, APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        from apps.analytics.services import supplier_dashboard

        return Response(supplier_dashboard(self.supplier))


class FinancialsView(SupplierContextMixin, APIView):
    permission_classes = [IsActiveAccount]
    supplier_permission = "finance.view"

    def get(self, request):
        from apps.analytics.services import supplier_financials

        p = request.query_params
        return Response(supplier_financials(self.supplier, parse_date(p.get("date_from") or "") or None, parse_date(p.get("date_to") or "") or None))


class PermissionsView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        sp = services.get_user_supplier(request.user)
        return Response({"available": [{"code": c, "label": lbl} for c, lbl in SUPPLIER_PERMISSIONS],
                         "mine": sorted(services.supplier_permissions(request.user, sp)) if sp else []})


class AccountingExportView(SupplierContextMixin, APIView):
    """Accounting integration adapter: exports invoices/payments in a neutral CSV layout for external accounting software."""

    permission_classes = [IsActiveAccount]
    supplier_permission = "finance.view"

    def get(self, request):
        import csv

        from django.http import HttpResponse

        from apps.finance.models import Invoice

        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = 'attachment; filename="cars-accounting-export.csv"'
        resp.write("﻿")
        w = csv.writer(resp)
        w.writerow(["invoice_number", "issued_at", "customer", "subtotal", "discount", "shipping", "tax", "total", "paid", "status"])
        for inv in Invoice.objects.filter(issuer_supplier=self.supplier).select_related("customer").order_by("issued_at"):
            w.writerow([inv.number, inv.issued_at.isoformat() if inv.issued_at else "", inv.customer.full_name, inv.subtotal, inv.discount, inv.shipping,
                        inv.tax, inv.total, inv.paid_amount, inv.status])
        return resp
