"""
Financial core. Every balance change goes through `credit` / `debit`, which lock the wallet row,
write an immutable ledger entry and update the cached balance in the same transaction.
Amounts are integer Toman.
"""
from django.db import IntegrityError, transaction
from django.utils import timezone

from apps.administration.services import get_setting
from common.audit import log_action
from common.exceptions import BusinessError
from common.money import apply_bp
from common.numbering import generate_number
from common.providers.payment import GatewayError, get_payment_gateway

from .models import Commission, Invoice, InvoiceItem, Payment, PaymentTransaction, Refund, Settlement, Wallet, WalletTransaction

# ---------------------------------------------------------------- wallets


def get_wallet(*, user=None, workshop=None, supplier=None, platform=False, lock=False) -> Wallet:
    if platform:
        lookup, owner_type = {"owner_type": Wallet.OwnerType.PLATFORM}, Wallet.OwnerType.PLATFORM
    elif user is not None:
        lookup, owner_type = {"user": user}, Wallet.OwnerType.USER
    elif workshop is not None:
        lookup, owner_type = {"workshop": workshop}, Wallet.OwnerType.WORKSHOP
    elif supplier is not None:
        lookup, owner_type = {"supplier": supplier}, Wallet.OwnerType.SUPPLIER
    else:
        raise ValueError("wallet owner required")
    try:
        wallet, _ = Wallet.objects.get_or_create(**lookup, defaults={"owner_type": owner_type})
    except IntegrityError:
        wallet = Wallet.objects.get(**lookup)
    if lock:
        wallet = Wallet.objects.select_for_update().get(pk=wallet.pk)
    return wallet


def _ledger(wallet_id, kind, amount, reason, *, reference=None, description="", idempotency_key=None, actor=None):
    amount = int(amount)
    if amount <= 0:
        raise BusinessError("مبلغ تراکنش باید مثبت باشد.")
    with transaction.atomic():
        if idempotency_key:
            existing = WalletTransaction.objects.filter(idempotency_key=idempotency_key).first()
            if existing:
                return existing
        wallet = Wallet.objects.select_for_update().get(pk=wallet_id)
        if wallet.is_frozen:
            raise BusinessError("کیف پول مسدود است.", code="wallet_frozen")
        if kind == WalletTransaction.Kind.DEBIT and wallet.balance < amount:
            raise BusinessError("موجودی کیف پول کافی نیست.", code="insufficient_balance")
        wallet.balance = wallet.balance + amount if kind == WalletTransaction.Kind.CREDIT else wallet.balance - amount
        wallet.save(update_fields=["balance", "updated_at"])
        ref_type, ref_id = ("", "")
        if reference is not None:
            ref_type, ref_id = f"{reference._meta.app_label}.{reference._meta.model_name}", str(reference.pk)
        return WalletTransaction.objects.create(
            wallet=wallet, kind=kind, reason=reason, amount=amount, balance_after=wallet.balance,
            reference_type=ref_type, reference_id=ref_id, description=description, idempotency_key=idempotency_key,
            created_by=actor if getattr(actor, "is_authenticated", False) else None,
        )


def credit(wallet: Wallet, amount, reason, **kw):
    return _ledger(wallet.pk, WalletTransaction.Kind.CREDIT, amount, reason, **kw)


def debit(wallet: Wallet, amount, reason, **kw):
    return _ledger(wallet.pk, WalletTransaction.Kind.DEBIT, amount, reason, **kw)


# ---------------------------------------------------------------- invoices


