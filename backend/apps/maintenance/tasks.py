from celery import shared_task


@shared_task(bind=True, autoretry_for=(Exception,), retry_backoff=True, max_retries=3)
def generate_maintenance_reminders(self):
    """Recompute schedules (time passes even when mileage doesn't) and emit idempotent reminders."""
    from apps.vehicles.models import Vehicle

    from .services import generate_reminders, recompute_vehicle_schedules

    for vehicle in Vehicle.objects.all().select_related("trim").iterator(chunk_size=200):
        recompute_vehicle_schedules(vehicle)
    return generate_reminders()
