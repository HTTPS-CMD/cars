from django.conf import settings
from django.db import models
from django.db.models import Q

from common.models import TimeStampedModel


class CustomerProfile(TimeStampedModel):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="customer_profile")
    birth_date = models.DateField(null=True, blank=True)
    address = models.CharField(max_length=255, blank=True)
    lat = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    lng = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    marketing_opt_in = models.BooleanField(default=True)


class Favorite(TimeStampedModel):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites")
    workshop = models.ForeignKey("workshops.Workshop", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    supplier = models.ForeignKey("suppliers.SupplierProfile", null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    product = models.ForeignKey("catalog.Product", null=True, blank=True, on_delete=models.CASCADE, related_name="+")

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "workshop"], condition=Q(workshop__isnull=False), name="uniq_fav_workshop"),
            models.UniqueConstraint(fields=["user", "supplier"], condition=Q(supplier__isnull=False), name="uniq_fav_supplier"),
            models.UniqueConstraint(fields=["user", "product"], condition=Q(product__isnull=False), name="uniq_fav_product"),
            models.CheckConstraint(
                condition=(
                    Q(workshop__isnull=False, supplier__isnull=True, product__isnull=True)
                    | Q(workshop__isnull=True, supplier__isnull=False, product__isnull=True)
                    | Q(workshop__isnull=True, supplier__isnull=True, product__isnull=False)
                ),
                name="fav_exactly_one_target",
            ),
        ]
