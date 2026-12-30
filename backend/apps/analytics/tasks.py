from celery import shared_task


@shared_task
def aggregate_daily_metrics(days: int = 2):
    from .services import aggregate

    return aggregate(days)
