from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from common.exceptions import BusinessError
from common.numbering import generate_number

from .models import Warranty, WarrantyClaim


def _add_months(d, months):
    from dateutil.relativedelta import relativedelta

    return d + relativedelta(months=months)


@transaction.atomic
def register_repair_warranties(order):
    """Service warranty for the repair job plus component warranties for replaced parts. Idempotent."""
    today = timezone.localdate()
    created = []
    if order.warranty_days and not Warranty.objects.filter(repair_order=order, warranty_type=Warranty.Type.SERVICE).exists():
        created.append(Warranty.objects.create(
            number=generate_number(Warranty, "WR"), warranty_type=Warranty.Type.SERVICE, issuer_workshop=order.workshop, customer=order.customer,
            vehicle=order.vehicle, covered_item=f"خدمات سفارش تعمیر {order.number}", repair_order=order, starts_on=today,
            expires_on=today + timedelta(days=order.warranty_days), conditions=order.warranty_terms,
        ))
    for item in order.items.filter(item_type="part", warranty_days__gt=0):
        if Warranty.objects.filter(repair_item=item).exists():
            continue
        created.append(Warranty.objects.create(
            number=generate_number(Warranty, "WR"), warranty_type=Warranty.Type.COMPONENT, issuer_workshop=order.workshop, customer=order.customer,
            vehicle=order.vehicle, covered_item=item.description, product=item.product, repair_order=order, repair_item=item, starts_on=today,
            expires_on=today + timedelta(days=item.warranty_days), conditions=order.warranty_terms,
        ))
    return created


@transaction.atomic
def register_order_warranties(order):
    today = timezone.localdate()
    created = []
    for item in order.items.select_related("product").filter(warranty_months__gt=0):
        if Warranty.objects.filter(order_item=item).exists():
            continue
        created.append(Warranty.objects.create(
            number=generate_number(Warranty, "WR"), warranty_type=Warranty.Type.PART, issuer_supplier=order.supplier, customer=order.buyer,
            covered_item=f"{item.product_name} ({item.sku})", product=item.product, order=order, order_item=item, starts_on=today,
            expires_on=_add_months(today, item.warranty_months), conditions=item.product.warranty_terms or order.supplier.warranty_policy,
        ))
    return created


def submit_claim(user, warranty: Warranty, description: str, attachment=None):
    if warranty.customer_id != user.id:
        raise BusinessError("این گارانتی متعلق به شما نیست.", status_code=403)
    if warranty.status not in (Warranty.Status.ACTIVE, Warranty.Status.CLAIMED) or warranty.expires_on < timezone.localdate():
        raise BusinessError("گارانتی منقضی یا غیرفعال است.", code="warranty_expired")
    claim = WarrantyClaim.objects.create(warranty=warranty, claimant=user, description=description, attachment=attachment)
    warranty.status = Warranty.Status.CLAIMED
    warranty.save(update_fields=["status", "updated_at"])
    from apps.notifications.services import notify

    issuer_owner = warranty.issuer_workshop.owner if warranty.issuer_workshop_id else warranty.issuer_supplier.owner
    notify(issuer_owner, "warranty", "درخواست گارانتی", f"درخواست گارانتی برای «{warranty.covered_item}» ثبت شد.", entity=claim)
    return claim


@transaction.atomic
def review_claim(user, claim: WarrantyClaim, status: str, resolution: str = ""):
    if status not in (WarrantyClaim.Status.UNDER_REVIEW, WarrantyClaim.Status.APPROVED, WarrantyClaim.Status.REJECTED, WarrantyClaim.Status.RESOLVED):
        raise BusinessError("وضعیت نامعتبر است.")
    claim.status, claim.resolution, claim.reviewed_by, claim.reviewed_at = status, resolution, user, timezone.now()
    claim.save()
    if status in (WarrantyClaim.Status.REJECTED, WarrantyClaim.Status.RESOLVED):
        w = claim.warranty
        w.status = Warranty.Status.ACTIVE if w.expires_on >= timezone.localdate() else Warranty.Status.EXPIRED
        w.save(update_fields=["status", "updated_at"])
    from apps.notifications.services import notify

    notify(claim.claimant, "warranty", "نتیجه بررسی گارانتی", f"درخواست گارانتی «{claim.warranty.covered_item}»: {claim.get_status_display()}. {resolution}".strip(),
           entity=claim, url="/customer/warranties")
    return claim


def process_expirations(notice_days=14) -> dict:
    from apps.notifications.services import notify

    today = timezone.localdate()
    expired = Warranty.objects.filter(status=Warranty.Status.ACTIVE, expires_on__lt=today).update(status=Warranty.Status.EXPIRED)
    notified = 0
    for w in Warranty.objects.filter(status=Warranty.Status.ACTIVE, expires_on__lte=today + timedelta(days=notice_days),
                                     expires_on__gte=today, expiry_notified_at__isnull=True).select_related("customer"):
        notify(w.customer, "warranty", "انقضای نزدیک گارانتی", f"گارانتی «{w.covered_item}» تا {(w.expires_on - today).days} روز دیگر منقضی می‌شود.",
               entity=w, url="/customer/warranties")
        w.expiry_notified_at = timezone.now()
        w.save(update_fields=["expiry_notified_at"])
        notified += 1
    return {"expired": expired, "notified": notified}
