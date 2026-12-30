from rest_framework import serializers

from common.validators import validate_upload

from .models import Warranty, WarrantyClaim


class ClaimSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    claimant_name = serializers.CharField(source="claimant.full_name", read_only=True)
    covered_item = serializers.CharField(source="warranty.covered_item", read_only=True)
    attachment = serializers.FileField(write_only=True, required=False, validators=[validate_upload])

    class Meta:
        model = WarrantyClaim
        fields = ["id", "warranty", "covered_item", "claimant_name", "description", "attachment", "status", "status_display", "resolution",
                  "reviewed_at", "created_at"]
        read_only_fields = ["status", "resolution", "reviewed_at"]


class WarrantySerializer(serializers.ModelSerializer):
    type_display = serializers.CharField(source="get_warranty_type_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    issuer_name = serializers.SerializerMethodField()
    vehicle_name = serializers.CharField(source="vehicle.display_name", read_only=True, default="")
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    days_left = serializers.SerializerMethodField()
    claims = ClaimSerializer(many=True, read_only=True)

    class Meta:
        model = Warranty
        fields = ["id", "number", "warranty_type", "type_display", "issuer_name", "customer_name", "vehicle", "vehicle_name", "covered_item", "product",
                  "order", "repair_order", "starts_on", "expires_on", "days_left", "mileage_limit_km", "conditions", "status", "status_display",
                  "claims", "created_at"]

    def get_issuer_name(self, obj):
        return obj.issuer_workshop.name if obj.issuer_workshop_id else obj.issuer_supplier.company_name if obj.issuer_supplier_id else ""

    def get_days_left(self, obj):
        from django.utils import timezone

        return (obj.expires_on - timezone.localdate()).days
