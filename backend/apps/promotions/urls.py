from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("coupons", views.CouponViewSet, basename="coupon")
router.register("campaigns", views.CampaignViewSet, basename="campaign")
urlpatterns = [
    path("coupons/check/", views.CouponCheckView.as_view()),
    path("offers/", views.PublicOffersView.as_view()),
    path("loyalty/", views.LoyaltyView.as_view()),
] + router.urls
