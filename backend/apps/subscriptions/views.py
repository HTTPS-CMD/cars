from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from . import services
from .models import Subscription, SubscriptionPlan
from .serializers import PlanSerializer, SubscriptionSerializer


class PlanListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = SubscriptionPlan.objects.filter(is_active=True)
        if request.query_params.get("audience"):
            qs = qs.filter(audience=request.query_params["audience"])
        return Response(PlanSerializer(qs, many=True).data)


def _owner(user):
    from apps.suppliers.services import get_user_supplier
    from apps.workshops.services import get_user_workshop

    ws = get_user_workshop(user)
    if ws and ws.owner_id == user.id:
        return {"workshop": ws}
    sp = get_user_supplier(user)
    if sp and sp.owner_id == user.id:
        return {"supplier": sp}
    raise BusinessError("فقط مالک کسب‌وکار می‌تواند اشتراک تهیه کند.", status_code=403)


class MySubscriptionView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        owner = _owner(request.user)
        current = services.active_subscription(**owner)
        history = Subscription.objects.filter(**owner).select_related("plan")[:20]
        audience = "workshop" if "workshop" in owner else "supplier"
        return Response({"current": SubscriptionSerializer(current).data if current else None,
                         "history": SubscriptionSerializer(history, many=True).data,
                         "plans": PlanSerializer(SubscriptionPlan.objects.filter(is_active=True, audience=audience), many=True).data})

    def post(self, request):
        owner = _owner(request.user)
        plan = get_object_or_404(SubscriptionPlan, pk=request.data.get("plan"), is_active=True)
        sub, invoice = services.subscribe(plan, requested_by=request.user, **owner)
        return Response({"subscription": SubscriptionSerializer(sub).data, "invoice": invoice.id if invoice else None}, status=status.HTTP_201_CREATED)
