from django.contrib.postgres.search import TrigramSimilarity
from django.db.models import Q
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from common.permissions import IsActiveAccount

from .models import SearchQuery


class UnifiedSearchView(APIView):
    """Persian partial-match search across workshops, suppliers, parts, services and vehicle catalog."""

    permission_classes = [AllowAny]

    def get(self, request):
        from apps.catalog.services import marketplace_queryset
        from apps.services.models import Service
        from apps.suppliers.models import SupplierProfile
        from apps.vehicles.models import VehicleBrand, VehicleModel
        from apps.workshops.models import Workshop

        term = (request.query_params.get("q") or "").strip()
        scope = request.query_params.get("scope", "all")
        limit = min(int(request.query_params.get("limit", 6)), 30)
        if len(term) < 2:
            return Response({"query": term, "results": {}})
        res = {}
        if scope in ("all", "workshops"):
            qs = Workshop.objects.filter(verification_status="approved").filter(
                Q(name__icontains=term) | Q(city__icontains=term) | Q(description__icontains=term) | Q(specializations__name__icontains=term)).distinct()
            res["workshops"] = list(qs.values("id", "name", "slug", "city", "rating_avg", "workshop_type")[:limit])
        if scope in ("all", "suppliers"):
            qs = SupplierProfile.objects.filter(verification_status="approved").filter(Q(company_name__icontains=term) | Q(city__icontains=term))
            res["suppliers"] = list(qs.values("id", "company_name", "slug", "city", "rating_avg")[:limit])
        if scope in ("all", "products"):
            qs = marketplace_queryset().annotate(sim=TrigramSimilarity("name", term)).filter(
                Q(name__icontains=term) | Q(sim__gt=0.25) | Q(oem_code__iexact=term) | Q(sku__iexact=term) | Q(manufacturer_part_number__iexact=term)
            ).order_by("-sim")
            res["products"] = list(qs.values("id", "name", "base_price", "supplier__company_name", "oem_code")[:limit])
        if scope in ("all", "services"):
            res["services"] = list(Service.objects.filter(is_active=True).filter(Q(name__icontains=term) | Q(category__name__icontains=term))
                                   .values("id", "name", "slug", "category__name", "category_id")[:limit])
        if scope in ("all", "vehicles"):
            res["brands"] = list(VehicleBrand.objects.filter(is_active=True).filter(Q(name__icontains=term) | Q(name_en__icontains=term)).values("id", "name")[:limit])
            res["models"] = list(VehicleModel.objects.filter(is_active=True).filter(Q(name__icontains=term) | Q(name_en__icontains=term))
                                 .values("id", "name", "brand__name", "brand_id")[:limit])
        total = sum(len(v) for v in res.values())
        if request.user.is_authenticated:
            SearchQuery.objects.create(user=request.user, query=term[:120], scope=scope, results_count=total)
        return Response({"query": term, "results": res, "total": total})


class SearchHistoryView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        rows = SearchQuery.objects.filter(user=request.user).values_list("query", flat=True).order_by("-created_at")[:50]
        seen, out = set(), []
        for q in rows:
            if q not in seen:
                seen.add(q)
                out.append(q)
        return Response(out[:10])

    def delete(self, request):
        SearchQuery.objects.filter(user=request.user).delete()
        return Response(status=204)
