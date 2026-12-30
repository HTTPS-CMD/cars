from django.db import transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import mixins, serializers, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import LoginHistory, User, UserRole
from apps.accounts.serializers import LoginHistorySerializer, UserSerializer
from apps.accounts.services import change_account_status
from apps.appointments.models import Appointment
from apps.appointments.serializers import AppointmentSerializer
from apps.audit_logs.models import AuditLog
from apps.catalog.models import Product, ProductCompatibility, ProductReport
from apps.catalog.serializers import CompatibilitySerializer, ProductDetailSerializer, ProductListSerializer, ReportSerializer
from apps.finance import services as finance
from apps.finance.models import Commission, Payment, Refund, Settlement, Wallet
from apps.finance.serializers import CommissionSerializer, PaymentSerializer, RefundSerializer, SettlementSerializer, WalletSerializer, WalletTxSerializer
from apps.notifications.models import NotificationTemplate, SMSLog
from apps.notifications.serializers import SMSLogSerializer, TemplateSerializer
from apps.orders.models import Order
from apps.orders.serializers import OrderListSerializer, OrderSerializer
from apps.procurement.models import RFQ, SupplierQuotation
from apps.procurement.serializers import QuotationSerializer, RFQSerializer
from apps.repairs.models import RepairOrder
from apps.repairs.serializers import RepairListSerializer, RepairOrderSerializer
from apps.reviews.models import Review, ReviewReport
from apps.reviews.serializers import ReviewReportSerializer, ReviewSerializer
from apps.reviews.services import moderate
from apps.subscriptions.models import Subscription, SubscriptionPlan
from apps.subscriptions.serializers import PlanSerializer, SubscriptionSerializer
from apps.suppliers.models import SupplierDocument, SupplierProfile
from apps.suppliers.serializers import DocumentSerializer as SupplierDocumentSerializer
from apps.suppliers.serializers import SupplierProfileSerializer
from apps.suppliers.services import set_verification as set_supplier_verification
from apps.support import services as support
from apps.support.models import Dispute, SupportTicket
from apps.support.serializers import DisputeSerializer, TicketMessageSerializer, TicketSerializer
from apps.workshops.models import Workshop, WorkshopDocument
from apps.workshops.serializers import DocumentSerializer as WorkshopDocumentSerializer
from apps.workshops.serializers import WorkshopProfileSerializer
from apps.workshops.services import set_verification as set_workshop_verification
from common.audit import log_action
from common.exceptions import BusinessError
from common.permissions import IsAdminOrSupport, IsAdminRole, Roles

from .models import PlatformSetting
from .services import DEFAULT_SETTINGS, ensure_default_settings, integrations_overview, set_integration, set_setting


class AuditLogSerializer(serializers.ModelSerializer):
    actor_name = serializers.CharField(source="actor.full_name", read_only=True, default="سیستم")
    actor_phone = serializers.CharField(source="actor.phone", read_only=True, default="")

    class Meta:
        model = AuditLog
        fields = ["id", "actor", "actor_name", "actor_phone", "action", "entity_type", "entity_id", "changes", "ip_address", "note", "created_at"]


class SettingSerializer(serializers.ModelSerializer):
    class Meta:
        model = PlatformSetting
        fields = ["key", "group", "label", "value", "value_type", "description", "updated_at"]


class DashboardView(APIView):
    permission_classes = [IsAdminOrSupport]

    def get(self, request):
        from apps.analytics.services import admin_dashboard

        return Response(admin_dashboard())


class ReportView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        from datetime import timedelta

        from django.utils import timezone

        from apps.analytics.services import aggregate, platform_report

        date_to = parse_date(request.query_params.get("date_to") or "") or timezone.localdate()
        date_from = parse_date(request.query_params.get("date_from") or "") or date_to - timedelta(days=30)
        aggregate(min((timezone.localdate() - date_from).days + 1, 120))
        return Response(platform_report(date_from, date_to))


# ------------------------------------------------------------------ users


class AdminUserViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminOrSupport]
    serializer_class = UserSerializer
    search_fields = ["phone", "first_name", "last_name", "email"]
    filterset_fields = ["status"]
    http_method_names = ["get", "post", "patch"]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "reveal_phone": True}

    def get_queryset(self):
        qs = User.objects.prefetch_related("roles")
        role = self.request.query_params.get("role")
        if role:
            qs = qs.filter(roles__role=role)
        return qs.distinct()

    def partial_update(self, request, *args, **kwargs):
        if not request.user.has_role(Roles.ADMIN):
            raise BusinessError("فقط مدیر سیستم می‌تواند پروفایل را ویرایش کند.", status_code=403)
        user = self.get_object()
        before = {f: getattr(user, f) for f in ("first_name", "last_name", "email", "city")}
        for f in before:
            if f in request.data:
                setattr(user, f, request.data[f])
        user.save()
        log_action(request.user, "admin.user_edited", user, {"before": before, "after": {f: getattr(user, f) for f in before}})
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"], url_path="status", permission_classes=[IsAdminRole])
    def set_status(self, request, pk=None):
        user = self.get_object()
        if user.pk == request.user.pk:
            raise BusinessError("نمی‌توانید وضعیت حساب خودتان را تغییر دهید.")
        return Response(UserSerializer(change_account_status(request.user, user, request.data.get("status"), request.data.get("reason", ""))).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def roles(self, request, pk=None):
        user = self.get_object()
        if isinstance(request.data.get("roles"), list):
            # Replace the whole role set in one step (the admin dialog sends the checked roles).
            wanted = set(request.data["roles"])
            if not wanted or not wanted <= set(dict(Roles.CHOICES)):
                raise BusinessError("حداقل یک نقش معتبر لازم است.")
            if user.pk == request.user.pk and Roles.ADMIN not in wanted:
                raise BusinessError("نمی‌توانید نقش مدیر را از خودتان حذف کنید.")
            with transaction.atomic():
                before = set(UserRole.objects.filter(user=user).values_list("role", flat=True))
                UserRole.objects.filter(user=user).exclude(role__in=wanted).delete()
                for r in wanted - before:
                    UserRole.objects.get_or_create(user=user, role=r)
                staff = bool(wanted & {Roles.ADMIN, Roles.SUPPORT})
                if user.is_staff != staff:
                    user.is_staff = staff
                    user.save(update_fields=["is_staff"])
            log_action(request.user, "admin.roles_set", user, {"from": sorted(before), "to": sorted(wanted)})
            return Response(UserSerializer(User.objects.get(pk=user.pk)).data)
        role, op = request.data.get("role"), request.data.get("op", "add")
        if role not in dict(Roles.CHOICES):
            raise BusinessError("نقش نامعتبر است.")
        if op == "add":
            UserRole.objects.get_or_create(user=user, role=role)
            if role in (Roles.ADMIN, Roles.SUPPORT):
                user.is_staff = True
                user.save(update_fields=["is_staff"])
        else:
            if user.pk == request.user.pk and role == Roles.ADMIN:
                raise BusinessError("نمی‌توانید نقش مدیر را از خودتان حذف کنید.")
            UserRole.objects.filter(user=user, role=role).delete()
        log_action(request.user, f"admin.role_{op}", user, {"role": role})
        user = User.objects.get(pk=user.pk)
        return Response(UserSerializer(user).data)

    @action(detail=True, methods=["post"], url_path="mfa-reset", permission_classes=[IsAdminRole])
    def mfa_reset(self, request, pk=None):
        """Recovery for a staff member who lost their authenticator and recovery codes. Another admin must do it, never the user themself."""
        from apps.accounts import mfa

        user = self.get_object()
        if user.pk == request.user.pk:
            raise BusinessError("نمی‌توانید تأیید دومرحله‌ای حساب خودتان را بازنشانی کنید؛ از مدیر دیگری بخواهید.")
        mfa.reset(user)
        log_action(request.user, "admin.mfa_reset", user, {"target": user.pk})
        return Response({"detail": "تأیید دومرحله‌ای بازنشانی شد؛ کاربر در ورود بعدی باید دوباره آن را راه‌اندازی کند."})

    @action(detail=True, methods=["post"], url_path="reset-access", permission_classes=[IsAdminRole])
    def reset_access(self, request, pk=None):
        """Revoke all sessions and require OTP-based password reset."""
        from apps.accounts.services import _blacklist_all

        user = self.get_object()
        _blacklist_all(user)
        user.set_unusable_password()
        user.save(update_fields=["password"])
        log_action(request.user, "admin.access_reset", user, {"reason": request.data.get("reason", "")})
        return Response({"detail": "نشست‌ها باطل شد؛ کاربر باید با کد یکبارمصرف رمز جدید تعیین کند."})

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        user = self.get_object()
        return Response({
            "logins": LoginHistorySerializer(LoginHistory.objects.filter(user=user)[:50], many=True).data,
            "audit": AuditLogSerializer(AuditLog.objects.filter(Q(actor=user) | Q(entity_type="accounts.user", entity_id=str(user.pk)))[:100], many=True).data,
            "stats": {"vehicles": user.vehicles.count(), "appointments": user.appointments.count(), "orders": user.orders.count(),
                      "repairs": user.repair_orders.count(), "tickets": user.tickets.count()},
        })


# ------------------------------------------------------------------ verification


class _VerificationViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminOrSupport]
    filterset_fields = ["verification_status", "city"]
    setter = None
    doc_model = None
    doc_serializer = None
    owner_field = None

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def verify(self, request, pk=None):
        obj = type(self).setter(request.user, self.get_object(), request.data.get("status"), request.data.get("note", ""))
        return Response(self.get_serializer(obj).data)

    @action(detail=True, methods=["get"])
    def documents(self, request, pk=None):
        docs = self.doc_model.objects.filter(**{self.owner_field: self.get_object()})
        return Response(self.doc_serializer(docs, many=True).data)

    @action(detail=True, methods=["post"], url_path=r"documents/(?P<doc_id>\d+)/review", permission_classes=[IsAdminRole])
    def review_document(self, request, pk=None, doc_id=None):
        doc = get_object_or_404(self.doc_model, pk=doc_id, **{self.owner_field: self.get_object()})
        if request.data.get("status") not in ("accepted", "rejected"):
            raise BusinessError("وضعیت نامعتبر است.")
        doc.status, doc.review_note = request.data["status"], request.data.get("note", "")
        doc.save(update_fields=["status", "review_note"])
        log_action(request.user, "admin.document_reviewed", doc, {"status": doc.status})
        return Response(self.doc_serializer(doc).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def feature(self, request, pk=None):
        obj = self.get_object()
        obj.is_featured = bool(request.data.get("featured", not obj.is_featured))
        obj.save(update_fields=["is_featured"])
        return Response({"is_featured": obj.is_featured})


class AdminWorkshopViewSet(_VerificationViewSet):
    serializer_class = WorkshopProfileSerializer
    search_fields = ["name", "owner__phone", "city", "license_number"]
    setter = staticmethod(set_workshop_verification)
    doc_model, doc_serializer, owner_field = WorkshopDocument, WorkshopDocumentSerializer, "workshop"

    def get_queryset(self):
        return Workshop.objects.select_related("owner").annotate(documents_count=Count("documents"))


class AdminSupplierViewSet(_VerificationViewSet):
    serializer_class = SupplierProfileSerializer
    search_fields = ["company_name", "legal_name", "owner__phone", "city"]
    setter = staticmethod(set_supplier_verification)
    doc_model, doc_serializer, owner_field = SupplierDocument, SupplierDocumentSerializer, "supplier"

    def get_queryset(self):
        return SupplierProfile.objects.select_related("owner")


# ------------------------------------------------------------------ catalog moderation


class AdminProductViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminOrSupport]
    filterset_fields = ["status", "category", "brand", "supplier", "is_featured"]
    search_fields = ["name", "sku", "oem_code", "supplier__company_name"]

    def get_serializer_class(self):
        return ProductDetailSerializer if self.action == "retrieve" else ProductListSerializer

    def get_queryset(self):
        return Product.objects.select_related("supplier", "brand", "category").prefetch_related("images", "inventories", "price_tiers")

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def moderate(self, request, pk=None):
        p = self.get_object()
        new = request.data.get("status")
        if new not in Product.Status.values:
            raise BusinessError("وضعیت نامعتبر است.")
        old = p.status
        p.status, p.moderation_note = new, request.data.get("note", "")
        if "featured" in request.data:
            p.is_featured = bool(request.data["featured"])
        p.save()
        log_action(request.user, "admin.product_moderated", p, {"from": old, "to": new, "note": p.moderation_note})
        from apps.notifications.services import notify

        notify(p.supplier.owner, "system", "بررسی کالا", f"وضعیت «{p.name}»: {p.get_status_display()}. {p.moderation_note}".strip(), entity=p)
        return Response(ProductListSerializer(p, context={"request": request}).data)

    @action(detail=False, methods=["get"])
    def duplicates(self, request):
        """Same OEM code listed more than once by the same supplier, or same name+brand within a supplier."""
        rows = (Product.objects.exclude(oem_code="").values("supplier_id", "supplier__company_name", "oem_code")
                .annotate(n=Count("id")).filter(n__gt=1).order_by("-n")[:100])
        out = []
        for r in rows:
            out.append({**r, "products": list(Product.objects.filter(supplier_id=r["supplier_id"], oem_code=r["oem_code"]).values("id", "name", "sku", "status"))})
        return Response(out)

    @action(detail=False, methods=["get"])
    def reports(self, request):
        qs = ProductReport.objects.select_related("product", "reporter")
        if request.query_params.get("status"):
            qs = qs.filter(status=request.query_params["status"])
        return Response(ReportSerializer(qs[:200], many=True).data)

    @action(detail=False, methods=["post"], url_path=r"reports/(?P<rid>\d+)/resolve", permission_classes=[IsAdminRole])
    def resolve_report(self, request, rid=None):
        r = get_object_or_404(ProductReport, pk=rid)
        r.status, r.resolved_by = request.data.get("status", "resolved"), request.user
        r.save(update_fields=["status", "resolved_by"])
        return Response(ReportSerializer(r).data)