@transaction.atomic
def create_invoice(*, kind, customer, items, issuer_workshop=None, issuer_supplier=None, repair_order=None, order=None,
                   subscription=None, discount=0, shipping=0, tax_rate_bp=0, is_preliminary=False, notes="", due_date=None):
    """items: iterable of dicts {description, quantity, unit_price, discount, item_type} — totals computed here."""
    invoice = Invoice.objects.create(
        number=generate_number(Invoice, "INV"), kind=kind, customer=customer, issuer_workshop=issuer_workshop,
        issuer_supplier=issuer_supplier, repair_order=repair_order, order=order, subscription=subscription,
        is_preliminary=is_preliminary, status=Invoice.Status.DRAFT if is_preliminary else Invoice.Status.ISSUED,
        issued_at=None if is_preliminary else timezone.now(), notes=notes, due_date=due_date,
    )
    subtotal = 0
    for it in items:
        from decimal import Decimal

        qty = Decimal(str(it.get("quantity", 1)))
        unit = int(it["unit_price"])
        line_discount = int(it.get("discount", 0))
        line_total = int((qty * unit).to_integral_value()) - line_discount
        if line_total < 0:
            raise BusinessError("تخفیف ردیف نمی‌تواند بیشتر از مبلغ ردیف باشد.")
        InvoiceItem.objects.create(
            invoice=invoice, description=it["description"][:200], item_type=it.get("item_type", ""), quantity=qty,
            unit_price=unit, discount=line_discount, total=line_total,
        )
        subtotal += line_total
    discount = min(int(discount), subtotal)
    taxable = subtotal - discount
    tax = apply_bp(taxable, tax_rate_bp) if tax_rate_bp else 0
    invoice.subtotal, invoice.discount, invoice.shipping, invoice.tax = subtotal, discount, int(shipping), tax
    invoice.total = taxable + int(shipping) + tax
    invoice.save(update_fields=["subtotal", "discount", "shipping", "tax", "total"])
    return invoice


def _apply_payment_to_invoice(invoice: Invoice, amount: int):
    invoice = Invoice.objects.select_for_update().get(pk=invoice.pk)
    invoice.paid_amount += amount
    invoice.status = Invoice.Status.PAID if invoice.paid_amount >= invoice.total else Invoice.Status.PARTIALLY_PAID
    invoice.save(update_fields=["paid_amount", "status", "updated_at"])
    return invoice


# ---------------------------------------------------------------- payments


def _payment_target_amount(*, invoice=None, order=None, subscription=None):
    if invoice is not None:
        if invoice.status in (Invoice.Status.PAID, Invoice.Status.VOID):
            raise BusinessError("این فاکتور قابل پرداخت نیست.", code="invoice_not_payable")
        return invoice.balance_due
    if order is not None:
        if order.payment_status != "unpaid" or order.status in ("cancelled", "returned", "refunded"):
            raise BusinessError("این سفارش قابل پرداخت نیست.", code="order_not_payable")
        return order.total
    if subscription is not None:
        if subscription.status != "pending_payment":
            raise BusinessError("این اشتراک در انتظار پرداخت نیست.")
        return subscription.plan.price
    raise BusinessError("هدف پرداخت مشخص نیست.")


def _purpose_for(invoice, order, subscription):
    if invoice is not None:
        return Payment.Purpose.INVOICE
    if order is not None:
        return Payment.Purpose.ORDER
    return Payment.Purpose.SUBSCRIPTION


@transaction.atomic
def pay_with_wallet(payer, *, invoice=None, order=None, subscription=None):
    amount = _payment_target_amount(invoice=invoice, order=order, subscription=subscription)
    if amount <= 0:
        raise BusinessError("مبلغی برای پرداخت وجود ندارد.")
    payment = Payment.objects.create(
        number=generate_number(Payment, "PAY"), payer=payer, purpose=_purpose_for(invoice, order, subscription), invoice=invoice,
        order=order, subscription=subscription, amount=amount, method=Payment.Method.WALLET, provider="wallet",
    )
    debit(get_wallet(user=payer), amount, WalletTransaction.Reason.PAYMENT, reference=payment, description=f"پرداخت {payment.number}",
          idempotency_key=f"pay:{payment.number}", actor=payer)
    return _mark_succeeded(payment, ref_id=payment.number)


