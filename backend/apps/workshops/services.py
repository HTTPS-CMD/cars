from datetime import time

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from common.audit import log_action
from common.exceptions import BusinessError
from common.numbering import unique_slug
from common.permissions import Roles

from .models import ROLE_DEFAULT_PERMISSIONS, WORKSHOP_PERMISSIONS, VerificationStatus, WorkingHour, Workshop, WorkshopBranch, WorkshopStaff

ALL_PERMS = {p for p, _ in WORKSHOP_PERMISSIONS}

# Iranian work-week template applied to new branches; owners edit it afterwards.
DEFAULT_HOURS = {5: (time(8), time(18)), 6: (time(8), time(18)), 0: (time(8), time(18)), 1: (time(8), time(18)),
                 2: (time(8), time(18)), 3: (time(8), time(13))}  # Sat..Thu ; Friday (4) closed


def create_default_hours(branch):
    for wd in range(7):
        hours = DEFAULT_HOURS.get(wd)
        WorkingHour.objects.get_or_create(
            branch=branch, weekday=wd,
            defaults={"opens_at": hours[0] if hours else None, "closes_at": hours[1] if hours else None, "is_closed": hours is None},
        )


@transaction.atomic
def create_workshop_for_owner(user, name, city="", **extra) -> Workshop:
    ws = Workshop.objects.create(owner=user, name=name, slug=unique_slug(Workshop, name), city=city, verification_status=VerificationStatus.PENDING, **extra)
    branch = WorkshopBranch.objects.create(workshop=ws, name="شعبه مرکزی", is_main=True, city=city, address=ws.address, lat=ws.lat, lng=ws.lng)
    create_default_hours(branch)
    WorkshopStaff.objects.create(workshop=ws, user=user, branch=branch, role="manager", title="مالک", permissions=sorted(ALL_PERMS))
    user.add_role(Roles.WORKSHOP_OWNER)
    return ws


def get_user_workshop(user, workshop_id=None) -> Workshop | None:
    if not user or not user.is_authenticated:
        return None
    qs = Workshop.objects.filter(Q(owner=user) | Q(staff__user=user, staff__is_active=True)).distinct()
    if workshop_id:
        qs = qs.filter(pk=workshop_id)
    return qs.order_by("id").first()


def workshop_permissions(user, workshop) -> set[str]:
    if workshop.owner_id == user.id:
        return set(ALL_PERMS)
    staff = WorkshopStaff.objects.filter(workshop=workshop, user=user, is_active=True).first()
    if not staff:
        return set()
    return set(staff.permissions or ROLE_DEFAULT_PERMISSIONS.get(staff.role, []))


def require_workshop_perm(user, workshop, perm: str):
    if perm and perm not in workshop_permissions(user, workshop):
        raise BusinessError("شما مجوز انجام این عملیات در تعمیرگاه را ندارید.", code="permission_denied", status_code=403)


def require_verified(workshop):
    if not workshop.is_verified:
        raise BusinessError("این قابلیت پس از تأیید تعمیرگاه توسط مدیریت فعال می‌شود.", code="workshop_not_verified", status_code=403)


@transaction.atomic
def set_verification(actor, workshop: Workshop, status: str, note: str = ""):
    if status not in VerificationStatus.values:
        raise BusinessError("وضعیت نامعتبر است.")
    old = workshop.verification_status
    workshop.verification_status = status
    workshop.verification_note = note
    if status == VerificationStatus.APPROVED:
        workshop.verified_at, workshop.verified_by = timezone.now(), actor
    workshop.save()
    log_action(actor, "workshop.verification", workshop, {"from": old, "to": status, "note": note})
    from apps.notifications.services import notify

    notify(workshop.owner, "verification", "وضعیت احراز تعمیرگاه",
           f"وضعیت تعمیرگاه «{workshop.name}» به «{workshop.get_verification_status_display()}» تغییر کرد. {note}".strip(), entity=workshop,
           url="/mechanic/profile", force_sms=True)
    return workshop


@transaction.atomic
def add_staff(actor, workshop, *, phone, first_name="", last_name="", role="mechanic", branch=None, permissions=None, title="", monthly_salary=0):
    from apps.accounts.models import User
    from common.validators import normalize_phone

    phone = normalize_phone(phone)
    user = User.objects.filter(phone=phone).first()
    if user is None:
        user = User.objects.create_user(phone=phone, first_name=first_name, last_name=last_name)
    user.add_role(Roles.WORKSHOP_STAFF)
    if role == "mechanic":
        user.add_role(Roles.MECHANIC)
    perms = [p for p in (permissions or ROLE_DEFAULT_PERMISSIONS.get(role, [])) if p in ALL_PERMS]
    staff, created = WorkshopStaff.objects.update_or_create(
        workshop=workshop, user=user,
        defaults={"role": role, "branch": branch, "permissions": perms, "title": title, "monthly_salary": monthly_salary, "is_active": True},
    )
    log_action(actor, "workshop.staff_added" if created else "workshop.staff_updated", staff, {"role": role, "permissions": perms})
    return staff


def service_price_for(workshop_service, vehicle=None, on_date=None) -> int:
    on_date = on_date or timezone.localdate()
    rules = workshop_service.price_rules.filter(
        Q(valid_from__isnull=True) | Q(valid_from__lte=on_date), Q(valid_to__isnull=True) | Q(valid_to__gte=on_date)
    )
    best = None
    for r in rules:
        if r.model_id and (not vehicle or r.model_id != vehicle.model_id):
            continue
        if r.brand_id and (not vehicle or r.brand_id != vehicle.brand_id):
            continue
        score = (2 if r.model_id else 0) + (1 if r.brand_id else 0)
        if best is None or score > best[0] or (score == best[0] and r.price < best[1].price):
            best = (score, r)
    return best[1].price if best else workshop_service.labor_price
