from django.db.models import Count, Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.views import APIView

from common.audit import log_action
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount, ReadOnlyOrAdmin

from . import serializers as s
from . import services
from . import vin as vin_service
from .models import (
    EngineType,
    OwnershipTransfer,
    PartSpec,
    Vehicle,
    VehicleAccessGrant,
    VehicleBrand,
    VehicleGeneration,
    VehicleModel,
    VehiclePart,
    VehicleShareLink,
    VehicleSpecification,
    VehicleTrim,
    VinPattern,
)


class CatalogBase(viewsets.ModelViewSet):
    permission_classes = [ReadOnlyOrAdmin]
    pagination_class = None

    def get_permissions(self):
        if self.request.method in ("GET", "HEAD", "OPTIONS"):
            return [AllowAny()]
        return [IsAuthenticated(), ReadOnlyOrAdmin()]

    def perform_create(self, serializer):
        obj = serializer.save()
        log_action(self.request.user, f"catalog.{obj._meta.model_name}.created", obj)

    def perform_update(self, serializer):
        obj = serializer.save()
        log_action(self.request.user, f"catalog.{obj._meta.model_name}.updated", obj, {"fields": list(self.request.data.keys())})

    def perform_destroy(self, instance):
        from django.db.models import ProtectedError

        try:
            instance.delete()
        except ProtectedError as exc:
            raise BusinessError("این مورد در سوابق استفاده شده و قابل حذف نیست؛ آن را غیرفعال کنید.") from exc
        log_action(self.request.user, f"catalog.{instance._meta.model_name}.deleted", entity_type=instance._meta.label_lower, entity_id=instance.pk)


class BrandViewSet(CatalogBase):
    serializer_class = s.VehicleBrandSerializer
    search_fields = ["name", "name_en"]

    def get_queryset(self):
        qs = VehicleBrand.objects.annotate(models_count=Count("models"))
        if self.request.method == "GET" and not self.request.query_params.get("all"):
            qs = qs.filter(is_active=True)
        return qs


class ModelViewSet(CatalogBase):
    serializer_class = s.VehicleModelSerializer
    filterset_fields = ["brand"]
    search_fields = ["name", "name_en", "brand__name"]

    def get_queryset(self):
        return VehicleModel.objects.select_related("brand")


class GenerationViewSet(CatalogBase):
    serializer_class = s.VehicleGenerationSerializer
    filterset_fields = ["model"]
    queryset = VehicleGeneration.objects.all()


class TrimViewSet(CatalogBase):
    serializer_class = s.VehicleTrimSerializer
    filterset_fields = ["model", "generation"]
    queryset = VehicleTrim.objects.select_related("engine")


class EngineViewSet(CatalogBase):
    serializer_class = s.EngineTypeSerializer
    queryset = EngineType.objects.all()
    search_fields = ["name", "code"]


class SpecificationViewSet(CatalogBase):
    serializer_class = s.VehicleSpecificationSerializer
    filterset_fields = ["model", "trim"]
    queryset = VehicleSpecification.objects.all()


class PartSpecViewSet(CatalogBase):
    serializer_class = s.PartSpecSerializer
    filterset_fields = ["model", "generation", "trim", "engine", "category", "is_active"]
    search_fields = ["name", "oem_number"]
    queryset = PartSpec.objects.select_related("model")
    pagination_class = api_settings.DEFAULT_PAGINATION_CLASS


class VinPatternViewSet(CatalogBase):
    """Admin-only (reads included): VIN rules reveal how decoding is configured."""

    serializer_class = s.VinPatternSerializer
    filterset_fields = ["brand", "model", "wmi", "is_active"]
    search_fields = ["wmi", "vds", "brand__name", "model__name"]
    queryset = VinPattern.objects.select_related("brand", "model")
    pagination_class = api_settings.DEFAULT_PAGINATION_CLASS

    def get_permissions(self):
        from common.permissions import IsAdminRole

        return [IsAuthenticated(), IsAdminRole()]


