from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("supplier/movements", views.SupplierMovementViewSet, basename="stock-movement")
router.register("supplier", views.SupplierInventoryViewSet, basename="supplier-inventory")
router.register("workshop", views.WorkshopStockViewSet, basename="workshop-stock")
urlpatterns = router.urls
