"""API smoke test: python manage.py shell < deploy/ops/smoke_api.py
Hits public and admin endpoints as the first admin user and prints any non-2xx/3xx status (read-only GET requests)."""
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

host = "localhost"
anon = APIClient()
admin = APIClient()
admin.force_authenticate(get_user_model().objects.filter(roles__role="admin").first())

PUBLIC = ["/health/", "/api/v1/meta/", "/api/v1/meta/stats/", "/api/v1/meta/featured-reviews/", "/api/v1/workshops/", "/api/v1/marketplace/products/",
          "/api/v1/suppliers/", "/api/v1/services/categories/", "/api/v1/vehicles/brands/", "/api/v1/auth/me/"]
ADMIN = ["/api/v1/auth/me/", "/api/v1/notifications/", "/api/v1/notifications/unread-count/", "/api/v1/admin/dashboard/", "/api/v1/admin/reports/", "/api/v1/admin/settings/"]
for name in ("users", "workshops", "suppliers", "products", "compatibilities", "orders", "appointments", "repairs", "rfqs", "payments", "refunds", "commissions",
             "settlements", "wallets", "plans", "subscriptions", "tickets", "disputes", "reviews", "templates", "sms-logs", "audit-logs"):
    ADMIN.append(f"/api/v1/admin/{name}/")
ME = ["/api/v1/workshops/me/dashboard/", "/api/v1/suppliers/me/dashboard/", "/api/v1/customers/me/", "/api/v1/vehicles/"]

bad = 0
for label, client, paths in (("public", anon, PUBLIC), ("admin", admin, ADMIN), ("admin-as-role", admin, ME)):
    for p in paths:
        r = client.get(p, HTTP_HOST=host)
        flag = "" if r.status_code < 400 else "  <-- " + str(getattr(r, "data", ""))[:110]
        if r.status_code >= 400:
            bad += 1
        print(f"{label:13} {r.status_code} {p}{flag}")
print("non-OK:", bad)
