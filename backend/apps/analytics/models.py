from django.db import models


class DailyMetric(models.Model):
    """Pre-aggregated daily metric, refreshed idempotently by a periodic task."""

    date = models.DateField(db_index=True)
    metric = models.CharField(max_length=40)
    scope_type = models.CharField(max_length=12, default="platform")  # platform | workshop | supplier
    scope_id = models.PositiveBigIntegerField(default=0)
    value = models.BigIntegerField(default=0)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["date"]
        constraints = [models.UniqueConstraint(fields=["date", "metric", "scope_type", "scope_id"], name="uniq_daily_metric")]