@transaction.atomic
def start_gateway_payment(payer, *, invoice=None, order=None, subscription=None, topup_amount=None, callback_url: str):
    if topup_amount is not None:
        amount, purpose = int(topup_amount), Payment.Purpose.WALLET_TOPUP
        if amount < 10000:
            raise BusinessError("حداقل مبلغ شارژ ۱۰٬۰۰۰ تومان است.")
    else:
        amount, purpose = _payment_target_amount(invoice=invoice, order=order, subscription=subscription), _purpose_for(invoice, order, subscription)
    gateway = get_payment_gateway(get_setting("payment_provider"))
    payment = Payment.objects.create(
        number=generate_number(Payment, "PAY"), payer=payer, purpose=purpose, invoice=invoice, order=order, subscription=subscription,
        amount=amount, method=Payment.Method.GATEWAY, provider=gateway.name,
    )
    try:
        req = gateway.request(amount=amount, description=f"CARS {payment.number}", callback_url=callback_url, mobile=payer.phone)
    except GatewayError as exc:
        payment.status = Payment.Status.FAILED
        payment.save(update_fields=["status"])
        PaymentTransaction.objects.create(payment=payment, action="request", success=False, payload={"error": str(exc)})
        raise BusinessError(str(exc), code="gateway_error") from exc
    payment.authority = req.authority
    payment.save(update_fields=["authority"])
    PaymentTransaction.objects.create(payment=payment, action="request", success=True, payload=req.raw)
    return payment, req.redirect_url


@transaction.atomic
def verify_gateway_payment(authority: str, params: dict):
    payment = Payment.objects.select_for_update().filter(authority=authority).first()
    if payment is None:
        raise BusinessError("تراکنش یافت نشد.", status_code=404)
    if payment.status != Payment.Status.PENDING:
        return payment  # idempotent callback
    gateway = get_payment_gateway(payment.provider)
    result = gateway.verify(amount=payment.amount, authority=authority, params=params)
    PaymentTransaction.objects.create(payment=payment, action="verify", success=result.success, payload=result.raw or {"error": result.error})
    if not result.success:
        payment.status = Payment.Status.FAILED if params.get("status", params.get("Status")) == "OK" else Payment.Status.CANCELLED
        payment.description = result.error[:255]
        payment.save(update_fields=["status", "description", "updated_at"])
        return payment
    payment.card_mask = result.card_mask
    return _mark_succeeded(payment, ref_id=result.ref_id)


@transaction.atomic
def record_offline_payment(actor, invoice: Invoice, amount: int, method: str, note: str = ""):
    """Workshop/supplier records a cash, POS or transfer payment against its own invoice."""
    if method not in (Payment.Method.CASH, Payment.Method.CARD_POS, Payment.Method.BANK_TRANSFER):
        raise BusinessError("روش پرداخت نامعتبر است.")
    amount = int(amount)
    if amount <= 0 or amount > invoice.balance_due:
        raise BusinessError("مبلغ پرداخت نامعتبر است.")
    payment = Payment.objects.create(
        number=generate_number(Payment, "PAY"), payer=invoice.customer, purpose=Payment.Purpose.INVOICE, invoice=invoice,
        amount=amount, method=method, provider="offline", recorded_by=actor, description=note,
    )
    log_action(actor, "payment.offline_recorded", payment, {"amount": amount, "method": method, "invoice": invoice.number})
    return _mark_succeeded(payment, ref_id=payment.number, offline=True)


