from collections import defaultdict

from django.db import transaction
from django.db.models import F
from django.utils import timezone

from apps.administration.services import get_setting
from apps.catalog.models import Product
from apps.catalog.services import quote
from apps.inventory import services as stock
from common.audit import log_action
from common.exceptions import BusinessError
from common.money import apply_bp
from common.numbering import generate_number

from .models import Cart, CartItem, Order, OrderItem, OrderStatusHistory, ReturnRequest, Shipment, ShipmentItem

S = Order.Status


def get_cart(user) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def add_to_cart(user, product: Product, quantity: int):
    if product.status != Product.Status.ACTIVE or not product.supplier.is_verified:
        raise BusinessError("این کالا در حال حاضر قابل خرید نیست.")
    cart = get_cart(user)
    item, created = CartItem.objects.get_or_create(cart=cart, product=product, defaults={"quantity": max(int(quantity), product.min_order_qty)})
    if not created:
        item.quantity += int(quantity)
        item.save(update_fields=["quantity", "updated_at"])
    quote(product, item.quantity, user)  # validates MOQ / negotiable tiers early
    return item


def cart_summary(user) -> dict:
    cart = get_cart(user)
    groups = defaultdict(list)
    for ci in cart.items.select_related("product", "product__supplier").prefetch_related("product__price_tiers", "product__images", "product__inventories"):
        groups[ci.product.supplier].append(ci)
    result, grand = [], 0
    for supplier, items in groups.items():
        lines, subtotal = [], 0
        for ci in items:
            try:
                q = quote(ci.product, ci.quantity, user)
                line_total, error = q.unit_price * ci.quantity, ""
                unit = q.unit_price
            except BusinessError as exc:
                unit, line_total, error = 0, 0, str(exc.detail)
            available = sum(max(i.quantity - i.reserved, 0) for i in ci.product.inventories.all())
            lines.append({"id": ci.id, "product_id": ci.product_id, "name": ci.product.name, "sku": ci.product.sku, "quantity": ci.quantity,
                          "unit_price": unit, "list_price": ci.product.base_price, "total": line_total, "error": error, "available": available,
                          "min_order_qty": ci.product.min_order_qty,
                          "image": ci.product.images.first().image.url if ci.product.images.first() else None})
            subtotal += line_total
        shipping = shipping_cost_for(subtotal)
        result.append({"supplier": {"id": supplier.id, "name": supplier.company_name, "city": supplier.city}, "items": lines, "subtotal": subtotal,
                       "shipping": shipping, "total": subtotal + shipping})
        grand += subtotal + shipping
    return {"groups": result, "grand_total": grand, "items_count": sum(len(g["items"]) for g in result)}


def shipping_cost_for(subtotal: int) -> int:
    if subtotal <= 0:
        return 0
    if subtotal >= int(get_setting("free_shipping_threshold", 0) or 0):
        return 0
    return int(get_setting("default_shipping_cost", 0) or 0)


def _history(order, old, new, user, note=""):
    OrderStatusHistory.objects.create(order=order, from_status=old, to_status=new, changed_by=user, note=note)


