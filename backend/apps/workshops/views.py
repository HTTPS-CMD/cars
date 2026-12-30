from datetime import date as date_cls

from django.db.models import F, Min, Q
from django.shortcuts import get_object_or_404
from django.utils.dateparse import parse_date
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from apps.appointments.services import available_slots
from common.audit import log_action
from common.context import WorkshopContextMixin
from common.exceptions import BusinessError
from common.geo import bounding_box, haversine_km
from common.permissions import IsActiveAccount

from . import serializers as s
from . import services
from .models import (
    WORKSHOP_PERMISSIONS,
    BlockedSlot,
    Holiday,
    ServicePriceRule,
    StaffShift,
    WorkingHour,
    Workshop,
    WorkshopBranch,
    WorkshopDocument,
    WorkshopExpense,
    WorkshopPhoto,
    WorkshopService,
    WorkshopStaff,
)

# ------------------------------------------------------------------ public directory


class PublicWorkshopViewSet(viewsets.ReadOnlyModelViewSet):
    permission_classes = [AllowAny]
    lookup_field = "slug"
    lookup_value_regex = "[^/]+"

    def get_serializer_class(self):
        return s.WorkshopDetailSerializer if self.action == "retrieve" else s.WorkshopListSerializer

    def get_queryset(self):
        p = self.request.query_params
        qs = Workshop.objects.filter(verification_status="approved").prefetch_related("specializations").annotate(
            min_price=Min("services__labor_price", filter=Q(services__is_active=True)))
        if self.action != "list":
            return qs
        if p.get("q"):
            term = p["q"].strip()
            qs = qs.filter(Q(name__icontains=term) | Q(description__icontains=term) | Q(services__service__name__icontains=term)
                           | Q(specializations__name__icontains=term) | Q(city__icontains=term))
        if p.get("city"):
            qs = qs.filter(city=p["city"])
        if p.get("type"):
            qs = qs.filter(workshop_type__in=p["type"].split(","))
        if p.get("category"):
            qs = qs.filter(Q(specializations__id=p["category"]) | Q(services__service__category_id=p["category"], services__is_active=True))
        if p.get("service"):
            qs = qs.filter(services__service_id=p["service"], services__is_active=True)
        if p.get("brand"):
            qs = qs.filter(Q(supported_brands__id=p["brand"]) | Q(supported_brands__isnull=True))
        if p.get("vehicle") and self.request.user.is_authenticated:
            from apps.vehicles.models import Vehicle

            v = Vehicle.objects.filter(pk=p["vehicle"], owner=self.request.user).first()
            if v:
                qs = qs.filter(Q(supported_brands__id=v.brand_id) | Q(supported_brands__isnull=True))
        if p.get("min_rating"):
            qs = qs.filter(rating_avg__gte=p["min_rating"])
        if p.get("home_service") in ("1", "true"):
            qs = qs.filter(home_service=True)
        if p.get("max_price"):
            qs = qs.filter(services__labor_price__lte=int(p["max_price"]), services__is_active=True)
        if p.get("available_on"):
            day = parse_date(p["available_on"])
            if day:
                from apps.workshops.models import WorkingHour as WH

                closed = WH.objects.filter(weekday=day.weekday(), is_closed=True, branch__is_main=True).values("branch__workshop_id")
                qs = qs.exclude(pk__in=closed).exclude(branches__holidays__date=day)
        qs = qs.distinct()
        ordering = p.get("ordering", "")
        if ordering == "rating":
            qs = qs.order_by("-rating_avg", "-rating_count")
        elif ordering == "price":
            qs = qs.order_by("min_price")
        return qs

    def list(self, request, *args, **kwargs):
        p = request.query_params
        qs = self.filter_queryset(self.get_queryset())
        lat, lng = p.get("lat"), p.get("lng")
        if lat and lng:
            try:
                lat, lng = float(lat), float(lng)
            except ValueError as exc:
                raise ValidationError({"lat": "مختصات نامعتبر است."}) from exc
            radius = float(p.get("radius_km", 25))
            a, b, c, d = bounding_box(lat, lng, radius)
            items = list(qs.filter(lat__range=(a, b), lng__range=(c, d)))
            for w in items:
                w.distance_km = round(haversine_km(lat, lng, w.lat, w.lng), 1)
            items = [w for w in items if w.distance_km <= radius]
            if p.get("ordering") in ("", None, "distance"):
                items.sort(key=lambda w: w.distance_km)
            page = self.paginate_queryset(items)
            return self.get_paginated_response(self.get_serializer(page, many=True).data)
        return super().list(request, *args, **kwargs)

    @action(detail=True, methods=["get"])
    def slots(self, request, slug=None):
        ws = self.get_object()
        branch = get_object_or_404(WorkshopBranch, pk=request.query_params.get("branch") or ws.main_branch.pk, workshop=ws, is_active=True)
        day = parse_date(request.query_params.get("date", "")) or date_cls.today()
        duration = branch.slot_minutes
        if request.query_params.get("service"):
            duration = get_object_or_404(WorkshopService, pk=request.query_params["service"], workshop=ws).duration_minutes
        return Response({"branch": branch.id, "date": day, "duration": duration, "slots": available_slots(branch, day, duration)})

    @action(detail=True, methods=["get"])
    def reviews(self, request, slug=None):
        from apps.reviews.serializers import ReviewSerializer

        qs = self.get_object().reviews.filter(status="published").select_related("author")
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(ReviewSerializer(page, many=True, context={"request": request}).data)


