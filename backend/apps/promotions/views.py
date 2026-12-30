from django.db.models import Q
from django.utils import timezone
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from common.audit import log_action
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount, Roles

from . import services
from .models import Campaign, Coupon, Referral
from .serializers import CampaignSerializer, CouponSerializer, LoyaltySerializer, ReferralSerializer


def _owner(user):
    from apps.suppliers.services import get_user_supplier, supplier_permissions
    from apps.workshops.services import get_user_workshop, workshop_permissions

    if user.has_role(Roles.ADMIN):
        return "platform", None
    ws = get_user_workshop(user)
    if ws and (ws.owner_id == user.id or "marketing.manage" in workshop_permissions(user, ws)):
        return "workshop", ws
    sp = get_user_supplier(user)
    if sp and (sp.owner_id == user.id or "pricing.manage" in supplier_permissions(user, sp)):
        return "supplier", sp
    raise BusinessError("مجوز مدیریت تخفیف ندارید.", status_code=403)


class CouponViewSet(viewsets.ModelViewSet):
    """Coupons owned by the acting workshop/supplier (or platform for admins)."""

    permission_classes = [IsActiveAccount]
    serializer_class = CouponSerializer
    filterset_fields = ["is_active", "applies_to"]
    search_fields = ["code", "title"]

    def get_queryset(self):
        kind, owner = _owner(self.request.user)
        qs = Coupon.objects.select_related("workshop", "supplier")
        if kind == "platform":
            return qs if self.request.query_params.get("all") else qs.filter(issuer_type="platform")
        return qs.filter(**{kind: owner})

    def perform_create(self, serializer):
        kind, owner = _owner(self.request.user)
        if Coupon.objects.filter(code__iexact=serializer.validated_data["code"]).exists():
            raise BusinessError("این کد قبلاً استفاده شده است.")
        obj = serializer.save(issuer_type=kind, created_by=self.request.user, **({kind: owner} if owner else {}))
        log_action(self.request.user, "coupon.created", obj)

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


class CouponCheckView(APIView):
    permission_classes = [IsActiveAccount]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "coupon"  # stops brute-forcing coupon codes

    def post(self, request):
        from apps.suppliers.models import SupplierProfile
        from apps.workshops.models import Workshop

        amount = int(request.data.get("amount") or 0)
        supplier = SupplierProfile.objects.filter(pk=request.data.get("supplier")).first() if request.data.get("supplier") else None
        workshop = Workshop.objects.filter(pk=request.data.get("workshop")).first() if request.data.get("workshop") else None
        coupon, discount = services.evaluate_coupon(request.data.get("code", ""), request.user, amount, request.data.get("scope", "all"), supplier, workshop)
        return Response({"code": coupon.code, "title": coupon.title, "discount": discount, "payable": amount - discount})


class PublicOffersView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        now = timezone.now()
        coupons = Coupon.objects.filter(is_active=True, issuer_type="platform").filter(Q(ends_at__isnull=True) | Q(ends_at__gt=now)).filter(
            Q(starts_at__isnull=True) | Q(starts_at__lte=now))[:10]
        return Response(CouponSerializer(coupons, many=True).data)


class LoyaltyView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        from apps.administration.services import get_setting

        acc = services.get_loyalty(request.user)
        data = LoyaltySerializer(acc).data
        data.update({"referral_code": request.user.referral_code, "point_value": int(get_setting("loyalty_point_value", 100)),
                     "referral_reward": int(get_setting("referral_reward_points", 0)),
                     "referrals": ReferralSerializer(Referral.objects.filter(referrer=request.user).select_related("referred"), many=True).data})
        return Response(data)

    def post(self, request):
        value = services.redeem_points(request.user, int(request.data.get("points") or 0))
        return Response({"credited": value, **LoyaltySerializer(services.get_loyalty(request.user)).data}, status=status.HTTP_201_CREATED)


class CampaignViewSet(viewsets.ModelViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = CampaignSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        kind, owner = _owner(self.request.user)
        qs = Campaign.objects.select_related("coupon")
        return qs.filter(workshop__isnull=True, supplier__isnull=True) if kind == "platform" else qs.filter(**{kind: owner})

    def perform_create(self, serializer):
        kind, owner = _owner(self.request.user)
        coupon = serializer.validated_data.get("coupon")
        if coupon and owner and getattr(coupon, f"{kind}_id") != owner.id:
            raise BusinessError("کد تخفیف متعلق به شما نیست.")
        serializer.save(created_by=self.request.user, **({kind: owner} if owner else {}))

    @action(detail=True, methods=["post"])
    def send(self, request, pk=None):
        return Response(CampaignSerializer(services.send_campaign(self.get_object(), request.user)).data)

    @action(detail=True, methods=["get"])
    def audience(self, request, pk=None):
        return Response({"count": services.campaign_audience(self.get_object()).count()})
