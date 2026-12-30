from django.db import IntegrityError, transaction
from django.db.models import Avg, Count
from django.utils import timezone

from apps.administration.services import get_setting
from common.exceptions import BusinessError

from .models import Review


def _refresh_rating(obj, field):
    agg = Review.objects.filter(**{field: obj}, status=Review.Status.PUBLISHED).aggregate(a=Avg("rating"), c=Count("id"))
    obj.rating_avg = round(agg["a"] or 0, 2)
    obj.rating_count = agg["c"]
    obj.save(update_fields=["rating_avg", "rating_count"])


def refresh_target(review):
    if review.workshop_id:
        _refresh_rating(review.workshop, "workshop")
    if review.supplier_id:
        _refresh_rating(review.supplier, "supplier")
    if review.product_id:
        _refresh_rating(review.product, "product")


@transaction.atomic
def create_review(user, *, rating, comment="", title="", repair_order=None, appointment=None, order=None, product=None):
    """Only eligible, completed transactions may be reviewed; one review per transaction."""
    data = {"author": user, "rating": int(rating), "comment": comment, "title": title}
    if repair_order is not None:
        if repair_order.customer_id != user.id or repair_order.status not in ("ready", "delivered"):
            raise BusinessError("فقط پس از تکمیل تعمیر می‌توانید نظر ثبت کنید.", code="review_not_eligible")
        data.update(repair_order=repair_order, workshop=repair_order.workshop)
    elif appointment is not None:
        if appointment.customer_id != user.id or appointment.status != "completed":
            raise BusinessError("فقط برای نوبت‌های انجام‌شده می‌توانید نظر ثبت کنید.", code="review_not_eligible")
        data.update(appointment=appointment, workshop=appointment.workshop)
    elif order is not None:
        if order.buyer_id != user.id or order.status not in ("delivered", "returned", "refunded"):
            raise BusinessError("فقط برای سفارش‌های تحویل‌شده می‌توانید نظر ثبت کنید.", code="review_not_eligible")
        if product is not None and not order.items.filter(product=product).exists():
            raise BusinessError("این کالا در سفارش شما نبوده است.")
        data.update(order=order, supplier=order.supplier, product=product)
    else:
        raise BusinessError("ثبت نظر فقط برای خدمات و خریدهای انجام‌شده امکان‌پذیر است.", code="review_not_eligible")
    if not 1 <= int(rating) <= 5:
        raise BusinessError("امتیاز باید بین ۱ تا ۵ باشد.")
    try:
        with transaction.atomic():
            review = Review.objects.create(**data)
    except IntegrityError as exc:
        raise BusinessError("شما قبلاً برای این مورد نظر ثبت کرده‌اید.", code="duplicate_review") from exc
    refresh_target(review)
    from apps.promotions.services import add_points

    add_points(user, int(get_setting("review_reward_points", 0) or 0), "review", "review", review.pk, "ثبت نظر")
    from apps.notifications.services import notify

    owner = review.workshop.owner if review.workshop_id else review.supplier.owner
    notify(owner, "review", "نظر جدید", f"یک نظر {review.rating} ستاره ثبت شد.", entity=review)
    return review


def respond(review, user, text):
    review.response, review.responded_at, review.responded_by = text, timezone.now(), user
    review.save(update_fields=["response", "responded_at", "responded_by", "updated_at"])
    return review


def moderate(review, status):
    if status not in Review.Status.values:
        raise BusinessError("وضعیت نامعتبر است.")
    review.status = status
    review.save(update_fields=["status", "updated_at"])
    refresh_target(review)
    return review
