from decimal import Decimal

from django.db import transaction
from django.db.models import F

from common.audit import log_action
from common.exceptions import BusinessError

from .models import Inventory, StockMovement, StockReservation, WorkshopStockItem, WorkshopStockMovement


def _move(inv, kind, qty_change, reserved_change=0, unit_cost=0, reference="", note="", user=None):
    return StockMovement.objects.create(
        inventory=inv, kind=kind, quantity=qty_change, reserved_change=reserved_change, quantity_after=inv.quantity,
        reserved_after=inv.reserved, unit_cost=unit_cost, reference=reference, note=note, created_by=user,
    )


def get_inventory(product, warehouse, lock=True) -> Inventory:
    if warehouse.supplier_id != product.supplier_id:
        raise BusinessError("انبار متعلق به تأمین‌کننده این کالا نیست.")
    inv, _ = Inventory.objects.get_or_create(product=product, warehouse=warehouse)
    if lock:
        inv = Inventory.objects.select_for_update().get(pk=inv.pk)
    return inv


@transaction.atomic
def receive(product, warehouse, quantity, unit_cost=0, user=None, reference="", note=""):
    quantity = int(quantity)
    if quantity <= 0:
        raise BusinessError("تعداد رسید باید مثبت باشد.")
    inv = get_inventory(product, warehouse)
    total_cost = inv.avg_cost * inv.quantity + int(unit_cost) * quantity
    inv.quantity += quantity
    inv.avg_cost = total_cost // inv.quantity if inv.quantity else 0
    inv.low_stock_alerted_at = None
    inv.save()
    return _move(inv, StockMovement.Kind.RECEIPT, quantity, unit_cost=unit_cost, reference=reference, note=note, user=user)


@transaction.atomic
def issue(product, warehouse, quantity, user=None, note="", kind=StockMovement.Kind.ISSUE, reference=""):
    quantity = int(quantity)
    inv = get_inventory(product, warehouse)
    if quantity <= 0 or inv.available < quantity:
        raise BusinessError(f"موجودی آزاد کافی نیست (موجود: {inv.available}).", code="insufficient_stock")
    inv.quantity -= quantity
    inv.save()
    return _move(inv, kind, -quantity, unit_cost=inv.avg_cost, note=note, user=user, reference=reference)


@transaction.atomic
def adjust(product, warehouse, new_quantity, user=None, note=""):
    if not note:
        raise BusinessError("ذکر دلیل اصلاح موجودی الزامی است.")
    inv = get_inventory(product, warehouse)
    new_quantity = int(new_quantity)
    if new_quantity < inv.reserved:
        raise BusinessError(f"موجودی نمی‌تواند کمتر از مقدار رزرو شده ({inv.reserved}) باشد.")
    delta = new_quantity - inv.quantity
    inv.quantity = new_quantity
    inv.save()
    log_action(user, "inventory.adjusted", inv, {"delta": delta, "note": note})
    return _move(inv, StockMovement.Kind.ADJUSTMENT, delta, note=note, user=user)


@transaction.atomic
def transfer(product, from_wh, to_wh, quantity, user=None, note=""):
    if from_wh.pk == to_wh.pk:
        raise BusinessError("انبار مبدأ و مقصد یکسان است.")
    quantity = int(quantity)
    # lock in a consistent order to avoid deadlocks
    first, second = sorted([from_wh, to_wh], key=lambda w: w.pk)
    get_inventory(product, first)
    get_inventory(product, second)
    src = get_inventory(product, from_wh)
    if quantity <= 0 or src.available < quantity:
        raise BusinessError("موجودی آزاد انبار مبدأ کافی نیست.", code="insufficient_stock")
    dst = get_inventory(product, to_wh)
    src.quantity -= quantity
    src.save()
    total_cost = dst.avg_cost * dst.quantity + src.avg_cost * quantity
    dst.quantity += quantity
    dst.avg_cost = total_cost // dst.quantity
    dst.save()
    ref = f"TR-{src.pk}-{dst.pk}"
    _move(src, StockMovement.Kind.TRANSFER_OUT, -quantity, note=note, user=user, reference=ref)
    return _move(dst, StockMovement.Kind.TRANSFER_IN, quantity, note=note, user=user, reference=ref)


