from celery import shared_task


@shared_task
def expire_quotations_and_rfqs():
    from .services import expire_due

    return expire_due()