class VehicleViewSet(viewsets.ModelViewSet):
    permission_classes = [IsActiveAccount]
    search_fields = ["nickname", "plate", "brand__name", "model__name"]

    def get_queryset(self):
        return Vehicle.objects.filter(owner=self.request.user).select_related("brand", "model", "trim", "engine").prefetch_related("maintenance_schedules")

    def get_serializer_class(self):
        return s.VehicleCreateSerializer if self.action == "create" else s.VehicleSerializer

    def perform_create(self, serializer):
        mileage = serializer.validated_data.get("current_mileage", 0)
        vehicle = serializer.save(owner=self.request.user, initial_mileage=mileage, mileage_updated_at=timezone.now())
        from common.permissions import Roles

        self.request.user.add_role(Roles.CUSTOMER)
        from apps.maintenance.services import generate_reminders, recompute_vehicle_schedules

        recompute_vehicle_schedules(vehicle)
        generate_reminders(vehicle=vehicle)
        vin_service.sync_parts(vehicle)
        log_action(self.request.user, "vehicle.created", vehicle)

    def perform_update(self, serializer):
        serializer.validated_data.pop("current_mileage", None)
        vehicle = serializer.save()
        from apps.maintenance.services import recompute_vehicle_schedules

        recompute_vehicle_schedules(vehicle)
        vin_service.sync_parts(vehicle)
        log_action(self.request.user, "vehicle.updated", vehicle, {"fields": [k for k in self.request.data.keys() if k not in ("vin", "engine_number")]})

    def perform_destroy(self, instance):
        services.delete_vehicle(self.request.user, instance)


    @action(detail=False, methods=["post"], url_path="decode-vin")
    def decode_vin(self, request):
        """Suggests brand/model/trim/engine/year (and how many factory parts are known) from a VIN. Nothing is stored."""
        return Response(vin_service.decode_vin(request.data.get("vin", "")))

    @action(detail=True, methods=["get", "post"])
    def parts(self, request, pk=None):
        vehicle = self.get_object()
        if request.method == "POST":
            ser = s.VehiclePartSerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            part = ser.save(vehicle=vehicle, source=VehiclePart.Source.MANUAL)
            return Response(s.VehiclePartSerializer(part).data, status=status.HTTP_201_CREATED)
        return Response(s.VehiclePartSerializer(vehicle.parts.all(), many=True).data)

    @action(detail=True, methods=["post"], url_path="parts/sync")
    def sync_parts(self, request, pk=None):
        vehicle = self.get_object()
        added = vin_service.sync_parts(vehicle)
        return Response({"added": added, "total": vehicle.parts.count()})

    @action(detail=True, methods=["patch", "delete"], url_path=r"parts/(?P<part_id>\d+)")
    def part(self, request, pk=None, part_id=None):
        part = get_object_or_404(self.get_object().parts, pk=part_id)
        if request.method == "DELETE":
            part.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)
        ser = s.VehiclePartSerializer(part, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        return Response(ser.data)

    @action(detail=True, methods=["post"])
    def mileage(self, request, pk=None):
        ser = s.MileageSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        vehicle = services.update_mileage(self.get_object(), ser.validated_data["mileage"], request.user)
        return Response(s.VehicleSerializer(vehicle, context={"request": request}).data)

    @action(detail=True, methods=["get"], url_path="mileage-logs")
    def mileage_logs(self, request, pk=None):
        return Response(s.MileageLogSerializer(self.get_object().mileage_logs.all()[:100], many=True).data)

    @action(detail=True, methods=["get", "post"])
    def documents(self, request, pk=None):
        vehicle = self.get_object()
        if request.method == "POST":
            ser = s.VehicleDocumentSerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            ser.save(vehicle=vehicle)
            return Response(ser.data, status=status.HTTP_201_CREATED)
        return Response(s.VehicleDocumentSerializer(vehicle.documents.all(), many=True).data)

    @action(detail=True, methods=["delete"], url_path=r"documents/(?P<doc_id>\d+)")
    def delete_document(self, request, pk=None, doc_id=None):
        get_object_or_404(self.get_object().documents, pk=doc_id).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["get"])
    def grants(self, request, pk=None):
        return Response(s.AccessGrantSerializer(self.get_object().access_grants.select_related("workshop"), many=True).data)

    @action(detail=True, methods=["post"], url_path=r"grants/(?P<grant_id>\d+)/revoke")
    def revoke_grant(self, request, pk=None, grant_id=None):
        grant = get_object_or_404(VehicleAccessGrant, pk=grant_id, vehicle=self.get_object())
        services.revoke_access(request.user, grant)
        return Response(s.AccessGrantSerializer(grant).data)

    @action(detail=True, methods=["post"], url_path="grant")
    def grant(self, request, pk=None):
        from apps.workshops.models import Workshop

        ws = get_object_or_404(Workshop, pk=request.data.get("workshop"), verification_status="approved")
        grant = services.grant_access(self.get_object(), ws, request.user, days=int(request.data.get("days", 30)))
        log_action(request.user, "vehicle.access_granted", grant.vehicle, {"workshop": ws.pk})
        return Response(s.AccessGrantSerializer(grant).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def transfer(self, request, pk=None):
        t = services.start_transfer(request.user, self.get_object(), request.data.get("to_phone", ""), bool(request.data.get("include_history", True)))
        return Response(s.TransferSerializer(t).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get", "post"], url_path="share-links")
    def share_links(self, request, pk=None):
        vehicle = self.get_object()
        if request.method == "POST":
            link = services.create_share_link(request.user, vehicle, int(request.data.get("days", 7)))
            return Response(s.ShareLinkSerializer(link).data, status=status.HTTP_201_CREATED)
        return Response(s.ShareLinkSerializer(vehicle.share_links.all(), many=True).data)

    @action(detail=True, methods=["post"], url_path=r"share-links/(?P<link_id>\d+)/revoke")
    def revoke_share(self, request, pk=None, link_id=None):
        link = get_object_or_404(VehicleShareLink, pk=link_id, vehicle=self.get_object())
        link.revoked_at = timezone.now()
        link.save(update_fields=["revoked_at"])
        return Response(s.ShareLinkSerializer(link).data)

    @action(detail=True, methods=["get"])
    def report(self, request, pk=None):
        return Response(build_vehicle_report(self.get_object(), include_private=True))


def build_vehicle_report(vehicle, include_private=False):
    from apps.maintenance.serializers import ScheduleSerializer, ServiceRecordSerializer
    from apps.maintenance.services import vehicle_health_score

    records = vehicle.service_records.select_related("workshop", "category").prefetch_related("items")
    return {
        "vehicle": {"name": vehicle.display_name, "brand": vehicle.brand.name, "model": vehicle.model.name, "year": vehicle.year,
                    "fuel_type": vehicle.get_fuel_type_display(), "transmission": vehicle.get_transmission_display(),
                    "mileage": vehicle.current_mileage, "plate": vehicle.plate if include_private else "", "health": vehicle_health_score(vehicle)},
        "records": ServiceRecordSerializer(records, many=True, context={"hide_private": not include_private}).data,
        "schedules": ScheduleSerializer(vehicle.maintenance_schedules.select_related("item", "rule"), many=True, context={"vehicle": vehicle}).data,
        "generated_at": timezone.now(),
    }


class TransferViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.TransferSerializer
    pagination_class = None

    def get_queryset(self):
        u = self.request.user
        return OwnershipTransfer.objects.filter(Q(from_user=u) | Q(to_phone=u.phone)).select_related("vehicle", "vehicle__brand", "vehicle__model", "from_user")

    @action(detail=True, methods=["post"])
    def accept(self, request, pk=None):
        return Response(s.TransferSerializer(services.decide_transfer(request.user, self.get_object(), True)).data)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return Response(s.TransferSerializer(services.decide_transfer(request.user, self.get_object(), False)).data)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        t = self.get_object()
        if t.from_user_id != request.user.id or t.status != OwnershipTransfer.Status.PENDING:
            raise BusinessError("امکان لغو وجود ندارد.")
        t.status = OwnershipTransfer.Status.CANCELLED
        t.save(update_fields=["status"])
        return Response(s.TransferSerializer(t).data)


class SharedVehicleView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, token):
        link = VehicleShareLink.objects.filter(token=token, revoked_at__isnull=True, expires_at__gt=timezone.now()).select_related("vehicle").first()
        if not link or link.vehicle.deleted_at:
            raise BusinessError("لینک نامعتبر یا منقضی شده است.", status_code=404)
        VehicleShareLink.objects.filter(pk=link.pk).update(views=link.views + 1)
        return Response(build_vehicle_report(link.vehicle, include_private=False))
