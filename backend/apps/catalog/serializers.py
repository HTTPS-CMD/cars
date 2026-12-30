from rest_framework import serializers

from common.validators import validate_image_upload

from .models import (
    CustomerPrice,
    PriceTier,
    Product,
    ProductBrand,
    ProductCategory,
    ProductCompatibility,
    ProductImage,
    ProductOEMNumber,
    ProductReport,
    ProductSpecification,
    ProductVariant,
)


class CategorySerializer(serializers.ModelSerializer):
    products_count = serializers.IntegerField(read_only=True, required=False)
    parent_name = serializers.CharField(source="parent.name", read_only=True, default="")

    class Meta:
        model = ProductCategory
        fields = ["id", "parent", "parent_name", "name", "slug", "icon", "sort", "is_active", "products_count"]
        extra_kwargs = {"slug": {"required": False}}


class BrandSerializer(serializers.ModelSerializer):
    products_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = ProductBrand
        fields = ["id", "name", "name_en", "slug", "country", "logo", "is_active", "products_count"]
        read_only_fields = ["logo"]
        extra_kwargs = {"slug": {"required": False}}


class TierSerializer(serializers.ModelSerializer):
    class Meta:
        model = PriceTier
        fields = ["id", "min_quantity", "max_quantity", "unit_price", "is_negotiable"]


class CompatibilitySerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True)
    model_name = serializers.CharField(source="model.name", read_only=True, default="")
    generation_name = serializers.CharField(source="generation.name", read_only=True, default="")
    trim_name = serializers.CharField(source="trim.name", read_only=True, default="")
    engine_name = serializers.CharField(source="engine.name", read_only=True, default="")

    class Meta:
        model = ProductCompatibility
        fields = ["id", "product", "brand", "brand_name", "model", "model_name", "generation", "generation_name", "trim", "trim_name", "engine",
                  "engine_name", "year_from", "year_to", "notes", "source", "is_verified", "flagged"]
        read_only_fields = ["product", "source", "is_verified", "flagged"]

    def validate(self, attrs):
        model, brand = attrs.get("model"), attrs.get("brand")
        if model and brand and model.brand_id != brand.id:
            raise serializers.ValidationError({"model": "مدل متعلق به برند انتخاب‌شده نیست."})
        if attrs.get("trim") and model and attrs["trim"].model_id != model.id:
            raise serializers.ValidationError({"trim": "تیپ متعلق به مدل انتخاب‌شده نیست."})
        if attrs.get("year_from") and attrs.get("year_to") and attrs["year_from"] > attrs["year_to"]:
            raise serializers.ValidationError({"year_to": "بازه سال نامعتبر است."})
        return attrs


class ImageSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(validators=[validate_image_upload])

    class Meta:
        model = ProductImage
        fields = ["id", "image", "sort", "is_primary"]


class SpecSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductSpecification
        fields = ["id", "name", "value"]


class OEMSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductOEMNumber
        fields = ["id", "number", "brand_name"]


class VariantSerializer(serializers.ModelSerializer):
    class Meta:
        model = ProductVariant
        fields = ["id", "name", "sku", "price", "is_active"]


class ProductListSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.company_name", read_only=True)
    supplier_slug = serializers.CharField(source="supplier.slug", read_only=True)
    supplier_city = serializers.CharField(source="supplier.city", read_only=True)
    supplier_rating = serializers.DecimalField(source="supplier.rating_avg", max_digits=3, decimal_places=2, read_only=True)
    brand_name = serializers.CharField(source="brand.name", read_only=True, default="")
    category_name = serializers.CharField(source="category.name", read_only=True)
    image = serializers.SerializerMethodField()
    stock = serializers.SerializerMethodField()
    price = serializers.SerializerMethodField()
    tiers = TierSerializer(source="price_tiers", many=True, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    condition_display = serializers.CharField(source="get_condition_display", read_only=True)
    unit_display = serializers.CharField(source="get_unit_display", read_only=True)

    class Meta:
        model = Product
        fields = ["id", "name", "slug", "sku", "manufacturer_part_number", "oem_code", "brand", "brand_name", "category", "category_name", "supplier",
                  "supplier_name", "supplier_slug", "supplier_city", "supplier_rating", "condition", "condition_display", "unit", "unit_display",
                  "base_price", "promo_price", "promo_ends_at", "price", "min_order_qty", "warranty_months", "status", "status_display", "is_featured",
                  "rating_avg", "rating_count", "sales_count", "image", "stock", "tiers", "created_at"]

    def get_image(self, obj):
        imgs = list(obj.images.all())
        return imgs[0].image.url if imgs else None

    def get_stock(self, obj):
        return sum(max(i.quantity - i.reserved, 0) for i in obj.inventories.all())

    def get_price(self, obj):
        from .services import quote

        request = self.context.get("request")
        buyer = request.user if request and request.user.is_authenticated else None
        try:
            q = quote(obj, obj.min_order_qty, buyer, enforce_moq=False)
            return {"unit_price": q.unit_price, "source": q.source, "list_price": q.list_price}
        except Exception:
            return {"unit_price": None, "source": "negotiable", "list_price": obj.base_price}


class ProductDetailSerializer(ProductListSerializer):
    images = ImageSerializer(many=True, read_only=True)
    specifications = SpecSerializer(many=True, read_only=True)
    oem_numbers = OEMSerializer(many=True, read_only=True)
    variants = VariantSerializer(many=True, read_only=True)
    compatibilities = CompatibilitySerializer(many=True, read_only=True)
    supplier_detail = serializers.SerializerMethodField()
    stock_by_city = serializers.SerializerMethodField()

    class Meta(ProductListSerializer.Meta):
        fields = ProductListSerializer.Meta.fields + ["description", "manufacturer", "barcode", "country_of_origin", "warranty_terms", "weight_grams",
                                                      "shipping_info", "promo_starts_at", "images", "specifications", "oem_numbers", "variants",
                                                      "compatibilities", "supplier_detail", "stock_by_city", "moderation_note"]

    def get_supplier_detail(self, obj):
        sp = obj.supplier
        return {"id": sp.id, "name": sp.company_name, "slug": sp.slug, "city": sp.city, "rating": float(sp.rating_avg), "rating_count": sp.rating_count,
                "return_policy": sp.return_policy, "warranty_policy": sp.warranty_policy, "delivery_methods": sp.delivery_methods,
                "lat": sp.lat, "lng": sp.lng}

    def get_stock_by_city(self, obj):
        rows = {}
        for inv in obj.inventories.select_related("warehouse"):
            rows[inv.warehouse.city or inv.warehouse.name] = rows.get(inv.warehouse.city or inv.warehouse.name, 0) + max(inv.quantity - inv.reserved, 0)
        return rows


class ProductWriteSerializer(serializers.ModelSerializer):
    tiers = TierSerializer(many=True, required=False)
    specifications = SpecSerializer(many=True, required=False)
    oem_numbers = OEMSerializer(many=True, required=False)

    class Meta:
        model = Product
        fields = ["id", "name", "sku", "manufacturer_part_number", "oem_code", "barcode", "brand", "manufacturer", "category", "description",
                  "condition", "country_of_origin", "warranty_months", "warranty_terms", "unit", "base_price", "promo_price", "promo_starts_at",
                  "promo_ends_at", "min_order_qty", "weight_grams", "shipping_info", "status", "tiers", "specifications", "oem_numbers"]

    def validate_status(self, v):
        if v not in (Product.Status.DRAFT, Product.Status.ACTIVE, Product.Status.INACTIVE):
            raise serializers.ValidationError("وضعیت نامعتبر است.")
        if self.instance and self.instance.status == Product.Status.REJECTED and v == Product.Status.ACTIVE:
            raise serializers.ValidationError("کالای ردشده پس از اصلاح باید مجدداً بررسی شود.")
        return v

    def validate_base_price(self, v):
        if v <= 0:
            raise serializers.ValidationError("قیمت باید بیشتر از صفر باشد.")
        return v

    def validate_tiers(self, tiers):
        tiers = sorted(tiers, key=lambda t: t["min_quantity"])
        for i, t in enumerate(tiers):
            if t["min_quantity"] < 1:
                raise serializers.ValidationError("حداقل تعداد هر پله باید حداقل ۱ باشد.")
            if not t.get("is_negotiable") and t.get("unit_price", 0) <= 0:
                raise serializers.ValidationError("قیمت پله‌های غیرتوافقی باید مثبت باشد.")
            if t.get("max_quantity") is not None and t["max_quantity"] < t["min_quantity"]:
                raise serializers.ValidationError("بازه پله قیمت نامعتبر است.")
            if i > 0:
                prev = tiers[i - 1]
                if prev.get("max_quantity") is None or prev["max_quantity"] >= t["min_quantity"]:
                    raise serializers.ValidationError("بازه پله‌های قیمت نباید هم‌پوشانی داشته باشند.")
        return tiers

    def validate(self, attrs):
        promo = attrs.get("promo_price", getattr(self.instance, "promo_price", 0))
        base = attrs.get("base_price", getattr(self.instance, "base_price", 0))
        if promo and promo >= base:
            raise serializers.ValidationError({"promo_price": "قیمت ویژه باید کمتر از قیمت پایه باشد."})
        if attrs.get("promo_starts_at") and attrs.get("promo_ends_at") and attrs["promo_ends_at"] <= attrs["promo_starts_at"]:
            raise serializers.ValidationError({"promo_ends_at": "پایان تخفیف باید بعد از شروع آن باشد."})
        return attrs

    def _save_nested(self, product, tiers, specs, oems):
        if tiers is not None:
            product.price_tiers.all().delete()
            PriceTier.objects.bulk_create([PriceTier(product=product, **t) for t in tiers])
        if specs is not None:
            product.specifications.all().delete()
            ProductSpecification.objects.bulk_create([ProductSpecification(product=product, **sp) for sp in specs])
        if oems is not None:
            product.oem_numbers.all().delete()
            ProductOEMNumber.objects.bulk_create([ProductOEMNumber(product=product, **o) for o in oems])

    def create(self, validated):
        tiers, specs, oems = validated.pop("tiers", None), validated.pop("specifications", None), validated.pop("oem_numbers", None)
        product = super().create(validated)
        self._save_nested(product, tiers, specs, oems)
        return product

    def update(self, instance, validated):
        tiers, specs, oems = validated.pop("tiers", None), validated.pop("specifications", None), validated.pop("oem_numbers", None)
        product = super().update(instance, validated)
        self._save_nested(product, tiers, specs, oems)
        return product


class CustomerPriceSerializer(serializers.ModelSerializer):
    buyer_name = serializers.CharField(source="buyer.full_name", read_only=True)
    buyer_phone = serializers.CharField(write_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = CustomerPrice
        fields = ["id", "product", "product_name", "buyer_name", "buyer_phone", "unit_price", "valid_until", "note"]


class ReportSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    reporter_name = serializers.CharField(source="reporter.full_name", read_only=True)

    class Meta:
        model = ProductReport
        fields = ["id", "product", "product_name", "reporter_name", "reason", "description", "status", "created_at"]
        read_only_fields = ["status"]
