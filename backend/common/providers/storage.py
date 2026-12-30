"""Secure attachment access via short-lived signed URLs.

Files are stored by the configured Django storage backend (local filesystem in development,
any S3-compatible backend in production through STORAGE_BACKEND). Private files are never
linked directly; they are served by `PrivateFileView` after validating a signed token.
"""
from django.conf import settings
from django.core import signing

SALT = "cars.private-file"


def signed_file_url(file_field, max_age: int = 600) -> str | None:
    if not file_field:
        return None
    token = signing.dumps({"n": file_field.name}, salt=SALT)
    return f"/api/v1/files/?token={token}"


def resolve_signed_token(token: str, max_age: int = 600) -> str:
    data = signing.loads(token, salt=SALT, max_age=max_age)
    return data["n"]


def public_media_url(file_field) -> str | None:
    if not file_field:
        return None
    return settings.MEDIA_URL + file_field.name
