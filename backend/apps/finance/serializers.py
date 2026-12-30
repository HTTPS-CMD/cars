from rest_framework import serializers

from .models import Commission, Invoice, InvoiceItem, Payment, Refund, Settlement, Wallet, WalletTransaction


class InvoiceItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = InvoiceItem
        fields = ["id", "description", "item_type", "quantity", "unit_price", "discount", "total"]


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True, read_only=True)
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    issuer_name = serializers.SerializerMethodField()
    customer_name = serializers.CharField(source="customer.full_name", read_only=True)
    customer_phone = serializers.CharField(source="customer.phone", read_only=True)
    balance_due = serializers.IntegerField(read_only=True)
    repair_number = serializers.CharField(source="repair_order.number", read_only=True, default="")
    order_number = serializers.CharField(source="order.number", read_only=True, default="")
    vehicle_name = serializers.SerializerMethodField()
    payments = serializers.SerializerMethodField()

    class Meta:
        model = Invoice
        fields = ["id", "number", "kind", "kind_display", "is_preliminary", "issuer_name", "issuer_workshop", "issuer_supplier", "customer_name",
                  "customer_phone", "repair_order", "repair_number", "order", "order_number", "vehicle_name", "subtotal", "discount", "shipping", "tax",
                  "total", "paid_amount", "balance_due", "status", "status_display", "issued_at", "due_date", "notes", "items", "payments", "created_at"]

    def get_issuer_name(self, obj):
        if obj.issuer_workshop_id:
            return obj.issuer_workshop.name
        if obj.issuer_supplier_id:
            return obj.issuer_supplier.company_name
        return "پلتفرم CARS"

    def get_vehicle_name(self, obj):
        return obj.repair_order.vehicle.display_name if obj.repair_order_id else ""

    def get_payments(self, obj):
        return [{"id": p.id, "number": p.number, "amount": p.amount, "method": p.get_method_display(), "status": p.status, "paid_at": p.paid_at,
                 "ref_id": p.ref_id} for p in obj.payments.all()]


class PaymentSerializer(serializers.ModelSerializer):
    method_display = serializers.CharField(source="get_method_display", read_only=True)
    purpose_display = serializers.CharField(source="get_purpose_display", read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    invoice_number = serializers.CharField(source="invoice.number", read_only=True, default="")
    order_number = serializers.CharField(source="order.number", read_only=True, default="")
    payer_name = serializers.CharField(source="payer.full_name", read_only=True)

    class Meta:
        model = Payment
        fields = ["id", "number", "payer_name", "purpose", "purpose_display", "invoice", "invoice_number", "order", "order_number", "amount",
                  "refunded_amount", "method", "method_display", "provider", "status", "status_display", "ref_id", "card_mask", "paid_at", "description",
                  "created_at"]


class WalletSerializer(serializers.ModelSerializer):
    class Meta:
        model = Wallet
        fields = ["id", "owner_type", "balance", "is_frozen", "updated_at"]


class WalletTxSerializer(serializers.ModelSerializer):
    kind_display = serializers.CharField(source="get_kind_display", read_only=True)
    reason_display = serializers.CharField(source="get_reason_display", read_only=True)

    class Meta:
        model = WalletTransaction
        fields = ["id", "kind", "kind_display", "reason", "reason_display", "amount", "balance_after", "reference_type", "reference_id", "description",
                  "created_at"]


class RefundSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    payment_number = serializers.CharField(source="payment.number", read_only=True)
    payment_amount = serializers.IntegerField(source="payment.amount", read_only=True)
    requested_by_name = serializers.CharField(source="requested_by.full_name", read_only=True)

    class Meta:
        model = Refund
        fields = ["id", "number", "payment", "payment_number", "payment_amount", "amount", "reason", "status", "status_display", "requested_by_name",
                  "review_note", "processed_at", "created_at"]
        read_only_fields = ["status", "review_note", "processed_at"]


class SettlementSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = Settlement
        fields = ["id", "number", "supplier", "workshop", "owner_name", "amount", "status", "status_display", "iban_masked", "bank_reference", "paid_at",
                  "note", "created_at"]

    def get_owner_name(self, obj):
        return obj.supplier.company_name if obj.supplier_id else obj.workshop.name if obj.workshop_id else ""


class CommissionSerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(source="order.number", read_only=True, default="")
    repair_number = serializers.CharField(source="repair_order.number", read_only=True, default="")
    owner_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Commission
        fields = ["id", "order", "order_number", "repair_order", "repair_number", "owner_name", "base_amount", "rate_bp", "amount", "status",
                  "status_display", "created_at"]

    def get_owner_name(self, obj):
        return obj.supplier.company_name if obj.supplier_id else obj.workshop.name if obj.workshop_id else ""