class AdminCompatibilityViewSet(mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = CompatibilitySerializer
    filterset_fields = ["is_verified", "flagged", "brand", "model", "product"]

    def get_queryset(self):
        return ProductCompatibility.objects.select_related("product", "brand", "model", "generation", "trim", "engine")

    def perform_update(self, serializer):
        obj = serializer.save()
        for f in ("is_verified", "flagged"):
            if f in self.request.data:
                setattr(obj, f, bool(self.request.data[f]))
        obj.source = ProductCompatibility.Source.ADMIN if "is_verified" in self.request.data else obj.source
        obj.save()
        log_action(self.request.user, "admin.compatibility_corrected", obj, dict(self.request.data))

    @action(detail=True, methods=["post"])
    def verify(self, request, pk=None):
        obj = self.get_object()
        obj.is_verified, obj.flagged = True, False
        obj.save(update_fields=["is_verified", "flagged"])
        return Response(self.get_serializer(obj).data)


# ------------------------------------------------------------------ supervision (read-only)


class _Supervise(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminOrSupport]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "workshop_view": True, "reveal_phone": True, "staff_view": True}


class AdminOrderViewSet(_Supervise):
    filterset_fields = ["status", "payment_status", "supplier", "source"]
    search_fields = ["number", "buyer__phone", "supplier__company_name"]

    def get_serializer_class(self):
        return OrderListSerializer if self.action == "list" else OrderSerializer

    def get_queryset(self):
        return Order.objects.select_related("supplier", "buyer", "buyer_workshop").prefetch_related("items", "shipments", "history", "returns", "invoices")


