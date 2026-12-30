from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from apps.services.models import ServiceCategory
from apps.vehicles.models import Vehicle
from apps.vehicles.services import user_can_view_vehicle
from common.audit import log_action
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount, IsAdminOrSupport, ReadOnlyOrAdmin, Roles

from . import serializers as s
from . import services
from .models import MaintenanceItem, MaintenanceReminder, MaintenanceRule, ServiceRecordAttachment, ServiceRecordCorrection, VehicleServiceRecord


class ItemViewSet(viewsets.ModelViewSet):
    serializer_class = s.MaintenanceItemSerializer
    queryset = MaintenanceItem.objects.all()
    pagination_class = None

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated(), ReadOnlyOrAdmin()]


class RuleViewSet(viewsets.ModelViewSet):
    """Readable by everyone (transparency); editable only by administrators."""

    serializer_class = s.MaintenanceRuleSerializer
    filterset_fields = ["item", "brand", "model", "is_active", "source"]
    search_fields = ["item__name", "brand__name", "model__name", "notes"]

    def get_queryset(self):
        return MaintenanceRule.objects.select_related("item", "brand", "model", "trim", "engine")

    def get_permissions(self):
        return [AllowAny()] if self.request.method == "GET" else [IsAuthenticated(), ReadOnlyOrAdmin()]

    def perform_create(self, serializer):
        rule = serializer.save(created_by=self.request.user)
        log_action(self.request.user, "maintenance_rule.created", rule, serializer.data)

    def perform_update(self, serializer):
        before = s.MaintenanceRuleSerializer(serializer.instance).data
        rule = serializer.save()
        log_action(self.request.user, "maintenance_rule.updated", rule, {"before": before, "after": serializer.data})

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        log_action(self.request.user, "maintenance_rule.deactivated", instance)


def _vehicle_for(request, vehicle_id):
    vehicle = get_object_or_404(Vehicle.objects.select_related("brand", "model", "trim"), pk=vehicle_id)
    if not user_can_view_vehicle(request.user, vehicle):
        raise BusinessError("دسترسی به این خودرو مجاز نیست.", status_code=403)
    return vehicle


class ScheduleViewSet(viewsets.ViewSet):
    permission_classes = [IsActiveAccount]

    def list(self, request):
        vehicle = _vehicle_for(request, request.query_params.get("vehicle"))
        schedules = services.recompute_vehicle_schedules(vehicle)
        return Response(s.ScheduleSerializer(schedules, many=True, context={"vehicle": vehicle}).data)

    @action(detail=False, methods=["get"])
    def overview(self, request):
        from .models import MaintenanceSchedule

        qs = MaintenanceSchedule.objects.filter(vehicle__owner=request.user, vehicle__deleted_at__isnull=True).select_related("item", "rule", "vehicle")
        return Response(s.ScheduleSerializer(qs, many=True).data)


class ReminderViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.ReminderSerializer
    filterset_fields = ["vehicle", "kind"]

    def get_queryset(self):
        qs = MaintenanceReminder.objects.filter(user=self.request.user).select_related("vehicle", "vehicle__brand", "vehicle__model", "schedule__item")
        if self.request.query_params.get("active") == "1":
            qs = qs.filter(dismissed_at__isnull=True)
        return qs

    @action(detail=True, methods=["post"])
    def dismiss(self, request, pk=None):
        r = self.get_object()
        r.dismissed_at = timezone.now()
        r.save(update_fields=["dismissed_at"])
        return Response(s.ReminderSerializer(r).data)


