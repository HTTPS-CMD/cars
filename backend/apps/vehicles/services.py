from datetime import timedelta

from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from common.audit import log_action
from common.exceptions import BusinessError
from common.permissions import Roles, user_has_role
from common.validators import normalize_phone

from .models import MileageLog, OwnershipTransfer, Vehicle, VehicleAccessGrant, VehicleShareLink


def active_grant_q(workshop):
    now = timezone.now()
    return Q(access_grants__workshop=workshop, access_grants__revoked_at__isnull=True) & (
        Q(access_grants__expires_at__isnull=True) | Q(access_grants__expires_at__gt=now)
    )


def workshop_vehicles(workshop):
    return Vehicle.objects.filter(active_grant_q(workshop)).distinct()


def workshop_can_access(workshop, vehicle) -> bool:
    return workshop_vehicles(workshop).filter(pk=vehicle.pk).exists()


def grant_access(vehicle, workshop, granted_by, days=60, can_write_history=True):
    expires = timezone.now() + timedelta(days=days) if days else None
    grant = VehicleAccessGrant.objects.filter(vehicle=vehicle, workshop=workshop, revoked_at__isnull=True).first()
    if grant:
        if grant.expires_at and (expires is None or expires > grant.expires_at):
            grant.expires_at = expires
            grant.save(update_fields=["expires_at", "updated_at"])
        return grant
    return VehicleAccessGrant.objects.create(vehicle=vehicle, workshop=workshop, granted_by=granted_by, expires_at=expires,
                                             can_write_history=can_write_history)


def revoke_access(user, grant: VehicleAccessGrant):
    if grant.vehicle.owner_id != user.id:
        raise BusinessError("فقط مالک خودرو می‌تواند دسترسی را لغو کند.", status_code=403)
    grant.revoked_at = timezone.now()
    grant.save(update_fields=["revoked_at", "updated_at"])
    log_action(user, "vehicle.access_revoked", grant.vehicle, {"workshop": grant.workshop_id})


@transaction.atomic
def update_mileage(vehicle: Vehicle, mileage: int, user, source="customer", allow_decrease=False):
    vehicle = Vehicle.objects.select_for_update().get(pk=vehicle.pk)
    mileage = int(mileage)
    if mileage < vehicle.current_mileage and not allow_decrease:
        raise BusinessError(
            f"کارکرد جدید ({mileage:,} کیلومتر) نمی‌تواند کمتر از کارکرد ثبت‌شده ({vehicle.current_mileage:,} کیلومتر) باشد.",
            code="mileage_decrease",
        )
    if mileage > vehicle.current_mileage + 200000:
        raise BusinessError("افزایش کارکرد غیرعادی است. لطفاً عدد را بررسی کنید.", code="mileage_unrealistic")
    old = vehicle.current_mileage
    vehicle.current_mileage = mileage
    vehicle.mileage_updated_at = timezone.now()
    vehicle.save(update_fields=["current_mileage", "mileage_updated_at", "updated_at"])
    MileageLog.objects.create(vehicle=vehicle, mileage=mileage, source=source, recorded_by=user)
    if allow_decrease and mileage < old:
        log_action(user, "vehicle.mileage_corrected", vehicle, {"from": old, "to": mileage})
    from apps.maintenance.services import generate_reminders, recompute_vehicle_schedules

    recompute_vehicle_schedules(vehicle)
    generate_reminders(vehicle=vehicle)
    return vehicle


def delete_vehicle(user, vehicle: Vehicle):
    active = vehicle.appointments.filter(status__in=["pending", "confirmed", "checked_in"]).exists() or vehicle.repair_orders.exclude(
        status__in=["delivered", "cancelled"]).exists()
    if active:
        raise BusinessError("این خودرو نوبت یا سفارش تعمیر فعال دارد و قابل حذف نیست.", code="vehicle_in_use")
    vehicle.delete()  # soft delete keeps history for auditing
    log_action(user, "vehicle.deleted", vehicle)