def _mark_succeeded(payment: Payment, ref_id: str, offline: bool = False):
    payment.status = Payment.Status.SUCCEEDED
    payment.ref_id = ref_id
    payment.paid_at = timezone.now()
    payment.save(update_fields=["status", "ref_id", "paid_at", "card_mask", "updated_at"])
    from apps.notifications.services import notify

    if payment.purpose == Payment.Purpose.WALLET_TOPUP:
        credit(get_wallet(user=payment.payer), payment.amount, WalletTransaction.Reason.TOPUP, reference=payment,
               description="شارژ کیف پول", idempotency_key=f"topup:{payment.number}")
    elif payment.invoice_id:
        invoice = _apply_payment_to_invoice(payment.invoice, payment.amount)
        if invoice.repair_order_id and not offline:
            _credit_workshop_for_online_repair_payment(payment, invoice)
        if invoice.order_id:
            _mark_order_paid(invoice.order)
        if invoice.subscription_id:
            from apps.subscriptions.services import activate_subscription

            activate_subscription(invoice.subscription)
    elif payment.order_id:
        _mark_order_paid(payment.order)
        inv = payment.order.invoices.filter(status__in=[Invoice.Status.ISSUED, Invoice.Status.PARTIALLY_PAID]).first()
        if inv:
            _apply_payment_to_invoice(inv, min(payment.amount, inv.balance_due))
    elif payment.subscription_id:
        from apps.subscriptions.services import activate_subscription

        activate_subscription(payment.subscription)
    from apps.promotions.services import award_purchase_points

    if payment.purpose != Payment.Purpose.WALLET_TOPUP:
        award_purchase_points(payment.payer, payment.amount, payment)
    notify(payment.payer, "payment", "پرداخت موفق", f"پرداخت {payment.amount:,} تومان با شماره پیگیری {payment.ref_id} انجام شد.",
           entity=payment, url="/customer/payments")
    return payment


def _credit_workshop_for_online_repair_payment(payment, invoice):
    workshop = invoice.issuer_workshop
    rate = int(get_setting("repair_commission_bp", 0))
    commission = apply_bp(payment.amount, rate)
    credit(get_wallet(workshop=workshop), payment.amount - commission if commission else payment.amount, WalletTransaction.Reason.SERVICE_INCOME,
           reference=payment, description=f"درآمد فاکتور {invoice.number}", idempotency_key=f"repair-income:{payment.number}")
    if commission:
        credit(get_wallet(platform=True), commission, WalletTransaction.Reason.COMMISSION, reference=payment,
               description=f"کارمزد تعمیر {invoice.number}", idempotency_key=f"repair-commission:{payment.number}")
        Commission.objects.update_or_create(
            repair_order=invoice.repair_order,
            defaults={"workshop": workshop, "base_amount": payment.amount, "rate_bp": rate, "amount": commission, "status": Commission.Status.COLLECTED},
        )


def _mark_order_paid(order):
    from apps.orders.models import Order

    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.payment_status != Order.PaymentStatus.PAID:
        order.payment_status = Order.PaymentStatus.PAID
        order.save(update_fields=["payment_status", "updated_at"])
    from apps.orders.services import settle_order_if_ready

    settle_order_if_ready(order)


# ---------------------------------------------------------------- commissions & settlement


def order_commission_rate(supplier) -> int:
    rate = supplier.commission_rate_bp if supplier.commission_rate_bp is not None else int(get_setting("order_commission_bp", 500))
    from apps.subscriptions.services import active_plan_for

    plan = active_plan_for(supplier=supplier)
    if plan and plan.commission_discount_bp:
        rate = max(rate - plan.commission_discount_bp, 0)
    return rate


@transaction.atomic
def settle_order(order):
    """Credit supplier proceeds and platform commission for a paid & delivered order. Idempotent."""
    rate = order_commission_rate(order.supplier)
    amount = apply_bp(order.total, rate)
    commission, created = Commission.objects.get_or_create(
        order=order, defaults={"supplier": order.supplier, "base_amount": order.total, "rate_bp": rate, "amount": amount, "status": Commission.Status.COLLECTED}
    )
    net = order.total - commission.amount
    if net > 0:
        credit(get_wallet(supplier=order.supplier), net, WalletTransaction.Reason.SALE, reference=order,
               description=f"درآمد سفارش {order.number}", idempotency_key=f"order-sale:{order.number}")
    if commission.amount > 0:
        credit(get_wallet(platform=True), commission.amount, WalletTransaction.Reason.COMMISSION, reference=order,
               description=f"کارمزد سفارش {order.number}", idempotency_key=f"order-commission:{order.number}")
    order.commission_amount = commission.amount
    order.settled = True
    order.save(update_fields=["commission_amount", "settled", "updated_at"])
    return commission


