from django.conf import settings
from django.db import models

from common.models import TimeStampedModel
from common.money import MoneyField


class Cart(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cart")


class CartItem(TimeStampedModel):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="+")
    quantity = models.PositiveIntegerField(default=1)

    class Meta:
        ordering = ["id"]
        constraints = [models.UniqueConstraint(fields=["cart", "product"], name="uniq_cart_product")]


class Order(TimeStampedModel):
    class Status(models.TextChoices):
        NEW = "new", "جدید"
        AWAITING_CONFIRMATION = "awaiting_confirmation", "در انتظار تأیید"
        CONFIRMED = "confirmed", "تأیید شد"
        PREPARING = "preparing", "در حال آماده‌سازی"
        READY_TO_SHIP = "ready_to_ship", "آماده ارسال"
        SHIPPED = "shipped", "ارسال شد"
        IN_TRANSIT = "in_transit", "در مسیر"
        DELIVERED = "delivered", "تحویل شد"
        CANCELLED = "cancelled", "لغو شد"
        RETURN_REQUESTED = "return_requested", "درخواست مرجوعی"
        RETURNED = "returned", "مرجوع شد"
        REFUNDED = "refunded", "بازپرداخت شد"

    class PaymentStatus(models.TextChoices):
        UNPAID = "unpaid", "پرداخت نشده"
        PAID = "paid", "پرداخت شده"
        CREDIT = "credit", "اعتباری (پرداخت بعدی)"
        PARTIALLY_REFUNDED = "partially_refunded", "بخشی بازپرداخت شد"
        REFUNDED = "refunded", "بازپرداخت شد"

    class Source(models.TextChoices):
        CART = "cart", "سبد خرید"
        RFQ = "rfq", "استعلام"
        REORDER = "reorder", "سفارش مجدد"

    number = models.CharField(max_length=20, unique=True)
    buyer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="orders")
    buyer_workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.SET_NULL, related_name="purchase_orders")
    supplier = models.ForeignKey("suppliers.SupplierProfile", on_delete=models.PROTECT, related_name="orders")
    warehouse = models.ForeignKey("suppliers.SupplierWarehouse", null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    repair_order = models.ForeignKey("repairs.RepairOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="parts_orders")
    purchase_request = models.ForeignKey("procurement.PurchaseRequest", null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.AWAITING_CONFIRMATION, db_index=True)
    payment_status = models.CharField(max_length=20, choices=PaymentStatus.choices, default=PaymentStatus.UNPAID, db_index=True)
    source = models.CharField(max_length=10, choices=Source.choices, default=Source.CART)
    subtotal = MoneyField()
    discount = MoneyField()
    shipping_cost = MoneyField()
    tax_amount = MoneyField()
    total = MoneyField()
    commission_amount = MoneyField()
    coupon = models.ForeignKey("promotions.Coupon", null=True, blank=True, on_delete=models.SET_NULL, related_name="orders")
    shipping_city = models.CharField(max_length=80, blank=True)
    shipping_address = models.CharField(max_length=255, blank=True)
    recipient_name = models.CharField(max_length=100, blank=True)
    recipient_phone = models.CharField(max_length=11, blank=True)
    buyer_note = models.TextField(blank=True)
    supplier_note = models.TextField(blank=True)
    rejection_reason = models.CharField(max_length=255, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    shipped_at = models.DateTimeField(null=True, blank=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    settled = models.BooleanField(default=False, help_text="Supplier proceeds credited to supplier wallet")

    class Meta:
        ordering = ["-created_at"]
        indexes = [models.Index(fields=["supplier", "status"]), models.Index(fields=["buyer", "status"])]

    def __str__(self):
        return self.number


class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", on_delete=models.PROTECT, related_name="order_items")
    product_name = models.CharField(max_length=200)
    sku = models.CharField(max_length=60)
    quantity = models.PositiveIntegerField()
    shipped_quantity = models.PositiveIntegerField(default=0)
    returned_quantity = models.PositiveIntegerField(default=0)
    unit_price = MoneyField()
    discount = MoneyField()
    total = MoneyField()
    price_source = models.CharField(max_length=20, default="base")
    warranty_months = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["id"]
        constraints = [models.CheckConstraint(condition=models.Q(shipped_quantity__lte=models.F("quantity")), name="shipped_lte_qty")]


class Shipment(TimeStampedModel):
    class Status(models.TextChoices):
        SHIPPED = "shipped", "ارسال شد"
        IN_TRANSIT = "in_transit", "در مسیر"
        DELIVERED = "delivered", "تحویل شد"
        FAILED = "failed", "ناموفق"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="shipments")
    carrier = models.CharField(max_length=80)
    method = models.CharField(max_length=40, blank=True)
    tracking_number = models.CharField(max_length=60, blank=True)
    cost = MoneyField()
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SHIPPED)
    shipped_at = models.DateTimeField(auto_now_add=True)
    delivered_at = models.DateTimeField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)


class ShipmentItem(models.Model):
    shipment = models.ForeignKey(Shipment, on_delete=models.CASCADE, related_name="items")
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name="shipment_items")
    quantity = models.PositiveIntegerField()


class OrderStatusHistory(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="history")
    from_status = models.CharField(max_length=24, blank=True)
    to_status = models.CharField(max_length=24)
    changed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]


class ReturnRequest(TimeStampedModel):
    class Status(models.TextChoices):
        REQUESTED = "requested", "درخواست شده"
        APPROVED = "approved", "تأیید شد"
        REJECTED = "rejected", "رد شد"
        RECEIVED = "received", "کالا دریافت شد"
        REFUNDED = "refunded", "بازپرداخت شد"

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="returns")
    order_item = models.ForeignKey(OrderItem, on_delete=models.CASCADE, related_name="returns")
    quantity = models.PositiveIntegerField()
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.REQUESTED, db_index=True)
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    resolution_note = models.CharField(max_length=255, blank=True)
    refund = models.ForeignKey("finance.Refund", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
