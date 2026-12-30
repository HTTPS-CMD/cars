from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.vehicles.models import Vehicle
from apps.workshops.models import WorkshopBranch, WorkshopService
from common.context import WorkshopContextMixin
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from . import serializers as s
from . import services
from .models import Appointment


def _qs():
    return Appointment.objects.select_related("workshop", "branch", "vehicle", "vehicle__brand", "vehicle__model", "customer",
                                              "workshop_service", "workshop_service__service", "repair_order").prefetch_related("history__changed_by")


class CustomerAppointmentViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.AppointmentSerializer
    filterset_fields = ["status", "vehicle", "workshop"]
    ordering_fields = ["starts_at", "created_at"]

    def get_queryset(self):
        qs = _qs().filter(customer=self.request.user)
        when = self.request.query_params.get("when")
        from django.utils import timezone

        if when == "upcoming":
            qs = qs.filter(starts_at__gte=timezone.now()).order_by("starts_at")
        elif when == "past":
            qs = qs.filter(starts_at__lt=timezone.now())
        return qs

    def create(self, request, *args, **kwargs):
        ser = s.BookSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        vehicle = get_object_or_404(Vehicle, pk=d["vehicle"], owner=request.user)
        branch = get_object_or_404(WorkshopBranch, pk=d["branch"])
        offering = get_object_or_404(WorkshopService, pk=d["workshop_service"], workshop=branch.workshop) if d.get("workshop_service") else None
        appt = services.book_appointment(customer=request.user, vehicle=vehicle, branch=branch, workshop_service=offering, starts_at=d["starts_at"],
                                         customer_notes=d.get("customer_notes", ""), at_home=d.get("at_home", False),
                                         service_address=d.get("service_address", ""))
        return Response(s.AppointmentSerializer(_qs().get(pk=appt.pk), context={"request": request}).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        appt = services.change_status(self.get_object(), Appointment.Status.CANCELLED, request.user, request.data.get("reason", "لغو توسط مشتری"))
        return Response(s.AppointmentSerializer(_qs().get(pk=appt.pk), context={"request": request}).data)

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        ser = s.RescheduleSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        appt = services.reschedule(self.get_object(), ser.validated_data["starts_at"], request.user)
        return Response(s.AppointmentSerializer(_qs().get(pk=appt.pk), context={"request": request}).data)


class WorkshopAppointmentViewSet(WorkshopContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    serializer_class = s.AppointmentSerializer
    workshop_permission = "appointments.manage"
    filterset_fields = ["status", "branch", "source", "assigned_staff"]
    search_fields = ["number", "customer__first_name", "customer__last_name", "customer__phone", "vehicle__plate"]
    ordering_fields = ["starts_at", "created_at"]
    http_method_names = ["get", "post", "patch"]

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "workshop_view": True, "reveal_phone": True}

    def get_queryset(self):
        qs = _qs().filter(workshop=self.workshop)
        p = self.request.query_params
        if p.get("date"):
            qs = qs.filter(starts_at__date=parse_date(p["date"]))
        if p.get("date_from"):
            qs = qs.filter(starts_at__date__gte=parse_date(p["date_from"]))
        if p.get("date_to"):
            qs = qs.filter(starts_at__date__lte=parse_date(p["date_to"]))
        return qs

    def partial_update(self, request, *args, **kwargs):
        appt = self.get_object()
        for field in ("internal_notes", "assigned_staff"):
            if field in request.data:
                value = request.data[field]
                if field == "assigned_staff" and value:
                    value = get_object_or_404(self.workshop.staff, pk=value)
                setattr(appt, field, value or (None if field == "assigned_staff" else ""))
        appt.save()
        return Response(self.get_serializer(appt).data)

    def _transition(self, request, new_status):
        appt = services.change_status(self.get_object(), new_status, request.user, request.data.get("reason", ""))
        return Response(self.get_serializer(_qs().get(pk=appt.pk)).data)

    @action(detail=True, methods=["post"])
    def confirm(self, request, pk=None):
        return self._transition(request, Appointment.Status.CONFIRMED)

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        return self._transition(request, Appointment.Status.REJECTED)

    @action(detail=True, methods=["post"])
    def cancel(self, request, pk=None):
        if not request.data.get("reason"):
            raise BusinessError("ذکر دلیل لغو الزامی است.")
        return self._transition(request, Appointment.Status.CANCELLED)

    @action(detail=True, methods=["post"], url_path="no-show")
    def no_show(self, request, pk=None):
        return self._transition(request, Appointment.Status.NO_SHOW)

    @action(detail=True, methods=["post"])
    def complete(self, request, pk=None):
        return self._transition(request, Appointment.Status.COMPLETED)

    @action(detail=True, methods=["post"])
    def reschedule(self, request, pk=None):
        ser = s.RescheduleSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        appt = services.reschedule(self.get_object(), ser.validated_data["starts_at"], request.user)
        return Response(self.get_serializer(appt).data)

    @action(detail=True, methods=["post"], url_path="check-in")
    def check_in(self, request, pk=None):
        """Receive the vehicle: creates the repair order and moves the appointment to checked-in."""
        from apps.repairs.serializers import RepairOrderSerializer
        from apps.repairs.services import create_repair_order

        appt = self.get_object()
        order = create_repair_order(workshop=self.workshop, user=request.user, vehicle=appt.vehicle, customer=appt.customer, appointment=appt,
                                    mileage_in=int(request.data.get("mileage_in") or 0), reported_issue=request.data.get("reported_issue", ""),
                                    visible_damage=request.data.get("visible_damage", ""), fuel_level=request.data.get("fuel_level"))
        return Response(RepairOrderSerializer(order, context={"request": request, "workshop_view": True}).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["post"], url_path="walk-in")
    def walk_in(self, request):
        ser = s.WalkInBookSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        from apps.vehicles.services import workshop_vehicles

        vehicle = get_object_or_404(workshop_vehicles(self.workshop), pk=d["vehicle"], owner_id=d["customer"])
        branch = get_object_or_404(WorkshopBranch, pk=d["branch"], workshop=self.workshop)
        offering = get_object_or_404(WorkshopService, pk=d["workshop_service"], workshop=self.workshop) if d.get("workshop_service") else None
        appt = services.book_appointment(customer=vehicle.owner, vehicle=vehicle, branch=branch, workshop_service=offering, starts_at=d["starts_at"],
                                         customer_notes=d.get("customer_notes", ""), source=d["source"], created_by=request.user)
        return Response(self.get_serializer(_qs().get(pk=appt.pk)).data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=["get"])
    def calendar(self, request):
        """Compact events feed for day/week/month views."""
        start, end = parse_date(request.query_params.get("start", "")), parse_date(request.query_params.get("end", ""))
        if not start or not end:
            raise BusinessError("بازه تاریخ الزامی است.")
        qs = _qs().filter(workshop=self.workshop, starts_at__date__gte=start, starts_at__date__lte=end).exclude(status__in=["rejected"])
        if request.query_params.get("branch"):
            qs = qs.filter(branch_id=request.query_params["branch"])
        return Response([{"id": a.id, "number": a.number, "starts_at": a.starts_at, "ends_at": a.ends_at, "status": a.status,
                          "status_display": a.get_status_display(), "customer": a.customer.full_name, "vehicle": a.vehicle.display_name,
                          "service": a.workshop_service.display_title if a.workshop_service_id else "", "branch": a.branch_id} for a in qs.order_by("starts_at")])
