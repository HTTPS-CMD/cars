import threading

from django.conf import settings

_local = threading.local()


def get_current_request():
    return getattr(_local, "request", None)


def get_client_ip(request) -> str | None:
    """
    Client IP that cannot be spoofed by the caller.

    X-Forwarded-For is only trusted for the number of reverse proxies we actually run
    (settings.TRUSTED_PROXY_COUNT). Each proxy appends the address it saw, so the real
    client is the entry `count` positions from the right; anything to the left of it was
    written by the client and is ignored.
    """
    if request is None:
        return None
    from django.conf import settings

    count = getattr(settings, "TRUSTED_PROXY_COUNT", 0)
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR")
    if count and forwarded:
        parts = [p.strip() for p in forwarded.split(",") if p.strip()]
        if len(parts) >= count:
            return parts[-count]
    return request.META.get("REMOTE_ADDR")


class RequestContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        _local.request = request
        try:
            return self.get_response(request)
        finally:
            _local.request = None


class ApiSecurityHeadersMiddleware:
    """Hardening headers for JSON API responses.

    - `no-store` so tokens/PII in authenticated responses never land in shared or browser caches;
    - a deny-everything CSP, since an API response must never be rendered as a document (the interactive docs are exempt).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        path = request.path
        admin_prefix = "/" + settings.DJANGO_ADMIN_URL if settings.DJANGO_ADMIN_ENABLED else None
        if admin_prefix and path.startswith(admin_prefix):
            # Django admin is an HTML app (may live under /api/): own-origin assets only, never framed, never cached.
            response.setdefault("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                                           "script-src 'self'; frame-ancestors 'none'; form-action 'self'; base-uri 'self'")
            response.setdefault("Cache-Control", "no-store")
            return response
        if path.startswith("/api/") and not path.startswith(("/api/docs", "/api/schema")):
            if "Cache-Control" not in response and (request.META.get("HTTP_AUTHORIZATION") or request.method != "GET"):
                response["Cache-Control"] = "no-store"
            response.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
            response.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        return response