class AdminAppointmentViewSet(_Supervise):
    serializer_class = AppointmentSerializer
    filterset_fields = ["status", "workshop", "source"]
    search_fields = ["number", "customer__phone", "workshop__name"]

    def get_queryset(self):
        return Appointment.objects.select_related("workshop", "branch", "vehicle", "customer", "workshop_service__service").prefetch_related("history")


class AdminRepairViewSet(_Supervise):
    filterset_fields = ["status", "workshop", "approval_status"]
    search_fields = ["number", "customer__phone", "workshop__name"]

    def get_serializer_class(self):
        return RepairListSerializer if self.action == "list" else RepairOrderSerializer

    def get_queryset(self):
        return RepairOrder.objects.select_related("workshop", "customer", "vehicle", "assigned_mechanic__user").prefetch_related("items", "history")


class AdminRFQViewSet(_Supervise):
    serializer_class = RFQSerializer
    filterset_fields = ["status", "workshop"]
    search_fields = ["number", "title"]

    def get_queryset(self):
        return RFQ.objects.select_related("workshop").prefetch_related("items")

    @action(detail=True, methods=["get"])
    def quotations(self, request, pk=None):
        qs = SupplierQuotation.objects.filter(rfq_id=pk).select_related("supplier").prefetch_related("items", "messages")
        return Response(QuotationSerializer(qs, many=True).data)


