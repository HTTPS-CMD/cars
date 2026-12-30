import logging

from django.core.exceptions import PermissionDenied as DjangoPermissionDenied
from django.core.exceptions import ValidationError as DjangoValidationError
from django.http import Http404
from rest_framework import exceptions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger("cars")


class BusinessError(exceptions.APIException):
    """Raised by service layer when a business rule is violated."""

    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = "عملیات مجاز نیست."
    default_code = "business_error"

    def __init__(self, detail=None, code=None, status_code=None):
        super().__init__(detail=detail, code=code)
        if status_code:
            self.status_code = status_code
        self.error_code = code or self.default_code


class ConflictError(BusinessError):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"


PERSIAN_MESSAGES = {
    "not_authenticated": "برای دسترسی باید وارد حساب کاربری شوید.",
    "authentication_failed": "احراز هویت ناموفق بود.",
    "permission_denied": "شما اجازه انجام این عملیات را ندارید.",
    "not_found": "مورد درخواستی یافت نشد.",
    "throttled": "تعداد درخواست‌ها بیش از حد مجاز است. لطفاً کمی بعد تلاش کنید.",
    "method_not_allowed": "این متد مجاز نیست.",
    "token_not_valid": "نشست شما منقضی شده است. دوباره وارد شوید.",
}


def api_exception_handler(exc, context):
    if isinstance(exc, DjangoValidationError):
        exc = exceptions.ValidationError(exc.message_dict if hasattr(exc, "message_dict") else exc.messages)
    elif isinstance(exc, Http404):
        exc = exceptions.NotFound()
    elif isinstance(exc, DjangoPermissionDenied):
        exc = exceptions.PermissionDenied(str(exc) or None)

    response = exception_handler(exc, context)
    if response is None:
        logger.exception("Unhandled API error", exc_info=exc)
        return Response(
            {"error": {"code": "server_error", "message": "خطای داخلی سرور رخ داد.", "details": None}},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )

    code = getattr(exc, "error_code", None)
    if not code:
        codes = exc.get_codes() if hasattr(exc, "get_codes") else None
        code = codes if isinstance(codes, str) else ("validation_error" if isinstance(exc, exceptions.ValidationError) else "error")
    if isinstance(exc, exceptions.ValidationError):
        details = response.data
        message = "اطلاعات ارسالی معتبر نیست."
        if isinstance(details, list) and details:
            message = str(details[0])
        elif isinstance(details, dict):
            nf = details.get("non_field_errors") or details.get("detail")
            if nf:
                message = str(nf[0] if isinstance(nf, list) else nf)
    else:
        details = None
        detail = response.data.get("detail") if isinstance(response.data, dict) else response.data
        message = PERSIAN_MESSAGES.get(code if isinstance(code, str) else "", None) or str(detail)
        # A permission error raised with its own explanatory text (e.g. "no workshop registered for this account") keeps that text.
        if isinstance(exc, exceptions.PermissionDenied) and str(detail) != str(exceptions.PermissionDenied.default_detail):
            message = str(detail)
        if isinstance(response.data, dict) and response.data.get("code") == "token_not_valid":
            code, message = "token_not_valid", PERSIAN_MESSAGES["token_not_valid"]
    response.data = {"error": {"code": code, "message": message, "details": details}}
    return response
