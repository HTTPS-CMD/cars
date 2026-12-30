from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register("categories", views.CategoryViewSet, basename="product-category")
router.register("brands", views.BrandViewSet, basename="product-brand")
router.register("supplier/customer-prices", views.CustomerPriceViewSet, basename="customer-price")
router.register("supplier", views.SupplierProductViewSet, basename="supplier-product")
router.register("my-reports", views.ReportViewSet, basename="product-report")
router.register("", views.MarketplaceViewSet, basename="product")
urlpatterns = router.urls
