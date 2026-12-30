from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from common.exceptions import BusinessError

from .models import Subscription, SubscriptionPlan


def active_subscription(*, workshop=None, supplier=None, user=None):
    qs = Subscription.objects.filter(status=Subscription.Status.ACTIVE, ends_at__gt=timezone.now())
    if workshop is not None:
        qs = qs.filter(workshop=workshop)
    elif supplier is not None:
        qs = qs.filter(supplier=supplier)
    else:
        qs = qs.filter(user=user)
    return qs.select_related("plan").order_by("-ends_at").first()


def active_plan_for(**kw):
    sub = active_subscription(**kw)
    return sub.plan if sub else None


@transaction.atomic
def subscribe(plan: SubscriptionPlan, *, workshop=None, supplier=None, user=None, requested_by=None):
    expected = "workshop" if workshop else "supplier" if supplier else "customer"
    if plan.audience != expected or not plan.is_active:
        raise BusinessError("این طرح برای حساب شما قابل خرید نیست.")
    sub = Subscription.objects.create(plan=plan, workshop=workshop, supplier=supplier, user=user,
                                      status=Subscription.Status.PENDING_PAYMENT if plan.price > 0 else Subscription.Status.ACTIVE)
    if plan.price == 0:
        activate_subscription(sub)
        return sub, None
    from apps.finance.services import create_invoice

    invoice = create_invoice(kind="subscription", customer=requested_by, subscription=sub,
                             items=[{"description": f"اشتراک {plan.name} ({plan.duration_days} روزه)", "quantity": 1, "unit_price": plan.price}])
    return sub, invoice


@transaction.atomic
def activate_subscription(sub: Subscription):
    sub = Subscription.objects.select_for_update().get(pk=sub.pk)
    if sub.status == Subscription.Status.ACTIVE and sub.starts_at:
        return sub
    current = active_subscription(workshop=sub.workshop, supplier=sub.supplier, user=sub.user) if (sub.workshop_id or sub.supplier_id or sub.user_id) else None
    start = current.ends_at if current and current.pk != sub.pk else timezone.now()
    sub.starts_at, sub.ends_at, sub.status = start, start + timedelta(days=sub.plan.duration_days), Subscription.Status.ACTIVE
    sub.save()
    if sub.plan.featured_listing:
        if sub.workshop_id:
            sub.workshop.__class__.objects.filter(pk=sub.workshop_id).update(is_featured=True)
        if sub.supplier_id:
            sub.supplier.__class__.objects.filter(pk=sub.supplier_id).update(is_featured=True)
    return sub


def process_due() -> dict:
    from apps.notifications.services import notify

    now = timezone.now()
    expiring = Subscription.objects.filter(status=Subscription.Status.ACTIVE, ends_at__lte=now + timedelta(days=5), ends_at__gt=now,
                                           reminder_sent_at__isnull=True).select_related("plan", "workshop", "supplier", "user")
    reminded = 0
    for sub in expiring:
        owner = sub.workshop.owner if sub.workshop_id else sub.supplier.owner if sub.supplier_id else sub.user
        notify(owner, "subscription", "تمدید اشتراک", f"اشتراک «{sub.plan.name}» شما تا {(sub.ends_at - now).days + 1} روز دیگر به پایان می‌رسد.", entity=sub)
        sub.reminder_sent_at = now
        sub.save(update_fields=["reminder_sent_at"])
        reminded += 1
    expired = 0
    for sub in Subscription.objects.filter(status=Subscription.Status.ACTIVE, ends_at__lte=now).select_related("plan"):
        sub.status = Subscription.Status.EXPIRED
        sub.save(update_fields=["status", "updated_at"])
        expired += 1
        if sub.plan.featured_listing and not active_subscription(workshop=sub.workshop, supplier=sub.supplier, user=sub.user):
            if sub.workshop_id:
                sub.workshop.__class__.objects.filter(pk=sub.workshop_id).update(is_featured=False)
            if sub.supplier_id:
                sub.supplier.__class__.objects.filter(pk=sub.supplier_id).update(is_featured=False)
    return {"reminded": reminded, "expired": expired}
