from django.conf import settings
from django.db import models

from common.models import TimeStampedModel
from common.money import MoneyField


class PurchaseRequest(TimeStampedModel):
    class Status(models.TextChoices):
        OPEN = "open", "باز"
        RFQ_SENT = "rfq_sent", "استعلام ارسال شد"
        ORDERED = "ordered", "سفارش داده شد"
        CLOSED = "closed", "بسته شد"
        CANCELLED = "cancelled", "لغو شد"

    workshop = models.ForeignKey("workshops.Workshop", on_delete=models.CASCADE, related_name="purchase_requests")
    repair_order = models.ForeignKey("repairs.RepairOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="purchase_requests")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    note = models.TextField(blank=True)

    class Meta:
        ordering = ["-created_at"]


class PurchaseRequestItem(models.Model):
    request = models.ForeignKey(PurchaseRequest, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    repair_item = models.ForeignKey("repairs.RepairOrderItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    description = models.CharField(max_length=200)
    quantity = models.PositiveIntegerField(default=1)


class RFQ(TimeStampedModel):
    class Status(models.TextChoices):
        OPEN = "open", "در حال دریافت پیشنهاد"
        AWARDED = "awarded", "برنده انتخاب شد"
        CLOSED = "closed", "بسته شد"
        EXPIRED = "expired", "منقضی شد"
        CANCELLED = "cancelled", "لغو شد"

    number = models.CharField(max_length=20, unique=True)
    workshop = models.ForeignKey("workshops.Workshop", on_delete=models.CASCADE, related_name="rfqs")
    requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    purchase_request = models.ForeignKey(PurchaseRequest, null=True, blank=True, on_delete=models.SET_NULL, related_name="rfqs")
    title = models.CharField(max_length=160)
    vehicle_brand = models.ForeignKey("vehicles.VehicleBrand", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    vehicle_model = models.ForeignKey("vehicles.VehicleModel", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    vehicle_year = models.PositiveSmallIntegerField(null=True, blank=True)
    delivery_city = models.CharField(max_length=80)
    delivery_address = models.CharField(max_length=255, blank=True)
    delivery_deadline = models.DateField(null=True, blank=True)
    response_deadline = models.DateTimeField()
    notes = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.OPEN, db_index=True)
    awarded_quotation = models.ForeignKey("procurement.SupplierQuotation", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.number


class RFQItem(models.Model):
    rfq = models.ForeignKey(RFQ, on_delete=models.CASCADE, related_name="items")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    category = models.ForeignKey("catalog.ProductCategory", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    description = models.CharField(max_length=200)
    part_number = models.CharField(max_length=60, blank=True)
    quantity = models.PositiveIntegerField(default=1)
    specifications = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["id"]


class RFQRecipient(models.Model):
    rfq = models.ForeignKey(RFQ, on_delete=models.CASCADE, related_name="recipients")
    supplier = models.ForeignKey("suppliers.SupplierProfile", on_delete=models.CASCADE, related_name="rfq_invitations")
    notified_at = models.DateTimeField(auto_now_add=True)
    viewed_at = models.DateTimeField(null=True, blank=True)
    declined = models.BooleanField(default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["rfq", "supplier"], name="uniq_rfq_recipient")]


class SupplierQuotation(TimeStampedModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "ارسال شده"
        COUNTERED = "countered", "پیشنهاد متقابل"
        ACCEPTED = "accepted", "پذیرفته شد"
        REJECTED = "rejected", "رد شد"
        EXPIRED = "expired", "منقضی شد"
        WITHDRAWN = "withdrawn", "پس گرفته شد"

    rfq = models.ForeignKey(RFQ, on_delete=models.CASCADE, related_name="quotations")
    supplier = models.ForeignKey("suppliers.SupplierProfile", on_delete=models.CASCADE, related_name="quotations")
    submitted_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    items_total = MoneyField()
    delivery_cost = MoneyField()
    total = MoneyField()
    counter_total = MoneyField(help_text="Buyer counteroffer for the full quotation; 0 = none")
    delivery_days = models.PositiveSmallIntegerField(default=1)
    warranty_terms = models.CharField(max_length=255, blank=True)
    payment_terms = models.CharField(max_length=160, blank=True)
    valid_until = models.DateTimeField()
    notes = models.TextField(blank=True)
    revision = models.PositiveSmallIntegerField(default=1)
    order = models.OneToOneField("orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="source_quotation")

    class Meta:
        ordering = ["total"]
        constraints = [models.UniqueConstraint(fields=["rfq", "supplier"], name="uniq_quotation_per_supplier")]


class QuotationItem(models.Model):
    quotation = models.ForeignKey(SupplierQuotation, on_delete=models.CASCADE, related_name="items")
    rfq_item = models.ForeignKey(RFQItem, on_delete=models.CASCADE, related_name="quoted_items")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    unit_price = MoneyField()
    available_quantity = models.PositiveIntegerField()
    min_order_qty = models.PositiveIntegerField(default=1)
    warranty_months = models.PositiveSmallIntegerField(default=0)
    brand_name = models.CharField(max_length=80, blank=True)
    notes = models.CharField(max_length=255, blank=True)


class NegotiationMessage(models.Model):
    quotation = models.ForeignKey(SupplierQuotation, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    body = models.TextField()
    proposed_total = MoneyField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at"]
