from rest_framework import serializers

from common.geo import directions_links
from common.serializers import UserMiniSerializer
from common.validators import validate_image_upload, validate_upload

from .models import (
    WORKSHOP_PERMISSIONS,
    BlockedSlot,
    Holiday,
    ServicePriceRule,
    StaffShift,
    WorkingHour,
    Workshop,
    WorkshopBranch,
    WorkshopDocument,
    WorkshopExpense,
    WorkshopPhoto,
    WorkshopService,
    WorkshopStaff,
)


class WorkingHourSerializer(serializers.ModelSerializer):
    class Meta:
        model = WorkingHour
        fields = ["id", "branch", "weekday", "opens_at", "closes_at", "is_closed"]
        read_only_fields = ["branch"]

    def validate(self, attrs):
        if not attrs.get("is_closed") and attrs.get("opens_at") and attrs.get("closes_at") and attrs["opens_at"] >= attrs["closes_at"]:
            raise serializers.ValidationError("ساعت پایان باید بعد از ساعت شروع باشد.")
        return attrs


class BranchSerializer(serializers.ModelSerializer):
    working_hours = WorkingHourSerializer(many=True, read_only=True)

    class Meta:
        model = WorkshopBranch
        fields = ["id", "name", "is_main", "phone", "city", "address", "lat", "lng", "service_bays", "slot_minutes", "is_active", "working_hours"]

    def validate_slot_minutes(self, v):
        if v not in (15, 20, 30, 45, 60):
            raise serializers.ValidationError("بازه نوبت باید یکی از ۱۵، ۲۰، ۳۰، ۴۵ یا ۶۰ دقیقه باشد.")
        return v


class HolidaySerializer(serializers.ModelSerializer):
    class Meta:
        model = Holiday
        fields = ["id", "branch", "date", "title"]


class BlockedSlotSerializer(serializers.ModelSerializer):
    class Meta:
        model = BlockedSlot
        fields = ["id", "branch", "starts_at", "ends_at", "reason"]

    def validate(self, attrs):
        if attrs["ends_at"] <= attrs["starts_at"]:
            raise serializers.ValidationError("پایان بازه باید بعد از شروع باشد.")
        return attrs


class PriceRuleSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True, default="")
    model_name = serializers.CharField(source="model.name", read_only=True, default="")

    class Meta:
        model = ServicePriceRule
        fields = ["id", "workshop_service", "label", "brand", "brand_name", "model", "model_name", "price", "valid_from", "valid_to", "is_offer"]
        read_only_fields = ["workshop_service"]


class WorkshopServiceSerializer(serializers.ModelSerializer):
    service_name = serializers.CharField(source="service.name", read_only=True)
    category = serializers.IntegerField(source="service.category_id", read_only=True)
    category_name = serializers.CharField(source="service.category.name", read_only=True)
    display_title = serializers.CharField(read_only=True)
    price_rules = PriceRuleSerializer(many=True, read_only=True)

    class Meta:
        model = WorkshopService
        fields = ["id", "service", "service_name", "category", "category_name", "title", "display_title", "description", "labor_price", "price_max",
                  "duration_minutes", "is_active", "at_home_available", "price_rules"]

    def validate(self, attrs):
        if attrs.get("price_max") and attrs.get("labor_price") and attrs["price_max"] < attrs["labor_price"]:
            raise serializers.ValidationError({"price_max": "حداکثر قیمت باید بیشتر از قیمت پایه باشد."})
        return attrs


class WorkshopListSerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_workshop_type_display", read_only=True)
    distance_km = serializers.FloatField(read_only=True, required=False)
    specializations = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")
    min_price = serializers.IntegerField(read_only=True, required=False)
    directions = serializers.SerializerMethodField()

    class Meta:
        model = Workshop
        fields = ["id", "name", "slug", "workshop_type", "type_display", "city", "address", "lat", "lng", "logo", "cover", "rating_avg",
                  "rating_count", "home_service", "is_featured", "auto_confirm_bookings", "specializations", "distance_km", "min_price", "directions"]

    def get_directions(self, obj):
        return directions_links(obj.lat, obj.lng)


