from rest_framework import serializers

from .models import Inventory, StockMovement, WorkshopStockItem, WorkshopStockMovement


class InventorySerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True)
    sku = serializers.CharField(source="product.sku", read_only=True)
    warehouse_name = serializers.CharField(source="warehouse.name", read_only=True)
    available = serializers.IntegerField(read_only=True)
    is_low = serializers.SerializerMethodField()
    value = serializers.SerializerMethodField()

    class Meta:
        model = Inventory
        fields = ["id", "product", "product_name", "sku", "warehouse", "warehouse_name", "quantity", "reserved", "available", "low_stock_threshold",
                  "avg_cost", "is_low", "value", "updated_at"]
        read_only_fields = ["quantity", "reserved", "avg_cost"]

    def get_is_low(self, obj):
        return obj.available <= obj.low_stock_threshold

    def get_value(self, obj):
        return obj.quantity * obj.avg_cost


class MovementSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    product_name = serializers.CharField(source="inventory.product.name", read_only=True)
    warehouse_name = serializers.CharField(source="inventory.warehouse.name", read_only=True)
    created_by_name = serializers.CharField(source="created_by.full_name", read_only=True, default="")

    class Meta:
        model = StockMovement
        fields = ["id", "kind", "kind_display", "product_name", "warehouse_name", "quantity", "reserved_change", "quantity_after", "reserved_after",
                  "unit_cost", "reference", "note", "created_by_name", "created_at"]


class StockOperationSerializer(serializers.Serializer):
    product = serializers.IntegerField()
    warehouse = serializers.IntegerField()
    quantity = serializers.IntegerField(min_value=0)
    unit_cost = serializers.IntegerField(min_value=0, default=0)
    to_warehouse = serializers.IntegerField(required=False)
    note = serializers.CharField(required=False, allow_blank=True, max_length=255)
    reference = serializers.CharField(required=False, allow_blank=True, max_length=60)


class WorkshopStockSerializer(serializers.ModelSerializer):
    branch_name = serializers.CharField(source="branch.name", read_only=True, default="")
    supplier_name = serializers.CharField(source="supplier.company_name", read_only=True, default="")
    is_low = serializers.BooleanField(read_only=True)
    value = serializers.SerializerMethodField()

    class Meta:
        model = WorkshopStockItem
        fields = ["id", "branch", "branch_name", "product", "name", "sku", "brand", "unit", "quantity", "min_quantity", "avg_cost", "sale_price",
                  "supplier", "supplier_name", "location", "is_active", "is_low", "value", "updated_at"]
        read_only_fields = ["quantity", "avg_cost"]

    def get_value(self, obj):
        return int(obj.quantity * obj.avg_cost)


class WorkshopMovementSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    item_name = serializers.CharField(source="item.name", read_only=True)
    repair_number = serializers.CharField(source="repair_order.number", read_only=True, default="")
    order_number = serializers.CharField(source="purchase_order.number", read_only=True, default="")

    class Meta:
        model = WorkshopStockMovement
        fields = ["id", "item", "item_name", "kind", "kind_display", "quantity", "quantity_after", "unit_cost", "repair_number", "order_number", "note",
                  "created_at"]
