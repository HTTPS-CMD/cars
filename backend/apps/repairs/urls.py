from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("workshop", views.WorkshopRepairViewSet, basename="workshop-repair")
router.register("", views.CustomerRepairViewSet, basename="repair")
urlpatterns = router.urls