@transaction.atomic
def reserve_order(order, user=None):
    """Transaction-safe reservation for every item. All-or-nothing; prevents overselling."""
    for item in order.items.select_related("product").order_by("product_id"):
        remaining = item.quantity - sum(r.quantity for r in item.reservations.filter(status=StockReservation.Status.ACTIVE))
        if remaining <= 0:
            continue
        inventories = list(
            Inventory.objects.select_for_update().filter(product=item.product, warehouse__is_active=True, warehouse__deleted_at__isnull=True)
            .order_by("-warehouse__is_main", "warehouse_id")
        )
        available = sum(max(i.quantity - i.reserved, 0) for i in inventories)
        if available < remaining:
            raise BusinessError(f"موجودی «{item.product_name}» کافی نیست (موجود: {available}).", code="insufficient_stock")
        for inv in inventories:
            if remaining <= 0:
                break
            take = min(inv.quantity - inv.reserved, remaining)
            if take <= 0:
                continue
            inv.reserved += take
            inv.save(update_fields=["reserved", "updated_at"])
            StockReservation.objects.create(inventory=inv, order_item=item, quantity=take)
            _move(inv, StockMovement.Kind.RESERVE, 0, reserved_change=take, reference=order.number, user=user)
            remaining -= take


@transaction.atomic
def release_item(item, quantity=None, user=None, note="آزادسازی رزرو"):
    to_release = quantity
    for res in item.reservations.select_for_update().filter(status=StockReservation.Status.ACTIVE).order_by("-id"):
        if to_release is not None and to_release <= 0:
            break
        take = res.quantity if to_release is None else min(res.quantity, to_release)
        inv = Inventory.objects.select_for_update().get(pk=res.inventory_id)
        inv.reserved -= take
        inv.save(update_fields=["reserved", "updated_at"])
        _move(inv, StockMovement.Kind.RELEASE, 0, reserved_change=-take, reference=item.order.number, user=user, note=note)
        res.quantity -= take
        res.status = StockReservation.Status.RELEASED if res.quantity == 0 else res.status
        if res.quantity == 0:
            res.quantity = take  # keep historical amount on fully released rows
        res.save()
        if to_release is not None:
            to_release -= take


def release_order(order, user=None):
    for item in order.items.all():
        release_item(item, user=user)


@transaction.atomic
def consume_for_shipment(item, quantity, user=None):
    """Convert reservations into an actual stock issue when goods leave the warehouse."""
    remaining = int(quantity)
    for res in item.reservations.select_for_update().filter(status=StockReservation.Status.ACTIVE).order_by("id"):
        if remaining <= 0:
            break
        take = min(res.quantity, remaining)
        inv = Inventory.objects.select_for_update().get(pk=res.inventory_id)
        inv.reserved -= take
        inv.quantity -= take
        inv.save(update_fields=["reserved", "quantity", "updated_at"])
        _move(inv, StockMovement.Kind.SALE, -take, reserved_change=-take, unit_cost=inv.avg_cost, reference=item.order.number, user=user)
        if take == res.quantity:
            res.status = StockReservation.Status.CONSUMED
        else:
            res.quantity -= take
            StockReservation.objects.create(inventory=inv, order_item=item, quantity=take, status=StockReservation.Status.CONSUMED)
        res.save()
        remaining -= take
    if remaining > 0:
        raise BusinessError("مقدار ارسالی بیش از مقدار رزرو شده است.", code="shipment_exceeds_reservation")


@transaction.atomic
def restock_return(item, quantity, user=None):
    from apps.suppliers.models import SupplierWarehouse

    wh = SupplierWarehouse.objects.filter(supplier_id=item.order.supplier_id, is_active=True).order_by("-is_main").first()
    if wh is None:
        raise BusinessError("انبار فعالی برای دریافت مرجوعی وجود ندارد.")
    inv = get_inventory(item.product, wh)
    inv.quantity += int(quantity)
    inv.save()
    return _move(inv, StockMovement.Kind.RETURN, int(quantity), reference=item.order.number, user=user, note="مرجوعی")


