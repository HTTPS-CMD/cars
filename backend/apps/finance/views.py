from django.conf import settings
from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from common.context import SupplierContextMixin, WorkshopContextMixin
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from . import serializers as s
from . import services
from .models import Invoice, Payment, Refund, Settlement


def _invoice_qs():
    return Invoice.objects.select_related("issuer_workshop", "issuer_supplier", "customer", "repair_order__vehicle__brand",
                                          "repair_order__vehicle__model", "order").prefetch_related("items", "payments")


class CustomerInvoiceViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.InvoiceSerializer
    filterset_fields = ["status", "kind"]
    search_fields = ["number"]

    def get_queryset(self):
        return _invoice_qs().filter(customer=self.request.user).exclude(status="draft")


class WorkshopInvoiceViewSet(WorkshopContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.InvoiceSerializer
    workshop_permission = {"list": "finance.view", "retrieve": "finance.view", "*": "finance.manage"}
    filterset_fields = ["status", "kind"]
    search_fields = ["number", "customer__first_name", "customer__last_name"]

    def get_queryset(self):
        return _invoice_qs().filter(issuer_workshop=self.workshop)

    @action(detail=True, methods=["post"], url_path="record-payment")
    def record_payment(self, request, pk=None):
        services.record_offline_payment(request.user, self.get_object(), int(request.data.get("amount") or 0), request.data.get("method", "cash"),
                                        request.data.get("note", ""))
        return Response(s.InvoiceSerializer(_invoice_qs().get(pk=pk)).data)


class SupplierInvoiceViewSet(SupplierContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.InvoiceSerializer
    supplier_permission = "finance.view"
    filterset_fields = ["status"]
    search_fields = ["number"]

    def get_queryset(self):
        return _invoice_qs().filter(issuer_supplier=self.supplier)

    @action(detail=True, methods=["post"], url_path="record-payment")
    def record_payment(self, request, pk=None):
        services.record_offline_payment(request.user, self.get_object(), int(request.data.get("amount") or 0), request.data.get("method", "bank_transfer"),
                                        request.data.get("note", ""))
        return Response(s.InvoiceSerializer(_invoice_qs().get(pk=pk)).data)


class PaymentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.PaymentSerializer
    filterset_fields = ["status", "method", "purpose"]

    def get_queryset(self):
        return Payment.objects.filter(payer=self.request.user).select_related("invoice", "order", "payer")

    def _target(self, request):
        from apps.orders.models import Order
        from apps.subscriptions.models import Subscription

        d = request.data
        invoice = get_object_or_404(Invoice, pk=d["invoice"], customer=request.user) if d.get("invoice") else None
        order = get_object_or_404(Order, pk=d["order"], buyer=request.user) if d.get("order") else None
        subscription = None
        if d.get("subscription"):
            subscription = get_object_or_404(Subscription, pk=d["subscription"])
            owner_ok = (subscription.workshop and subscription.workshop.owner_id == request.user.id) or (
                subscription.supplier and subscription.supplier.owner_id == request.user.id) or subscription.user_id == request.user.id
            if not owner_ok:
                raise BusinessError("دسترسی غیرمجاز.", status_code=403)
        if not any([invoice, order, subscription]):
            raise BusinessError("هدف پرداخت را مشخص کنید.")
        return {"invoice": invoice, "order": order, "subscription": subscription}

    @action(detail=False, methods=["post"])
    def start(self, request):
        callback = f"{settings.FRONTEND_URL}/payment/result"
        if request.data.get("topup_amount"):
            payment, url = services.start_gateway_payment(request.user, topup_amount=int(request.data["topup_amount"]), callback_url=callback)
        else:
            payment, url = services.start_gateway_payment(request.user, callback_url=callback, **self._target(request))
        return Response({"payment": s.PaymentSerializer(payment).data, "redirect_url": url}, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"])
    def wallet(self, request):
        payment = services.pay_with_wallet(request.user, **self._target(request))
        return Response(s.PaymentSerializer(payment).data, status=status.HTTP_201_CREATED)


class PaymentVerifyView(APIView):
    """Gateway callback target (called by the frontend result page with the gateway's query params)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "payment_verify"

    def post(self, request):
        authority = request.data.get("authority") or request.data.get("Authority")
        if not authority:
            raise BusinessError("شناسه تراکنش ارسال نشده است.")
        payment = services.verify_gateway_payment(authority, {k: v for k, v in request.data.items()})
        return Response(s.PaymentSerializer(payment).data)


class WalletView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        wallet = services.get_wallet(user=request.user)
        txs = wallet.transactions.all()[:100]
        return Response({"wallet": s.WalletSerializer(wallet).data, "transactions": s.WalletTxSerializer(txs, many=True).data})


class BusinessWalletView(APIView):
    """Wallet of the workshop or supplier the user manages."""

    permission_classes = [IsActiveAccount]

    def get(self, request, kind):
        if kind == "workshop":
            from apps.workshops.services import get_user_workshop, require_workshop_perm

            owner = get_user_workshop(request.user)
            if not owner:
                raise BusinessError("تعمیرگاهی یافت نشد.", status_code=404)
            require_workshop_perm(request.user, owner, "finance.view")
            wallet = services.get_wallet(workshop=owner)
            settlements = Settlement.objects.filter(workshop=owner)
        else:
            from apps.suppliers.services import get_user_supplier, require_supplier_perm

            owner = get_user_supplier(request.user)
            if not owner:
                raise BusinessError("تأمین‌کننده‌ای یافت نشد.", status_code=404)
            require_supplier_perm(request.user, owner, "finance.view")
            wallet = services.get_wallet(supplier=owner)
            settlements = Settlement.objects.filter(supplier=owner)
        return Response({"wallet": s.WalletSerializer(wallet).data, "transactions": s.WalletTxSerializer(wallet.transactions.all()[:100], many=True).data,
                         "settlements": s.SettlementSerializer(settlements[:50], many=True).data})

    def post(self, request, kind):
        """Request a settlement (payout) of the available balance."""
        amount = request.data.get("amount")
        if kind == "workshop":
            from apps.workshops.services import get_user_workshop, require_workshop_perm

            ws = get_user_workshop(request.user)
            require_workshop_perm(request.user, ws, "finance.manage")
            st = services.request_settlement(request.user, workshop=ws, amount=amount)
        else:
            from apps.suppliers.services import get_user_supplier, require_supplier_perm

            sp = get_user_supplier(request.user)
            require_supplier_perm(request.user, sp, "finance.view")
            if not sp.iban:
                raise BusinessError("ابتدا شماره شبا را در پروفایل ثبت کنید.")
            st = services.request_settlement(request.user, supplier=sp, amount=amount)
        return Response(s.SettlementSerializer(st).data, status=status.HTTP_201_CREATED)


class RefundViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.RefundSerializer

    def get_queryset(self):
        return Refund.objects.filter(Q(requested_by=self.request.user) | Q(payment__payer=self.request.user)).select_related("payment", "requested_by").distinct()

    def create(self, request, *args, **kwargs):
        payment = get_object_or_404(Payment, pk=request.data.get("payment"), payer=request.user)
        refund = services.request_refund(request.user, payment, int(request.data.get("amount") or 0), request.data.get("reason", ""))
        return Response(s.RefundSerializer(refund).data, status=status.HTTP_201_CREATED)
