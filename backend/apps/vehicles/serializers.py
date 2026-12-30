from rest_framework import serializers

from common.validators import mask_identifier, validate_image_upload, validate_upload

from .models import (
    EngineType,
    MileageLog,
    OwnershipTransfer,
    PartSpec,
    Vehicle,
    VehicleAccessGrant,
    VehicleBrand,
    VehicleDocument,
    VehicleGeneration,
    VehicleModel,
    VehiclePart,
    VehicleShareLink,
    VehicleSpecification,
    VehicleTrim,
    VinPattern,
)


class VehicleBrandSerializer(serializers.ModelSerializer):
    models_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = VehicleBrand
        fields = ["id", "name", "name_en", "slug", "country", "logo", "is_active", "sort", "models_count"]
        read_only_fields = ["logo"]


class VehicleModelSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True)

    class Meta:
        model = VehicleModel
        fields = ["id", "brand", "brand_name", "name", "name_en", "body_type", "is_active"]


class VehicleGenerationSerializer(serializers.ModelSerializer):
    class Meta:
        model = VehicleGeneration
        fields = ["id", "model", "name", "year_from", "year_to"]


class EngineTypeSerializer(serializers.ModelSerializer):
    fuel_type_display = serializers.CharField(source="get_fuel_type_display", read_only=True)

    class Meta:
        model = EngineType
        fields = ["id", "code", "name", "fuel_type", "fuel_type_display", "capacity_cc", "cylinders", "turbo"]


class VehicleTrimSerializer(serializers.ModelSerializer):
    engine_name = serializers.CharField(source="engine.name", read_only=True, default="")

    class Meta:
        model = VehicleTrim
        fields = ["id", "model", "generation", "name", "engine", "engine_name", "transmission", "year_from", "year_to"]


class VehicleSpecificationSerializer(serializers.ModelSerializer):
    class Meta:
        model = VehicleSpecification
        fields = ["id", "model", "trim", "name", "value", "unit"]


class VehicleSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True)
    model_name = serializers.CharField(source="model.name", read_only=True)
    trim_name = serializers.CharField(source="trim.name", read_only=True, default="")
    engine_name = serializers.CharField(source="engine.name", read_only=True, default="")
    display_name = serializers.CharField(read_only=True)
    fuel_type_display = serializers.CharField(source="get_fuel_type_display", read_only=True)
    transmission_display = serializers.CharField(source="get_transmission_display", read_only=True)
    vin_masked = serializers.SerializerMethodField()
    engine_number_masked = serializers.SerializerMethodField()
    health = serializers.SerializerMethodField()
    image = serializers.ImageField(required=False, allow_null=True, validators=[validate_image_upload])

    class Meta:
        model = Vehicle
        fields = [
            "id", "display_name", "nickname", "brand", "brand_name", "model", "model_name", "generation", "trim", "trim_name", "engine", "engine_name",
            "year", "fuel_type", "fuel_type_display", "transmission", "transmission_display", "engine_capacity_cc", "vin", "vin_masked",
            "engine_number", "engine_number_masked", "plate", "color", "current_mileage", "initial_mileage", "mileage_updated_at", "purchase_date",
            "image", "notes", "health", "created_at",
        ]
        read_only_fields = ["current_mileage", "mileage_updated_at", "initial_mileage"]
        extra_kwargs = {"vin": {"write_only": True}, "engine_number": {"write_only": True}}

    def get_vin_masked(self, obj):
        return mask_identifier(obj.vin, 4)

    def get_engine_number_masked(self, obj):
        return mask_identifier(obj.engine_number, 3)

    def get_health(self, obj):
        from apps.maintenance.services import vehicle_health_score

        return vehicle_health_score(obj)

    def validate(self, attrs):
        brand = attrs.get("brand") or getattr(self.instance, "brand", None)
        model = attrs.get("model") or getattr(self.instance, "model", None)
        if model and brand and model.brand_id != brand.id:
            raise serializers.ValidationError({"model": "مدل انتخاب‌شده متعلق به این برند نیست."})
        trim = attrs.get("trim")
        if trim and model and trim.model_id != model.id:
            raise serializers.ValidationError({"trim": "تیپ انتخاب‌شده متعلق به این مدل نیست."})
        generation = attrs.get("generation")
        if generation and model and generation.model_id != model.id:
            raise serializers.ValidationError({"generation": "نسل انتخاب‌شده متعلق به این مدل نیست."})
        year = attrs.get("year")
        if year and not 1300 <= year <= 2100:
            raise serializers.ValidationError({"year": "سال تولید نامعتبر است."})
        vin = attrs.get("vin")
        if vin:
            vin = vin.upper().strip()
            if len(vin) not in (17,) and not (6 <= len(vin) <= 20):
                raise serializers.ValidationError({"vin": "شماره شاسی نامعتبر است."})
            dup = Vehicle.objects.filter(vin=vin)
            if self.instance:
                dup = dup.exclude(pk=self.instance.pk)
            if dup.exists():
                raise serializers.ValidationError({"vin": "این شماره شاسی قبلاً ثبت شده است."})
            attrs["vin"] = vin
        if trim and not attrs.get("engine") and trim.engine_id:
            attrs["engine"] = trim.engine
        return attrs