@transaction.atomic
def request_settlement(actor, *, supplier=None, workshop=None, amount=None):
    wallet = get_wallet(supplier=supplier, workshop=workshop, lock=True)
    amount = int(amount or wallet.balance)
    if amount <= 0 or amount > wallet.balance:
        raise BusinessError("مبلغ تسویه بیشتر از موجودی قابل برداشت است.", code="insufficient_balance")
    owner = supplier or workshop
    iban = getattr(owner, "iban", "") or ""
    settlement = Settlement.objects.create(
        number=generate_number(Settlement, "STL"), supplier=supplier, workshop=workshop, amount=amount, requested_by=actor,
        iban_masked=("*" * max(len(iban) - 4, 0) + iban[-4:]) if iban else "",
    )
    debit(wallet, amount, WalletTransaction.Reason.SETTLEMENT, reference=settlement, description=f"تسویه {settlement.number}",
          idempotency_key=f"settlement:{settlement.number}", actor=actor)
    log_action(actor, "settlement.requested", settlement, {"amount": amount})
    return settlement


@transaction.atomic
def mark_settlement(actor, settlement: Settlement, status: str, bank_reference: str = "", note: str = ""):
    settlement = Settlement.objects.select_for_update().get(pk=settlement.pk)
    if settlement.status in (Settlement.Status.PAID, Settlement.Status.FAILED, Settlement.Status.CANCELLED):
        raise BusinessError("وضعیت این تسویه نهایی شده است.")
    if status == Settlement.Status.PAID:
        if not bank_reference:
            raise BusinessError("شماره پیگیری بانکی الزامی است.")
        settlement.paid_at = timezone.now()
    elif status in (Settlement.Status.FAILED, Settlement.Status.CANCELLED):
        wallet = get_wallet(supplier=settlement.supplier, workshop=settlement.workshop)
        credit(wallet, settlement.amount, WalletTransaction.Reason.ADJUSTMENT, reference=settlement,
               description=f"برگشت تسویه ناموفق {settlement.number}", idempotency_key=f"settlement-reverse:{settlement.number}", actor=actor)
    elif status != Settlement.Status.PROCESSING:
        raise BusinessError("وضعیت نامعتبر است.")
    old = settlement.status
    settlement.status, settlement.bank_reference, settlement.note, settlement.processed_by = status, bank_reference, note, actor
    settlement.save()
    log_action(actor, "settlement.status_changed", settlement, {"from": old, "to": status, "bank_reference": bank_reference})
    return settlement


# ---------------------------------------------------------------- refunds


@transaction.atomic
def request_refund(actor, payment: Payment, amount: int, reason: str) -> Refund:
    payment = Payment.objects.select_for_update().get(pk=payment.pk)
    if payment.status not in (Payment.Status.SUCCEEDED, Payment.Status.PARTIALLY_REFUNDED):
        raise BusinessError("فقط پرداخت‌های موفق قابل بازپرداخت هستند.")
    pending = sum(payment.refunds.filter(status__in=[Refund.Status.REQUESTED, Refund.Status.APPROVED]).values_list("amount", flat=True))
    if int(amount) <= 0 or int(amount) + pending > payment.amount - payment.refunded_amount:
        raise BusinessError("مبلغ بازپرداخت بیش از مبلغ قابل استرداد است.")
    refund = Refund.objects.create(number=generate_number(Refund, "RFD"), payment=payment, amount=int(amount), reason=reason, requested_by=actor)
    log_action(actor, "refund.requested", refund, {"amount": int(amount)})
    return refund


