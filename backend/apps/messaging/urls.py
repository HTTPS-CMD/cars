from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import ConversationViewSet

router = DefaultRouter()
router.register("", ConversationViewSet, basename="conversation")
urlpatterns = [path("start/", ConversationViewSet.as_view({"post": "create"}))] + router.urls
