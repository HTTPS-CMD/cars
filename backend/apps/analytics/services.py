"""Dashboard metrics and reports — every number here comes from a live database query."""
from datetime import timedelta

from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncDate, TruncMonth
from django.utils import timezone

from .models import DailyMetric


def _series(qs, date_field, value_expr, days=30, trunc=TruncDate):
    start = timezone.now() - timedelta(days=days)
    rows = qs.filter(**{f"{date_field}__gte": start}).annotate(d=trunc(date_field)).values("d").annotate(v=value_expr).order_by("d")
    data = {r["d"].isoformat()[:10]: int(r["v"] or 0) for r in rows if r["d"]}
    if trunc is TruncDate:
        out = []
        for i in range(days, -1, -1):
            day = (timezone.localdate() - timedelta(days=i)).isoformat()
            out.append({"date": day, "value": data.get(day, 0)})
        return out
    return [{"date": k, "value": v} for k, v in data.items()]


def _sum(qs, field):
    return int(qs.aggregate(s=Sum(field))["s"] or 0)


# ------------------------------------------------------------------ customer


def customer_dashboard(user):
    from apps.appointments.models import Appointment
    from apps.finance.models import Invoice
    from apps.maintenance.models import MaintenanceSchedule, VehicleServiceRecord
    from apps.maintenance.services import schedule_summary, vehicle_health_score
    from apps.notifications.models import Notification
    from apps.repairs.models import RepairOrder
    from apps.vehicles.models import Vehicle

    vehicles = list(Vehicle.objects.filter(owner=user).select_related("brand", "model").prefetch_related("maintenance_schedules"))
    schedules = MaintenanceSchedule.objects.filter(vehicle__owner=user, vehicle__deleted_at__isnull=True).select_related("item", "vehicle", "rule")
    upcoming, overdue = [], []
    for s in schedules:
        row = {"id": s.id, "item": s.item.name, "vehicle": s.vehicle.display_name, "vehicle_id": s.vehicle_id, "next_due_km": s.next_due_km,
               "next_due_date": s.next_due_date, "status": s.status, **schedule_summary(s, s.vehicle)}
        if s.status == MaintenanceSchedule.Status.OVERDUE:
            overdue.append(row)
        elif s.status == MaintenanceSchedule.Status.UPCOMING:
            upcoming.append(row)
    records = VehicleServiceRecord.objects.filter(vehicle__owner=user)
    now = timezone.now()
    return {
        "vehicles": [{"id": v.id, "name": v.display_name, "mileage": v.current_mileage, "health": vehicle_health_score(v), "plate": v.plate,
                      "image": v.image.url if v.image else None} for v in vehicles],
        "upcoming_maintenance": upcoming[:8],
        "overdue_maintenance": overdue[:8],
        "upcoming_appointments": list(
            Appointment.objects.filter(customer=user, starts_at__gte=now, status__in=["pending", "confirmed"]).order_by("starts_at")
            .values("id", "number", "starts_at", "status", "workshop__name", "vehicle_id")[:5]),
        "active_repairs": list(RepairOrder.objects.filter(customer=user).exclude(status__in=["delivered", "cancelled"])
                               .values("id", "number", "status", "total", "workshop__name", "vehicle_id")[:5]),
        "recent_repairs": list(records.order_by("-service_date").values("id", "title", "service_date", "total", "workshop_name", "vehicle_id")[:5]),
        "recent_invoices": list(Invoice.objects.filter(customer=user).exclude(status="draft").order_by("-created_at")
                                .values("id", "number", "total", "status", "created_at", "kind")[:5]),
        "total_expenses": _sum(records, "total"),
        "expenses_this_year": _sum(records.filter(service_date__year=timezone.localdate().year), "total"),
        "monthly_expenses": _series(records, "service_date", Sum("total"), days=365, trunc=TruncMonth),
        "unread_notifications": Notification.objects.filter(recipient=user, is_read=False).count(),
        "notifications": list(Notification.objects.filter(recipient=user).order_by("-created_at").values("id", "title", "body", "type", "is_read", "created_at", "url")[:5]),
    }


