from django.db import transaction
from django.utils import timezone

from common.audit import log_action
from common.exceptions import BusinessError
from common.numbering import generate_number
from common.permissions import Roles

from .models import Dispute, DisputeEvent, SupportTicket, TicketMessage


def _staff_users():
    from apps.accounts.models import User

    return User.objects.filter(roles__role__in=[Roles.SUPPORT, Roles.ADMIN], status="active").distinct()


@transaction.atomic
def open_ticket(user, *, subject, body, category="general", priority="normal", **links):
    ticket = SupportTicket.objects.create(number=generate_number(SupportTicket, "TKT"), user=user, subject=subject, category=category,
                                          priority=priority, **links)
    TicketMessage.objects.create(ticket=ticket, author=user, body=body)
    from apps.notifications.services import notify

    agent = _staff_users().filter(roles__role=Roles.SUPPORT).first()
    if agent:
        ticket.assigned_to = agent
        ticket.save(update_fields=["assigned_to"])
        notify(agent, "support", "تیکت جدید", f"تیکت {ticket.number}: {subject}", entity=ticket, url=f"/admin/support/{ticket.pk}")
    notify(user, "support", "تیکت ثبت شد", f"تیکت {ticket.number} ثبت شد. کارشناسان ما به‌زودی پاسخ می‌دهند.", entity=ticket)
    return ticket


def is_staff(user):
    return user.has_role(Roles.SUPPORT, Roles.ADMIN) or user.is_superuser


@transaction.atomic
def reply(ticket, user, body, is_internal=False, attachment=None):
    staff = is_staff(user)
    if not staff and ticket.user_id != user.id:
        raise BusinessError("دسترسی غیرمجاز.", status_code=403)
    if ticket.status == SupportTicket.Status.CLOSED:
        raise BusinessError("این تیکت بسته شده است.")
    msg = TicketMessage.objects.create(ticket=ticket, author=user, body=body, is_internal=is_internal and staff, attachment=attachment)
    if staff and not msg.is_internal:
        ticket.status = SupportTicket.Status.WAITING_USER
        from apps.notifications.services import notify

        notify(ticket.user, "support", "پاسخ پشتیبانی", f"به تیکت {ticket.number} پاسخ داده شد.", entity=ticket, url=f"/customer/support/{ticket.pk}")
    elif not staff:
        ticket.status = SupportTicket.Status.IN_PROGRESS if ticket.assigned_to_id else SupportTicket.Status.OPEN
    ticket.save(update_fields=["status", "updated_at"])
    return msg


@transaction.atomic
def update_ticket(ticket, actor, *, status=None, priority=None, assigned_to=None):
    changes = {}
    if status:
        changes["status"] = (ticket.status, status)
        ticket.status = status
        if status in (SupportTicket.Status.RESOLVED, SupportTicket.Status.CLOSED):
            ticket.resolved_at = timezone.now()
    if priority:
        ticket.priority = priority
    if assigned_to is not None:
        ticket.assigned_to = assigned_to
        changes["assigned_to"] = assigned_to.pk
    ticket.save()
    log_action(actor, "ticket.updated", ticket, {k: str(v) for k, v in changes.items()})
    return ticket


@transaction.atomic
def open_dispute(user, *, kind, description, amount=0, order=None, repair_order=None):
    if order is not None and order.buyer_id != user.id and order.supplier.owner_id != user.id:
        raise BusinessError("دسترسی غیرمجاز.", status_code=403)
    if repair_order is not None and repair_order.customer_id != user.id and repair_order.workshop.owner_id != user.id:
        raise BusinessError("دسترسی غیرمجاز.", status_code=403)
    d = Dispute.objects.create(
        number=generate_number(Dispute, "DSP"), kind=kind, raised_by=user, description=description, amount=int(amount or 0), order=order,
        repair_order=repair_order, supplier=order.supplier if order else None, workshop=repair_order.workshop if repair_order else None,
    )
    DisputeEvent.objects.create(dispute=d, actor=user, action="opened", note=description)
    return d


@transaction.atomic
def dispute_action(d: Dispute, actor, action: str, note: str = "", is_internal=False, assigned_to=None):
    mapping = {"review": Dispute.Status.UNDER_REVIEW, "resolve": Dispute.Status.RESOLVED, "reject": Dispute.Status.REJECTED}
    if action in mapping:
        if d.status in (Dispute.Status.RESOLVED, Dispute.Status.REJECTED):
            raise BusinessError("این اختلاف بسته شده است.")
        d.status = mapping[action]
        if action in ("resolve", "reject"):
            if not note:
                raise BusinessError("ثبت شرح تصمیم الزامی است.")
            d.resolution, d.resolved_at = note, timezone.now()
    elif action == "assign":
        d.assigned_to = assigned_to
    elif action != "note":
        raise BusinessError("اقدام نامعتبر است.")
    d.save()
    DisputeEvent.objects.create(dispute=d, actor=actor, action=action, note=note, is_internal=is_internal)
    log_action(actor, f"dispute.{action}", d, {"note": note})
    if action in ("resolve", "reject"):
        from apps.notifications.services import notify

        notify(d.raised_by, "support", "نتیجه بررسی اختلاف", f"پرونده {d.number}: {d.get_status_display()}. {note}", entity=d)
    return d
