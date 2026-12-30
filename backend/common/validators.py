import re

from django.conf import settings
from django.core.exceptions import ValidationError

PERSIAN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
PHONE_RE = re.compile(r"^09\d{9}$")


def normalize_digits(value: str) -> str:
    return (value or "").translate(PERSIAN_DIGITS)


def normalize_phone(value: str) -> str:
    """Normalise Iranian mobile numbers to 09XXXXXXXXX."""
    v = re.sub(r"[\s\-()]", "", normalize_digits(value or ""))
    if v.startswith("+98"):
        v = "0" + v[3:]
    elif v.startswith("0098"):
        v = "0" + v[4:]
    elif v.startswith("98") and len(v) == 12:
        v = "0" + v[2:]
    elif v.startswith("9") and len(v) == 10:
        v = "0" + v
    if not PHONE_RE.match(v):
        raise ValidationError("شماره موبایل معتبر نیست. نمونه صحیح: ۰۹۱۲۱۲۳۴۵۶۷")
    return v


def mask_phone(phone: str) -> str:
    if not phone or len(phone) < 7:
        return phone or ""
    return f"{phone[:4]}***{phone[-4:]}"


def mask_identifier(value: str, visible: int = 4) -> str:
    if not value:
        return ""
    if len(value) <= visible:
        return "*" * len(value)
    return "*" * (len(value) - visible) + value[-visible:]


ALLOWED_IMAGE_SIGNATURES = {
    b"\xff\xd8\xff": "image/jpeg",
    b"\x89PNG\r\n\x1a\n": "image/png",
    b"RIFF": "image/webp",
}
PDF_SIGNATURE = b"%PDF"


def sniff_mime(fileobj) -> str | None:
    pos = fileobj.tell() if hasattr(fileobj, "tell") else 0
    head = fileobj.read(16)
    try:
        fileobj.seek(pos)
    except Exception:  # pragma: no cover
        pass
    for sig, mime in ALLOWED_IMAGE_SIGNATURES.items():
        if head.startswith(sig):
            if mime == "image/webp" and head[8:12] != b"WEBP":
                continue
            return mime
    if head.startswith(PDF_SIGNATURE):
        return "application/pdf"
    return None


def validate_upload(fileobj, allowed=("image/jpeg", "image/png", "image/webp", "application/pdf")):
    size = getattr(fileobj, "size", None)
    if size is not None and size > settings.UPLOAD_MAX_SIZE_BYTES:
        raise ValidationError(f"حجم فایل بیش از حد مجاز ({settings.UPLOAD_MAX_SIZE_BYTES // (1024 * 1024)} مگابایت) است.")
    mime = sniff_mime(fileobj)
    if mime not in allowed:
        raise ValidationError("نوع فایل مجاز نیست. فقط تصاویر JPG/PNG/WEBP و PDF پذیرفته می‌شوند.")
    return fileobj


def validate_image_upload(fileobj):
    return validate_upload(fileobj, allowed=("image/jpeg", "image/png", "image/webp"))
