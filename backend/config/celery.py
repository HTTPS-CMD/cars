import os

from celery import Celery
from celery.schedules import crontab

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

app = Celery("cars")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()

app.conf.beat_schedule = {
    "maintenance-reminders": {"task": "apps.maintenance.tasks.generate_maintenance_reminders", "schedule": crontab(minute=0, hour="*/6")},
    "appointment-reminders": {"task": "apps.appointments.tasks.send_appointment_reminders", "schedule": crontab(minute="*/15")},
    "overdue-appointments": {"task": "apps.appointments.tasks.mark_overdue_appointments", "schedule": crontab(minute="*/30")},
    "sms-retry": {"task": "apps.notifications.tasks.retry_failed_sms", "schedule": crontab(minute="*/5")},
    "expire-quotations": {"task": "apps.procurement.tasks.expire_quotations_and_rfqs", "schedule": crontab(minute="*/30")},
    "expire-promotions": {"task": "apps.promotions.tasks.expire_promotions", "schedule": crontab(minute=10, hour="*")},
    "warranty-expiration": {"task": "apps.warranties.tasks.notify_expiring_warranties", "schedule": crontab(minute=0, hour=9)},
    "low-stock-alerts": {"task": "apps.inventory.tasks.low_stock_alerts", "schedule": crontab(minute=0, hour="*/4")},
    "subscription-expiration": {"task": "apps.subscriptions.tasks.process_subscriptions", "schedule": crontab(minute=30, hour=8)},
    "pending-settlements": {"task": "apps.finance.tasks.process_pending_settlements", "schedule": crontab(minute=0, hour=2)},
    "analytics-aggregation": {"task": "apps.analytics.tasks.aggregate_daily_metrics", "schedule": crontab(minute=15, hour="*")},
    "cleanup-temporary-data": {"task": "apps.accounts.tasks.cleanup_expired_data", "schedule": crontab(minute=45, hour=3)},
}
