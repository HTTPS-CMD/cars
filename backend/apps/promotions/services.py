from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.administration.services import get_setting
from common.exceptions import BusinessError

from .models import Campaign, Coupon, CouponRedemption, LoyaltyAccount, LoyaltyTransaction, Referral


def _coupon_qs(code):
    return Coupon.objects.filter(code__iexact=(code or "").strip())


def evaluate_coupon(code, user, amount, scope="all", supplier=None, workshop=None) -> tuple[Coupon, int]:
    coupon = _coupon_qs(code).first()
    now = timezone.now()
    if not coupon or not coupon.is_active:
        raise BusinessError("کد تخفیف نامعتبر است.", code="coupon_invalid")
    if (coupon.starts_at and coupon.starts_at > now) or (coupon.ends_at and coupon.ends_at < now):
        raise BusinessError("کد تخفیف منقضی شده یا هنوز فعال نشده است.", code="coupon_expired")
    if coupon.applies_to not in ("all", scope):
        raise BusinessError("این کد تخفیف برای این نوع خرید قابل استفاده نیست.", code="coupon_scope")
    if coupon.supplier_id and (supplier is None or coupon.supplier_id != supplier.id):
        raise BusinessError("این کد فقط برای خرید از تأمین‌کننده صادرکننده معتبر است.", code="coupon_scope")
    if coupon.workshop_id and (workshop is None or coupon.workshop_id != workshop.id):
        raise BusinessError("این کد فقط در تعمیرگاه صادرکننده معتبر است.", code="coupon_scope")
    if coupon.usage_limit is not None and coupon.used_count >= coupon.usage_limit:
        raise BusinessError("ظرفیت استفاده از این کد تکمیل شده است.", code="coupon_exhausted")
    if CouponRedemption.objects.filter(coupon=coupon, user=user).count() >= coupon.per_user_limit:
        raise BusinessError("شما قبلاً از این کد تخفیف استفاده کرده‌اید.", code="coupon_used")
    if amount < coupon.min_purchase:
        raise BusinessError(f"حداقل مبلغ خرید برای این کد {coupon.min_purchase:,} تومان است.", code="coupon_min")
    if coupon.discount_type == Coupon.DiscountType.PERCENT:
        discount = amount * coupon.value // 100
        if coupon.max_discount:
            discount = min(discount, coupon.max_discount)
    else:
        discount = min(coupon.value, amount)
    return coupon, int(discount)


@transaction.atomic
def apply_coupon(code, user, amount, scope="all", supplier=None, workshop=None, order=None, invoice=None) -> int:
    coupon, discount = evaluate_coupon(code, user, amount, scope, supplier, workshop)
    locked = Coupon.objects.select_for_update().get(pk=coupon.pk)
    if locked.usage_limit is not None and locked.used_count >= locked.usage_limit:
        raise BusinessError("ظرفیت استفاده از این کد تکمیل شده است.", code="coupon_exhausted")
    try:
        with transaction.atomic():
            CouponRedemption.objects.create(coupon=locked, user=user, order=order, invoice=invoice, amount=discount)
    except IntegrityError as exc:
        raise BusinessError("این کد قبلاً برای این خرید اعمال شده است.") from exc
    Coupon.objects.filter(pk=locked.pk).update(used_count=F("used_count") + 1)
    if order is not None:
        order.coupon = locked
    return discount


def get_loyalty(user) -> LoyaltyAccount:
    acc, _ = LoyaltyAccount.objects.get_or_create(user=user)
    return acc


TIERS = [(5000, LoyaltyAccount.Tier.GOLD), (1500, LoyaltyAccount.Tier.SILVER), (0, LoyaltyAccount.Tier.BRONZE)]


@transaction.atomic
def add_points(user, points: int, reason: str, source_type: str, source_id, description="") -> LoyaltyTransaction | None:
    """Idempotent per (reason, source) — duplicate rewards are impossible by constraint."""
    if points == 0:
        return None
    acc = LoyaltyAccount.objects.select_for_update().get(pk=get_loyalty(user).pk)
    if points < 0 and acc.points + points < 0:
        raise BusinessError("امتیاز کافی نیست.", code="insufficient_points")
    try:
        with transaction.atomic():
            tx = LoyaltyTransaction.objects.create(account=acc, points=points, reason=reason, source_type=source_type, source_id=str(source_id),
                                                   description=description)
    except IntegrityError:
        return None
    acc.points += points
    if points > 0:
        acc.lifetime_points += points
    acc.tier = next(t for threshold, t in TIERS if acc.lifetime_points >= threshold)
    acc.save()
    return tx