@transaction.atomic
def place_order(*, buyer, supplier, lines, shipping, source=Order.Source.CART, buyer_workshop=None, repair_order=None, purchase_request=None,
                coupon_code: str = "", shipping_cost=None, note=""):
    """lines: [(product, quantity, fixed_unit_price_or_None)] — fixed prices only come from accepted quotations."""
    if not supplier.is_verified:
        raise BusinessError("این تأمین‌کننده هنوز تأیید نشده است.")
    if not lines:
        raise BusinessError("سفارش خالی است.")
    order = Order.objects.create(
        number=generate_number(Order, "ORD"), buyer=buyer, buyer_workshop=buyer_workshop, supplier=supplier, repair_order=repair_order,
        purchase_request=purchase_request, source=source, status=S.AWAITING_CONFIRMATION, shipping_city=shipping.get("city", ""),
        shipping_address=shipping.get("address", ""), recipient_name=shipping.get("recipient_name", "") or buyer.full_name,
        recipient_phone=shipping.get("recipient_phone", "") or buyer.phone, buyer_note=note,
    )
    subtotal = 0
    for product, qty, fixed in lines:
        if product.supplier_id != supplier.id:
            raise BusinessError("کالاهای یک سفارش باید از یک تأمین‌کننده باشند.")
        if product.status != Product.Status.ACTIVE:
            raise BusinessError(f"کالای «{product.name}» فعال نیست.")
        if fixed is not None:
            unit, source_label = int(fixed), "quotation"
        else:
            q = quote(product, qty, buyer)
            unit, source_label = q.unit_price, q.source
        total = unit * int(qty)
        OrderItem.objects.create(order=order, product=product, product_name=product.name, sku=product.sku, quantity=int(qty), unit_price=unit,
                                 total=total, price_source=source_label, warranty_months=product.warranty_months)
        subtotal += total
    if supplier.min_order_amount and subtotal < supplier.min_order_amount:
        raise BusinessError(f"حداقل مبلغ سفارش از این تأمین‌کننده {supplier.min_order_amount:,} تومان است.", code="below_min_order")
    discount = 0
    if coupon_code:
        from apps.promotions.services import apply_coupon

        discount = apply_coupon(coupon_code, buyer, subtotal, scope="orders", supplier=supplier, order=order)
    order.subtotal = subtotal
    order.discount = discount
    order.shipping_cost = shipping_cost_for(subtotal) if shipping_cost is None else int(shipping_cost)
    order.tax_amount = apply_bp(subtotal - discount, int(get_setting("tax_rate_bp", 0))) if get_setting("tax_enabled_for_orders", False) else 0
    order.total = subtotal - discount + order.shipping_cost + order.tax_amount
    order.save()
    stock.reserve_order(order, user=buyer)
    _history(order, "", order.status, buyer, "ثبت سفارش")
    from apps.notifications.services import notify

    notify(supplier.owner, "order", "سفارش جدید", f"سفارش {order.number} به مبلغ {order.total:,} تومان ثبت شد.", entity=order,
           url=f"/supplier/orders/{order.pk}")
    notify(buyer, "order", "سفارش ثبت شد", f"سفارش {order.number} ثبت شد و در انتظار تأیید تأمین‌کننده است.", entity=order,
           url=f"/{'mechanic' if buyer_workshop else 'customer'}/orders/{order.pk}")
    log_action(buyer, "order.placed", order, {"total": order.total})
    return order


@transaction.atomic
def checkout(user, *, shipping: dict, coupon_code="", buyer_workshop=None, note="", repair_order=None):
    cart = get_cart(user)
    items = list(cart.items.select_related("product", "product__supplier").order_by("product__supplier_id", "id"))
    if not items:
        raise BusinessError("سبد خرید خالی است.")
    by_supplier = defaultdict(list)
    for ci in items:
        by_supplier[ci.product.supplier].append((ci.product, ci.quantity, None))
    orders = [place_order(buyer=user, supplier=sup, lines=lines, shipping=shipping, buyer_workshop=buyer_workshop, coupon_code=coupon_code if i == 0 else "",
                          note=note, repair_order=repair_order)
              for i, (sup, lines) in enumerate(by_supplier.items())]
    cart.items.all().delete()
    return orders


@transaction.atomic
def reorder(user, order: Order, buyer_workshop=None):
    if order.buyer_id != user.id:
        raise BusinessError("دسترسی غیرمجاز.", status_code=403)
    lines = [(it.product, it.quantity, None) for it in order.items.select_related("product")]
    return place_order(buyer=user, supplier=order.supplier, lines=lines, source=Order.Source.REORDER, buyer_workshop=buyer_workshop,
                       shipping={"city": order.shipping_city, "address": order.shipping_address, "recipient_name": order.recipient_name,
                                 "recipient_phone": order.recipient_phone})


SUPPLIER_TRANSITIONS = {
    S.AWAITING_CONFIRMATION: {S.CONFIRMED, S.CANCELLED},
    S.CONFIRMED: {S.PREPARING, S.CANCELLED},
    S.PREPARING: {S.READY_TO_SHIP, S.CANCELLED},
    S.READY_TO_SHIP: {S.CANCELLED},
    S.SHIPPED: {S.IN_TRANSIT, S.DELIVERED},
    S.IN_TRANSIT: {S.DELIVERED},
}
STATUS_MESSAGES = {
    S.CONFIRMED: "سفارش {n} توسط تأمین‌کننده تأیید شد.",
    S.PREPARING: "سفارش {n} در حال آماده‌سازی است.",
    S.READY_TO_SHIP: "سفارش {n} آماده ارسال است.",
    S.SHIPPED: "سفارش {n} ارسال شد.",
    S.IN_TRANSIT: "سفارش {n} در مسیر تحویل است.",
    S.DELIVERED: "سفارش {n} تحویل شد.",
    S.CANCELLED: "سفارش {n} لغو شد. {r}",
}


def _notify_buyer(order, status, reason=""):
    from apps.notifications.services import notify

    notify(order.buyer, "order", "وضعیت سفارش", STATUS_MESSAGES[status].format(n=order.number, r=reason).strip(), entity=order,
           url=f"/{'mechanic' if order.buyer_workshop_id else 'customer'}/orders/{order.pk}")


