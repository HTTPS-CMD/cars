import io

from django.contrib.postgres.search import TrigramSimilarity
from django.db import transaction
from django.db.models import Count, F, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.vehicles.models import Vehicle
from common.audit import log_action
from common.context import SupplierContextMixin
from common.exceptions import BusinessError
from common.numbering import unique_slug
from common.permissions import IsActiveAccount, ReadOnlyOrAdmin

from . import serializers as s
from .models import CustomerPrice, Product, ProductBrand, ProductCategory, ProductCompatibility, ProductImage, ProductReport, ProductVariant
from .services import compatibility_check, compatibility_q_for_vehicle, marketplace_queryset, quote


class _AdminWritable(viewsets.ModelViewSet):
    pagination_class = None

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated(), ReadOnlyOrAdmin()]

    def perform_create(self, serializer):
        name = serializer.validated_data["name"]
        obj = serializer.save(slug=serializer.validated_data.get("slug") or unique_slug(serializer.Meta.model, name))
        log_action(self.request.user, f"{obj._meta.model_name}.created", obj)

    def perform_update(self, serializer):
        log_action(self.request.user, f"{serializer.instance._meta.model_name}.updated", serializer.save())

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


class CategoryViewSet(_AdminWritable):
    serializer_class = s.CategorySerializer

    def get_queryset(self):
        qs = ProductCategory.objects.select_related("parent").annotate(
            products_count=Count("products", filter=Q(products__status="active", products__deleted_at__isnull=True)))
        return qs if self.request.query_params.get("all") else qs.filter(is_active=True)


class BrandViewSet(_AdminWritable):
    serializer_class = s.BrandSerializer
    search_fields = ["name", "name_en"]

    def get_queryset(self):
        qs = ProductBrand.objects.annotate(products_count=Count("products", filter=Q(products__status="active")))
        return qs if self.request.query_params.get("all") else qs.filter(is_active=True)


def apply_product_filters(qs, params, user=None):
    term = (params.get("q") or "").strip()
    if term:
        qs = qs.annotate(sim=TrigramSimilarity("name", term)).filter(
            Q(name__icontains=term) | Q(sim__gt=0.2) | Q(sku__iexact=term) | Q(oem_code__iexact=term) | Q(manufacturer_part_number__iexact=term)
            | Q(oem_numbers__number__iexact=term) | Q(brand__name__icontains=term) | Q(description__icontains=term))
    if params.get("category"):
        cat = params["category"]
        qs = qs.filter(Q(category_id=cat) | Q(category__parent_id=cat))
    if params.get("brand"):
        qs = qs.filter(brand_id__in=params["brand"].split(","))
    if params.get("supplier"):
        qs = qs.filter(supplier_id=params["supplier"])
    if params.get("condition"):
        qs = qs.filter(condition=params["condition"])
    if params.get("min_price"):
        qs = qs.filter(base_price__gte=int(params["min_price"]))
    if params.get("max_price"):
        qs = qs.filter(base_price__lte=int(params["max_price"]))
    if params.get("oem"):
        code = params["oem"].strip()
        qs = qs.filter(Q(oem_code__iexact=code) | Q(manufacturer_part_number__iexact=code) | Q(oem_numbers__number__iexact=code))
    if params.get("vehicle") and user and user.is_authenticated:
        v = Vehicle.objects.filter(pk=params["vehicle"]).filter(owner=user).first()
        if v is None:
            from apps.vehicles.services import user_can_view_vehicle

            v = Vehicle.objects.filter(pk=params["vehicle"]).first()
            if v and not user_can_view_vehicle(user, v):
                v = None
        if v:
            qs = qs.filter(compatibility_q_for_vehicle(v))
    elif params.get("vehicle_brand"):
        qs = qs.filter(compatibility_q_for_vehicle(brand_id=params["vehicle_brand"], model_id=params.get("vehicle_model"),
                                                   year=int(params["vehicle_year"]) if params.get("vehicle_year") else None))
    if params.get("in_stock") in ("1", "true"):
        qs = qs.annotate(avail=Sum(F("inventories__quantity") - F("inventories__reserved"))).filter(avail__gt=0)
    if params.get("city"):
        qs = qs.filter(Q(inventories__warehouse__city=params["city"]) | Q(supplier__city=params["city"]))
    if params.get("featured") in ("1", "true"):
        qs = qs.filter(is_featured=True)
    qs = qs.distinct()
    ordering = params.get("ordering")
    mapping = {"price": "base_price", "-price": "-base_price", "newest": "-created_at", "popular": "-sales_count", "rating": "-rating_avg"}
    if ordering in mapping:
        qs = qs.order_by(mapping[ordering])
    elif term:
        qs = qs.order_by("-sim", "-is_featured")
    return qs


class MarketplaceViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]

    def get_serializer_class(self):
        return s.ProductDetailSerializer if self.action == "retrieve" else s.ProductListSerializer

    def get_queryset(self):
        qs = marketplace_queryset().select_related("supplier", "brand", "category").prefetch_related("images", "inventories", "price_tiers")
        if self.action == "list":
            qs = apply_product_filters(qs, self.request.query_params, self.request.user)
            if self.request.user.is_authenticated and self.request.query_params.get("q"):
                from apps.search.models import SearchQuery

                SearchQuery.objects.create(user=self.request.user, query=self.request.query_params["q"][:120], scope="products")
        return qs

    @action(detail=True, methods=["get"])
    def quote(self, request, pk=None):
        product = self.get_object()
        qty = int(request.query_params.get("quantity", product.min_order_qty))
        q = quote(product, qty, request.user if request.user.is_authenticated else None)
        return Response({"quantity": qty, "unit_price": q.unit_price, "total": q.unit_price * qty, "source": q.source, "list_price": q.list_price,
                         "savings": q.savings * qty, "vip_discount_bp": q.vip_discount_bp})

    @action(detail=True, methods=["get"], permission_classes=[IsActiveAccount])
    def compatibility(self, request, pk=None):
        from apps.vehicles.services import user_can_view_vehicle

        vehicle = get_object_or_404(Vehicle, pk=request.query_params.get("vehicle"))
        if not user_can_view_vehicle(request.user, vehicle):
            raise BusinessError("دسترسی به خودرو مجاز نیست.", status_code=403)
        return Response(compatibility_check(self.get_object(), vehicle))

    @action(detail=True, methods=["get"])
    def alternatives(self, request, pk=None):
        """Same part from other suppliers (OEM / MPN cross reference) for price comparison."""
        product = self.get_object()
        codes = {c for c in [product.oem_code, product.manufacturer_part_number] if c} | set(product.oem_numbers.values_list("number", flat=True))
        if not codes:
            return Response([])
        q = Q()
        for c in codes:
            q |= Q(oem_code__iexact=c) | Q(manufacturer_part_number__iexact=c) | Q(oem_numbers__number__iexact=c)
        qs = marketplace_queryset().filter(q).exclude(pk=product.pk).select_related("supplier", "brand", "category").prefetch_related(
            "images", "inventories", "price_tiers").distinct()[:20]
        return Response(s.ProductListSerializer(qs, many=True, context={"request": request}).data)

    @action(detail=False, methods=["get"])
    def compare(self, request):
        ids = [int(i) for i in request.query_params.get("ids", "").split(",") if i.isdigit()][:6]
        qs = self.get_queryset().filter(pk__in=ids)
        qty = int(request.query_params.get("quantity", 1))
        rows = []
        for p in qs:
            try:
                qt = quote(p, max(qty, p.min_order_qty), request.user if request.user.is_authenticated else None)
                unit = qt.unit_price
            except BusinessError:
                unit = None
            data = s.ProductListSerializer(p, context={"request": request}).data
            data["quote"] = {"quantity": max(qty, p.min_order_qty), "unit_price": unit, "total": unit * max(qty, p.min_order_qty) if unit else None}
            data["shipping_info"] = p.shipping_info
            data["warranty_terms"] = p.warranty_terms
            rows.append(data)
        return Response(rows)

    @action(detail=True, methods=["post"], permission_classes=[IsActiveAccount])
    def report(self, request, pk=None):
        ser = s.ReportSerializer(data={**request.data, "product": pk})
        ser.is_valid(raise_exception=True)
        ser.save(reporter=request.user)
        return Response(ser.data, status=status.HTTP_201_CREATED)