# ------------------------------------------------------------------ mechanic panel


class MyWorkshopView(WorkshopContextMixin, generics.RetrieveUpdateAPIView):
    permission_classes = [IsActiveAccount]
    serializer_class = s.WorkshopProfileSerializer
    workshop_permission = {"put": "profile.manage", "patch": "profile.manage"}

    def get_object(self):
        return self.workshop

    def perform_update(self, serializer):
        ws = serializer.save()
        log_action(self.request.user, "workshop.profile_updated", ws, {"fields": list(self.request.data.keys())})


class PermissionsCatalogView(APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        from .services import workshop_permissions

        ws = services.get_user_workshop(request.user)
        return Response({"available": [{"code": c, "label": lbl} for c, lbl in WORKSHOP_PERMISSIONS],
                         "mine": sorted(workshop_permissions(request.user, ws)) if ws else []})


class WorkshopScopedViewSet(WorkshopContextMixin, viewsets.ModelViewSet):
    permission_classes = [IsActiveAccount]
    model = None
    workshop_field = "workshop"

    def get_queryset(self):
        return self.model.objects.filter(**{self.workshop_field: self.workshop})

    def perform_create(self, serializer):
        obj = serializer.save(**{self.workshop_field: self.workshop})
        log_action(self.request.user, f"workshop.{self.model._meta.model_name}.created", obj)

    def perform_update(self, serializer):
        obj = serializer.save()
        log_action(self.request.user, f"workshop.{self.model._meta.model_name}.updated", obj)


class BranchViewSet(WorkshopScopedViewSet):
    model = WorkshopBranch
    serializer_class = s.BranchSerializer
    workshop_permission = {"list": None, "retrieve": None, "*": "profile.manage"}
    pagination_class = None

    def get_queryset(self):
        return super().get_queryset().prefetch_related("working_hours")

    def perform_create(self, serializer):
        from apps.subscriptions.services import active_plan_for

        plan = active_plan_for(workshop=self.workshop)
        limit = plan.max_branches if plan else 1
        if self.workshop.branches.count() >= limit:
            raise BusinessError(f"طرح فعلی شما حداکثر {limit} شعبه را پشتیبانی می‌کند. برای افزودن شعبه اشتراک را ارتقا دهید.", code="plan_limit")
        branch = serializer.save(workshop=self.workshop)
        services.create_default_hours(branch)

    def perform_destroy(self, instance):
        if instance.is_main:
            raise BusinessError("شعبه اصلی قابل حذف نیست.")
        if instance.appointments.filter(status__in=["pending", "confirmed"]).exists():
            raise BusinessError("این شعبه نوبت فعال دارد.")
        instance.delete()

    @action(detail=True, methods=["put"], url_path="working-hours")
    def working_hours(self, request, pk=None):
        branch = self.get_object()
        rows = request.data if isinstance(request.data, list) else request.data.get("hours", [])
        for row in rows:
            ser = s.WorkingHourSerializer(data=row)
            ser.is_valid(raise_exception=True)
            WorkingHour.objects.update_or_create(branch=branch, weekday=ser.validated_data["weekday"], defaults={
                "opens_at": ser.validated_data.get("opens_at"), "closes_at": ser.validated_data.get("closes_at"),
                "is_closed": ser.validated_data.get("is_closed", False)})
        log_action(request.user, "workshop.hours_updated", branch)
        return Response(s.WorkingHourSerializer(branch.working_hours.all(), many=True).data)


class HolidayViewSet(WorkshopScopedViewSet):
    model = Holiday
    serializer_class = s.HolidaySerializer
    workshop_field = "branch__workshop"
    workshop_permission = "appointments.manage"
    filterset_fields = ["branch"]

    def perform_create(self, serializer):
        if serializer.validated_data["branch"].workshop_id != self.workshop.id:
            raise BusinessError("شعبه نامعتبر است.", status_code=403)
        serializer.save()


class BlockedSlotViewSet(HolidayViewSet):
    model = BlockedSlot
    serializer_class = s.BlockedSlotSerializer


class OfferingViewSet(WorkshopScopedViewSet):
    model = WorkshopService
    serializer_class = s.WorkshopServiceSerializer
    workshop_permission = {"list": None, "retrieve": None, "*": "profile.manage"}
    pagination_class = None

    def get_queryset(self):
        return super().get_queryset().select_related("service", "service__category").prefetch_related("price_rules")

    def perform_create(self, serializer):
        if WorkshopService.objects.filter(workshop=self.workshop, service=serializer.validated_data["service"]).exists():
            raise BusinessError("این خدمت قبلاً ثبت شده است.")
        serializer.save(workshop=self.workshop, duration_minutes=serializer.validated_data.get("duration_minutes")
                        or serializer.validated_data["service"].default_duration_minutes)

    @action(detail=True, methods=["get", "post"], url_path="price-rules")
    def price_rules(self, request, pk=None):
        offering = self.get_object()
        if request.method == "POST":
            ser = s.PriceRuleSerializer(data=request.data)
            ser.is_valid(raise_exception=True)
            ser.save(workshop_service=offering)
            return Response(ser.data, status=status.HTTP_201_CREATED)
        return Response(s.PriceRuleSerializer(offering.price_rules.all(), many=True).data)

    @action(detail=True, methods=["delete"], url_path=r"price-rules/(?P<rule_id>\d+)")
    def delete_price_rule(self, request, pk=None, rule_id=None):
        get_object_or_404(ServicePriceRule, pk=rule_id, workshop_service=self.get_object()).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class StaffViewSet(WorkshopScopedViewSet):
    model = WorkshopStaff
    serializer_class = s.StaffSerializer
    workshop_permission = {"list": None, "retrieve": None, "*": "staff.manage"}
    filterset_fields = ["branch", "role", "is_active"]

    def get_queryset(self):
        return super().get_queryset().select_related("user", "branch")

    def create(self, request, *args, **kwargs):
        ser = self.get_serializer(data=request.data)
        ser.is_valid(raise_exception=True)
        d = ser.validated_data
        if not d.get("phone"):
            raise ValidationError({"phone": "شماره موبایل کارمند الزامی است."})
        from apps.subscriptions.services import active_plan_for

        plan = active_plan_for(workshop=self.workshop)
        limit = plan.max_staff if plan else 3
        if self.workshop.staff.filter(is_active=True).count() >= limit:
            raise BusinessError(f"طرح فعلی شما حداکثر {limit} کارمند فعال را پشتیبانی می‌کند.", code="plan_limit")
        staff = services.add_staff(request.user, self.workshop, phone=d["phone"], first_name=d.get("first_name", ""), last_name=d.get("last_name", ""),
                                   role=d.get("role", "mechanic"), branch=d.get("branch"), permissions=d.get("permissions"), title=d.get("title", ""),
                                   monthly_salary=d.get("monthly_salary", 0))
        return Response(s.StaffSerializer(staff, context={"reveal_phone": True}).data, status=status.HTTP_201_CREATED)

    def get_serializer_context(self):
        return {**super().get_serializer_context(), "reveal_phone": True}

    def perform_destroy(self, instance):
        if instance.user_id == self.workshop.owner_id:
            raise BusinessError("مالک تعمیرگاه قابل حذف نیست.")
        instance.is_active = False
        instance.save(update_fields=["is_active"])
        log_action(self.request.user, "workshop.staff_deactivated", instance)

    @action(detail=True, methods=["get"])
    def history(self, request, pk=None):
        staff = self.get_object()
        from apps.repairs.models import RepairOrder

        jobs = RepairOrder.objects.filter(assigned_mechanic=staff).order_by("-created_at").values(
            "id", "number", "status", "total", "labor_total", "created_at", "vehicle__brand__name", "vehicle__model__name")[:50]
        payments = WorkshopExpense.objects.filter(staff=staff).values("id", "amount", "date", "category", "description")[:50]
        return Response({"jobs": list(jobs), "payments": list(payments), "completed": staff.repair_orders.filter(status__in=["ready", "delivered"]).count()})


class ShiftViewSet(WorkshopScopedViewSet):
    model = StaffShift
    serializer_class = s.ShiftSerializer
    workshop_field = "staff__workshop"
    workshop_permission = {"list": None, "*": "staff.manage"}
    filterset_fields = ["staff", "date"]

    def perform_create(self, serializer):
        if serializer.validated_data["staff"].workshop_id != self.workshop.id:
            raise BusinessError("کارمند نامعتبر است.", status_code=403)
        serializer.save()


class PhotoViewSet(WorkshopScopedViewSet):
    model = WorkshopPhoto
    serializer_class = s.PhotoSerializer
    workshop_permission = "profile.manage"
    pagination_class = None


class DocumentViewSet(WorkshopScopedViewSet):
    model = WorkshopDocument
    serializer_class = s.DocumentSerializer
    workshop_permission = "profile.manage"
    pagination_class = None
    http_method_names = ["get", "post", "delete"]

    def perform_create(self, serializer):
        serializer.save(workshop=self.workshop)
        if self.workshop.verification_status in ("needs_documents", "rejected", "draft"):
            self.workshop.verification_status = "pending"
            self.workshop.save(update_fields=["verification_status"])


class ExpenseViewSet(WorkshopScopedViewSet):
    model = WorkshopExpense
    serializer_class = s.ExpenseSerializer
    workshop_permission = {"list": "finance.view", "retrieve": "finance.view", "*": "finance.manage"}
    filterset_fields = ["category", "branch", "staff", "method"]
    ordering_fields = ["date", "amount"]

    def get_queryset(self):
        qs = super().get_queryset().select_related("staff__user", "branch")
        p = self.request.query_params
        if p.get("date_from"):
            qs = qs.filter(date__gte=p["date_from"])
        if p.get("date_to"):
            qs = qs.filter(date__lte=p["date_to"])
        return qs

    def perform_create(self, serializer):
        obj = serializer.save(workshop=self.workshop, created_by=self.request.user)
        log_action(self.request.user, "workshop.expense_created", obj, {"amount": obj.amount, "category": obj.category})

    def perform_update(self, serializer):
        before = {"amount": serializer.instance.amount, "category": serializer.instance.category}
        obj = serializer.save()
        log_action(self.request.user, "workshop.expense_updated", obj, {"before": before, "after": {"amount": obj.amount, "category": obj.category}})

    def perform_destroy(self, instance):
        log_action(self.request.user, "workshop.expense_deleted", instance, {"amount": instance.amount})
        instance.delete()


class DashboardView(WorkshopContextMixin, APIView):
    permission_classes = [IsActiveAccount]

    def get(self, request):
        from apps.analytics.services import workshop_dashboard

        return Response(workshop_dashboard(self.workshop))


class FinancialReportView(WorkshopContextMixin, APIView):
    permission_classes = [IsActiveAccount]
    workshop_permission = "finance.view"

    def get(self, request):
        from apps.analytics.services import workshop_financials

        p = request.query_params
        return Response(workshop_financials(self.workshop, parse_date(p.get("date_from", "") or "") or None, parse_date(p.get("date_to", "") or "") or None,
                                            p.get("branch"), p.get("staff")))


class CustomersView(WorkshopContextMixin, APIView):
    """Customers who granted (or have) access through appointments/repairs."""

    permission_classes = [IsActiveAccount]
    workshop_permission = "customers.view"

    def get(self, request):
        from django.db.models import Count, Max, Sum

        from apps.accounts.models import User
        from apps.vehicles.services import workshop_vehicles

        vehicles = workshop_vehicles(self.workshop)
        users = (User.objects.filter(vehicles__in=vehicles).distinct()
                 .annotate(visits=Count("repair_orders", filter=Q(repair_orders__workshop=self.workshop), distinct=True),
                           spent=Sum("repair_orders__total", filter=Q(repair_orders__workshop=self.workshop, repair_orders__status__in=["ready", "delivered"])),
                           last_visit=Max("repair_orders__created_at", filter=Q(repair_orders__workshop=self.workshop))))
        q = request.query_params.get("q")
        if q:
            users = users.filter(Q(first_name__icontains=q) | Q(last_name__icontains=q) | Q(phone__icontains=q))
        data = [{"id": u.id, "full_name": u.full_name, "phone": u.phone, "visits": u.visits, "spent": u.spent or 0, "last_visit": u.last_visit,
                 "vehicles": [{"id": v.id, "name": v.display_name, "plate": v.plate, "mileage": v.current_mileage} for v in vehicles if v.owner_id == u.id]}
                for u in users.order_by("-last_visit")[:200]]
        return Response(data)


class CustomerVehicleView(WorkshopContextMixin, APIView):
    permission_classes = [IsActiveAccount]
    workshop_permission = "customers.view"

    def get(self, request, vehicle_id):
        from apps.finance.models import Invoice
        from apps.maintenance.serializers import ScheduleSerializer, ServiceRecordSerializer
        from apps.vehicles.serializers import VehiclePartSerializer, VehicleSerializer
        from apps.vehicles.services import workshop_vehicles
        from apps.warranties.models import Warranty

        vehicle = get_object_or_404(workshop_vehicles(self.workshop), pk=vehicle_id)
        from apps.maintenance.services import recompute_vehicle_schedules

        schedules = recompute_vehicle_schedules(vehicle)
        records = vehicle.service_records.select_related("category").prefetch_related("items")
        return Response({
            "vehicle": VehicleSerializer(vehicle, context={"request": request}).data,
            "owner": {"id": vehicle.owner_id, "full_name": vehicle.owner.full_name, "phone": vehicle.owner.phone},
            "schedules": ScheduleSerializer(schedules, many=True, context={"vehicle": vehicle}).data,
            "records": ServiceRecordSerializer(records, many=True, context={"hide_private": True}).data,
            "repairs": list(vehicle.repair_orders.filter(workshop=self.workshop).values("id", "number", "status", "total", "created_at")),
            "invoices": list(Invoice.objects.filter(issuer_workshop=self.workshop, repair_order__vehicle=vehicle).values("id", "number", "total", "status", "created_at")),
            "warranties": list(Warranty.objects.filter(vehicle=vehicle).values("id", "number", "covered_item", "expires_on", "status")),
            "parts": VehiclePartSerializer(vehicle.parts.all(), many=True).data,
            "parts_used": list(vehicle.repair_orders.filter(workshop=self.workshop).values(
                name=F("items__description")).exclude(name=None).distinct()[:50]),
        })


class WalkInCustomerView(WorkshopContextMixin, APIView):
    """
    Step 1 of walk-in registration: send a consent code to the customer's phone.

    The response is identical whether or not the number is registered, so the endpoint
    cannot be used to discover users or read their data. Nothing is revealed and no access
    is granted until the customer (who is physically present) reads the code to the workshop.
    """

    permission_classes = [IsActiveAccount]
    workshop_permission = "appointments.manage"
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "consent"

    def post(self, request):
        from django.conf import settings as dj

        from apps.accounts.models import OTPCode
        from apps.accounts.services import request_otp
        from apps.workshops.services import require_verified
        from common.validators import normalize_phone

        require_verified(self.workshop)
        try:
            phone = normalize_phone(request.data.get("phone", ""))
        except Exception as exc:
            raise ValidationError({"phone": "شماره موبایل نامعتبر است."}) from exc
        name = self.workshop.name[:40]
        _, code = request_otp(phone, OTPCode.Purpose.CONSENT,
                              message=f"{name} درخواست دسترسی به سوابق خودروی شما در CARS را دارد.\nکد تأیید: {{code}}\nفقط اگر حضوری در تعمیرگاه هستید این کد را اعلام کنید.")
        log_action(request.user, "workshop.consent_requested", self.workshop, {"phone": phone[:4] + "***" + phone[-4:]})
        data = {"detail": "کد تأیید به موبایل مشتری ارسال شد.", "expires_in": dj.OTP_TTL_SECONDS}
        if dj.OTP_DEBUG_RETURN:
            data["debug_code"] = code
        return Response(data, status=status.HTTP_202_ACCEPTED)


class WalkInVerifyView(WorkshopContextMixin, APIView):
    """Step 2: the customer's consent code unlocks their vehicles for this workshop (90 days)."""

    permission_classes = [IsActiveAccount]
    workshop_permission = "appointments.manage"
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "consent"

    def post(self, request):
        from apps.accounts.models import OTPCode, User
        from apps.accounts.services import verify_otp
        from apps.vehicles.models import Vehicle, VehicleBrand, VehicleModel
        from apps.vehicles.services import grant_access
        from apps.workshops.services import require_verified
        from common.permissions import Roles
        from common.validators import normalize_phone

        require_verified(self.workshop)
        d = request.data
        try:
            phone = normalize_phone(d.get("phone", ""))
        except Exception as exc:
            raise ValidationError({"phone": "شماره موبایل نامعتبر است."}) from exc
        verify_otp(phone, OTPCode.Purpose.CONSENT, d.get("code", ""))  # 5 attempts, then the code is locked
        user = User.objects.filter(phone=phone).first()
        created = user is None
        if created:
            user = User.objects.create_user(phone=phone, first_name=d.get("first_name", ""), last_name=d.get("last_name", ""), phone_verified=True)
        user.add_role(Roles.CUSTOMER)
        vehicle = None
        if d.get("brand") and d.get("model"):
            brand = get_object_or_404(VehicleBrand, pk=d["brand"])
            model = get_object_or_404(VehicleModel, pk=d["model"], brand=brand)
            mileage = int(d.get("mileage") or 0)
            vehicle = Vehicle.objects.create(owner=user, brand=brand, model=model, year=int(d.get("year") or 1400), plate=d.get("plate", ""),
                                             current_mileage=mileage, initial_mileage=mileage)
        for v in user.vehicles.all():
            grant_access(v, self.workshop, user, days=90)
        log_action(request.user, "workshop.walkin_consented", user, {"created": created, "workshop": self.workshop.pk})
        from apps.notifications.services import notify

        notify(user, "system", "دسترسی تعمیرگاه", f"{self.workshop.name} با تأیید شما به سوابق خودروهایتان دسترسی ۹۰ روزه گرفت. از بخش خودروها می‌توانید آن را لغو کنید.",
               url="/customer/vehicles")
        return Response({"customer": {"id": user.id, "full_name": user.full_name, "phone": user.phone, "created": created},
                         "vehicles": [{"id": v.id, "name": v.display_name, "plate": v.plate, "mileage": v.current_mileage} for v in user.vehicles.all()],
                         "vehicle_id": vehicle.id if vehicle else None}, status=status.HTTP_201_CREATED)
