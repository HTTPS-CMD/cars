from rest_framework import serializers

from common.geo import directions_links
from common.serializers import UserMiniSerializer
from common.validators import validate_image_upload, validate_upload

from .models import SUPPLIER_PERMISSIONS, SupplierCustomer, SupplierDocument, SupplierPhoto, SupplierProfile, SupplierStaff, SupplierWarehouse


class SupplierPublicSerializer(serializers.ModelSerializer):
    business_type_display = serializers.CharField(source="get_business_type_display", read_only=True)
    categories = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    brands = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    products_count = serializers.IntegerField(read_only=True, required=False)
    directions = serializers.SerializerMethodField()

    class Meta:
        model = SupplierProfile
        fields = ["id", "company_name", "slug", "business_type", "business_type_display", "description", "city", "address", "lat", "lng", "logo",
                  "rating_avg", "rating_count", "is_featured", "categories", "brands", "service_regions", "delivery_methods", "return_policy",
                  "warranty_policy", "min_order_amount", "products_count", "directions"]

    def get_directions(self, obj):
        return directions_links(obj.lat, obj.lng)


class SupplierProfileSerializer(serializers.ModelSerializer):
    logo = serializers.ImageField(required=False, allow_null=True, validators=[validate_image_upload])
    verification_status_display = serializers.CharField(source="get_verification_status_display", read_only=True)

    class Meta:
        model = SupplierProfile
        fields = ["id", "company_name", "legal_name", "slug", "business_type", "description", "phone", "sales_contact_name", "sales_phone", "email",
                  "city", "address", "lat", "lng", "logo", "economic_code", "national_id", "iban", "return_policy", "warranty_policy",
                  "delivery_methods", "service_regions", "min_order_amount", "brands", "categories", "verification_status",
                  "verification_status_display", "verification_note", "rating_avg", "rating_count", "is_featured"]
        read_only_fields = ["slug", "verification_status", "verification_note", "rating_avg", "rating_count", "is_featured"]

    def validate_iban(self, v):
        v = (v or "").replace(" ", "").upper()
        if v and not (v.startswith("IR") and len(v) == 26 and v[2:].isdigit()):
            raise serializers.ValidationError("شماره شبا باید با IR شروع شده و ۲۶ کاراکتر باشد.")
        return v


class WarehouseSerializer(serializers.ModelSerializer):
    class Meta:
        model = SupplierWarehouse
        fields = ["id", "name", "code", "city", "address", "lat", "lng", "manager_phone", "is_main", "is_active"]


class StaffSerializer(serializers.ModelSerializer):
    user = UserMiniSerializer(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    phone = serializers.CharField(write_only=True, required=False)
    first_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    last_name = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = SupplierStaff
        fields = ["id", "user", "phone", "first_name", "last_name", "role", "role_display", "permissions", "warehouse", "is_active", "created_at"]

    def validate_permissions(self, value):
        valid = {p for p, _ in SUPPLIER_PERMISSIONS}
        if any(p not in valid for p in value):
            raise serializers.ValidationError("مجوز نامعتبر است.")
        return value


class SupplierCustomerSerializer(serializers.ModelSerializer):
    buyer = UserMiniSerializer(read_only=True)
    buyer_phone = serializers.CharField(write_only=True, required=False)
    workshop_name = serializers.CharField(source="workshop.name", read_only=True, default="")
    orders_count = serializers.IntegerField(read_only=True, required=False)
    total_spent = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = SupplierCustomer
        fields = ["id", "buyer", "buyer_phone", "workshop", "workshop_name", "is_vip", "discount_bp", "credit_limit", "notes", "orders_count", "total_spent"]

    def validate_discount_bp(self, v):
        if v > 5000:
            raise serializers.ValidationError("تخفیف اختصاصی حداکثر ۵۰ درصد است.")
        return v


class DocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True, validators=[validate_upload])
    url = serializers.SerializerMethodField()

    class Meta:
        model = SupplierDocument
        fields = ["id", "kind", "title", "file", "url", "status", "review_note", "created_at"]
        read_only_fields = ["status", "review_note"]

    def get_url(self, obj):
        from common.providers.storage import signed_file_url

        return signed_file_url(obj.file)


class PhotoSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(validators=[validate_image_upload])

    class Meta:
        model = SupplierPhoto
        fields = ["id", "image", "caption"]
