from rest_framework.routers import DefaultRouter

from .views import ClaimViewSet, WarrantyViewSet

router = DefaultRouter()
router.register("claims", ClaimViewSet, basename="warranty-claim")
router.register("", WarrantyViewSet, basename="warranty")
urlpatterns = router.urls