@transaction.atomic
def supplier_transition(order: Order, new_status: str, user, reason: str = ""):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if new_status not in SUPPLIER_TRANSITIONS.get(order.status, set()):
        raise BusinessError("این تغییر وضعیت برای سفارش مجاز نیست.", code="invalid_transition")
    old = order.status
    if new_status == S.CANCELLED:
        if not reason:
            raise BusinessError("ذکر دلیل رد/لغو سفارش الزامی است.")
        return _cancel(order, user, reason, by_supplier=True)
    order.status = new_status
    if new_status == S.CONFIRMED:
        order.confirmed_at = timezone.now()
        _issue_order_invoice(order)
    if new_status == S.DELIVERED:
        if any(it.shipped_quantity < it.quantity for it in order.items.all()):
            raise BusinessError("برخی اقلام هنوز ارسال نشده‌اند؛ ابتدا باقی‌مانده را ارسال یا حذف کنید.", code="unshipped_items")
        order.delivered_at = timezone.now()
        order.shipments.exclude(status="delivered").update(status="delivered", delivered_at=timezone.now())
    order.save()
    _history(order, old, new_status, user, reason)
    if new_status == S.DELIVERED:
        _after_delivery(order)
    _notify_buyer(order, new_status)
    log_action(user, "order.status", order, {"from": old, "to": new_status})
    return order


def _issue_order_invoice(order):
    from apps.finance.services import create_invoice

    if order.invoices.exists():
        return order.invoices.first()
    items = [{"description": f"{it.product_name} ({it.sku})", "quantity": it.quantity, "unit_price": it.unit_price, "item_type": "part"}
             for it in order.items.all()]
    inv = create_invoice(kind="order", customer=order.buyer, items=items, issuer_supplier=order.supplier, order=order, discount=order.discount,
                         shipping=order.shipping_cost, tax_rate_bp=int(get_setting("tax_rate_bp", 0)) if order.tax_amount else 0)
    if order.payment_status == Order.PaymentStatus.PAID:
        inv.paid_amount, inv.status = inv.total, "paid"
        inv.save(update_fields=["paid_amount", "status"])
    return inv


def _after_delivery(order):
    from apps.warranties.services import register_order_warranties

    register_order_warranties(order)
    for it in order.items.all():
        Product.objects.filter(pk=it.product_id).update(sales_count=F("sales_count") + it.shipped_quantity)
    if order.buyer_workshop_id:
        _receive_into_workshop_stock(order)
    settle_order_if_ready(order)


def _receive_into_workshop_stock(order):
    from apps.inventory.models import WorkshopStockItem

    branch = order.buyer_workshop.main_branch
    for it in order.items.select_related("product", "product__brand"):
        qty = it.shipped_quantity or it.quantity
        if qty <= 0:
            continue
        item, _ = WorkshopStockItem.objects.get_or_create(
            workshop=order.buyer_workshop, branch=branch, product=it.product,
            defaults={"name": it.product_name, "sku": it.sku, "brand": it.product.brand.name if it.product.brand else "", "supplier": order.supplier},
        )
        stock.ws_receive(item, qty, it.unit_price, note=f"دریافت سفارش {order.number}", purchase_order=order)


def settle_order_if_ready(order):
    order.refresh_from_db()
    if order.settled or order.status != S.DELIVERED or order.payment_status != Order.PaymentStatus.PAID:
        return None
    from apps.finance.services import settle_order

    return settle_order(order)


def _cancel(order, user, reason, by_supplier=False):
    old = order.status
    stock.release_order(order, user=user)
    order.status = S.CANCELLED
    order.cancelled_at = timezone.now()
    if by_supplier:
        order.rejection_reason = reason
    else:
        order.cancel_reason = reason
    order.save()
    _history(order, old, S.CANCELLED, user, reason)
    order.invoices.exclude(status="paid").update(status="void")
    if order.payment_status == Order.PaymentStatus.PAID:
        _auto_refund(order, order.total, user, f"لغو سفارش {order.number}")
    if by_supplier:
        _notify_buyer(order, S.CANCELLED, reason)
    else:
        from apps.notifications.services import notify

        notify(order.supplier.owner, "order", "لغو سفارش", f"سفارش {order.number} توسط خریدار لغو شد. {reason}", entity=order)
    log_action(user, "order.cancelled", order, {"reason": reason, "by_supplier": by_supplier})
    return order