class VehicleCreateSerializer(VehicleSerializer):
    current_mileage = serializers.IntegerField(min_value=0, max_value=3000000)

    class Meta(VehicleSerializer.Meta):
        read_only_fields = ["mileage_updated_at", "initial_mileage"]


class MileageSerializer(serializers.Serializer):
    mileage = serializers.IntegerField(min_value=0, max_value=3000000)


class MileageLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MileageLog
        fields = ["id", "mileage", "source", "created_at"]


class VehicleDocumentSerializer(serializers.ModelSerializer):
    file = serializers.FileField(write_only=True, validators=[validate_upload])
    url = serializers.SerializerMethodField()
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = VehicleDocument
        fields = ["id", "kind", "kind_display", "title", "file", "url", "expires_on", "created_at"]

    def get_url(self, obj):
        from common.providers.storage import signed_file_url

        return signed_file_url(obj.file)


class AccessGrantSerializer(serializers.ModelSerializer):
    workshop_name = serializers.CharField(source="workshop.name", read_only=True)
    is_active = serializers.SerializerMethodField()

    class Meta:
        model = VehicleAccessGrant
        fields = ["id", "vehicle", "workshop", "workshop_name", "can_write_history", "expires_at", "revoked_at", "is_active", "created_at"]
        read_only_fields = ["revoked_at"]

    def get_is_active(self, obj):
        from django.utils import timezone

        return obj.revoked_at is None and (obj.expires_at is None or obj.expires_at > timezone.now())


class TransferSerializer(serializers.ModelSerializer):
    vehicle_name = serializers.CharField(source="vehicle.display_name", read_only=True)
    from_name = serializers.CharField(source="from_user.full_name", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = OwnershipTransfer
        fields = ["id", "vehicle", "vehicle_name", "from_name", "to_phone", "include_history", "status", "status_display", "expires_at", "created_at"]


class ShareLinkSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = VehicleShareLink
        fields = ["id", "token", "url", "expires_at", "revoked_at", "views", "created_at"]

    def get_url(self, obj):
        from django.conf import settings

        return f"{settings.FRONTEND_URL}/shared/vehicle/{obj.token}"


class VehiclePartSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    source_display = serializers.CharField(source="get_source_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = VehiclePart
        fields = ["id", "spec", "category", "category_display", "name", "oem_number", "quantity", "attributes", "source", "source_display", "status",
                  "status_display", "installed_km", "replaced_at", "brand_name", "notes", "is_sample"]
        read_only_fields = ["spec", "source", "is_sample"]


class PartSpecSerializer(serializers.ModelSerializer):
    model_name = serializers.CharField(source="model.name", read_only=True)
    category_display = serializers.CharField(source="get_category_display", read_only=True)

    class Meta:
        model = PartSpec
        fields = ["id", "model", "model_name", "generation", "trim", "engine", "year_from", "year_to", "category", "category_display", "name", "oem_number",
                  "quantity", "spec", "maintenance_item", "is_sample", "is_active"]


class VinPatternSerializer(serializers.ModelSerializer):
    brand_name = serializers.CharField(source="brand.name", read_only=True)
    model_name = serializers.CharField(source="model.name", read_only=True, default="")

    class Meta:
        model = VinPattern
        fields = ["id", "wmi", "vds", "brand", "brand_name", "model", "model_name", "generation", "trim", "engine", "fuel_type", "transmission", "notes", "is_active"]

    def validate(self, attrs):
        attrs["wmi"] = attrs.get("wmi", getattr(self.instance, "wmi", "")).upper().strip()
        attrs["vds"] = attrs.get("vds", getattr(self.instance, "vds", "")).upper().replace("؟", "?").strip()
        if len(attrs["wmi"]) != 3:
            raise serializers.ValidationError({"wmi": "WMI باید سه نویسه باشد."})
        model, brand = attrs.get("model"), attrs.get("brand")
        if model and brand and model.brand_id != brand.id:
            raise serializers.ValidationError({"model": "مدل انتخاب‌شده متعلق به این برند نیست."})
        return attrs