# ------------------------------------------------------------------ finance


class AdminPaymentViewSet(_Supervise):
    serializer_class = PaymentSerializer
    filterset_fields = ["status", "method", "purpose", "provider"]
    search_fields = ["number", "ref_id", "payer__phone"]

    def get_queryset(self):
        return Payment.objects.select_related("payer", "invoice", "order")


class AdminRefundViewSet(_Supervise):
    serializer_class = RefundSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        return Refund.objects.select_related("payment", "requested_by")

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def review(self, request, pk=None):
        refund = finance.review_refund(request.user, self.get_object(), bool(request.data.get("approve")), request.data.get("note", ""))
        return Response(RefundSerializer(refund).data)


class AdminCommissionViewSet(_Supervise):
    serializer_class = CommissionSerializer
    filterset_fields = ["status", "supplier", "workshop"]

    def get_queryset(self):
        return Commission.objects.select_related("order", "repair_order", "supplier", "workshop")


class AdminSettlementViewSet(_Supervise):
    serializer_class = SettlementSerializer
    filterset_fields = ["status", "supplier", "workshop"]

    def get_queryset(self):
        return Settlement.objects.select_related("supplier", "workshop")

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def mark(self, request, pk=None):
        st = finance.mark_settlement(request.user, self.get_object(), request.data.get("status"), request.data.get("bank_reference", ""),
                                     request.data.get("note", ""))
        return Response(SettlementSerializer(st).data)

    @action(detail=False, methods=["post"], permission_classes=[IsAdminRole])
    def run(self, request):
        from apps.finance.tasks import process_pending_settlements

        return Response({"created": process_pending_settlements()})


