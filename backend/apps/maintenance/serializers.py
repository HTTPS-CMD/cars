from decimal import Decimal

from rest_framework import serializers

from common.validators import validate_upload

from .models import (
    MaintenanceItem,
    MaintenanceReminder,
    MaintenanceRule,
    MaintenanceSchedule,
    ServiceRecordAttachment,
    ServiceRecordCorrection,
    ServiceRecordItem,
    VehicleServiceRecord,
)


class MaintenanceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = MaintenanceItem
        fields = ["id", "code", "name", "description", "category", "icon", "sort", "is_active"]


class MaintenanceRuleSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    brand_name = serializers.CharField(source="brand.name", read_only=True, default="")
    model_name = serializers.CharField(source="model.name", read_only=True, default="")
    trim_name = serializers.CharField(source="trim.name", read_only=True, default="")
    engine_name = serializers.CharField(source="engine.name", read_only=True, default="")
    source_display = serializers.CharField(source="get_source_display", read_only=True)

    class Meta:
        model = MaintenanceRule
        fields = [
            "id", "item", "item_name", "brand", "brand_name", "model", "model_name", "generation", "trim", "trim_name", "engine", "engine_name",
            "year_from", "year_to", "mileage_interval_km", "time_interval_days", "remind_before_km", "remind_before_days", "source",
            "source_display", "notes", "is_active", "updated_at",
        ]

    def validate(self, attrs):
        km = attrs.get("mileage_interval_km", getattr(self.instance, "mileage_interval_km", None))
        days = attrs.get("time_interval_days", getattr(self.instance, "time_interval_days", None))
        if not km and not days:
            raise serializers.ValidationError("حداقل یکی از بازه‌های کیلومتری یا زمانی باید تعیین شود.")
        yf, yt = attrs.get("year_from"), attrs.get("year_to")
        if yf and yt and yf > yt:
            raise serializers.ValidationError({"year_to": "سال پایان باید بعد از سال شروع باشد."})
        model, brand = attrs.get("model"), attrs.get("brand")
        if model and brand and model.brand_id != brand.id:
            raise serializers.ValidationError({"model": "مدل متعلق به برند انتخاب‌شده نیست."})
        if model and not brand:
            attrs["brand"] = model.brand
        return attrs


class ScheduleSerializer(serializers.ModelSerializer):
    item_name = serializers.CharField(source="item.name", read_only=True)
    item_code = serializers.CharField(source="item.code", read_only=True)
    item_icon = serializers.CharField(source="item.icon", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    mileage_interval_km = serializers.IntegerField(source="rule.mileage_interval_km", read_only=True, default=None)
    time_interval_days = serializers.IntegerField(source="rule.time_interval_days", read_only=True, default=None)
    rule_source = serializers.CharField(source="rule.get_source_display", read_only=True, default="")
    remaining_km = serializers.SerializerMethodField()
    remaining_days = serializers.SerializerMethodField()
    progress = serializers.SerializerMethodField()

    class Meta:
        model = MaintenanceSchedule
        fields = ["id", "vehicle", "item", "item_name", "item_code", "item_icon", "status", "status_display", "last_service_km", "last_service_date",
                  "next_due_km", "next_due_date", "mileage_interval_km", "time_interval_days", "rule_source", "remaining_km", "remaining_days", "progress"]

    def _summary(self, obj):
        from .services import schedule_summary

        if not hasattr(obj, "_summary"):
            obj._summary = schedule_summary(obj, self.context.get("vehicle") or obj.vehicle)
        return obj._summary

    def get_remaining_km(self, obj):
        return self._summary(obj)["remaining_km"]

    def get_remaining_days(self, obj):
        return self._summary(obj)["remaining_days"]

    def get_progress(self, obj):
        return self._summary(obj)["progress"]


class ReminderSerializer(serializers.ModelSerializer):
    vehicle_name = serializers.CharField(source="vehicle.display_name", read_only=True)
    item_name = serializers.CharField(source="schedule.item.name", read_only=True)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)

    class Meta:
        model = MaintenanceReminder
        fields = ["id", "vehicle", "vehicle_name", "item_name", "kind", "kind_display", "trigger", "message", "dismissed_at", "created_at"]