class SupplierProductViewSet(SupplierContextMixin, viewsets.ModelViewSet):
    permission_classes = [IsActiveAccount]
    supplier_permission = {"list": None, "retrieve": None, "export": None, "*": "products.manage"}
    filterset_fields = ["status", "category", "brand", "is_featured"]
    search_fields = ["name", "sku", "oem_code", "manufacturer_part_number", "barcode"]
    ordering_fields = ["created_at", "base_price", "sales_count", "name"]

    def get_queryset(self):
        qs = Product.objects.filter(supplier=self.supplier).select_related("brand", "category", "supplier").prefetch_related(
            "images", "inventories", "price_tiers", "specifications", "oem_numbers", "compatibilities", "variants")
        stock = self.request.query_params.get("stock")
        if stock == "out":
            qs = qs.annotate(av=Sum(F("inventories__quantity") - F("inventories__reserved"))).filter(Q(av__lte=0) | Q(av__isnull=True))
        elif stock == "low":
            qs = qs.filter(inventories__quantity__lte=F("inventories__low_stock_threshold") + F("inventories__reserved")).distinct()
        return qs

    def get_serializer_class(self):
        if self.action in ("create", "update", "partial_update"):
            return s.ProductWriteSerializer
        return s.ProductDetailSerializer if self.action == "retrieve" else s.ProductListSerializer

    def _check_limit(self):
        from apps.subscriptions.services import active_plan_for

        plan = active_plan_for(supplier=self.supplier)
        limit = plan.max_products if plan else 200
        if Product.objects.filter(supplier=self.supplier).count() >= limit:
            raise BusinessError(f"طرح فعلی شما حداکثر {limit} کالا را پشتیبانی می‌کند. برای افزودن کالا اشتراک را ارتقا دهید.", code="plan_limit")

    def perform_create(self, serializer):
        self._check_limit()
        sku = serializer.validated_data["sku"]
        if Product.objects.filter(supplier=self.supplier, sku=sku).exists():
            raise BusinessError("کد SKU تکراری است.", code="duplicate_sku")
        product = serializer.save(supplier=self.supplier, slug=unique_slug(Product, serializer.validated_data["name"]))
        log_action(self.request.user, "product.created", product)

    def perform_update(self, serializer):
        sku = serializer.validated_data.get("sku")
        if sku and Product.objects.filter(supplier=self.supplier, sku=sku).exclude(pk=serializer.instance.pk).exists():
            raise BusinessError("کد SKU تکراری است.", code="duplicate_sku")
        product = serializer.save()
        log_action(self.request.user, "product.updated", product, {"fields": list(self.request.data.keys())})

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        self.perform_create(ser)
        return Response(s.ProductDetailSerializer(ser.instance, context={"request": request}).data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        ser = self.get_serializer(self.get_object(), data=request.data, partial=partial)
        ser.is_valid(raise_exception=True)
        self.perform_update(ser)
        return Response(s.ProductDetailSerializer(Product.objects.get(pk=ser.instance.pk), context={"request": request}).data)

    def perform_destroy(self, instance):
        if instance.order_items.exclude(order__status__in=["delivered", "cancelled", "returned", "refunded"]).exists():
            raise BusinessError("این کالا در سفارش فعال وجود دارد؛ آن را غیرفعال کنید.")
        instance.status = Product.Status.INACTIVE
        instance.save(update_fields=["status"])
        instance.delete()

    @action(detail=True, methods=["post"])
    def deactivate(self, request, pk=None):
        p = self.get_object()
        if p.status in (Product.Status.REJECTED, Product.Status.PENDING_REVIEW):
            raise BusinessError("وضعیت این کالا توسط مدیریت تعیین می‌شود.")
        p.status = Product.Status.INACTIVE if p.status == Product.Status.ACTIVE else Product.Status.ACTIVE
        p.save(update_fields=["status"])
        log_action(request.user, "product.status_toggled", p, {"status": p.status})
        return Response({"status": p.status})

    @action(detail=True, methods=["post"])
    @transaction.atomic
    def duplicate(self, request, pk=None):
        self._check_limit()
        src = self.get_object()
        clone = Product.objects.get(pk=src.pk)
        clone.pk = None
        clone.id = None
        clone.name = f"{src.name} (کپی)"
        clone.slug = unique_slug(Product, clone.name)
        base_sku, i = f"{src.sku}-C", 1
        sku = base_sku
        while Product.all_objects.filter(supplier=self.supplier, sku=sku).exists():
            i += 1
            sku = f"{base_sku}{i}"
        clone.sku, clone.status, clone.sales_count, clone.rating_avg, clone.rating_count = sku, Product.Status.DRAFT, 0, 0, 0
        clone.save()
        for t in src.price_tiers.all():
            t.pk = None
            t.product = clone
            t.save()
        for sp in src.specifications.all():
            sp.pk = None
            sp.product = clone
            sp.save()
        for c in src.compatibilities.all():
            c.pk = None
            c.product = clone
            c.save()
        for o in src.oem_numbers.all():
            o.pk = None
            o.product = clone
            o.save()
        return Response(s.ProductDetailSerializer(clone, context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"])
    def compatibilities(self, request, pk=None):
        product = self.get_object()
        if request.method == "POST":
            ser = s.CompatibilitySerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            ser.save(product=product, source=ProductCompatibility.Source.SUPPLIER)
            return Response(ser.data, status=status.HTTP_201_CREATED)
        return Response(s.CompatibilitySerializer(product.compatibilities.select_related("brand", "model", "generation", "trim", "engine"), many=True).data)

    @action(detail=True, methods=["delete"], url_path=r"compatibilities/(?P<cid>\d+)")
    def delete_compatibility(self, request, pk=None, cid=None):
        get_object_or_404(ProductCompatibility, pk=cid, product=self.get_object()).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def images(self, request, pk=None):
        product = self.get_object()
        ser = s.ImageSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        if ser.validated_data.get("is_primary") or not product.images.exists():
            product.images.update(is_primary=False)
            ser.validated_data["is_primary"] = True
        ser.save(product=product)
        return Response(ser.data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete", "patch"], url_path=r"images/(?P<image_id>\d+)")
    def image(self, request, pk=None, image_id=None):
        product = self.get_object()
        img = get_object_or_404(ProductImage, pk=image_id, product=product)
        if request.method == "DELETE":
            img.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        product.images.update(is_primary=False)
        img.is_primary = True
        img.save(update_fields=["is_primary"])
        return Response(s.ImageSerializer(img).data)

    @action(detail=True, methods=["get", "post"])
    def variants(self, request, pk=None):
        product = self.get_object()
        if request.method == "POST":
            ser = s.VariantSerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            if ProductVariant.objects.filter(product=product, sku=ser.validated_data["sku"]).exists():
                raise BusinessError("SKU تنوع تکراری است.")
            ser.save(product=product)
            return Response(ser.data, status=status.HTTP_201_CREATED)
        return Response(s.VariantSerializer(product.variants.all(), many=True).data)

    @action(detail=True, methods=["delete"], url_path=r"variants/(?P<vid>\d+)")
    def delete_variant(self, request, pk=None, vid=None):
        get_object_or_404(ProductVariant, pk=vid, product=self.get_object()).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=False, methods=["get"])
    def export(self, request):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.title = "products"
        ws.sheet_view.rightToLeft = True
        ws.append(IMPORT_COLUMNS + ["stock"])
        for p in self.get_queryset():
            stock = sum(max(i.quantity - i.reserved, 0) for i in p.inventories.all())
            ws.append([p.sku, p.name, p.category.name, p.brand.name if p.brand else "", p.manufacturer_part_number, p.oem_code, p.barcode, p.base_price,
                       p.min_order_qty, p.warranty_months, p.condition, p.country_of_origin, p.description, p.status, stock])
        buf = io.BytesIO()
        wb.save(buf)
        resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = 'attachment; filename="cars-products.xlsx"'
        return resp

    @action(detail=False, methods=["get"], url_path="import-template")
    def import_template(self, request):
        from openpyxl import Workbook

        wb = Workbook()
        ws = wb.active
        ws.sheet_view.rightToLeft = True
        ws.append(IMPORT_COLUMNS + ["initial_stock"])
        buf = io.BytesIO()
        wb.save(buf)
        resp = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        resp["Content-Disposition"] = 'attachment; filename="cars-import-template.xlsx"'
        return resp

    @action(detail=False, methods=["post"], url_path="import")
    def bulk_import(self, request):
        upload = request.FILES.get("file")
        if not upload:
            raise BusinessError("فایل اکسل ارسال نشده است.")
        if upload.size > 5 * 1024 * 1024 or not upload.name.lower().endswith(".xlsx"):
            raise BusinessError("فقط فایل xlsx تا حجم ۵ مگابایت پذیرفته می‌شود.")
        result = import_products(self.supplier, upload, request.user, dry_run=request.data.get("dry_run") in ("1", "true", True))
        return Response(result)


IMPORT_COLUMNS = ["sku", "name", "category", "brand", "manufacturer_part_number", "oem_code", "barcode", "base_price", "min_order_qty", "warranty_months",
                  "condition", "country_of_origin", "description", "status"]


def import_products(supplier, upload, user, dry_run=False):
    """Validate every row first; write all rows in one transaction only if there are no errors."""
    from openpyxl import load_workbook

    from apps.inventory.services import receive

    try:
        wb = load_workbook(upload, read_only=True, data_only=True)
    except Exception as exc:
        raise BusinessError("فایل اکسل قابل خواندن نیست.") from exc
    rows = list(wb.active.iter_rows(values_only=True))
    if not rows:
        raise BusinessError("فایل خالی است.")
    header = [str(h or "").strip() for h in rows[0]]
    missing = [c for c in ("sku", "name", "category", "base_price") if c not in header]
    if missing:
        raise BusinessError(f"ستون‌های الزامی موجود نیست: {', '.join(missing)}")
    idx = {h: i for i, h in enumerate(header)}
    cats = {c.name: c for c in ProductCategory.objects.all()}
    brands = {b.name: b for b in ProductBrand.objects.all()}
    errors, prepared = [], []
    seen = set()
    for n, row in enumerate(rows[1:], start=2):
        if not any(row):
            continue
        get = lambda k, row=row: (row[idx[k]] if k in idx and idx[k] < len(row) else None)  # noqa: E731
        sku, name = str(get("sku") or "").strip(), str(get("name") or "").strip()
        cat = cats.get(str(get("category") or "").strip())
        try:
            price = int(float(get("base_price") or 0))
        except (TypeError, ValueError):
            price = 0
        row_errors = []
        if not sku:
            row_errors.append("SKU خالی است")
        if sku in seen:
            row_errors.append("SKU تکراری در فایل")
        if not name:
            row_errors.append("نام خالی است")
        if not cat:
            row_errors.append("دسته‌بندی نامعتبر")
        if price <= 0:
            row_errors.append("قیمت نامعتبر")
        if row_errors:
            errors.append({"row": n, "errors": row_errors})
            continue
        seen.add(sku)
        prepared.append({
            "sku": sku, "name": name[:200], "category": cat, "brand": brands.get(str(get("brand") or "").strip()), "base_price": price,
            "manufacturer_part_number": str(get("manufacturer_part_number") or "")[:60], "oem_code": str(get("oem_code") or "")[:60],
            "barcode": str(get("barcode") or "")[:40], "min_order_qty": int(get("min_order_qty") or 1), "warranty_months": int(get("warranty_months") or 0),
            "condition": str(get("condition") or "new") if str(get("condition") or "new") in Product.Condition.values else "new",
            "country_of_origin": str(get("country_of_origin") or "")[:60], "description": str(get("description") or ""),
            "status": str(get("status") or "active") if str(get("status") or "active") in ("draft", "active", "inactive") else "active",
            "_stock": int(get("initial_stock") or 0) if "initial_stock" in idx else 0,
        })
    if errors or dry_run:
        return {"created": 0, "updated": 0, "errors": errors, "valid_rows": len(prepared), "dry_run": dry_run}
    created = updated = 0
    warehouse = supplier.warehouses.filter(is_main=True).first() or supplier.warehouses.first()
    with transaction.atomic():
        for data in prepared:
            stock = data.pop("_stock")
            product = Product.objects.filter(supplier=supplier, sku=data["sku"]).first()
            if product:
                for k, v in data.items():
                    setattr(product, k, v)
                product.save()
                updated += 1
            else:
                product = Product.objects.create(supplier=supplier, slug=unique_slug(Product, data["name"]), **data)
                created += 1
                if stock > 0 and warehouse:
                    receive(product, warehouse, stock, user=user, note="ورود از فایل اکسل")
    log_action(user, "product.bulk_import", supplier, {"created": created, "updated": updated})
    return {"created": created, "updated": updated, "errors": [], "valid_rows": len(prepared), "dry_run": False}


class CustomerPriceViewSet(SupplierContextMixin, viewsets.ModelViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.CustomerPriceSerializer
    supplier_permission = "pricing.manage"
    filterset_fields = ["product"]

    def get_queryset(self):
        return CustomerPrice.objects.filter(product__supplier=self.supplier).select_related("product", "buyer")

    def perform_create(self, serializer):
        from apps.accounts.models import User
        from common.validators import normalize_phone

        product = serializer.validated_data["product"]
        if product.supplier_id != self.supplier.id:
            raise BusinessError("کالا متعلق به شما نیست.", status_code=403)
        buyer = get_object_or_404(User, phone=normalize_phone(serializer.validated_data.pop("buyer_phone")))
        CustomerPrice.objects.filter(product=product, buyer=buyer).delete()
        obj = serializer.save(buyer=buyer)
        log_action(self.request.user, "pricing.customer_price_set", obj, {"unit_price": obj.unit_price})


class ReportViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """Users see their own product reports (moderation happens in the admin API)."""

    permission_classes = [IsActiveAccount]
    serializer_class = s.ReportSerializer

    def get_queryset(self):
        return ProductReport.objects.filter(reporter=self.request.user).select_related("product")