def customer_expenses(user, group_by="month", year=None):
    from apps.maintenance.models import VehicleServiceRecord
    from apps.orders.models import Order

    qs = VehicleServiceRecord.objects.filter(vehicle__owner=user)
    if year:
        qs = qs.filter(service_date__year=year)
    if group_by == "vehicle":
        rows = qs.values(label=F("vehicle__nickname"), brand=F("vehicle__brand__name"), model=F("vehicle__model__name"), vid=F("vehicle_id")).annotate(total=Sum("total"), count=Count("id"))
        data = [{"label": r["label"] or f"{r['brand']} {r['model']}", "total": r["total"], "count": r["count"]} for r in rows]
    elif group_by == "category":
        rows = qs.values(label=F("category__name")).annotate(total=Sum("total"), count=Count("id"))
        data = [{"label": r["label"] or "سایر", "total": r["total"], "count": r["count"]} for r in rows]
    elif group_by == "workshop":
        rows = qs.values(label=F("workshop_name")).annotate(total=Sum("total"), count=Count("id"))
        data = [{"label": r["label"] or "نامشخص", "total": r["total"], "count": r["count"]} for r in rows]
    elif group_by == "year":
        rows = qs.values(label=F("service_date__year")).annotate(total=Sum("total"), count=Count("id")).order_by("label")
        data = [{"label": str(r["label"]), "total": r["total"], "count": r["count"]} for r in rows]
    else:
        rows = qs.annotate(m=TruncMonth("service_date")).values("m").annotate(total=Sum("total"), count=Count("id")).order_by("m")
        data = [{"label": r["m"].isoformat()[:7], "total": r["total"], "count": r["count"]} for r in rows]
    parts = _sum(Order.objects.filter(buyer=user, payment_status="paid"), "total")
    return {"group_by": group_by, "rows": data, "service_total": _sum(qs, "total"), "parts_purchases_total": parts}


# ------------------------------------------------------------------ workshop


def workshop_dashboard(workshop):
    from apps.appointments.models import Appointment
    from apps.finance.models import Invoice, Payment
    from apps.orders.models import Order
    from apps.repairs.models import RepairOrder
    from apps.workshops.models import WorkshopExpense

    today = timezone.localdate()
    month_start = today.replace(day=1)
    appts = Appointment.objects.filter(workshop=workshop)
    repairs = RepairOrder.objects.filter(workshop=workshop)
    payments = Payment.objects.filter(invoice__issuer_workshop=workshop, status__in=["succeeded", "partially_refunded"])
    staff_perf = list(repairs.filter(status__in=["ready", "delivered"], assigned_mechanic__isnull=False)
                      .values(name=F("assigned_mechanic__user__first_name"), last=F("assigned_mechanic__user__last_name"))
                      .annotate(jobs=Count("id"), revenue=Sum("labor_total")).order_by("-jobs")[:6])
    return {
        "today_appointments": list(appts.filter(starts_at__date=today).exclude(status__in=["cancelled", "rejected"]).order_by("starts_at")
                                   .values("id", "number", "starts_at", "status", "customer__first_name", "customer__last_name",
                                           "vehicle__brand__name", "vehicle__model__name", "workshop_service__service__name")),
        "pending_requests": appts.filter(status="pending").count(),
        "confirmed_appointments": appts.filter(status="confirmed", starts_at__gte=timezone.now()).count(),
        "in_repair": repairs.exclude(status__in=["delivered", "cancelled", "ready", "draft"]).count(),
        "ready_for_delivery": repairs.filter(status="ready").count(),
        "completed_this_month": repairs.filter(completed_at__date__gte=month_start).count(),
        "parts_orders_open": Order.objects.filter(buyer_workshop=workshop).exclude(status__in=["delivered", "cancelled", "returned", "refunded"]).count(),
        "pending_deliveries": Order.objects.filter(buyer_workshop=workshop, status__in=["shipped", "in_transit"]).count(),
        "revenue_today": _sum(payments.filter(paid_at__date=today), "amount"),
        "revenue_month": _sum(payments.filter(paid_at__date__gte=month_start), "amount"),
        "expenses_month": _sum(WorkshopExpense.objects.filter(workshop=workshop, date__gte=month_start), "amount")
        + _sum(Order.objects.filter(buyer_workshop=workshop, created_at__date__gte=month_start).exclude(status="cancelled"), "total"),
        "receivables": _sum(Invoice.objects.filter(issuer_workshop=workshop, status__in=["issued", "partially_paid"]), "total")
        - _sum(Invoice.objects.filter(issuer_workshop=workshop, status__in=["issued", "partially_paid"]), "paid_amount"),
        "customer_count": repairs.values("customer").distinct().count(),
        "rating": float(workshop.rating_avg), "rating_count": workshop.rating_count,
        "revenue_series": _series(payments, "paid_at", Sum("amount"), days=30),
        "repairs_by_status": list(repairs.values("status").annotate(count=Count("id"))),
        "staff_performance": [{"name": f"{s['name']} {s['last']}".strip(), "jobs": s["jobs"], "revenue": s["revenue"] or 0} for s in staff_perf],
    }


