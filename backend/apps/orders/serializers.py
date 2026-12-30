from rest_framework import serializers

from common.serializers import UserMiniSerializer

from .models import Order, OrderItem, OrderStatusHistory, ReturnRequest, Shipment, ShipmentItem


class OrderItemSerializer(serializers.ModelSerializer):
    image = serializers.SerializerMethodField()

    class Meta:
        model = OrderItem
        fields = ["id", "product", "product_name", "sku", "quantity", "shipped_quantity", "returned_quantity", "unit_price", "discount", "total",
                  "price_source", "warranty_months", "image"]

    def get_image(self, obj):
        img = obj.product.images.first()
        return img.image.url if img else None


class ShipmentItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="order_item.product_name", read_only=True)

    class Meta:
        model = ShipmentItem
        fields = ["order_item", "product_name", "quantity"]


class ShipmentSerializer(serializers.ModelSerializer):
    items = ShipmentItemSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Shipment
        fields = ["id", "carrier", "method", "tracking_number", "cost", "status", "status_display", "shipped_at", "delivered_at", "note", "items"]


class HistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.CharField(source="changed_by.full_name", read_only=True, default="")

    class Meta:
        model = OrderStatusHistory
        fields = ["from_status", "to_status", "changed_by_name", "note", "created_at"]


class ReturnSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    product_name = serializers.CharField(source="order_item.product_name", read_only=True)
    order_number = serializers.CharField(source="order.number", read_only=True)
    buyer_name = serializers.CharField(source="requested_by.full_name", read_only=True)
    unit_price = serializers.IntegerField(source="order_item.unit_price", read_only=True)

    class Meta:
        model = ReturnRequest
        fields = ["id", "order", "order_number", "order_item", "product_name", "unit_price", "quantity", "reason", "status", "status_display",
                  "buyer_name", "resolution_note", "created_at"]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    shipments = ShipmentSerializer(many=True, read_only=True)
    history = HistorySerializer(many=True, read_only=True)
    returns = ReturnSerializer(many=True, read_only=True)
    buyer = UserMiniSerializer(read_only=True)
    buyer_workshop_name = serializers.CharField(source="buyer_workshop.name", read_only=True, default="")
    supplier_name = serializers.CharField(source="supplier.company_name", read_only=True)
    supplier_slug = serializers.CharField(source="supplier.slug", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    payment_status_display = serializers.CharField(source="get_payment_status_display", read_only=True)
    invoice = serializers.SerializerMethodField()
    repair_number = serializers.CharField(source="repair_order.number", read_only=True, default="")
    has_review = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = ["id", "number", "buyer", "buyer_workshop", "buyer_workshop_name", "supplier", "supplier_name", "supplier_slug", "status",
                  "status_display", "payment_status", "payment_status_display", "source", "subtotal", "discount", "shipping_cost", "tax_amount",
                  "total", "commission_amount", "shipping_city", "shipping_address", "recipient_name", "recipient_phone", "buyer_note",
                  "supplier_note", "rejection_reason", "cancel_reason", "repair_order", "repair_number", "confirmed_at", "shipped_at", "delivered_at",
                  "cancelled_at", "items", "shipments", "history", "returns", "invoice", "has_review", "created_at"]

    def get_invoice(self, obj):
        inv = obj.invoices.exclude(status="void").first()
        return {"id": inv.id, "number": inv.number, "status": inv.status, "total": inv.total} if inv else None

    def get_has_review(self, obj):
        return obj.reviews.filter(product__isnull=True).exists()


class OrderListSerializer(serializers.ModelSerializer):
    supplier_name = serializers.CharField(source="supplier.company_name", read_only=True)
    buyer_name = serializers.CharField(source="buyer.full_name", read_only=True)
    buyer_workshop_name = serializers.CharField(source="buyer_workshop.name", read_only=True, default="")
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    payment_status_display = serializers.CharField(source="get_payment_status_display", read_only=True)
    items_count = serializers.IntegerField(source="items.count", read_only=True)

    class Meta:
        model = Order
        fields = ["id", "number", "supplier", "supplier_name", "buyer_name", "buyer_workshop_name", "status", "status_display", "payment_status",
                  "payment_status_display", "total", "items_count", "source", "created_at"]


class ShippingSerializer(serializers.Serializer):
    city = serializers.CharField(max_length=80)
    address = serializers.CharField(max_length=255)
    recipient_name = serializers.CharField(required=False, allow_blank=True, max_length=100)
    recipient_phone = serializers.CharField(required=False, allow_blank=True, max_length=11)


class CheckoutSerializer(serializers.Serializer):
    shipping = ShippingSerializer()
    coupon_code = serializers.CharField(required=False, allow_blank=True)
    note = serializers.CharField(required=False, allow_blank=True)
    repair_order = serializers.IntegerField(required=False, allow_null=True)


class ShipmentCreateSerializer(serializers.Serializer):
    carrier = serializers.CharField(max_length=80)
    tracking_number = serializers.CharField(required=False, allow_blank=True, max_length=60)
    method = serializers.CharField(required=False, allow_blank=True, max_length=40)
    cost = serializers.IntegerField(min_value=0, default=0)
    note = serializers.CharField(required=False, allow_blank=True)
    items = serializers.ListField(child=serializers.DictField(), required=False)
