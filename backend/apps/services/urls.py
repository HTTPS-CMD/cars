from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("categories", views.ServiceCategoryViewSet, basename="service-category")
router.register("", views.ServiceViewSet, basename="service")
urlpatterns = router.urls