# --------------------------------------------------------------- workshop inventory

def _ws_move(item, kind, qty, unit_cost=0, user=None, note="", repair_order=None, purchase_order=None):
    return WorkshopStockMovement.objects.create(item=item, kind=kind, quantity=qty, quantity_after=item.quantity, unit_cost=unit_cost,
                                                note=note, created_by=user, repair_order=repair_order, purchase_order=purchase_order)


@transaction.atomic
def ws_receive(item: WorkshopStockItem, quantity, unit_cost=0, user=None, note="", purchase_order=None):
    item = WorkshopStockItem.objects.select_for_update().get(pk=item.pk)
    quantity = Decimal(str(quantity))
    if quantity <= 0:
        raise BusinessError("مقدار رسید باید مثبت باشد.")
    total_cost = Decimal(item.avg_cost) * item.quantity + Decimal(int(unit_cost)) * quantity
    item.quantity += quantity
    item.avg_cost = int(total_cost / item.quantity) if item.quantity else 0
    item.low_stock_alerted_at = None
    item.save()
    return _ws_move(item, WorkshopStockMovement.Kind.RECEIPT, quantity, unit_cost, user, note, purchase_order=purchase_order)


@transaction.atomic
def ws_issue(item: WorkshopStockItem, quantity, user=None, note="", repair_order=None, kind=WorkshopStockMovement.Kind.ISSUE):
    item = WorkshopStockItem.objects.select_for_update().get(pk=item.pk)
    quantity = Decimal(str(quantity))
    if quantity <= 0 or item.quantity < quantity:
        raise BusinessError(f"موجودی «{item.name}» کافی نیست (موجود: {item.quantity}).", code="insufficient_stock")
    item.quantity -= quantity
    item.save()
    return _ws_move(item, kind, -quantity, item.avg_cost, user, note, repair_order=repair_order)


@transaction.atomic
def ws_adjust(item, new_quantity, user=None, note=""):
    if not note:
        raise BusinessError("ذکر دلیل اصلاح الزامی است.")
    item = WorkshopStockItem.objects.select_for_update().get(pk=item.pk)
    new_quantity = Decimal(str(new_quantity))
    if new_quantity < 0:
        raise BusinessError("موجودی نمی‌تواند منفی باشد.")
    delta = new_quantity - item.quantity
    item.quantity = new_quantity
    item.save()
    return _ws_move(item, WorkshopStockMovement.Kind.ADJUSTMENT, delta, user=user, note=note)


@transaction.atomic
def ws_transfer(item, to_branch, quantity, user=None, note=""):
    if item.branch_id == to_branch.pk:
        raise BusinessError("شعبه مقصد با مبدأ یکسان است.")
    ws_issue(item, quantity, user, note or "انتقال بین شعب", kind=WorkshopStockMovement.Kind.TRANSFER_OUT)
    target, _ = WorkshopStockItem.objects.get_or_create(
        workshop=item.workshop, branch=to_branch, name=item.name, sku=item.sku,
        defaults={"product": item.product, "brand": item.brand, "unit": item.unit, "min_quantity": item.min_quantity, "sale_price": item.sale_price,
                  "supplier": item.supplier},
    )
    target = WorkshopStockItem.objects.select_for_update().get(pk=target.pk)
    qty = Decimal(str(quantity))
    total = Decimal(target.avg_cost) * target.quantity + Decimal(item.avg_cost) * qty
    target.quantity += qty
    target.avg_cost = int(total / target.quantity)
    target.save()
    return _ws_move(target, WorkshopStockMovement.Kind.TRANSFER_IN, qty, item.avg_cost, user, note)


def low_stock_supplier_qs():
    return Inventory.objects.filter(quantity__lte=F("low_stock_threshold") + F("reserved"))


def low_stock_workshop_qs():
    return WorkshopStockItem.objects.filter(is_active=True, quantity__lte=F("min_quantity"))
