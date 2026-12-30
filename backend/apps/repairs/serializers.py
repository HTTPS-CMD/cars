from decimal import Decimal

from rest_framework import serializers

from common.serializers import UserMiniSerializer
from common.validators import validate_image_upload

from .models import Inspection, InspectionItem, RepairEstimate, RepairOrder, RepairOrderItem, RepairPhoto, RepairStatusHistory


class ItemSerializer(serializers.ModelSerializer):
    item_type_display = serializers.CharField(source="get_item_type_display", read_only=True)
    stock_item_name = serializers.CharField(source="stock_item.name", read_only=True, default="")

    class Meta:
        model = RepairOrderItem
        fields = ["id", "item_type", "item_type_display", "description", "workshop_service", "product", "stock_item", "stock_item_name",
                  "maintenance_item", "part_brand", "part_number", "quantity", "unit_price", "discount", "total", "warranty_days",
                  "added_after_approval", "stock_issued", "assigned_to"]
        read_only_fields = ["total", "added_after_approval", "stock_issued"]


class InspectionItemSerializer(serializers.ModelSerializer):
    result_display = serializers.CharField(source="get_result_display", read_only=True)

    class Meta:
        model = InspectionItem
        fields = ["id", "section", "label", "result", "result_display", "note"]


class InspectionSerializer(serializers.ModelSerializer):
    items = InspectionItemSerializer(many=True, read_only=True)
    inspector_name = serializers.CharField(source="inspector.full_name", read_only=True, default="")

    class Meta:
        model = Inspection
        fields = ["id", "inspector_name", "diagnostic_results", "recommendations", "estimated_cost", "is_completed", "items", "created_at"]


class PhotoSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()
    image = serializers.ImageField(write_only=True, validators=[validate_image_upload])

    class Meta:
        model = RepairPhoto
        fields = ["id", "image", "url", "stage", "caption", "customer_visible", "created_at"]

    def get_url(self, obj):
        from common.providers.storage import signed_file_url

        return signed_file_url(obj.image)


class EstimateSerializer(serializers.ModelSerializer):
    class Meta:
        model = RepairEstimate
        fields = ["id", "version", "total", "snapshot", "decision", "decided_at", "customer_note", "created_at"]


class HistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source="changed_by.full_name", read_only=True, default="")

    class Meta:
        model = RepairStatusHistory
        fields = ["from_status", "to_status", "changed_by_name", "note", "created_at"]


class RepairOrderSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    approval_status_display = serializers.CharField(source="get_approval_status_display", read_only=True)
    customer = UserMiniSerializer(read_only=True)
    vehicle_name = serializers.CharField(source="vehicle.display_name", read_only=True)
    vehicle_plate = serializers.CharField(source="vehicle.plate", read_only=True)
    workshop_name = serializers.CharField(source="workshop.name", read_only=True)
    workshop_phone = serializers.CharField(source="workshop.phone", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True, default="")
    mechanic_name = serializers.CharField(source="assigned_mechanic.user.full_name", read_only=True, default="")
    items = ItemSerializer(many=True, read_only=True)
    inspections = InspectionSerializer(many=True, read_only=True)
    photos = serializers.SerializerMethodField()
    estimates = EstimateSerializer(many=True, read_only=True)
    history = HistorySerializer(many=True, read_only=True)
    final_invoice_number = serializers.CharField(source="final_invoice.number", read_only=True, default="")
    final_invoice_status = serializers.CharField(source="final_invoice.status", read_only=True, default="")
    allowed_transitions = serializers.SerializerMethodField()
    has_review = serializers.SerializerMethodField()

    class Meta:
        model = RepairOrder
        fields = ["id", "number", "workshop", "workshop_name", "workshop_phone", "branch", "branch_name", "customer", "vehicle", "vehicle_name",
                  "vehicle_plate", "appointment", "assigned_mechanic", "mechanic_name", "status", "status_display", "mileage_in", "fuel_level",
                  "reported_issue", "visible_damage", "customer_notes", "internal_notes", "labor_total", "parts_total", "other_total",
                  "discount_total", "tax_rate_bp", "tax_amount", "total", "approval_status", "approval_status_display", "approved_total",
                  "approved_at", "estimate_version", "requires_reapproval", "warranty_days", "warranty_terms", "promised_at", "received_at",
                  "completed_at", "delivered_at", "cancel_reason", "final_invoice", "final_invoice_number", "final_invoice_status", "items",
                  "inspections", "photos", "estimates", "history", "allowed_transitions", "has_review", "created_at"]
        read_only_fields = [f for f in fields if f not in ("assigned_mechanic", "customer_notes", "internal_notes", "warranty_days", "warranty_terms",
                                                           "promised_at", "visible_damage", "reported_issue", "fuel_level")]

    def get_photos(self, obj):
        qs = obj.photos.all()
        if not self.context.get("workshop_view"):
            qs = [p for p in qs if p.customer_visible]
        return PhotoSerializer(qs, many=True).data

    def get_allowed_transitions(self, obj):
        from .services import TRANSITIONS

        return sorted(TRANSITIONS.get(obj.status, set())) if self.context.get("workshop_view") else []

    def get_has_review(self, obj):
        return obj.reviews.exists()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if not self.context.get("workshop_view"):
            data.pop("internal_notes", None)
        return data


class RepairListSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    vehicle_name = serializers.CharField(source="vehicle.display_name", read_only=True)
    vehicle_plate = serializers.CharField(source="vehicle.plate", read_only=True)
    workshop_name = serializers.CharField(source="workshop.name", read_only=True)
    mechanic_name = serializers.CharField(source="assigned_mechanic.user.full_name", read_only=True, default="")

    class Meta:
        model = RepairOrder
        fields = ["id", "number", "status", "status_display", "approval_status", "customer_name", "vehicle_name", "vehicle_plate", "workshop_name",
                  "mechanic_name", "total", "received_at", "promised_at", "created_at"]


class CreateRepairSerializer(serializers.Serializer):
    vehicle = serializers.IntegerField()
    appointment = serializers.IntegerField(required=False, allow_null=True)
    branch = serializers.IntegerField(required=False, allow_null=True)
    mileage_in = serializers.IntegerField(min_value=0, required=False, default=0)
    reported_issue = serializers.CharField(required=False, allow_blank=True)
    visible_damage = serializers.CharField(required=False, allow_blank=True)
    fuel_level = serializers.IntegerField(required=False, allow_null=True, min_value=0, max_value=100)
    assigned_mechanic = serializers.IntegerField(required=False, allow_null=True)
    promised_at = serializers.DateTimeField(required=False, allow_null=True)


class AddItemSerializer(serializers.Serializer):
    item_type = serializers.ChoiceField(choices=RepairOrderItem.ItemType.choices)
    description = serializers.CharField(max_length=200)
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2, default=1, min_value=Decimal("0.01"))
    unit_price = serializers.IntegerField(min_value=0)
    discount = serializers.IntegerField(min_value=0, default=0)
    workshop_service = serializers.IntegerField(required=False, allow_null=True)
    product = serializers.IntegerField(required=False, allow_null=True)
    stock_item = serializers.IntegerField(required=False, allow_null=True)
    maintenance_item = serializers.IntegerField(required=False, allow_null=True)
    part_brand = serializers.CharField(required=False, allow_blank=True)
    part_number = serializers.CharField(required=False, allow_blank=True)
    warranty_days = serializers.IntegerField(required=False, min_value=0, default=0)
