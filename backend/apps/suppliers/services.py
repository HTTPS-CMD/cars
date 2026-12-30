from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from apps.workshops.models import VerificationStatus
from common.audit import log_action
from common.exceptions import BusinessError
from common.numbering import unique_slug
from common.permissions import Roles

from .models import SUPPLIER_PERMISSIONS, SupplierProfile, SupplierStaff, SupplierWarehouse

ALL_PERMS = {p for p, _ in SUPPLIER_PERMISSIONS}
ROLE_DEFAULTS = {
    "manager": sorted(ALL_PERMS),
    "sales_rep": ["orders.manage", "rfq.manage", "customers.manage", "pricing.manage"],
    "warehouse": ["inventory.manage", "orders.manage"],
    "accountant": ["finance.view", "customers.manage"],
}


@transaction.atomic
def create_supplier_for_owner(user, company_name, city="", **extra) -> SupplierProfile:
    sp = SupplierProfile.objects.create(owner=user, company_name=company_name, slug=unique_slug(SupplierProfile, company_name), city=city,
                                        verification_status=VerificationStatus.PENDING, **extra)
    SupplierWarehouse.objects.create(supplier=sp, name="انبار مرکزی", code="MAIN", city=city, is_main=True)
    SupplierStaff.objects.create(supplier=sp, user=user, role="manager", permissions=sorted(ALL_PERMS))
    user.add_role(Roles.SUPPLIER)
    return sp


def get_user_supplier(user, supplier_id=None) -> SupplierProfile | None:
    if not user or not user.is_authenticated:
        return None
    qs = SupplierProfile.objects.filter(Q(owner=user) | Q(staff__user=user, staff__is_active=True)).distinct()
    if supplier_id:
        qs = qs.filter(pk=supplier_id)
    return qs.order_by("id").first()


def supplier_permissions(user, supplier) -> set[str]:
    if supplier.owner_id == user.id:
        return set(ALL_PERMS)
    staff = SupplierStaff.objects.filter(supplier=supplier, user=user, is_active=True).first()
    return set(staff.permissions or ROLE_DEFAULTS.get(staff.role, [])) if staff else set()


def require_supplier_perm(user, supplier, perm):
    if perm and perm not in supplier_permissions(user, supplier):
        raise BusinessError("شما مجوز این عملیات را ندارید.", code="permission_denied", status_code=403)


def require_verified(supplier):
    if not supplier.is_verified:
        raise BusinessError("این قابلیت پس از تأیید حساب تأمین‌کننده فعال می‌شود.", code="supplier_not_verified", status_code=403)


@transaction.atomic
def set_verification(actor, supplier, status, note=""):
    if status not in VerificationStatus.values:
        raise BusinessError("وضعیت نامعتبر است.")
    old = supplier.verification_status
    supplier.verification_status, supplier.verification_note = status, note
    if status == VerificationStatus.APPROVED:
        supplier.verified_at, supplier.verified_by = timezone.now(), actor
    supplier.save()
    log_action(actor, "supplier.verification", supplier, {"from": old, "to": status, "note": note})
    from apps.notifications.services import notify

    notify(supplier.owner, "verification", "وضعیت احراز تأمین‌کننده",
           f"وضعیت «{supplier.company_name}» به «{supplier.get_verification_status_display()}» تغییر کرد. {note}".strip(), entity=supplier,
           url="/supplier/profile", force_sms=True)
    return supplier


@transaction.atomic
def add_staff(actor, supplier, *, phone, first_name="", last_name="", role="sales_rep", permissions=None, warehouse=None):
    from apps.accounts.models import User
    from common.validators import normalize_phone

    phone = normalize_phone(phone)
    user = User.objects.filter(phone=phone).first() or User.objects.create_user(phone=phone, first_name=first_name, last_name=last_name)
    user.add_role(Roles.SUPPLIER_STAFF)
    perms = [p for p in (permissions or ROLE_DEFAULTS.get(role, [])) if p in ALL_PERMS]
    staff, created = SupplierStaff.objects.update_or_create(supplier=supplier, user=user,
                                                            defaults={"role": role, "permissions": perms, "warehouse": warehouse, "is_active": True})
    log_action(actor, "supplier.staff_saved", staff, {"role": role, "permissions": perms})
    return staff