def workshop_financials(workshop, date_from=None, date_to=None, branch_id=None, staff_id=None):
    from apps.finance.models import Invoice, Payment
    from apps.orders.models import Order
    from apps.repairs.models import RepairOrder
    from apps.workshops.models import WorkshopExpense

    date_to = date_to or timezone.localdate()
    date_from = date_from or date_to.replace(day=1)
    repairs = RepairOrder.objects.filter(workshop=workshop, completed_at__date__range=(date_from, date_to))
    expenses = WorkshopExpense.objects.filter(workshop=workshop, date__range=(date_from, date_to))
    payments = Payment.objects.filter(invoice__issuer_workshop=workshop, status__in=["succeeded", "partially_refunded"], paid_at__date__range=(date_from, date_to))
    purchases = Order.objects.filter(buyer_workshop=workshop, created_at__date__range=(date_from, date_to)).exclude(status="cancelled")
    if branch_id:
        repairs, expenses = repairs.filter(branch_id=branch_id), expenses.filter(branch_id=branch_id)
        payments = payments.filter(invoice__repair_order__branch_id=branch_id)
    if staff_id:
        repairs = repairs.filter(assigned_mechanic_id=staff_id)
        payments = payments.filter(invoice__repair_order__assigned_mechanic_id=staff_id)
    labor, parts = _sum(repairs, "labor_total"), _sum(repairs, "parts_total") + _sum(repairs, "other_total")
    expense_total = _sum(expenses, "amount")
    parts_cost = _sum(purchases, "total")
    income = _sum(payments, "amount")
    by_method = {r["method"]: r["s"] for r in payments.values("method").annotate(s=Sum("amount"))}
    open_invoices = Invoice.objects.filter(issuer_workshop=workshop, status__in=["issued", "partially_paid"])
    return {
        "period": {"from": date_from, "to": date_to},
        "revenue": {"labor": labor, "parts": parts, "total_billed": labor + parts - _sum(repairs, "discount_total") + _sum(repairs, "tax_amount"),
                    "collected": income, "cash": by_method.get("cash", 0) + by_method.get("card_pos", 0) + by_method.get("bank_transfer", 0),
                    "online": by_method.get("gateway", 0) + by_method.get("wallet", 0)},
        "expenses": {"total": expense_total, "parts_purchases": parts_cost,
                     "by_category": list(expenses.values("category").annotate(total=Sum("amount")).order_by("-total")),
                     "salaries": _sum(expenses.filter(category="salary"), "amount")},
        "profit": income - expense_total - parts_cost,
        "customer_debts": _sum(open_invoices, "total") - _sum(open_invoices, "paid_amount"),
        "supplier_debts": _sum(Order.objects.filter(buyer_workshop=workshop, payment_status="unpaid").exclude(status__in=["cancelled"]), "total"),
        "refunds": _sum(payments.filter(refunded_amount__gt=0), "refunded_amount"),
        "by_service": list(repairs.values(name=F("items__description")).annotate(total=Sum("items__total"), count=Count("items__id"))
                           .filter(name__isnull=False).order_by("-total")[:10]),
        "by_branch": list(RepairOrder.objects.filter(workshop=workshop, completed_at__date__range=(date_from, date_to))
                          .values(name=F("branch__name")).annotate(total=Sum("total"), count=Count("id"))),
        "series": _series(payments, "paid_at", Sum("amount"), days=max((date_to - date_from).days, 1)),
    }


# ------------------------------------------------------------------ supplier


