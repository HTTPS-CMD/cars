from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from .models import CustomerProfile, Favorite


class ProfileSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerProfile
        fields = ["birth_date", "address", "lat", "lng", "marketing_opt_in"]


class ProfileView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
        return Response(ProfileSerializer(profile).data)

    def patch(self, request):
        profile, _ = CustomerProfile.objects.get_or_create(user=request.user)
        ser = ProfileSerializer(profile, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data)


class DashboardView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        from apps.analytics.services import customer_dashboard

        data = customer_dashboard(request.user)
        from apps.workshops.models import Workshop
        from apps.workshops.serializers import WorkshopListSerializer

        profile = CustomerProfile.objects.filter(user=request.user).first()
        qs = Workshop.objects.filter(verification_status="approved")
        if request.user.city:
            qs = qs.filter(city=request.user.city)
        nearby = list(qs.order_by("-rating_avg")[:4])
        if profile and profile.lat and profile.lng:
            from common.geo import haversine_km

            nearby = sorted([w for w in Workshop.objects.filter(verification_status="approved", lat__isnull=False)],
                            key=lambda w: haversine_km(profile.lat, profile.lng, w.lat, w.lng))[:4]
        data["nearby_workshops"] = WorkshopListSerializer(nearby, many=True).data
        from apps.maintenance.models import MaintenanceSchedule
        from apps.services.models import Service

        due_items = MaintenanceSchedule.objects.filter(vehicle__owner=request.user, status__in=["upcoming", "overdue"]).values_list("item_id", flat=True)
        data["recommended_services"] = list(Service.objects.filter(maintenance_item_id__in=due_items, is_active=True).values("id", "name", "slug", "category__name")[:6])
        return Response(data)


class ExpensesView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        from apps.analytics.services import customer_expenses

        year = request.query_params.get("year")
        return Response(customer_expenses(request.user, request.query_params.get("group_by", "month"), int(year) if year else None))


class FavoritesView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        favs = Favorite.objects.filter(user=request.user).select_related("workshop", "supplier", "product")
        out = {"workshops": [], "suppliers": [], "products": []}
        for f in favs:
            if f.workshop_id:
                out["workshops"].append({"favorite_id": f.id, "id": f.workshop_id, "name": f.workshop.name, "slug": f.workshop.slug,
                                         "city": f.workshop.city, "rating": float(f.workshop.rating_avg)})
            elif f.supplier_id:
                out["suppliers"].append({"favorite_id": f.id, "id": f.supplier_id, "name": f.supplier.company_name, "slug": f.supplier.slug,
                                         "city": f.supplier.city, "rating": float(f.supplier.rating_avg)})
            elif f.product_id:
                out["products"].append({"favorite_id": f.id, "id": f.product_id, "name": f.product.name, "price": f.product.base_price,
                                        "supplier": f.product.supplier.company_name})
        return Response(out)

    def post(self, request):
        kind, pk = request.data.get("kind"), request.data.get("id")
        if kind not in ("workshop", "supplier", "product"):
            raise BusinessError("نوع علاقه‌مندی نامعتبر است.")
        from django.apps import apps

        model = {"workshop": "workshops.Workshop", "supplier": "suppliers.SupplierProfile", "product": "catalog.Product"}[kind]
        obj = get_object_or_404(apps.get_model(model), pk=pk)
        try:
            fav, created = Favorite.objects.get_or_create(user=request.user, **{kind: obj})
        except IntegrityError as exc:
            raise BusinessError("قبلاً اضافه شده است.") from exc
        return Response({"favorite_id": fav.id, "created": created}, status=status.HTTP_201_CREATED)

    def delete(self, request):
        Favorite.objects.filter(user=request.user, pk=request.query_params.get("favorite_id")).delete()
        kind, pk = request.query_params.get("kind"), request.query_params.get("id")
        if kind in ("workshop", "supplier", "product") and pk:
            Favorite.objects.filter(user=request.user, **{f"{kind}_id": pk}).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
