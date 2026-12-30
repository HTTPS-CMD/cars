from rest_framework import serializers

from .models import RFQ, NegotiationMessage, PurchaseRequest, PurchaseRequestItem, QuotationItem, RFQItem, SupplierQuotation


class PRItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = PurchaseRequestItem
        fields = ["id", "product", "repair_item", "description", "quantity"]


class PurchaseRequestSerializer(serializers.ModelSerializer):
    items = PRItemSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    repair_number = serializers.CharField(source="repair_order.number", read_only=True, default="")
    requested_by_name = serializers.CharField(source="requested_by.full_name", read_only=True)

    class Meta:
        model = PurchaseRequest
        fields = ["id", "repair_order", "repair_number", "requested_by_name", "status", "status_display", "note", "items", "created_at"]


class RFQItemSerializer(serializers.ModelSerializer):
    product_name = serializers.CharField(source="product.name", read_only=True, default="")
    category_name = serializers.CharField(source="category.name", read_only=True, default="")

    class Meta:
        model = RFQItem
        fields = ["id", "product", "product_name", "category", "category_name", "description", "part_number", "quantity", "specifications"]


class QuotationItemSerializer(serializers.ModelSerializer):
    rfq_item_description = serializers.CharField(source="rfq_item.description", read_only=True)
    requested_quantity = serializers.IntegerField(source="rfq_item.quantity", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True, default="")

    class Meta:
        model = QuotationItem
        fields = ["id", "rfq_item", "rfq_item_description", "requested_quantity", "product", "product_name", "unit_price", "available_quantity",
                  "min_order_qty", "warranty_months", "brand_name", "notes"]


class MessageSerializer(serializers.ModelSerializer):
    sender_name = serializers.CharField(source="sender.full_name", read_only=True)

    class Meta:
        model = NegotiationMessage
        fields = ["id", "sender", "sender_name", "body", "proposed_total", "created_at"]


class QuotationSerializer(serializers.ModelSerializer):
    items = QuotationItemSerializer(many=True, read_only=True)
    messages = MessageSerializer(many=True, read_only=True)
    supplier_name = serializers.CharField(source="supplier.company_name", read_only=True)
    supplier_city = serializers.CharField(source="supplier.city", read_only=True)
    supplier_rating = serializers.DecimalField(source="supplier.rating_avg", max_digits=3, decimal_places=2, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    rfq_number = serializers.CharField(source="rfq.number", read_only=True)
    rfq_title = serializers.CharField(source="rfq.title", read_only=True)
    order_number = serializers.CharField(source="order.number", read_only=True, default="")

    class Meta:
        model = SupplierQuotation
        fields = ["id", "rfq", "rfq_number", "rfq_title", "supplier", "supplier_name", "supplier_city", "supplier_rating", "status", "status_display",
                  "items_total", "delivery_cost", "total", "counter_total", "delivery_days", "warranty_terms", "payment_terms", "valid_until", "notes",
                  "revision", "order", "order_number", "items", "messages", "created_at", "updated_at"]


class RFQSerializer(serializers.ModelSerializer):
    items = RFQItemSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    workshop_name = serializers.CharField(source="workshop.name", read_only=True)
    workshop_city = serializers.CharField(source="workshop.city", read_only=True)
    vehicle_brand_name = serializers.CharField(source="vehicle_brand.name", read_only=True, default="")
    vehicle_model_name = serializers.CharField(source="vehicle_model.name", read_only=True, default="")
    quotations_count = serializers.SerializerMethodField()
    recipients_count = serializers.SerializerMethodField()
    my_quotation = serializers.SerializerMethodField()

    class Meta:
        model = RFQ
        fields = ["id", "number", "workshop", "workshop_name", "workshop_city", "title", "vehicle_brand", "vehicle_brand_name", "vehicle_model",
                  "vehicle_model_name", "vehicle_year", "delivery_city", "delivery_address", "delivery_deadline", "response_deadline", "notes", "status",
                  "status_display", "awarded_quotation", "purchase_request", "items", "quotations_count", "recipients_count", "my_quotation", "created_at"]

    def get_quotations_count(self, obj):
        return obj.quotations.count()

    def get_recipients_count(self, obj):
        return obj.recipients.count()

    def get_my_quotation(self, obj):
        sup = self.context.get("supplier")
        if not sup:
            return None
        q = obj.quotations.filter(supplier=sup).first()
        return QuotationSerializer(q).data if q else None


class RFQItemInput(serializers.Serializer):
    product = serializers.IntegerField(required=False, allow_null=True)
    category = serializers.IntegerField(required=False, allow_null=True)
    description = serializers.CharField(max_length=200)
    part_number = serializers.CharField(required=False, allow_blank=True, max_length=60)
    quantity = serializers.IntegerField(min_value=1)
    specifications = serializers.CharField(required=False, allow_blank=True, max_length=255)


class RFQCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=160)
    delivery_city = serializers.CharField(max_length=80)
    delivery_address = serializers.CharField(required=False, allow_blank=True)
    delivery_deadline = serializers.DateField(required=False, allow_null=True)
    response_deadline = serializers.DateTimeField()
    notes = serializers.CharField(required=False, allow_blank=True)
    vehicle_brand = serializers.IntegerField(required=False, allow_null=True)
    vehicle_model = serializers.IntegerField(required=False, allow_null=True)
    vehicle_year = serializers.IntegerField(required=False, allow_null=True)
    purchase_request = serializers.IntegerField(required=False, allow_null=True)
    supplier_ids = serializers.ListField(child=serializers.IntegerField(), required=False)
    items = RFQItemInput(many=True)


class QuoteItemInput(serializers.Serializer):
    rfq_item_id = serializers.IntegerField()
    product = serializers.IntegerField(required=False, allow_null=True)
    unit_price = serializers.IntegerField(min_value=1)
    available_quantity = serializers.IntegerField(min_value=0)
    min_order_qty = serializers.IntegerField(min_value=1, default=1)
    warranty_months = serializers.IntegerField(min_value=0, default=0)
    brand_name = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)


class QuoteSubmitSerializer(serializers.Serializer):
    items = QuoteItemInput(many=True)
    delivery_cost = serializers.IntegerField(min_value=0, default=0)
    delivery_days = serializers.IntegerField(min_value=0, default=1)
    valid_until = serializers.DateTimeField()
    warranty_terms = serializers.CharField(required=False, allow_blank=True)
    payment_terms = serializers.CharField(required=False, allow_blank=True)
    notes = serializers.CharField(required=False, allow_blank=True)
