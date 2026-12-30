from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

panel = DefaultRouter()
panel.register("warehouses", views.WarehouseViewSet, basename="sp-warehouse")
panel.register("staff", views.StaffViewSet, basename="sp-staff")
panel.register("customers", views.CustomerViewSet, basename="sp-customer")
panel.register("documents", views.DocumentViewSet, basename="sp-document")
panel.register("photos", views.PhotoViewSet, basename="sp-photo")

public = DefaultRouter()
public.register("", views.PublicSupplierViewSet, basename="supplier")

urlpatterns = [
    path("me/", views.MySupplierView.as_view()),
    path("me/dashboard/", views.DashboardView.as_view()),
    path("me/financials/", views.FinancialsView.as_view()),
    path("me/permissions/", views.PermissionsView.as_view()),
    path("me/accounting-export/", views.AccountingExportView.as_view()),
    path("me/", include(panel.urls)),
] + public.urls
