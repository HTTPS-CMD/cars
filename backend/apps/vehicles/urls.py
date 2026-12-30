from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("brands", views.BrandViewSet, basename="vehicle-brand")
router.register("models", views.ModelViewSet, basename="vehicle-model")
router.register("generations", views.GenerationViewSet, basename="vehicle-generation")
router.register("trims", views.TrimViewSet, basename="vehicle-trim")
router.register("engines", views.EngineViewSet, basename="vehicle-engine")
router.register("specifications", views.SpecificationViewSet, basename="vehicle-spec")
router.register("transfers", views.TransferViewSet, basename="vehicle-transfer")
router.register("part-specs", views.PartSpecViewSet, basename="vehicle-part-spec")
router.register("vin-patterns", views.VinPatternViewSet, basename="vin-pattern")
router.register("", views.VehicleViewSet, basename="vehicle")

urlpatterns = [path("shared/<str:token>/", views.SharedVehicleView.as_view())] + router.urls