def award_purchase_points(user, amount: int, payment):
    per = int(get_setting("loyalty_points_per_100k", 0) or 0)
    points = (int(amount) // 100000) * per
    if points:
        add_points(user, points, "purchase", "payment", payment.pk, f"خرید {payment.number}")
    referral = Referral.objects.filter(referred=user, status="pending").first()
    if referral:
        reward = int(get_setting("referral_reward_points", 0) or 0)
        if add_points(referral.referrer, reward, "referral", "user", user.pk, "معرفی دوست"):
            referral.status, referral.rewarded_at = "rewarded", timezone.now()
            referral.save(update_fields=["status", "rewarded_at"])


def register_referral(referrer, referred):
    if referrer.pk == referred.pk:
        return None
    ref, _ = Referral.objects.get_or_create(referred=referred, defaults={"referrer": referrer})
    return ref


@transaction.atomic
def redeem_points(user, points: int):
    from apps.finance.services import credit, get_wallet

    points = int(points)
    if points < 100:
        raise BusinessError("حداقل امتیاز قابل تبدیل ۱۰۰ است.")
    value = points * int(get_setting("loyalty_point_value", 100))
    tx = add_points(user, -points, "redeem", "redeem", f"{user.pk}-{timezone.now().timestamp()}", "تبدیل امتیاز به اعتبار")
    credit(get_wallet(user=user), value, "reward", description=f"تبدیل {points} امتیاز", idempotency_key=f"loyalty-redeem:{tx.pk}", actor=user)
    return value


def campaign_audience(campaign: Campaign):
    from apps.accounts.models import User

    if campaign.workshop_id:
        base = User.objects.filter(repair_orders__workshop=campaign.workshop).distinct() | User.objects.filter(appointments__workshop=campaign.workshop).distinct()
        if campaign.audience == Campaign.Audience.INACTIVE:
            cutoff = timezone.now() - __import__("datetime").timedelta(days=90)
            base = base.exclude(appointments__workshop=campaign.workshop, appointments__starts_at__gte=cutoff)
        return base.distinct()
    if campaign.supplier_id:
        qs = User.objects.filter(orders__supplier=campaign.supplier).distinct()
        if campaign.audience == Campaign.Audience.VIP:
            qs = qs.filter(supplier_relations__supplier=campaign.supplier, supplier_relations__is_vip=True)
        return qs.distinct()
    return User.objects.filter(status="active", customer_profile__marketing_opt_in=True)


@transaction.atomic
def send_campaign(campaign: Campaign, user):
    from apps.notifications.services import notify

    campaign = Campaign.objects.select_for_update().get(pk=campaign.pk)
    if campaign.status not in (Campaign.Status.DRAFT, Campaign.Status.SCHEDULED):
        raise BusinessError("این کمپین قبلاً ارسال شده است.")
    recipients = list(campaign_audience(campaign).filter(Q(customer_profile__marketing_opt_in=True) | Q(customer_profile__isnull=True)))
    body = campaign.message + (f"\nکد تخفیف: {campaign.coupon.code}" if campaign.coupon_id else "")
    for r in recipients:
        notify(r, "promotion", campaign.title, body, entity=campaign, force_sms=campaign.send_sms)
    campaign.status, campaign.sent_at, campaign.recipients_count = Campaign.Status.SENT, timezone.now(), len(recipients)
    campaign.save()
    return campaign


def expire_due():
    now = timezone.now()
    coupons = Coupon.objects.filter(is_active=True, ends_at__lt=now).update(is_active=False)
    campaigns = Campaign.objects.filter(status__in=[Campaign.Status.ACTIVE, Campaign.Status.SENT, Campaign.Status.SCHEDULED], ends_at__lt=now).update(status=Campaign.Status.ENDED)
    from apps.catalog.models import Product

    promos = Product.objects.filter(promo_price__gt=0, promo_ends_at__lt=now).update(promo_price=0, promo_starts_at=None, promo_ends_at=None)
    return {"coupons": coupons, "campaigns": campaigns, "product_promos": promos}
