from django.urls import path, re_path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("invoices/workshop", views.WorkshopInvoiceViewSet, basename="workshop-invoice")
router.register("invoices/supplier", views.SupplierInvoiceViewSet, basename="supplier-invoice")
router.register("invoices", views.CustomerInvoiceViewSet, basename="invoice")
router.register("payments", views.PaymentViewSet, basename="payment")
router.register("refunds", views.RefundViewSet, basename="refund")

urlpatterns = [
    path("payments/verify/", views.PaymentVerifyView.as_view()),
    path("wallet/", views.WalletView.as_view()),
    re_path(r"^wallet/(?P<kind>workshop|supplier)/$", views.BusinessWalletView.as_view()),
] + router.urls
