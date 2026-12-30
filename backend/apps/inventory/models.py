from django.conf import settings
from django.db import models

from common.models import TimeStampedModel
from common.money import MoneyField


class Inventory(TimeStampedModel):
    """Supplier stock per product per warehouse. `available = quantity - reserved`."""

    product = models.ForeignKey("catalog.Product", on_delete=models.CASCADE, related_name="inventories")
    warehouse = models.ForeignKey("suppliers.SupplierWarehouse", on_delete=models.CASCADE, related_name="inventories")
    quantity = models.IntegerField(default=0)
    reserved = models.IntegerField(default=0)
    low_stock_threshold = models.PositiveIntegerField(default=5)
    avg_cost = MoneyField()
    low_stock_alerted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name_plural = "inventories"
        constraints = [
            models.UniqueConstraint(fields=["product", "warehouse"], name="uniq_inventory"),
            models.CheckConstraint(condition=models.Q(quantity__gte=0), name="inventory_qty_nonneg"),
            models.CheckConstraint(condition=models.Q(reserved__gte=0) & models.Q(reserved__lte=models.F("quantity")), name="inventory_reserved_valid"),
        ]

    @property
    def available(self):
        return self.quantity - self.reserved


class StockMovement(models.Model):
    class Kind(models.TextChoices):
        RECEIPT = "receipt", "رسید کالا"
        ISSUE = "issue", "حواله خروج"
        SALE = "sale", "فروش / ارسال"
        TRANSFER_OUT = "transfer_out", "انتقال (خروج)"
        TRANSFER_IN = "transfer_in", "انتقال (ورود)"
        ADJUSTMENT = "adjustment", "اصلاح موجودی"
        RESERVE = "reserve", "رزرو"
        RELEASE = "release", "آزادسازی رزرو"
        RETURN = "return", "مرجوعی"

    inventory = models.ForeignKey(Inventory, on_delete=models.CASCADE, related_name="movements")
    kind = models.CharField(max_length=14, choices=Kind.choices)
    quantity = models.IntegerField(help_text="Signed change to on-hand quantity (0 for reserve/release)")
    reserved_change = models.IntegerField(default=0)
    quantity_after = models.IntegerField()
    reserved_after = models.IntegerField(default=0)
    unit_cost = MoneyField()
    reference = models.CharField(max_length=60, blank=True)
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class StockReservation(TimeStampedModel):
    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        RELEASED = "released", "آزاد شده"
        CONSUMED = "consumed", "مصرف شده"

    inventory = models.ForeignKey(Inventory, on_delete=models.PROTECT, related_name="reservations")
    order_item = models.ForeignKey("orders.OrderItem", on_delete=models.CASCADE, related_name="reservations")
    quantity = models.PositiveIntegerField()
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.ACTIVE, db_index=True)


class WorkshopStockItem(TimeStampedModel):
    """Workshop-internal inventory — distinct from supplier inventory."""

    workshop = models.ForeignKey("workshops.Workshop", on_delete=models.CASCADE, related_name="stock_items")
    branch = models.ForeignKey("workshops.WorkshopBranch", null=True, blank=True, on_delete=models.SET_NULL, related_name="stock_items")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    name = models.CharField(max_length=160)
    sku = models.CharField(max_length=60, blank=True)
    brand = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=12, default="piece")
    quantity = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    min_quantity = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    avg_cost = MoneyField()
    sale_price = MoneyField()
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    location = models.CharField(max_length=60, blank=True)
    is_active = models.BooleanField(default=True)
    low_stock_alerted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["name"]
        constraints = [models.CheckConstraint(condition=models.Q(quantity__gte=0), name="ws_stock_nonneg")]

    @property
    def is_low(self):
        return self.quantity <= self.min_quantity


class WorkshopStockMovement(models.Model):
    class Kind(models.TextChoices):
        RECEIPT = "receipt", "رسید"
        ISSUE = "issue", "خروج"
        USED = "used", "مصرف در تعمیر"
        TRANSFER_OUT = "transfer_out", "انتقال (خروج)"
        TRANSFER_IN = "transfer_in", "انتقال (ورود)"
        ADJUSTMENT = "adjustment", "اصلاح"

    item = models.ForeignKey(WorkshopStockItem, on_delete=models.CASCADE, related_name="movements")
    kind = models.CharField(max_length=14, choices=Kind.choices)
    quantity = models.DecimalField(max_digits=12, decimal_places=2)
    quantity_after = models.DecimalField(max_digits=12, decimal_places=2)
    unit_cost = MoneyField()
    repair_order = models.ForeignKey("repairs.RepairOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    purchase_order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    note = models.CharField(max_length=255, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at", "-id"]