@transaction.atomic
def start_transfer(user, vehicle: Vehicle, to_phone: str, include_history=True) -> OwnershipTransfer:
    if vehicle.owner_id != user.id:
        raise BusinessError("فقط مالک خودرو می‌تواند انتقال مالکیت را آغاز کند.", status_code=403)
    to_phone = normalize_phone(to_phone)
    if to_phone == user.phone:
        raise BusinessError("نمی‌توانید خودرو را به خودتان منتقل کنید.")
    if vehicle.transfers.filter(status=OwnershipTransfer.Status.PENDING).exists():
        raise BusinessError("یک درخواست انتقال در جریان است.")
    from apps.accounts.models import User

    to_user = User.objects.filter(phone=to_phone).first()
    transfer = OwnershipTransfer.objects.create(
        vehicle=vehicle, from_user=user, to_phone=to_phone, to_user=to_user, include_history=include_history,
        expires_at=timezone.now() + timedelta(days=7),
    )
    log_action(user, "vehicle.transfer_started", vehicle, {"to": to_phone})
    from apps.notifications.services import notify, send_sms

    if to_user:
        notify(to_user, "system", "درخواست انتقال مالکیت خودرو", f"{user.full_name} قصد انتقال {vehicle.display_name} به شما را دارد.",
               entity=transfer, url="/customer/vehicles", force_sms=True)
    else:
        send_sms(to_phone, f"درخواست انتقال مالکیت خودرو {vehicle.display_name} در CARS برای شما ثبت شد. برای پذیرش ثبت‌نام کنید.")
    return transfer


@transaction.atomic
def decide_transfer(user, transfer: OwnershipTransfer, accept: bool):
    transfer = OwnershipTransfer.objects.select_for_update().get(pk=transfer.pk)
    if transfer.to_phone != user.phone:
        raise BusinessError("این درخواست برای شما نیست.", status_code=403)
    if transfer.status != OwnershipTransfer.Status.PENDING:
        raise BusinessError("این درخواست دیگر قابل پاسخ نیست.")
    if transfer.expires_at < timezone.now():
        transfer.status = OwnershipTransfer.Status.EXPIRED
        transfer.save(update_fields=["status"])
        raise BusinessError("مهلت پذیرش درخواست به پایان رسیده است.")
    transfer.to_user = user
    transfer.decided_at = timezone.now()
    transfer.status = OwnershipTransfer.Status.ACCEPTED if accept else OwnershipTransfer.Status.REJECTED
    transfer.save()
    if accept:
        vehicle = Vehicle.objects.select_for_update().get(pk=transfer.vehicle_id)
        previous_owner = vehicle.owner
        vehicle.owner = user
        vehicle.save(update_fields=["owner", "updated_at"])
        vehicle.access_grants.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())
        vehicle.share_links.filter(revoked_at__isnull=True).update(revoked_at=timezone.now())
        if not transfer.include_history:
            vehicle.service_records.update(deleted_at=timezone.now())
        user.add_role(Roles.CUSTOMER)
        log_action(user, "vehicle.transfer_accepted", vehicle, {"from_user": previous_owner.id, "to_user": user.id})
    from apps.notifications.services import notify

    notify(transfer.from_user, "system", "نتیجه انتقال مالکیت",
           f"درخواست انتقال {transfer.vehicle.display_name} {'پذیرفته' if accept else 'رد'} شد.", entity=transfer)
    return transfer


def create_share_link(user, vehicle, days=7):
    if vehicle.owner_id != user.id:
        raise BusinessError("فقط مالک می‌تواند لینک اشتراک بسازد.", status_code=403)
    return VehicleShareLink.objects.create(vehicle=vehicle, created_by=user, expires_at=timezone.now() + timedelta(days=days))


def user_can_view_vehicle(user, vehicle) -> bool:
    if vehicle.owner_id == user.id or user_has_role(user, Roles.ADMIN, Roles.SUPPORT):
        return True
    from apps.workshops.services import get_user_workshop

    ws = get_user_workshop(user)
    return bool(ws and workshop_can_access(ws, vehicle))
