import mimetypes

from django.core import signing
from django.core.files.storage import default_storage
from django.db import connection
from django.http import FileResponse, Http404, JsonResponse
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from .providers.storage import resolve_signed_token


class PrivateFileView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        try:
            name = resolve_signed_token(request.GET.get("token", ""))
        except signing.BadSignature as exc:
            raise Http404 from exc
        if ".." in name or not default_storage.exists(name):
            raise Http404
        content_type = mimetypes.guess_type(name)[0] or "application/octet-stream"
        resp = FileResponse(default_storage.open(name, "rb"), content_type=content_type)
        resp["Cache-Control"] = "private, max-age=300"
        resp["X-Content-Type-Options"] = "nosniff"
        return resp


def health(request):
    status = {"status": "ok", "database": "ok", "cache": "ok"}
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1")
    except Exception:
        status["database"] = "error"
        status["status"] = "degraded"
    try:
        from django.core.cache import cache

        cache.set("health", 1, 5)
    except Exception:
        status["cache"] = "error"
    return JsonResponse(status, status=200 if status["database"] == "ok" else 503)
