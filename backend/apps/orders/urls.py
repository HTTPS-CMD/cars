from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("supplier/returns", views.SupplierReturnViewSet, basename="supplier-return")
router.register("supplier", views.SupplierOrderViewSet, basename="supplier-order")
router.register("returns", views.BuyerReturnViewSet, basename="buyer-return")
router.register("", views.BuyerOrderViewSet, basename="order")

urlpatterns = [
    path("cart/", views.CartView.as_view()),
    path("cart/items/<int:item_id>/", views.CartItemView.as_view()),
    path("checkout/", views.CheckoutView.as_view()),
] + router.urls
