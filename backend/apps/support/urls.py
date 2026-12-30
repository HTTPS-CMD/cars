from rest_framework.routers import DefaultRouter

from .views import DisputeViewSet, TicketViewSet

router = DefaultRouter()
router.register("tickets", TicketViewSet, basename="ticket")
router.register("disputes", DisputeViewSet, basename="dispute")
urlpatterns = router.urls
