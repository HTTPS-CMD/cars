"""Wholesale pricing and structured vehicle compatibility. All prices are computed server-side."""
from dataclasses import dataclass

from django.db.models import Q
from django.utils import timezone

from common.exceptions import BusinessError
from common.money import apply_bp

from .models import CustomerPrice, Product, ProductCompatibility


@dataclass
class PriceQuote:
    unit_price: int
    source: str  # customer | promo | tier | base
    list_price: int
    vip_discount_bp: int = 0

    @property
    def savings(self):
        return max(self.list_price - self.unit_price, 0)


def tier_for(product: Product, quantity: int):
    for tier in sorted(product.price_tiers.all(), key=lambda t: t.min_quantity, reverse=True):
        if quantity >= tier.min_quantity and (tier.max_quantity is None or quantity <= tier.max_quantity):
            return tier
    return None


def quote(product: Product, quantity: int, buyer=None, enforce_moq: bool = True) -> PriceQuote:
    quantity = int(quantity)
    if quantity <= 0:
        raise BusinessError("تعداد باید بیشتر از صفر باشد.")
    if enforce_moq and quantity < product.min_order_qty:
        raise BusinessError(f"حداقل تعداد سفارش برای «{product.name}» {product.min_order_qty} {product.get_unit_display()} است.", code="below_moq")
    list_price = product.base_price
    if buyer is not None and getattr(buyer, "is_authenticated", True):
        cp = CustomerPrice.objects.filter(product=product, buyer=buyer).filter(Q(valid_until__isnull=True) | Q(valid_until__gt=timezone.now())).first()
        if cp:
            return PriceQuote(unit_price=cp.unit_price, source="customer", list_price=list_price)
    tier = tier_for(product, quantity)
    if tier and tier.is_negotiable:
        raise BusinessError("قیمت این تعداد توافقی است؛ لطفاً استعلام قیمت (RFQ) ارسال کنید.", code="price_negotiable")
    price, source = (tier.unit_price, "tier") if tier else (product.base_price, "base")
    if product.promo_active and product.promo_price < price:
        price, source = product.promo_price, "promo"
    vip_bp = 0
    if buyer is not None and getattr(buyer, "pk", None):
        from apps.suppliers.models import SupplierCustomer

        rel = SupplierCustomer.objects.filter(supplier_id=product.supplier_id, buyer=buyer).first()
        if rel and rel.discount_bp:
            vip_bp = rel.discount_bp
            price = price - apply_bp(price, vip_bp)
    return PriceQuote(unit_price=price, source=source, list_price=list_price, vip_discount_bp=vip_bp)


def compatibility_q_for_vehicle(vehicle=None, *, brand_id=None, model_id=None, year=None, generation_id=None, trim_id=None, engine_id=None):
    if vehicle is not None:
        brand_id, model_id, year = vehicle.brand_id, vehicle.model_id, vehicle.year
        generation_id, trim_id = vehicle.generation_id, vehicle.trim_id
        engine_id = vehicle.engine_id or (vehicle.trim.engine_id if vehicle.trim_id else None)
    q = Q(compatibilities__brand_id=brand_id, compatibilities__flagged=False)
    if model_id:
        q &= Q(compatibilities__model__isnull=True) | Q(compatibilities__model_id=model_id)
    if generation_id:
        q &= Q(compatibilities__generation__isnull=True) | Q(compatibilities__generation_id=generation_id)
    if trim_id:
        q &= Q(compatibilities__trim__isnull=True) | Q(compatibilities__trim_id=trim_id)
    if engine_id:
        q &= Q(compatibilities__engine__isnull=True) | Q(compatibilities__engine_id=engine_id)
    if year:
        q &= (Q(compatibilities__year_from__isnull=True) | Q(compatibilities__year_from__lte=year)) & (
            Q(compatibilities__year_to__isnull=True) | Q(compatibilities__year_to__gte=year))
    return q


def is_compatible(product: Product, vehicle) -> bool:
    return Product.objects.filter(pk=product.pk).filter(compatibility_q_for_vehicle(vehicle)).exists()


def compatibility_check(product: Product, vehicle) -> dict:
    ok = is_compatible(product, vehicle)
    match = None
    if ok:
        engine_id = vehicle.engine_id or (vehicle.trim.engine_id if vehicle.trim_id else None)
        candidates = ProductCompatibility.objects.filter(product=product, brand=vehicle.brand, flagged=False)
        for c in candidates:
            if (c.model_id in (None, vehicle.model_id)) and (c.generation_id in (None, vehicle.generation_id)) and (
                c.trim_id in (None, vehicle.trim_id)) and (c.engine_id in (None, engine_id)) and (
                c.year_from is None or c.year_from <= vehicle.year) and (c.year_to is None or c.year_to >= vehicle.year):
                match = c
                break
    return {"compatible": ok, "verified": bool(match and match.is_verified), "notes": match.notes if match else "",
            "vehicle": vehicle.display_name}


def product_stock(product: Product) -> int:
    return sum(max(inv.quantity - inv.reserved, 0) for inv in product.inventories.all())


def marketplace_queryset():
    return Product.objects.filter(status=Product.Status.ACTIVE, supplier__verification_status="approved", supplier__deleted_at__isnull=True)
