from django.conf import settings
from django.db import models

from common.models import TimeStampedModel


class Warranty(TimeStampedModel):
    class Type(models.TextChoices):
        PART = "part", "گارانتی قطعه"
        SERVICE = "service", "گارانتی خدمات"
        COMPONENT = "component", "گارانتی قطعه تعویضی"

    class Status(models.TextChoices):
        ACTIVE = "active", "فعال"
        EXPIRED = "expired", "منقضی شده"
        CLAIMED = "claimed", "در حال رسیدگی"
        VOID = "void", "باطل شده"

    number = models.CharField(max_length=24, unique=True)
    warranty_type = models.CharField(max_length=10, choices=Type.choices)
    issuer_workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.PROTECT, related_name="warranties")
    issuer_supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.PROTECT, related_name="warranties")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="warranties")
    vehicle = models.ForeignKey("vehicles.Vehicle", null=True, blank=True, on_delete=models.SET_NULL, related_name="warranties")
    covered_item = models.CharField(max_length=200)
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    order = models.ForeignKey("orders.Order", null=True, blank=True, on_delete=models.SET_NULL, related_name="warranties")
    order_item = models.ForeignKey("orders.OrderItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    repair_order = models.ForeignKey("repairs.RepairOrder", null=True, blank=True, on_delete=models.SET_NULL, related_name="warranties")
    repair_item = models.ForeignKey("repairs.RepairOrderItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    starts_on = models.DateField()
    expires_on = models.DateField(db_index=True)
    mileage_limit_km = models.PositiveIntegerField(null=True, blank=True)
    conditions = models.TextField(blank=True)
    status = models.CharField(max_length=8, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    expiry_notified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]


class WarrantyClaim(TimeStampedModel):
    class Status(models.TextChoices):
        SUBMITTED = "submitted", "ثبت شده"
        UNDER_REVIEW = "under_review", "در حال بررسی"
        APPROVED = "approved", "تأیید شد"
        REJECTED = "rejected", "رد شد"
        RESOLVED = "resolved", "حل شد"

    warranty = models.ForeignKey(Warranty, on_delete=models.CASCADE, related_name="claims")
    claimant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    description = models.TextField()
    attachment = models.FileField(upload_to="private/warranty-claims/", null=True, blank=True)
    status = models.CharField(max_length=14, choices=Status.choices, default=Status.SUBMITTED, db_index=True)
    resolution = models.TextField(blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
