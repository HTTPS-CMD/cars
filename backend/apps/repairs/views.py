from django.shortcuts import get_object_or_404
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.response import Response

from apps.vehicles.models import Vehicle
from common.audit import log_action
from common.context import WorkshopContextMixin
from common.exceptions import BusinessError
from common.permissions import IsActiveAccount

from . import serializers as s
from . import services
from .models import Inspection, InspectionItem, RepairOrder, RepairOrderItem, RepairPhoto


def _qs():
    return RepairOrder.objects.select_related("workshop", "branch", "customer", "vehicle", "vehicle__brand", "vehicle__model", "assigned_mechanic__user",
                                              "final_invoice").prefetch_related("items", "inspections__items", "photos", "estimates", "history__changed_by")


class WorkshopRepairViewSet(WorkshopContextMixin, mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin,
                            viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    workshop_permission = "repairs.manage"
    filterset_fields = ["status", "approval_status", "branch", "assigned_mechanic", "vehicle"]
    search_fields = ["number", "customer__first_name", "customer__last_name", "customer__phone", "vehicle__plate"]
    ordering_fields = ["created_at", "total", "promised_at"]
    http_method_names = ["get", "post", "patch", "delete"]

    def get_serializer_class(self):
        return s.RepairListSerializer if self.action == "list" else s.RepairOrderSerializer

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "workshop_view": True, "reveal_phone": True}

    def get_queryset(self):
        qs = _qs().filter(workshop=self.workshop)
        if self.request.query_params.get("active") == "1":
            qs = qs.exclude(status__in=["delivered", "cancelled"])
        return qs

    def _out(self, order, code=status.HTTP_200_OK):
        return Response(s.RepairOrderSerializer(_qs().get(pk=order.pk), context=self.get_serializer_context()).data, status=code)

    def create(self, request, *args, **kwargs):
        ser = s.CreateRepairSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        vehicle = get_object_or_404(Vehicle, pk=d["vehicle"])
        appointment = get_object_or_404(self.workshop.appointments, pk=d["appointment"]) if d.get("appointment") else None
        branch = get_object_or_404(self.workshop.branches, pk=d["branch"]) if d.get("branch") else None
        mechanic = get_object_or_404(self.workshop.staff, pk=d["assigned_mechanic"]) if d.get("assigned_mechanic") else None
        order = services.create_repair_order(workshop=self.workshop, user=request.user, vehicle=vehicle, appointment=appointment, branch=branch,
                                             mileage_in=d.get("mileage_in", 0), reported_issue=d.get("reported_issue", ""),
                                             visible_damage=d.get("visible_damage", ""), fuel_level=d.get("fuel_level"), assigned_mechanic=mechanic,
                                             promised_at=d.get("promised_at"))
        return self._out(order, status.HTTP_201_CREATED)

    def partial_update(self, request, *args, **kwargs):
        order = self.get_object()
        ser = s.RepairOrderSerializer(order, data=request.data, partial=True, context=self.get_serializer_context())
        ser.is_valid(raise_exception=True)
        mech = ser.validated_data.get("assigned_mechanic")
        if mech and mech.workshop_id != self.workshop.id:
            raise BusinessError("مکانیک انتخاب‌شده عضو این تعمیرگاه نیست.")
        ser.save()
        log_action(request.user, "repair.updated", order, {"fields": list(request.data.keys())})
        return self._out(order)

    @action(detail=True, methods=["post"])
    def items(self, request, pk=None):
        order = self.get_object()
        ser = s.AddItemSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = dict(ser.validated_data)
        extra = {}
        for key, model_path in (("workshop_service", "workshops.WorkshopService"), ("product", "catalog.Product"),
                                ("stock_item", "inventory.WorkshopStockItem"), ("maintenance_item", "maintenance.MaintenanceItem")):
            value = d.pop(key, None)
            if value:
                from django.apps import apps as django_apps

                extra[key] = get_object_or_404(django_apps.get_model(model_path), pk=value)
        for key in ("part_brand", "part_number", "warranty_days"):
            if key in d:
                extra[key] = d.pop(key)
        services.add_item(order, request.user, **d, **extra)
        return self._out(order, status.HTTP_201_CREATED)

    @action(detail=True, methods=["patch", "delete"], url_path=r"items/(?P<item_id>\d+)")
    def item(self, request, pk=None, item_id=None):
        order = self.get_object()
        item = get_object_or_404(RepairOrderItem, pk=item_id, order=order)
        if request.method == "DELETE":
            services.remove_item(item, request.user)
        else:
            fields = {k: v for k, v in request.data.items() if k in ("description", "unit_price", "quantity", "discount", "warranty_days", "part_brand", "part_number")}
            for k in ("unit_price", "discount", "warranty_days"):
                if k in fields:
                    fields[k] = int(fields[k])
            if "quantity" in fields:
                from decimal import Decimal

                fields["quantity"] = Decimal(str(fields["quantity"]))
            services.update_item(item, request.user, **fields)
        return self._out(order)

    @action(detail=True, methods=["post"])
    def transition(self, request, pk=None):
        order = services.transition(self.get_object(), request.data.get("status"), request.user, request.data.get("note", ""))
        return self._out(order)

    @action(detail=True, methods=["post"])
    def estimate(self, request, pk=None):
        return self._out(services.send_estimate(self.get_object(), request.user, request.data.get("note", "")))

    @action(detail=True, methods=["post"])
    def inspection(self, request, pk=None):
        services.start_inspection(self.get_object(), request.user)
        return self._out(self.get_object(), status.HTTP_201_CREATED)

    @action(detail=True, methods=["patch"], url_path=r"inspections/(?P<inspection_id>\d+)")
    def update_inspection(self, request, pk=None, inspection_id=None):
        order = self.get_object()
        insp = get_object_or_404(Inspection, pk=inspection_id, order=order)
        for f in ("diagnostic_results", "recommendations", "estimated_cost", "is_completed"):
            if f in request.data:
                setattr(insp, f, request.data[f])
        insp.save()
        for row in request.data.get("items", []):
            InspectionItem.objects.filter(pk=row.get("id"), inspection=insp).update(result=row.get("result", "na"), note=row.get("note", "")[:255])
        if request.data.get("add_item"):
            InspectionItem.objects.create(inspection=insp, section=request.data["add_item"].get("section", "سایر"), label=request.data["add_item"]["label"])
        return self._out(order)

    @action(detail=True, methods=["post"])
    def photos(self, request, pk=None):
        order = self.get_object()
        ser = s.PhotoSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        ser.save(order=order, uploaded_by=request.user)
        return self._out(order, status.HTTP_201_CREATED)

    @action(detail=True, methods=["delete"], url_path=r"photos/(?P<photo_id>\d+)")
    def delete_photo(self, request, pk=None, photo_id=None):
        get_object_or_404(RepairPhoto, pk=photo_id, order=self.get_object()).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=["post"], url_path="purchase-request")
    def purchase_request(self, request, pk=None):
        from apps.procurement.serializers import PurchaseRequestSerializer

        pr = services.create_purchase_request(self.get_object(), request.user, request.data.get("items"), request.data.get("note", ""))
        return Response(PurchaseRequestSerializer(pr).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def printable(self, request, pk=None):
        order = self.get_object()
        data = s.RepairOrderSerializer(order, context=self.get_serializer_context()).data
        data["workshop_detail"] = {"name": self.workshop.name, "phone": self.workshop.phone, "address": self.workshop.address,
                                   "license": self.workshop.license_number}
        return Response(data)


class CustomerRepairViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    permission_classes = [IsActiveAccount]
    filterset_fields = ["status", "vehicle"]

    def get_serializer_class(self):
        return s.RepairListSerializer if self.action == "list" else s.RepairOrderSerializer

    def get_queryset(self):
        return _qs().filter(customer=self.request.user).exclude(status="draft")

    @action(detail=True, methods=["post"], url_path="approve-estimate")
    def approve(self, request, pk=None):
        order = services.decide_estimate(self.get_object(), request.user, True, request.data.get("note", ""))
        return Response(s.RepairOrderSerializer(_qs().get(pk=order.pk), context={"request": request}).data)

    @action(detail=True, methods=["post"], url_path="reject-estimate")
    def reject(self, request, pk=None):
        order = services.decide_estimate(self.get_object(), request.user, False, request.data.get("note", ""))
        return Response(s.RepairOrderSerializer(_qs().get(pk=order.pk), context={"request": request}).data)
