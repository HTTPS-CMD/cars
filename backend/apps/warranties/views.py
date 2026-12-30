from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from . import services
from .models import Warranty, WarrantyClaim
from .serializers import ClaimSerializer, WarrantySerializer


class WarrantyViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    """Customers see their warranties; issuers (issued=1) see warranties they granted."""

    permission_classes = [IsActiveAccount]
    serializer_class = WarrantySerializer
    filterset_fields = ["status", "warranty_type", "vehicle"]

    def get_queryset(self):
        user = self.request.user
        qs = Warranty.objects.select_related("issuer_workshop", "issuer_supplier", "vehicle", "vehicle__brand", "vehicle__model", "customer").prefetch_related("claims")
        if self.request.query_params.get("issued") == "1":
            from apps.suppliers.services import get_user_supplier
            from apps.workshops.services import get_user_workshop

            ws, sp = get_user_workshop(user), get_user_supplier(user)
            cond = Q(pk__in=[])
            if ws:
                cond |= Q(issuer_workshop=ws)
            if sp:
                cond |= Q(issuer_supplier=sp)
            return qs.filter(cond)
        return qs.filter(customer=user)

    @action(detail=True, methods=["post"])
    def claim(self, request, pk=None):
        ser = ClaimSerializer(data={**request.data.dict(), "warranty": pk} if hasattr(request.data, "dict") else {**request.data, "warranty": pk})
        ser.is_valid(raise_exception=True)
        claim = services.submit_claim(request.user, self.get_object(), ser.validated_data["description"], ser.validated_data.get("attachment"))
        return Response(ClaimSerializer(claim).data, status=status.HTTP_201_CREATED)


class ClaimViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = ClaimSerializer
    filterset_fields = ["status"]

    def get_queryset(self):
        from apps.suppliers.services import get_user_supplier
        from apps.workshops.services import get_user_workshop

        user = self.request.user
        ws, sp = get_user_workshop(user), get_user_supplier(user)
        cond = Q(claimant=user)
        if ws:
            cond |= Q(warranty__issuer_workshop=ws)
        if sp:
            cond |= Q(warranty__issuer_supplier=sp)
        return WarrantyClaim.objects.filter(cond).select_related("warranty", "claimant")

    @action(detail=True, methods=["post"])
    def review(self, request, pk=None):
        claim = get_object_or_404(self.get_queryset(), pk=pk)
        w = claim.warranty
        is_issuer = (w.issuer_workshop_id and w.issuer_workshop.owner_id == request.user.id) or (w.issuer_supplier_id and w.issuer_supplier.owner_id == request.user.id)
        if not is_issuer:
            raise BusinessError("فقط صادرکننده گارانتی می‌تواند بررسی کند.", status_code=403)
        return Response(ClaimSerializer(services.review_claim(request.user, claim, request.data.get("status"), request.data.get("resolution", ""))).data)