def _auto_refund(order, amount, user, reason):
    from apps.finance.models import Payment
    from apps.finance.services import process_refund, request_refund

    remaining = int(amount)
    for payment in order.payments.filter(status__in=[Payment.Status.SUCCEEDED, Payment.Status.PARTIALLY_REFUNDED]).order_by("-id"):
        if remaining <= 0:
            break
        refundable = payment.amount - payment.refunded_amount
        take = min(refundable, remaining)
        if take <= 0:
            continue
        refund = request_refund(user, payment, take, reason)
        refund.status = "approved"
        refund.reviewed_by = user
        refund.save(update_fields=["status", "reviewed_by"])
        process_refund(user, refund)
        remaining -= take
    for inv in order.invoices.filter(status="paid"):
        for payment in inv.payments.filter(status__in=[Payment.Status.SUCCEEDED, Payment.Status.PARTIALLY_REFUNDED]):
            if remaining <= 0:
                break
            take = min(payment.amount - payment.refunded_amount, remaining)
            if take > 0:
                refund = request_refund(user, payment, take, reason)
                refund.status, refund.reviewed_by = "approved", user
                refund.save(update_fields=["status", "reviewed_by"])
                process_refund(user, refund)
                remaining -= take


@transaction.atomic
def buyer_cancel(order, user, reason):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.buyer_id != user.id:
        raise BusinessError("دسترسی غیرمجاز.", status_code=403)
    if order.status not in (S.AWAITING_CONFIRMATION, S.CONFIRMED):
        raise BusinessError("سفارش پس از شروع آماده‌سازی قابل لغو نیست.")
    return _cancel(order, user, reason or "لغو توسط خریدار")