def supplier_dashboard(supplier):
    from apps.catalog.models import Product
    from apps.inventory.models import Inventory
    from apps.orders.models import Order, OrderItem, ReturnRequest
    from apps.procurement.models import RFQRecipient

    today = timezone.localdate()
    month_start = today.replace(day=1)
    orders = Order.objects.filter(supplier=supplier)
    sales = orders.exclude(status__in=["cancelled", "awaiting_confirmation"])
    products = Product.objects.filter(supplier=supplier)
    stock = Inventory.objects.filter(product__supplier=supplier).values("product_id").annotate(q=Sum("quantity"), r=Sum("reserved"))
    out_of_stock = sum(1 for s in stock if (s["q"] or 0) - (s["r"] or 0) <= 0) + products.filter(status="active").exclude(inventories__isnull=False).count()
    low = Inventory.objects.filter(product__supplier=supplier, quantity__gt=F("reserved"), quantity__lte=F("low_stock_threshold") + F("reserved")).values("product_id").distinct().count()
    top = list(OrderItem.objects.filter(order__supplier=supplier).exclude(order__status="cancelled").values("product_id", name=F("product_name"))
               .annotate(qty=Sum("quantity"), revenue=Sum("total")).order_by("-revenue")[:5])
    return {
        "total_sales": _sum(sales, "total"),
        "today_sales": _sum(sales.filter(created_at__date=today), "total"),
        "month_revenue": _sum(sales.filter(created_at__date__gte=month_start), "total"),
        "new_orders": orders.filter(status="awaiting_confirmation").count(),
        "pending_orders": orders.filter(status__in=["confirmed", "preparing", "ready_to_ship"]).count(),
        "shipped_orders": orders.filter(status__in=["shipped", "in_transit"]).count(),
        "cancelled_orders": orders.filter(status="cancelled").count(),
        "active_products": products.filter(status="active").count(),
        "out_of_stock": out_of_stock,
        "low_stock": low,
        "customer_count": orders.values("buyer").distinct().count(),
        "pending_rfqs": RFQRecipient.objects.filter(supplier=supplier, rfq__status="open", rfq__response_deadline__gt=timezone.now())
        .exclude(rfq__quotations__supplier=supplier).count(),
        "returns": ReturnRequest.objects.filter(order__supplier=supplier, status__in=["requested", "approved"]).count(),
        "sales_series": _series(sales, "created_at", Sum("total"), days=30),
        "top_products": top,
        "orders_by_status": list(orders.values("status").annotate(count=Count("id"))),
    }


def supplier_financials(supplier, date_from=None, date_to=None):
    from apps.finance.models import Commission, Refund, Settlement
    from apps.finance.services import get_wallet
    from apps.inventory.models import StockMovement
    from apps.orders.models import Order

    date_to = date_to or timezone.localdate()
    date_from = date_from or date_to.replace(day=1)
    orders = Order.objects.filter(supplier=supplier, created_at__date__range=(date_from, date_to)).exclude(status="cancelled")
    delivered = orders.filter(status="delivered")
    commissions = Commission.objects.filter(supplier=supplier, created_at__date__range=(date_from, date_to))
    cogs = -_sum(StockMovement.objects.filter(inventory__product__supplier=supplier, kind="sale", created_at__date__range=(date_from, date_to))
                 .annotate(c=F("quantity") * F("unit_cost")), "c")
    wallet = get_wallet(supplier=supplier)
    revenue = _sum(delivered, "total")
    commission_total = _sum(commissions, "amount")
    return {
        "period": {"from": date_from, "to": date_to},
        "gross_sales": _sum(orders, "total"),
        "delivered_revenue": revenue,
        "commissions": commission_total,
        "cost_of_goods": cogs,
        "profit": revenue - commission_total - cogs,
        "refunds": _sum(Refund.objects.filter(payment__order__supplier=supplier, status="processed", processed_at__date__range=(date_from, date_to)), "amount"),
        "balance": wallet.balance,
        "pending_settlements": _sum(Settlement.objects.filter(supplier=supplier, status__in=["pending", "processing"]), "amount"),
        "paid_settlements": _sum(Settlement.objects.filter(supplier=supplier, status="paid"), "amount"),
        "customer_debts": _sum(Order.objects.filter(supplier=supplier, payment_status="unpaid").exclude(status__in=["cancelled"]), "total"),
        "series": _series(orders, "created_at", Sum("total"), days=max((date_to - date_from).days, 1)),
    }


# ------------------------------------------------------------------ admin