class ServiceRecordItemSerializer(serializers.ModelSerializer):
    maintenance_item_name = serializers.CharField(source="maintenance_item.name", read_only=True, default="")
    item_type_display = serializers.CharField(source="get_item_type_display", read_only=True)

    class Meta:
        model = ServiceRecordItem
        fields = ["id", "maintenance_item", "maintenance_item_name", "item_type", "item_type_display", "name", "manufacturer", "part_number",
                  "serial_number", "specification", "quantity", "unit_price", "total"]
        read_only_fields = ["total"]


class AttachmentSerializer(serializers.ModelSerializer):
    url = serializers.SerializerMethodField()

    class Meta:
        model = ServiceRecordAttachment
        fields = ["id", "caption", "url", "created_at"]

    def get_url(self, obj):
        from common.providers.storage import signed_file_url

        return signed_file_url(obj.file)


class ServiceRecordSerializer(serializers.ModelSerializer):
    items = ServiceRecordItemSerializer(many=True, read_only=True)
    attachments = AttachmentSerializer(many=True, read_only=True)
    vehicle_name = serializers.CharField(source="vehicle.display_name", read_only=True)
    category_name = serializers.CharField(source="category.name", read_only=True, default="")
    mechanic_name = serializers.CharField(source="mechanic.full_name", read_only=True, default="")
    source_display = serializers.CharField(source="get_source_display", read_only=True)
    invoice_number = serializers.CharField(source="invoice.number", read_only=True, default="")
    warranties = serializers.SerializerMethodField()

    class Meta:
        model = VehicleServiceRecord
        fields = ["id", "vehicle", "vehicle_name", "workshop", "workshop_name", "mechanic_name", "repair_order", "invoice", "invoice_number",
                  "category", "category_name", "service_date", "mileage", "title", "work_performed", "technician_notes", "labor_cost", "parts_cost",
                  "discount", "total", "source", "source_display", "is_verified", "items", "attachments", "warranties", "created_at"]

    def get_warranties(self, obj):
        if not obj.repair_order_id:
            return []
        return list(obj.repair_order.warranties.values("id", "number", "covered_item", "expires_on", "status"))

    def to_representation(self, instance):
        data = super().to_representation(instance)
        if self.context.get("hide_private"):
            data.pop("attachments", None)
            data.pop("invoice", None)
            data.pop("invoice_number", None)
        return data


class ServiceRecordItemInput(serializers.Serializer):
    name = serializers.CharField(max_length=160)
    item_type = serializers.ChoiceField(choices=ServiceRecordItem.ItemType.choices, default="part")
    maintenance_item = serializers.PrimaryKeyRelatedField(queryset=MaintenanceItem.objects.all(), required=False, allow_null=True)
    manufacturer = serializers.CharField(required=False, allow_blank=True)
    part_number = serializers.CharField(required=False, allow_blank=True)
    serial_number = serializers.CharField(required=False, allow_blank=True)
    specification = serializers.CharField(required=False, allow_blank=True)
    quantity = serializers.DecimalField(max_digits=10, decimal_places=2, default=1, min_value=Decimal("0.01"))
    unit_price = serializers.IntegerField(min_value=0, default=0)


class ServiceRecordCreateSerializer(serializers.Serializer):
    vehicle = serializers.IntegerField()
    service_date = serializers.DateField()
    mileage = serializers.IntegerField(min_value=0)
    title = serializers.CharField(max_length=160)
    workshop_name = serializers.CharField(required=False, allow_blank=True)
    category = serializers.IntegerField(required=False, allow_null=True)
    work_performed = serializers.CharField(required=False, allow_blank=True)
    technician_notes = serializers.CharField(required=False, allow_blank=True)
    labor_cost = serializers.IntegerField(required=False, min_value=0)
    parts_cost = serializers.IntegerField(required=False, min_value=0)
    discount = serializers.IntegerField(required=False, min_value=0)
    items = ServiceRecordItemInput(many=True, required=False)


class AttachmentUploadSerializer(serializers.Serializer):
    file = serializers.FileField(validators=[validate_upload])
    caption = serializers.CharField(required=False, allow_blank=True, max_length=120)


class CorrectionSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    record_title = serializers.CharField(source="record.title", read_only=True)
    requested_by_name = serializers.CharField(source="requested_by.full_name", read_only=True)

    class Meta:
        model = ServiceRecordCorrection
        fields = ["id", "record", "record_title", "requested_by_name", "proposed_changes", "previous_values", "reason", "status", "status_display",
                  "review_note", "reviewed_at", "created_at"]
        read_only_fields = ["previous_values", "status", "review_note", "reviewed_at"]
