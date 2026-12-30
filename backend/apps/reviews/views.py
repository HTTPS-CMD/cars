from django.db.models import Q
from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from common.exceptions import BusinessError
from common.permissions import IsActiveAccount, Roles

from . import services
from .models import Review, ReviewReport
from .serializers import ReviewSerializer


class ReviewViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    """mine=1 → my reviews; received=1 → reviews about my workshop/supplier."""

    permission_classes = [IsActiveAccount]
    serializer_class = ReviewSerializer
    filterset_fields = ["rating", "status"]

    def get_queryset(self):
        user = self.request.user
        qs = Review.objects.select_related("author", "workshop", "supplier", "product")
        if self.request.query_params.get("received") == "1":
            from apps.suppliers.services import get_user_supplier
            from apps.workshops.services import get_user_workshop

            ws, sp = get_user_workshop(user), get_user_supplier(user)
            cond = Q(pk__in=[])
            if ws:
                cond |= Q(workshop=ws)
            if sp:
                cond |= Q(supplier=sp)
            return qs.filter(cond)
        return qs.filter(author=user)

    def create(self, request, *args, **kwargs):
        from apps.appointments.models import Appointment
        from apps.catalog.models import Product
        from apps.orders.models import Order
        from apps.repairs.models import RepairOrder

        d = request.data
        review = services.create_review(
            request.user, rating=d.get("rating", 0), comment=d.get("comment", ""), title=d.get("title", ""),
            repair_order=get_object_or_404(RepairOrder, pk=d["repair_order"]) if d.get("repair_order") else None,
            appointment=get_object_or_404(Appointment, pk=d["appointment"]) if d.get("appointment") else None,
            order=get_object_or_404(Order, pk=d["order"]) if d.get("order") else None,
            product=get_object_or_404(Product, pk=d["product"]) if d.get("product") else None,
        )
        return Response(ReviewSerializer(review).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def respond(self, request, pk=None):
        review = get_object_or_404(Review, pk=pk)
        owner_ok = (review.workshop_id and review.workshop.owner_id == request.user.id) or (review.supplier_id and review.supplier.owner_id == request.user.id)
        if not owner_ok:
            raise BusinessError("فقط ارائه‌دهنده خدمت می‌تواند پاسخ دهد.", status_code=403)
        return Response(ReviewSerializer(services.respond(review, request.user, request.data.get("response", ""))).data)

    @action(detail=True, methods=["post"])
    def report(self, request, pk=None):
        review = get_object_or_404(Review, pk=pk)
        ReviewReport.objects.get_or_create(review=review, reporter=request.user, defaults={"reason": request.data.get("reason", "")[:255]})
        return Response({"reported": True}, status=status.HTTP_201_CREATED)


__all__ = ["Roles"]