class WorkshopDetailSerializer(WorkshopListSerializer):
    branches = serializers.SerializerMethodField()
    services = serializers.SerializerMethodField()
    photos = serializers.SerializerMethodField()
    supported_brands = serializers.SlugRelatedField(many=True, read_only=True, slug_field="name")

    class Meta(WorkshopListSerializer.Meta):
        fields = WorkshopListSerializer.Meta.fields + ["description", "phone", "website", "established_year", "branches", "services", "photos",
                                                       "supported_brands", "verification_status"]

    def get_branches(self, obj):
        return BranchSerializer(obj.branches.filter(is_active=True).prefetch_related("working_hours"), many=True).data

    def get_services(self, obj):
        return WorkshopServiceSerializer(obj.services.filter(is_active=True).select_related("service", "service__category").prefetch_related("price_rules"), many=True).data

    def get_photos(self, obj):
        return [{"id": p.id, "image": p.image.url, "caption": p.caption} for p in obj.photos.all()]


class WorkshopProfileSerializer(serializers.ModelSerializer):
    logo = serializers.ImageField(required=False, allow_null=True, validators=[validate_image_upload])
    cover = serializers.ImageField(required=False, allow_null=True, validators=[validate_image_upload])
    verification_status_display = serializers.CharField(source="get_verification_status_display", read_only=True)

    class Meta:
        model = Workshop
        fields = ["id", "name", "slug", "workshop_type", "description", "phone", "email", "website", "logo", "cover", "city", "address", "lat", "lng",
                  "license_number", "established_year", "auto_confirm_bookings", "home_service", "supported_brands", "supported_models",
                  "specializations", "verification_status", "verification_status_display", "verification_note", "rating_avg", "rating_count"]
        read_only_fields = ["slug", "verification_status", "verification_note", "rating_avg", "rating_count"]

    def validate(self, attrs):
        lat, lng = attrs.get("lat"), attrs.get("lng")
        if (lat is None) != (lng is None) and ("lat" in attrs or "lng" in attrs):
            raise serializers.ValidationError("مختصات جغرافیایی باید کامل وارد شود.")
        if lat is not None and not (24 <= float(lat) <= 40 and 44 <= float(lng) <= 64):
            raise serializers.ValidationError("مختصات واردشده خارج از محدوده ایران است.")
        return attrs


class StaffSerializer(serializers.ModelSerializer):
    user = UserMiniSerializer(read_only=True)
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True, default="")
    phone = serializers.CharField(write_only=True, required=False)
    first_name = serializers.CharField(write_only=True, required=False, allow_blank=True)
    last_name = serializers.CharField(write_only=True, required=False, allow_blank=True)

    class Meta:
        model = WorkshopStaff
        fields = ["id", "user", "phone", "first_name", "last_name", "branch", "branch_name", "role", "role_display", "title", "permissions",
                  "monthly_salary", "commission_bp", "is_active", "created_at"]

    def validate_permissions(self, value):
        valid = {p for p, _ in WORKSHOP_PERMISSIONS}
        bad = [p for p in value if p not in valid]
        if bad:
            raise serializers.ValidationError(f"مجوز نامعتبر: {', '.join(bad)}")
        return value


class ShiftSerializer(serializers.ModelSerializer):
    staff_name = serializers.CharField(source="staff.user.full_name", read_only=True)

    class Meta:
        model = StaffShift
        fields = ["id", "staff", "staff_name", "date", "start_time", "end_time", "note"]


class PhotoSerializer(serializers.ModelSerializer):
    image = serializers.ImageField(validators=[validate_image_upload])

    class Meta:
        model = WorkshopPhoto
        fields = ["id", "image", "caption", "sort"]


class DocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True, validators=[validate_upload])
    url = serializers.SerializerMethodField()
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = WorkshopDocument
        fields = ["id", "kind", "kind_display", "title", "file", "url", "status", "review_note", "created_at"]
        read_only_fields = ["status", "review_note"]

    def get_url(self, obj):
        from common.providers.storage import signed_file_url

        return signed_file_url(obj.file)


class ExpenseSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    staff_name = serializers.CharField(source="staff.user.full_name", read_only=True, default="")
    branch_name = serializers.CharField(source="branch.name", read_only=True, default="")

    class Meta:
        model = WorkshopExpense
        fields = ["id", "branch", "branch_name", "staff", "staff_name", "category", "category_display", "method", "method_display", "amount", "date",
                  "description", "created_at"]

    def validate_amount(self, v):
        if v <= 0:
            raise serializers.ValidationError("مبلغ باید مثبت باشد.")
        return v