class ServiceRecordViewSet(viewsets.ModelViewSet):
    """Owner sees all records of their vehicles; workshops see records of vehicles they are authorised for."""

    permission_classes = [IsActiveAccount]
    serializer_class = s.ServiceRecordSerializer
    filterset_fields = ["vehicle", "category", "is_verified", "source"]
    search_fields = ["title", "work_performed", "workshop_name"]
    ordering_fields = ["service_date", "mileage", "total"]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_queryset(self):
        user = self.request.user
        q = Q(vehicle__owner=user)
        if user.has_role(*Roles.WORKSHOP_ROLES):
            from apps.vehicles.services import active_grant_q
            from apps.workshops.services import get_user_workshop

            ws = get_user_workshop(user)
            if ws:
                q |= Q(vehicle__in=Vehicle.objects.filter(active_grant_q(ws)))
        return VehicleServiceRecord.objects.filter(q).select_related("vehicle", "vehicle__brand", "vehicle__model", "category", "mechanic", "invoice",
                                                                     "repair_order").prefetch_related("items", "attachments").distinct()

    def create(self, request, *args, **kwargs):
        ser = s.ServiceRecordCreateSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = dict(ser.validated_data)
        vehicle = _vehicle_for(request, data.pop("vehicle"))
        workshop = None
        verified = False
        if vehicle.owner_id != request.user.id:
            from apps.vehicles.models import VehicleAccessGrant
            from apps.workshops.services import get_user_workshop, require_workshop_perm

            workshop = get_user_workshop(request.user)
            require_workshop_perm(request.user, workshop, "repairs.manage")
            if not VehicleAccessGrant.objects.filter(vehicle=vehicle, workshop=workshop, revoked_at__isnull=True, can_write_history=True).exists():
                raise BusinessError("مجوز ثبت سابقه برای این خودرو ندارید.", status_code=403)
            verified = True
        if data.get("category"):
            data["category"] = get_object_or_404(ServiceCategory, pk=data["category"])
        items = data.pop("items", [])
        record = services.create_service_record(vehicle=vehicle, user=request.user, data=data, items=items, workshop=workshop, verified=verified)
        return Response(s.ServiceRecordSerializer(record).data, status=status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        record = self.get_object()
        if not services.can_edit_record(request.user, record):
            raise BusinessError("سوابق تأییدشده قابل ویرایش مستقیم نیستند؛ درخواست اصلاح ثبت کنید.", code="record_locked", status_code=403)
        allowed = services.CORRECTABLE_FIELDS
        for k, v in request.data.items():
            if k in allowed:
                setattr(record, k, record._meta.get_field(k).to_python(v))
        record.save()
        services.recompute_vehicle_schedules(record.vehicle)
        log_action(request.user, "service_record.edited", record, {"fields": [k for k in request.data if k in allowed]})
        return Response(s.ServiceRecordSerializer(record).data)

    def destroy(self, request, *args, **kwargs):
        record = self.get_object()
        if not services.can_edit_record(request.user, record):
            raise BusinessError("سوابق تأییدشده قابل حذف نیستند.", code="record_locked", status_code=403)
        record.delete()
        services.recompute_vehicle_schedules(record.vehicle)
        log_action(request.user, "service_record.deleted", record)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"])
    def attachments(self, request, pk=None):
        record = self.get_object()
        if record.vehicle.owner_id != request.user.id and record.workshop_id is None:
            raise BusinessError("دسترسی غیرمجاز.", status_code=403)
        ser = s.AttachmentUploadSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        att = ServiceRecordAttachment.objects.create(record=record, uploaded_by=request.user, **ser.validated_data)
        return Response(s.AttachmentSerializer(att).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def correction(self, request, pk=None):
        record = self.get_object()
        allowed = record.vehicle.owner_id == request.user.id or (record.workshop_id and record.workshop.owner_id == request.user.id)
        if not allowed:
            raise BusinessError("فقط مالک خودرو یا تعمیرگاه ثبت‌کننده می‌تواند درخواست اصلاح دهد.", status_code=403)
        corr = services.request_correction(request.user, record, request.data.get("changes") or {}, request.data.get("reason", ""))
        return Response(s.CorrectionSerializer(corr).data, status=status.HTTP_201_CREATED)


class CorrectionViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    serializer_class = s.CorrectionSerializer
    filterset_fields = ["status"]

    def get_permissions(self):
        return [IsActiveAccount()]

    def get_queryset(self):
        user = self.request.user
        qs = ServiceRecordCorrection.objects.select_related("record", "requested_by")
        if user.has_role(Roles.ADMIN, Roles.SUPPORT):
            return qs
        return qs.filter(Q(requested_by=user) | Q(record__vehicle__owner=user))

    @action(detail=True, methods=["post"], permission_classes=[IsAdminOrSupport])
    def review(self, request, pk=None):
        corr = services.review_correction(request.user, self.get_object(), bool(request.data.get("approve")), request.data.get("note", ""))
        return Response(s.CorrectionSerializer(corr).data)
