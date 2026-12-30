from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

panel = DefaultRouter()
panel.register("branches", views.BranchViewSet, basename="ws-branch")
panel.register("holidays", views.HolidayViewSet, basename="ws-holiday")
panel.register("blocked-slots", views.BlockedSlotViewSet, basename="ws-blocked")
panel.register("services", views.OfferingViewSet, basename="ws-offering")
panel.register("staff", views.StaffViewSet, basename="ws-staff")
panel.register("shifts", views.ShiftViewSet, basename="ws-shift")
panel.register("photos", views.PhotoViewSet, basename="ws-photo")
panel.register("documents", views.DocumentViewSet, basename="ws-document")
panel.register("expenses", views.ExpenseViewSet, basename="ws-expense")

public = DefaultRouter()
public.register("", views.PublicWorkshopViewSet, basename="workshop")

urlpatterns = [
    path("me/", views.MyWorkshopView.as_view()),
    path("me/permissions/", views.PermissionsCatalogView.as_view()),
    path("me/dashboard/", views.DashboardView.as_view()),
    path("me/financials/", views.FinancialReportView.as_view()),
    path("me/customers/", views.CustomersView.as_view()),
    path("me/customers/walk-in/", views.WalkInCustomerView.as_view()),
    path("me/customers/walk-in/verify/", views.WalkInVerifyView.as_view()),
    path("me/vehicles/<int:vehicle_id>/", views.CustomerVehicleView.as_view()),
] + [path("me/", include(panel.urls))] + public.urls
