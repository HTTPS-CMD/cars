from django.conf import settings
from django.contrib import admin
from django.urls import include, path
from django.views.static import serve
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from common.runtime_config import rc
from common.views import PrivateFileView, health


@api_view(["GET"])
@permission_classes([AllowAny])
def meta(request):
    """Public runtime configuration for clients (no secrets)."""
    from apps.administration.services import get_setting

    return Response({
        "platform_name": get_setting("platform_name"), "support_phone": get_setting("support_phone"), "currency": "تومان",
        "brand_primary_color": get_setting("brand_primary_color"), "map_provider": get_setting("map_provider"), "payment_provider": get_setting("payment_provider"),
        "sandbox_payments": bool(rc("payment_sandbox_allowed")), "environment": settings.ENVIRONMENT, "otp_ttl": settings.OTP_TTL_SECONDS,
    })


@api_view(["GET"])
@permission_classes([AllowAny])
def public_stats(request):
    """Live platform counters for the public website (aggregate, non-personal)."""
    from django.db.models import Avg

    from apps.catalog.models import Product
    from apps.reviews.models import Review
    from apps.suppliers.models import SupplierProfile
    from apps.vehicles.models import Vehicle
    from apps.workshops.models import Workshop

    return Response({
        "workshops": Workshop.objects.filter(verification_status="approved").count(),
        "suppliers": SupplierProfile.objects.filter(verification_status="approved").count(),
        "products": Product.objects.filter(status="active", supplier__verification_status="approved").count(),
        "vehicles": Vehicle.objects.count(),
        "avg_rating": round(Review.objects.filter(status="published").aggregate(a=Avg("rating"))["a"] or 0, 1),
    })


@api_view(["GET"])
@permission_classes([AllowAny])
def featured_reviews(request):
    from apps.reviews.models import Review

    rows = Review.objects.filter(status="published", rating__gte=4).exclude(comment="").select_related("author", "workshop", "supplier")[:6]
    return Response([{"id": r.id, "rating": r.rating, "comment": r.comment, "author": (r.author.first_name or "کاربر") + (f" {r.author.last_name[:1]}." if r.author.last_name else ""),
                      "target": r.workshop.name if r.workshop_id else (r.supplier.company_name if r.supplier_id else ""), "created_at": r.created_at} for r in rows])


api_v1 = [
    path("meta/", meta),
    path("meta/stats/", public_stats),
    path("meta/featured-reviews/", featured_reviews),
    path("files/", PrivateFileView.as_view()),
    path("auth/", include("apps.accounts.urls")),
    path("customers/", include("apps.customers.urls")),
    path("vehicles/", include("apps.vehicles.urls")),
    path("maintenance/", include("apps.maintenance.urls")),
    path("services/", include("apps.services.urls")),
    path("workshops/", include("apps.workshops.urls")),
    path("mechanics/", include("apps.workshops.urls")),
    path("appointments/", include("apps.appointments.urls")),
    path("repairs/", include("apps.repairs.urls")),
    path("suppliers/", include("apps.suppliers.urls")),
    path("products/", include("apps.catalog.urls")),
    path("inventory/", include("apps.inventory.urls")),
    path("rfqs/", include("apps.procurement.urls")),
    path("orders/", include("apps.orders.urls")),
    path("finance/", include("apps.finance.urls")),
    path("subscriptions/", include("apps.subscriptions.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("messages/", include("apps.messaging.urls")),
    path("reviews/", include("apps.reviews.urls")),
    path("warranties/", include("apps.warranties.urls")),
    path("promotions/", include("apps.promotions.urls")),
    path("support/", include("apps.support.urls")),
    path("search/", include("apps.search.urls")),
    path("admin/", include("apps.administration.urls")),
]

urlpatterns = [
    path("health/", health),
    path("api/v1/", include(api_v1)),

]
if settings.API_DOCS_ENABLED:
    urlpatterns += [
        path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
        path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger"),
    ]
if settings.DJANGO_ADMIN_ENABLED:
    urlpatterns += [path(settings.DJANGO_ADMIN_URL, admin.site.urls)]

if settings.DEBUG:
    # Public media only; private/ files are served exclusively through signed URLs.
    urlpatterns += [path("media/<path:path>", lambda r, path: serve(r, path, document_root=settings.MEDIA_ROOT) if not path.startswith("private/")
                         else __import__("django.http", fromlist=["HttpResponseNotFound"]).HttpResponseNotFound())]
