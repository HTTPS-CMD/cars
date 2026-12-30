from django.db.models import Count, Q
from rest_framework import viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated

from common.audit import log_action
from common.numbering import unique_slug
from common.permissions import ReadOnlyOrAdmin

from .models import Service, ServiceCategory
from .serializers import ServiceCategorySerializer, ServiceSerializer


class AdminWritable(viewsets.ModelViewSet):
    pagination_class = None

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated(), ReadOnlyOrAdmin()]

    def perform_create(self, serializer):
        name = serializer.validated_data.get("name", "")
        obj = serializer.save(slug=serializer.validated_data.get("slug") or unique_slug(serializer.Meta.model, name))
        log_action(self.request.user, f"{obj._meta.model_name}.created", obj)

    def perform_update(self, serializer):
        obj = serializer.save()
        log_action(self.request.user, f"{obj._meta.model_name}.updated", obj)

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])


class ServiceCategoryViewSet(AdminWritable):
    serializer_class = ServiceCategorySerializer
    search_fields = ["name"]

    def get_queryset(self):
        qs = ServiceCategory.objects.annotate(
            services_count=Count("services", distinct=True),
            workshops_count=Count("workshops", filter=Q(workshops__verification_status="approved"), distinct=True),
        )
        return qs if self.request.query_params.get("all") else qs.filter(is_active=True)


class ServiceViewSet(AdminWritable):
    serializer_class = ServiceSerializer
    filterset_fields = ["category", "maintenance_item"]
    search_fields = ["name", "description"]

    def get_queryset(self):
        qs = Service.objects.select_related("category", "maintenance_item")
        return qs if self.request.query_params.get("all") else qs.filter(is_active=True)
