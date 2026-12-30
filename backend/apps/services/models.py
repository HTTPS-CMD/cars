from django.db import models

from common.models import TimeStampedModel


class ServiceCategory(TimeStampedModel):
    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=90, unique=True, allow_unicode=True)
    icon = models.CharField(max_length=40, blank=True, help_text="Lucide icon name")
    description = models.TextField(blank=True)
    sort = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["sort", "name"]

    def __str__(self):
        return self.name


class Service(TimeStampedModel):
    """Platform-wide catalog of services; workshops publish priced offerings of these."""

    category = models.ForeignKey(ServiceCategory, on_delete=models.PROTECT, related_name="services")
    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True, allow_unicode=True)
    description = models.TextField(blank=True)
    default_duration_minutes = models.PositiveIntegerField(default=60)
    maintenance_item = models.ForeignKey("maintenance.MaintenanceItem", null=True, blank=True, on_delete=models.SET_NULL, related_name="services")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["category__sort", "name"]
        constraints = [models.UniqueConstraint(fields=["category", "name"], name="uniq_service_name")]

    def __str__(self):
        return self.name