@transaction.atomic
def create_shipment(order, user, *, carrier, tracking_number="", method="", cost=0, items=None, note=""):
    """items: [{order_item_id, quantity}] for partial fulfilment; None ships all remaining quantities."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status not in (S.CONFIRMED, S.PREPARING, S.READY_TO_SHIP, S.SHIPPED, S.IN_TRANSIT):
        raise BusinessError("سفارش در وضعیت قابل ارسال نیست.")
    shipment = Shipment.objects.create(order=order, carrier=carrier, tracking_number=tracking_number, method=method, cost=int(cost), note=note)
    plan = {}
    if items:
        for row in items:
            plan[int(row["order_item_id"])] = int(row["quantity"])
    else:
        for it in order.items.all():
            plan[it.id] = it.quantity - it.shipped_quantity
    shipped_any = False
    for item_id, qty in plan.items():
        if qty <= 0:
            continue
        it = order.items.select_for_update().get(pk=item_id)
        if it.shipped_quantity + qty > it.quantity:
            raise BusinessError(f"مقدار ارسالی «{it.product_name}» بیش از مقدار سفارش است.")
        stock.consume_for_shipment(it, qty, user)
        it.shipped_quantity += qty
        it.save(update_fields=["shipped_quantity"])
        ShipmentItem.objects.create(shipment=shipment, order_item=it, quantity=qty)
        shipped_any = True
    if not shipped_any:
        raise BusinessError("هیچ کالایی برای ارسال انتخاب نشده است.")
    old = order.status
    if order.status not in (S.SHIPPED, S.IN_TRANSIT):
        order.status = S.SHIPPED
        order.shipped_at = timezone.now()
        order.save(update_fields=["status", "shipped_at", "updated_at"])
        _history(order, old, S.SHIPPED, user, f"ارسال با {carrier} {tracking_number}".strip())
        _notify_buyer(order, S.SHIPPED)
    if not order.invoices.exists():
        _issue_order_invoice(order)
    log_action(user, "order.shipment_created", order, {"shipment": shipment.pk, "tracking": tracking_number})
    return shipment


@transaction.atomic
def cancel_remaining(order, user, reason):
    """Partial fulfilment: drop unshipped quantities, release reservations and refund the difference."""
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.status not in (S.SHIPPED, S.IN_TRANSIT, S.CONFIRMED, S.PREPARING, S.READY_TO_SHIP):
        raise BusinessError("سفارش در وضعیت مناسب نیست.")
    reduction = 0
    for it in order.items.select_for_update():
        remaining = it.quantity - it.shipped_quantity
        if remaining <= 0:
            continue
        stock.release_item(it, remaining, user, note="حذف اقلام ارسال‌نشده")
        reduction += remaining * it.unit_price
        it.quantity = it.shipped_quantity
        it.total = it.quantity * it.unit_price
        it.save(update_fields=["quantity", "total"])
    if reduction == 0:
        raise BusinessError("قلم ارسال‌نشده‌ای وجود ندارد.")
    if not order.items.filter(quantity__gt=0).exists():
        return _cancel(order, user, reason, by_supplier=True)
    order.subtotal -= reduction
    order.discount = min(order.discount, order.subtotal)
    order.total = order.subtotal - order.discount + order.shipping_cost + order.tax_amount
    order.save()
    for inv in order.invoices.exclude(status="void"):
        inv.notes = (inv.notes + f"\nاصلاحیه: کسر {reduction:,} تومان بابت اقلام ارسال‌نشده").strip()
        inv.total = order.total
        inv.subtotal = order.subtotal
        inv.status = "paid" if inv.paid_amount >= inv.total else inv.status
        inv.save()
    if order.payment_status == Order.PaymentStatus.PAID:
        _auto_refund(order, reduction, user, f"اقلام ارسال‌نشده سفارش {order.number}")
    _history(order, order.status, order.status, user, f"تحویل جزئی: {reason}")
    log_action(user, "order.partial_fulfilment", order, {"reduction": reduction, "reason": reason})
    return order


@transaction.atomic
def confirm_received(order, user):
    """Buyer confirms delivery."""
    if order.buyer_id != user.id:
        raise BusinessError("دسترسی غیرمجاز.", status_code=403)
    if order.status not in (S.SHIPPED, S.IN_TRANSIT):
        raise BusinessError("سفارش هنوز ارسال نشده است.")
    return supplier_transition(order, S.DELIVERED, user)


@transaction.atomic
def request_return(order, user, order_item_id, quantity, reason):
    order = Order.objects.select_for_update().get(pk=order.pk)
    if order.buyer_id != user.id:
        raise BusinessError("دسترسی غیرمجاز.", status_code=403)
    if order.status not in (S.DELIVERED, S.RETURN_REQUESTED):
        raise BusinessError("درخواست مرجوعی فقط برای سفارش‌های تحویل‌شده امکان‌پذیر است.")
    item = order.items.get(pk=order_item_id)
    pending = sum(item.returns.exclude(status="rejected").values_list("quantity", flat=True))
    if int(quantity) <= 0 or int(quantity) + pending > item.shipped_quantity:
        raise BusinessError("تعداد مرجوعی نامعتبر است.")
    rr = ReturnRequest.objects.create(order=order, order_item=item, quantity=int(quantity), reason=reason, requested_by=user)
    old = order.status
    order.status = S.RETURN_REQUESTED
    order.save(update_fields=["status", "updated_at"])
    _history(order, old, S.RETURN_REQUESTED, user, reason)
    from apps.notifications.services import notify

    notify(order.supplier.owner, "order", "درخواست مرجوعی", f"برای سفارش {order.number} درخواست مرجوعی ثبت شد.", entity=rr, url="/supplier/returns")
    return rr


@transaction.atomic
def process_return(rr: ReturnRequest, user, action: str, note: str = ""):
    rr = ReturnRequest.objects.select_for_update().get(pk=rr.pk)
    order = Order.objects.select_for_update().get(pk=rr.order_id)
    flow = {"approve": ("requested", "approved"), "reject": ("requested", "rejected"), "receive": ("approved", "received")}
    if action not in flow or rr.status != flow[action][0]:
        raise BusinessError("این اقدام برای درخواست مرجوعی مجاز نیست.")
    rr.status, rr.resolution_note = flow[action][1], note
    rr.save()
    if action == "reject" and not order.returns.filter(status__in=["requested", "approved", "received"]).exists():
        order.status = S.DELIVERED
        order.save(update_fields=["status", "updated_at"])
    if action == "receive":
        stock.restock_return(rr.order_item, rr.quantity, user)
        item = rr.order_item
        item.returned_quantity += rr.quantity
        item.save(update_fields=["returned_quantity"])
        amount = rr.quantity * item.unit_price
        if order.payment_status in (Order.PaymentStatus.PAID, Order.PaymentStatus.PARTIALLY_REFUNDED):
            _auto_refund(order, amount, user, f"مرجوعی سفارش {order.number}")
            rr.status = ReturnRequest.Status.REFUNDED
            rr.save(update_fields=["status"])
        order.refresh_from_db()
        all_returned = all(i.returned_quantity >= i.shipped_quantity for i in order.items.all())
        order.status = (S.REFUNDED if order.payment_status == Order.PaymentStatus.REFUNDED else S.RETURNED) if all_returned else S.DELIVERED
        order.save(update_fields=["status", "updated_at"])
    from apps.notifications.services import notify

    notify(rr.requested_by, "order", "وضعیت مرجوعی", f"درخواست مرجوعی سفارش {order.number}: {rr.get_status_display()}", entity=rr)
    log_action(user, f"order.return_{action}", rr, {"note": note})
    return rr