class AdminWalletViewSet(_Supervise):
    serializer_class = WalletSerializer
    filterset_fields = ["owner_type", "is_frozen"]

    def get_queryset(self):
        return Wallet.objects.all().order_by("-balance")

    @action(detail=True, methods=["get"])
    def transactions(self, request, pk=None):
        return Response(WalletTxSerializer(self.get_object().transactions.all()[:200], many=True).data)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def adjust(self, request, pk=None):
        tx = finance.admin_wallet_adjustment(request.user, self.get_object(), int(request.data.get("amount") or 0), request.data.get("kind", "credit"),
                                             request.data.get("reason", ""))
        return Response(WalletTxSerializer(tx).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def freeze(self, request, pk=None):
        w = self.get_object()
        w.is_frozen = bool(request.data.get("frozen", True))
        w.save(update_fields=["is_frozen"])
        log_action(request.user, "admin.wallet_freeze", w, {"frozen": w.is_frozen})
        return Response(WalletSerializer(w).data)

    @action(detail=False, methods=["get"])
    def reconciliation(self, request):
        """Verifies every wallet's cached balance equals its ledger total."""
        from django.db.models import Sum

        issues = []
        for w in Wallet.objects.all():
            credits = w.transactions.filter(kind="credit").aggregate(s=Sum("amount"))["s"] or 0
            debits = w.transactions.filter(kind="debit").aggregate(s=Sum("amount"))["s"] or 0
            if credits - debits != w.balance:
                issues.append({"wallet": w.id, "owner_type": w.owner_type, "balance": w.balance, "ledger": credits - debits})
        paid_mismatch = [{"invoice": p["invoice__number"]} for p in Payment.objects.filter(status="succeeded", invoice__isnull=False)
                         .values("invoice__number", "invoice__total", "invoice__paid_amount") if p["invoice__paid_amount"] > p["invoice__total"]]
        return Response({"wallets_checked": Wallet.objects.count(), "wallet_issues": issues, "invoice_issues": paid_mismatch, "ok": not issues and not paid_mismatch})


class AdminPlanViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = PlanSerializer
    queryset = SubscriptionPlan.objects.all()
    pagination_class = None

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


class AdminSubscriptionViewSet(_Supervise):
    serializer_class = SubscriptionSerializer
    filterset_fields = ["status", "plan"]

    def get_queryset(self):
        return Subscription.objects.select_related("plan", "workshop", "supplier", "user")


# ------------------------------------------------------------------ support


class AdminTicketViewSet(_Supervise):
    serializer_class = TicketSerializer
    filterset_fields = ["status", "category", "priority", "assigned_to"]
    search_fields = ["number", "subject", "user__phone"]

    def get_queryset(self):
        qs = SupportTicket.objects.select_related("user", "assigned_to")
        if self.request.query_params.get("mine") == "1":
            qs = qs.filter(assigned_to=self.request.user)
        return qs

    @action(detail=True, methods=["post"])
    def reply(self, request, pk=None):
        msg = support.reply(self.get_object(), request.user, request.data.get("body", ""), bool(request.data.get("is_internal")))
        return Response(TicketMessageSerializer(msg).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def update_ticket(self, request, pk=None):
        assignee = get_object_or_404(User, pk=request.data["assigned_to"]) if request.data.get("assigned_to") else None
        t = support.update_ticket(self.get_object(), request.user, status=request.data.get("status"), priority=request.data.get("priority"),
                                  assigned_to=assignee)
        return Response(self.get_serializer(t).data)

    @action(detail=False, methods=["get"])
    def agents(self, request):
        return Response(list(User.objects.filter(roles__role__in=[Roles.SUPPORT, Roles.ADMIN]).distinct().values("id", "first_name", "last_name")))


class AdminDisputeViewSet(_Supervise):
    serializer_class = DisputeSerializer
    filterset_fields = ["status", "kind"]
    search_fields = ["number"]

    def get_queryset(self):
        return Dispute.objects.select_related("raised_by", "order", "repair_order", "supplier", "workshop")

    @action(detail=True, methods=["post"])
    def act(self, request, pk=None):
        assignee = get_object_or_404(User, pk=request.data["assigned_to"]) if request.data.get("assigned_to") else None
        d = support.dispute_action(self.get_object(), request.user, request.data.get("action"), request.data.get("note", ""),
                                   bool(request.data.get("is_internal")), assignee)
        return Response(self.get_serializer(d).data)


class AdminReviewViewSet(_Supervise):
    serializer_class = ReviewSerializer
    filterset_fields = ["status", "rating", "workshop", "supplier"]
    search_fields = ["comment"]

    def get_queryset(self):
        return Review.objects.select_related("author", "workshop", "supplier", "product")

    @action(detail=True, methods=["post"])
    def moderate(self, request, pk=None):
        r = moderate(self.get_object(), request.data.get("status"))
        log_action(request.user, "admin.review_moderated", r, {"status": r.status})
        return Response(self.get_serializer(r).data)

    @action(detail=False, methods=["get"])
    def reports(self, request):
        return Response(ReviewReportSerializer(ReviewReport.objects.select_related("review").filter(status="open")[:200], many=True).data)


# ------------------------------------------------------------------ notifications & system


class AdminTemplateViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = TemplateSerializer
    queryset = NotificationTemplate.objects.all()
    pagination_class = None


class AdminSMSLogViewSet(_Supervise):
    serializer_class = SMSLogSerializer
    filterset_fields = ["status", "category", "provider"]

    def get_queryset(self):
        return SMSLog.objects.all()

    @action(detail=True, methods=["post"], permission_classes=[IsAdminRole])
    def retry(self, request, pk=None):
        from apps.notifications.services import attempt_sms_delivery

        log = self.get_object()
        if log.status == SMSLog.Status.GAVE_UP:
            log.status, log.max_attempts = SMSLog.Status.FAILED, log.max_attempts + 1
            log.save(update_fields=["status", "max_attempts"])
        return Response(SMSLogSerializer(attempt_sms_delivery(log.pk)).data)


class BroadcastView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request):
        from apps.notifications.services import notify

        role = request.data.get("role")
        title, body = request.data.get("title", ""), request.data.get("body", "")
        if not title or not body:
            raise BusinessError("عنوان و متن اعلان الزامی است.")
        users = User.objects.filter(status="active")
        if role:
            users = users.filter(roles__role=role).distinct()
        n = 0
        for u in users.iterator():
            notify(u, "system", title, body, force_sms=bool(request.data.get("sms")))
            n += 1
        log_action(request.user, "admin.broadcast", note=title, entity_type="notifications", entity_id="broadcast", changes={"recipients": n})
        return Response({"recipients": n})


class AuditLogViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsAdminRole]
    serializer_class = AuditLogSerializer
    filterset_fields = ["action", "entity_type", "actor"]
    search_fields = ["action", "entity_type", "entity_id", "note"]

    def get_queryset(self):
        qs = AuditLog.objects.select_related("actor")
        p = self.request.query_params
        if p.get("date_from"):
            qs = qs.filter(created_at__date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(created_at__date__lte=p["date_to"])
        return qs


class SettingsView(APIView):
    permission_classes = [IsAdminRole]

    def get(self, request):
        from django.conf import settings as dj

        from common.runtime_config import BY_KEY, SECTIONS

        from .demo import demo_status

        ensure_default_settings()
        rows = PlatformSetting.objects.exclude(key__in=list(BY_KEY)).exclude(value_type="secret")
        return Response({
            "settings": SettingSerializer(rows, many=True).data,
            "integrations": integrations_overview(), "sections": SECTIONS,
            "environment": dj.ENVIRONMENT, "demo": demo_status(),
        })

    @transaction.atomic
    def patch(self, request):
        from common.runtime_config import BY_KEY, rc

        data = dict(request.data or {})
        clear = data.pop("clear", []) or []
        updated = []
        for key in clear:
            if key not in BY_KEY or BY_KEY[key].kind != "secret":
                raise BusinessError(f"کلید نامعتبر: {key}")
            set_integration(request.user, key, "")
            updated.append(key)
        for key, value in data.items():
            if key not in DEFAULT_SETTINGS and key not in BY_KEY:
                raise BusinessError(f"کلید تنظیمات نامعتبر: {key}")
            if key in BY_KEY and BY_KEY[key].kind == "secret" and not str(value or "").strip():
                continue  # blank secret field = keep the saved key
            if key == "brand_primary_color":
                import re

                value = str(value).strip()
                if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                    raise BusinessError("رنگ برند باید به صورت #RRGGBB باشد (مثلاً #1D4ED8).")
            updated.append(set_setting(request.user, key, value).key)
        if rc("sms_provider") == "kavenegar" and not rc("kavenegar_api_key"):
            raise BusinessError("برای فعال‌سازی کاوه‌نگار ابتدا کلید API را ذخیره کنید.")
        if rc("payment_provider") == "zarinpal" and not rc("zarinpal_merchant_id"):
            raise BusinessError("برای فعال‌سازی زرین‌پال ابتدا مرچنت‌کد را ذخیره کنید.")
        if rc("map_provider") == "neshan" and not rc("neshan_api_key"):
            raise BusinessError("برای فعال‌سازی نقشه‌ی نشان ابتدا کلید API را ذخیره کنید.")
        return Response({"updated": updated})


def _throttle_test(request, name: str, limit: int = 5):
    from django.core.cache import cache

    key = f"settings-test:{name}:{request.user.pk}"
    n = cache.get(key, 0)
    if n >= limit:
        raise BusinessError("تعداد آزمایش‌ها زیاد است؛ یک دقیقه بعد دوباره تلاش کنید.", status_code=429)
    cache.set(key, n + 1, 60)


class TestSMSView(APIView):
    """Send a real test SMS through the currently configured provider (so the admin can verify the key and sender)."""

    permission_classes = [IsAdminRole]

    def post(self, request):
        from common.providers.sms import get_sms_provider
        from common.validators import normalize_phone

        _throttle_test(request, "sms")
        try:
            phone = normalize_phone(str(request.data.get("phone", "")))
        except Exception as exc:  # noqa: BLE001
            raise BusinessError("شماره‌ی موبایل معتبر نیست.") from exc
        provider = get_sms_provider()
        if provider.name == "console":
            raise BusinessError("سرویس پیامک روی «غیرفعال» است؛ ابتدا کاوه‌نگار را انتخاب و ذخیره کنید.")
        result = provider.send(phone, "پیام آزمایشی CARS: اتصال پیامک برقرار است.")
        log_action(request.user, "settings.test_sms", None, {"provider": provider.name, "success": result.success})
        if not result.success:
            raise BusinessError(f"ارسال ناموفق: {result.error}")
        return Response({"detail": "پیامک آزمایشی ارسال شد.", "provider": provider.name})


class TestEmailView(APIView):
    permission_classes = [IsAdminRole]

    def post(self, request):
        from django.core.mail import send_mail

        from common.runtime_config import rc

        _throttle_test(request, "email")
        to = str(request.data.get("to", "")).strip()
        if "@" not in to:
            raise BusinessError("ایمیل معتبر نیست.")
        if not rc("email_host"):
            raise BusinessError("سرور SMTP تنظیم نشده است.")
        try:
            send_mail("آزمایش ایمیل CARS", "اتصال ایمیل برقرار است.", rc("default_from_email"), [to], fail_silently=False)
        except Exception as exc:  # noqa: BLE001
            raise BusinessError(f"ارسال ناموفق: {str(exc)[:200]}") from exc
        return Response({"detail": "ایمیل آزمایشی ارسال شد."})


class ClearCacheView(APIView):
    """Drops the cached public settings (brand colour, provider choices ...). Security data in the cache (OTP lockouts, WebSocket tickets) is left alone."""

    permission_classes = [IsAdminRole]

    def post(self, request):
        from django.core.cache import cache

        from common import runtime_config as rcfg

        keys = [f"platform-setting:{k}" for k in DEFAULT_SETTINGS] + [rcfg.CACHE_KEY.format(k) for k in rcfg.BY_KEY]
        cache.delete_many(keys)
        log_action(request.user, "admin.cache_cleared", None, {})
        return Response({"detail": "کش تنظیمات پاک شد.", "cleared": len(keys)})


class DemoDataView(APIView):
    """GET status / POST seed / DELETE remove the demo data set (admin only; password for demo accounts is optional)."""

    permission_classes = [IsAdminRole]

    def get(self, request):
        from .demo import demo_status

        return Response(demo_status())

    def post(self, request):
        from .demo import seed_demo_data

        password = str(request.data.get("password", "") or "")
        if password and len(password) < 10:
            raise BusinessError("رمز حساب‌های نمایشی باید حداقل ۱۰ کاراکتر باشد (یا خالی بگذارید تا کسی نتواند وارد شود).")
        result = seed_demo_data(request.user, password or None)
        log_action(request.user, "admin.demo_seeded", None, {"login_enabled": bool(password)})
        return Response(result, status=status.HTTP_201_CREATED)

    def delete(self, request):
        from .demo import clear_demo_data

        result = clear_demo_data()
        log_action(request.user, "admin.demo_cleared", None, {})
        return Response(result)
