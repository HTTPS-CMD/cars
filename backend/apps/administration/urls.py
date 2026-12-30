from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("users", views.AdminUserViewSet, basename="admin-user")
router.register("workshops", views.AdminWorkshopViewSet, basename="admin-workshop")
router.register("suppliers", views.AdminSupplierViewSet, basename="admin-supplier")
router.register("products", views.AdminProductViewSet, basename="admin-product")
router.register("compatibilities", views.AdminCompatibilityViewSet, basename="admin-compat")
router.register("orders", views.AdminOrderViewSet, basename="admin-order")
router.register("appointments", views.AdminAppointmentViewSet, basename="admin-appointment")
router.register("repairs", views.AdminRepairViewSet, basename="admin-repair")
router.register("rfqs", views.AdminRFQViewSet, basename="admin-rfq")
router.register("payments", views.AdminPaymentViewSet, basename="admin-payment")
router.register("refunds", views.AdminRefundViewSet, basename="admin-refund")
router.register("commissions", views.AdminCommissionViewSet, basename="admin-commission")
router.register("settlements", views.AdminSettlementViewSet, basename="admin-settlement")
router.register("wallets", views.AdminWalletViewSet, basename="admin-wallet")
router.register("plans", views.AdminPlanViewSet, basename="admin-plan")
router.register("subscriptions", views.AdminSubscriptionViewSet, basename="admin-subscription")
router.register("tickets", views.AdminTicketViewSet, basename="admin-ticket")
router.register("disputes", views.AdminDisputeViewSet, basename="admin-dispute")
router.register("reviews", views.AdminReviewViewSet, basename="admin-review")
router.register("templates", views.AdminTemplateViewSet, basename="admin-template")
router.register("sms-logs", views.AdminSMSLogViewSet, basename="admin-sms")
router.register("audit-logs", views.AuditLogViewSet, basename="admin-audit")

urlpatterns = [
    path("dashboard/", views.DashboardView.as_view()),
    path("reports/", views.ReportView.as_view()),
    path("settings/", views.SettingsView.as_view()),
    path("settings/test-sms/", views.TestSMSView.as_view()),
    path("settings/test-email/", views.TestEmailView.as_view()),
    path("demo/", views.DemoDataView.as_view()),
    path("cache/clear/", views.ClearCacheView.as_view()),
    path("broadcast/", views.BroadcastView.as_view()),
] + router.urls