@transaction.atomic
def review_refund(actor, refund: Refund, approve: bool, note: str = ""):
    refund = Refund.objects.select_for_update().get(pk=refund.pk)
    if refund.status != Refund.Status.REQUESTED:
        raise BusinessError("این درخواست قبلاً بررسی شده است.")
    refund.reviewed_by, refund.review_note = actor, note
    refund.status = Refund.Status.APPROVED if approve else Refund.Status.REJECTED
    refund.save()
    log_action(actor, "refund.reviewed", refund, {"approved": approve, "note": note})
    if approve:
        return process_refund(actor, refund)
    return refund


@transaction.atomic
def process_refund(actor, refund: Refund):
    """Refunds are returned to the payer's CARS wallet (bank card refunds are an external manual operation)."""
    refund = Refund.objects.select_for_update().get(pk=refund.pk)
    if refund.status == Refund.Status.PROCESSED:
        return refund
    if refund.status != Refund.Status.APPROVED:
        raise BusinessError("بازپرداخت تأیید نشده است.")
    payment = Payment.objects.select_for_update().get(pk=refund.payment_id)
    credit(get_wallet(user=payment.payer), refund.amount, WalletTransaction.Reason.REFUND, reference=refund,
           description=f"بازپرداخت {payment.number}", idempotency_key=f"refund:{refund.number}", actor=actor)
    payment.refunded_amount += refund.amount
    payment.status = Payment.Status.REFUNDED if payment.refunded_amount >= payment.amount else Payment.Status.PARTIALLY_REFUNDED
    payment.save(update_fields=["refunded_amount", "status", "updated_at"])
    order = payment.order or (payment.invoice.order if payment.invoice_id else None)
    if order is not None:
        _reverse_order_proceeds(order, refund)
    refund.status, refund.processed_at = Refund.Status.PROCESSED, timezone.now()
    refund.save(update_fields=["status", "processed_at", "updated_at"])
    from apps.notifications.services import notify

    notify(payment.payer, "payment", "بازپرداخت انجام شد", f"مبلغ {refund.amount:,} تومان به کیف پول شما بازگردانده شد.", entity=refund)
    return refund


def _reverse_order_proceeds(order, refund):
    from apps.orders.models import Order

    order = Order.objects.select_for_update().get(pk=order.pk)
    refunded_total = sum(Refund.objects.filter(payment__order=order, status__in=[Refund.Status.PROCESSED]).values_list("amount", flat=True)) + refund.amount
    order.payment_status = Order.PaymentStatus.REFUNDED if refunded_total >= order.total else Order.PaymentStatus.PARTIALLY_REFUNDED
    order.save(update_fields=["payment_status", "updated_at"])
    if not order.settled:
        return
    commission = getattr(order, "commission", None)
    rate = commission.rate_bp if commission else 0
    commission_share = apply_bp(refund.amount, rate)
    supplier_share = refund.amount - commission_share
    if supplier_share > 0:
        debit(get_wallet(supplier=order.supplier), supplier_share, WalletTransaction.Reason.REFUND, reference=refund,
              description=f"کسر بابت بازپرداخت سفارش {order.number}", idempotency_key=f"refund-supplier:{refund.number}")
    if commission_share > 0:
        debit(get_wallet(platform=True), commission_share, WalletTransaction.Reason.REFUND, reference=refund,
              description=f"برگشت کارمزد سفارش {order.number}", idempotency_key=f"refund-commission:{refund.number}")
        if commission:
            commission.amount -= commission_share
            commission.status = Commission.Status.REVERSED if commission.amount <= 0 else commission.status
            commission.save(update_fields=["amount", "status", "updated_at"])


@transaction.atomic
def admin_wallet_adjustment(actor, wallet: Wallet, amount: int, kind: str, reason_note: str):
    if not reason_note:
        raise BusinessError("ذکر دلیل اصلاحیه الزامی است.")
    fn = credit if kind == "credit" else debit
    tx = fn(wallet, amount, WalletTransaction.Reason.ADJUSTMENT, description=reason_note, actor=actor)
    log_action(actor, "wallet.adjusted", wallet, {"kind": kind, "amount": int(amount), "note": reason_note})
    return tx
