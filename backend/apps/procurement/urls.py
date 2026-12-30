from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("purchase-requests", views.PurchaseRequestViewSet, basename="purchase-request")
router.register("supplier/quotations", views.SupplierQuotationViewSet, basename="supplier-quotation")
router.register("supplier", views.SupplierRFQViewSet, basename="supplier-rfq")
router.register("", views.WorkshopRFQViewSet, basename="rfq")
urlpatterns = router.urls
