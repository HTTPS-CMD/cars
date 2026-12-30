from rest_framework import serializers

from common.serializers import UserMiniSerializer

from .models import Appointment, AppointmentStatusHistory


class HistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source="changed_by.full_name", read_only=True, default="")

    class Meta:
        model = AppointmentStatusHistory
        fields = ["from_status", "to_status", "changed_by_name", "note", "created_at"]


class AppointmentSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    source_display = serializers.CharField(source="get_source_display", read_only=True)
    workshop_name = serializers.CharField(source="workshop.name", read_only=True)
    workshop_slug = serializers.CharField(source="workshop.slug", read_only=True)
    branch_name = serializers.CharField(source="branch.name", read_only=True)
    branch_address = serializers.CharField(source="branch.address", read_only=True)
    vehicle_name = serializers.CharField(source="vehicle.display_name", read_only=True)
    vehicle_plate = serializers.CharField(source="vehicle.plate", read_only=True)
    service_name = serializers.SerializerMethodField()
    customer = UserMiniSerializer(read_only=True)
    repair_order_id = serializers.SerializerMethodField()
    history = HistorySerializer(many=True, read_only=True)
    has_review = serializers.SerializerMethodField()

    class Meta:
        model = Appointment
        fields = ["id", "number", "customer", "vehicle", "vehicle_name", "vehicle_plate", "workshop", "workshop_name", "workshop_slug", "branch",
                  "branch_name", "branch_address", "workshop_service", "service_name", "starts_at", "ends_at", "status", "status_display", "source",
                  "source_display", "at_home", "service_address", "customer_notes", "internal_notes", "estimated_price", "rejection_reason",
                  "cancel_reason", "confirmed_at", "assigned_staff", "repair_order_id", "history", "has_review", "created_at"]

    def get_service_name(self, obj):
        return obj.workshop_service.display_title if obj.workshop_service_id else "مراجعه عمومی"

    def get_repair_order_id(self, obj):
        ro = getattr(obj, "repair_order", None)
        return ro.id if ro else None

    def get_has_review(self, obj):
        return obj.reviews.exists()

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        if request and request.user.id == instance.customer_id and not self.context.get("workshop_view"):
            data.pop("internal_notes", None)
        return data


class BookSerializer(serializers.Serializer):
    vehicle = serializers.IntegerField()
    branch = serializers.IntegerField()
    workshop_service = serializers.IntegerField(required=False, allow_null=True)
    starts_at = serializers.DateTimeField()
    customer_notes = serializers.CharField(required=False, allow_blank=True, max_length=1000)
    at_home = serializers.BooleanField(default=False)
    service_address = serializers.CharField(required=False, allow_blank=True, max_length=255)


class WalkInBookSerializer(BookSerializer):
    customer = serializers.IntegerField()
    source = serializers.ChoiceField(choices=[("walk_in", "walk_in"), ("phone", "phone")], default="walk_in")


class RescheduleSerializer(serializers.Serializer):
    starts_at = serializers.DateTimeField()
