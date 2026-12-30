from django.conf import settings
from django.db import models


class PlatformSetting(models.Model):
    """Runtime-editable, non-secret configuration. Secrets live only in environment variables."""

    class Group(models.TextChoices):
        GENERAL = "general", "عمومی"
        FINANCE = "finance", "مالی"
        PROVIDERS = "providers", "سرویس‌دهنده‌ها"
        LOYALTY = "loyalty", "باشگاه مشتریان"
        BRANDING = "branding", "برند"
        NOTIFICATIONS = "notifications", "اعلان‌ها"

    key = models.SlugField(max_length=60, unique=True)
    group = models.CharField(max_length=14, choices=Group.choices, default=Group.GENERAL)
    label = models.CharField(max_length=120)
    value = models.JSONField()
    value_type = models.CharField(max_length=8, default="str")  # str | int | bool
    description = models.CharField(max_length=255, blank=True)
    updated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["group", "key"]