def admin_dashboard():
    from apps.accounts.models import User
    from apps.appointments.models import Appointment
    from apps.catalog.models import Product
    from apps.finance.models import Commission, Payment, Refund, Settlement
    from apps.orders.models import Order
    from apps.repairs.models import RepairOrder
    from apps.suppliers.models import SupplierProfile
    from apps.support.models import SupportTicket
    from apps.vehicles.models import Vehicle
    from apps.workshops.models import Workshop

    users = User.objects.all()
    gmv_orders = Order.objects.exclude(status__in=["cancelled", "awaiting_confirmation"])
    paid = Payment.objects.filter(status__in=["succeeded", "partially_refunded", "refunded"])
    since = timezone.now() - timedelta(days=30)
    return {
        "total_users": users.count(),
        "customers": users.filter(roles__role="customer").distinct().count(),
        "mechanics": users.filter(roles__role__in=["mechanic", "workshop_owner"]).distinct().count(),
        "suppliers": SupplierProfile.objects.count(),
        "workshops": Workshop.objects.count(),
        "verified_workshops": Workshop.objects.filter(verification_status="approved").count(),
        "pending_workshops": Workshop.objects.filter(verification_status__in=["pending", "needs_documents"]).count(),
        "verified_suppliers": SupplierProfile.objects.filter(verification_status="approved").count(),
        "pending_suppliers": SupplierProfile.objects.filter(verification_status__in=["pending", "needs_documents"]).count(),
        "vehicles": Vehicle.objects.count(),
        "appointments": Appointment.objects.count(),
        "repair_orders": RepairOrder.objects.count(),
        "products": Product.objects.count(),
        "orders": Order.objects.count(),
        "gmv": _sum(gmv_orders, "total") + _sum(RepairOrder.objects.filter(status__in=["ready", "delivered"]), "total"),
        "platform_revenue": _sum(Commission.objects.exclude(status="reversed"), "amount"),
        "commissions_month": _sum(Commission.objects.filter(created_at__gte=since), "amount"),
        "pending_payments": Payment.objects.filter(status="pending").count(),
        "pending_refunds": Refund.objects.filter(status="requested").count(),
        "pending_settlements": _sum(Settlement.objects.filter(status__in=["pending", "processing"]), "amount"),
        "open_tickets": SupportTicket.objects.exclude(status__in=["resolved", "closed"]).count(),
        "active_users_30d": users.filter(last_login__gte=since).count(),
        "user_growth": _series(users, "date_joined", Count("id"), days=30),
        "gmv_series": _series(gmv_orders, "created_at", Sum("total"), days=30),
        "payments_series": _series(paid, "paid_at", Sum("amount"), days=30),
    }


def aggregate(days: int = 2) -> int:
    """Idempotent upsert of daily platform metrics for the last `days` days."""
    from apps.accounts.models import User
    from apps.appointments.models import Appointment
    from apps.finance.models import Commission, Payment
    from apps.orders.models import Order

    written = 0
    for i in range(days):
        day = timezone.localdate() - timedelta(days=i)
        metrics = {
            "new_users": User.objects.filter(date_joined__date=day).count(),
            "orders": Order.objects.filter(created_at__date=day).count(),
            "gmv": _sum(Order.objects.filter(created_at__date=day).exclude(status="cancelled"), "total"),
            "payments": _sum(Payment.objects.filter(paid_at__date=day, status="succeeded"), "amount"),
            "appointments": Appointment.objects.filter(created_at__date=day).count(),
            "commission": _sum(Commission.objects.filter(created_at__date=day), "amount"),
        }
        for metric, value in metrics.items():
            DailyMetric.objects.update_or_create(date=day, metric=metric, scope_type="platform", scope_id=0, defaults={"value": value})
            written += 1
    return written


def platform_report(date_from, date_to):
    rows = DailyMetric.objects.filter(date__range=(date_from, date_to), scope_type="platform").values("date", "metric", "value")
    table = {}
    for r in rows:
        table.setdefault(r["date"].isoformat(), {})[r["metric"]] = r["value"]
    totals = {}
    for metrics in table.values():
        for k, v in metrics.items():
            totals[k] = totals.get(k, 0) + v
    return {"days": [{"date": d, **m} for d, m in sorted(table.items())], "totals": totals}


__all__ = ["Q"]
