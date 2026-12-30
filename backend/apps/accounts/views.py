import secrets

from django.conf import settings
from django.core.cache import cache
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from common.audit import log_action
from common.exceptions import BusinessError

from . import mfa, services
from . import serializers as s
from .models import LoginHistory, User


def auth_payload(user):
    return {**services.issue_tokens(user), "user": s.UserSerializer(user).data}


def login_response(user):
    """Tokens for ordinary accounts; for staff, a second-factor challenge instead (no tokens until it is passed)."""
    return Response(mfa.challenge(user) or auth_payload(user))


class OTPRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "otp"

    def post(self, request):
        ser = s.OTPRequestSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        otp, code = services.request_otp(**ser.validated_data)
        data = {"detail": "کد تأیید ارسال شد.", "expires_in": settings.OTP_TTL_SECONDS}
        if settings.OTP_DEBUG_RETURN:
            data["debug_code"] = code  # development only
        return Response(data, status=status.HTTP_201_CREATED)


class RegisterView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        ser = s.RegisterSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = services.register_user(**ser.validated_data)
        services.record_login(user, user.phone, "register", True)
        return Response(auth_payload(user), status=status.HTTP_201_CREATED)


class PasswordLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        ser = s.PasswordLoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = services.login_with_password(**ser.validated_data)
        return login_response(user)


class OTPLoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        ser = s.OTPLoginSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = services.login_with_otp(**ser.validated_data)
        return login_response(user)


class PasswordResetView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        ser = s.PasswordResetSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        services.reset_password(**ser.validated_data)
        return Response({"detail": "رمز عبور با موفقیت تغییر کرد. اکنون وارد شوید."})


class LogoutView(APIView):
    """Blacklists a refresh token. The refresh token is itself the credential, so this works even after the access token expired
    (the BFF calls it with only the httpOnly cookie)."""

    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"
    authentication_classes: list = []

    def post(self, request):
        ser = s.LogoutSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            token = RefreshToken(ser.validated_data["refresh"])
            user = User.objects.filter(pk=token.get("user_id")).first()
            token.blacklist()
            if user:
                log_action(user, "account.logout", user)
        except TokenError:
            pass  # already invalid/blacklisted: the goal (an unusable token) is met
        return Response({"detail": "با موفقیت خارج شدید."})


class MeView(generics.RetrieveUpdateAPIView):
    permission_classes = [IsAuthenticated]

    def get_object(self):
        return self.request.user

    def get_serializer_class(self):
        return s.UserSerializer if self.request.method == "GET" else s.ProfileUpdateSerializer

    def update(self, request, *args, **kwargs):
        super().update(request, *args, **kwargs)
        log_action(request.user, "account.profile_updated", request.user, {"fields": list(request.data.keys())})
        return Response(s.UserSerializer(request.user).data)


class ChangePasswordView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        ser = s.ChangePasswordSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        request.user.set_password(ser.validated_data["new_password"])
        request.user.save(update_fields=["password"])
        log_action(request.user, "account.password_changed", request.user)
        return Response({"detail": "رمز عبور تغییر کرد."})


class LoginHistoryView(generics.ListAPIView):
    serializer_class = s.LoginHistorySerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        return LoginHistory.objects.filter(user=self.request.user)


class WSTicketView(APIView):
    """Short-lived, single-use ticket for opening a WebSocket, so the JWT never appears in a URL (proxy/access logs, history)."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "ws_ticket"

    def post(self, request):
        ticket = secrets.token_urlsafe(24)
        cache.set(f"wsticket:{ticket}", request.user.pk, timeout=settings.WS_TICKET_TTL_SECONDS)
        return Response({"ticket": ticket, "expires_in": settings.WS_TICKET_TTL_SECONDS})


class _MFABase(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "mfa"
    authentication_classes: list = []


class MFAVerifyView(_MFABase):
    """Second step of login for enrolled staff: a TOTP code (or a one-time recovery code) turns the mfa_token into real tokens."""

    def post(self, request):
        ser = s.MFACodeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = mfa.read_token(ser.validated_data["mfa_token"], ("verify",))
        used = mfa.verify_login(user, ser.validated_data["code"])
        services.ensure_can_login(user)
        services.record_login(user, user.phone, "mfa", True)
        if used == "recovery":
            log_action(user, "account.mfa_recovery_code_used", user)
        return Response(auth_payload(user))


class MFASetupView(_MFABase):
    """Staff without an authenticator must enrol one before receiving tokens. Returns the secret + otpauth URI (shown once)."""

    def post(self, request):
        ser = s.MFATokenSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = mfa.read_token(ser.validated_data["mfa_token"], ("setup",))
        return Response(mfa.start_setup(user))


class MFAConfirmView(_MFABase):
    def post(self, request):
        ser = s.MFACodeSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        user = mfa.read_token(ser.validated_data["mfa_token"], ("setup",))
        lockout_scope = str(user.pk)
        from common import lockout

        lockout.assert_not_locked("mfa", lockout_scope)
        try:
            codes = mfa.confirm_setup(user, ser.validated_data["code"])
        except BusinessError as exc:
            if exc.error_code == "mfa_invalid_code":
                lockout.register_failure("mfa", lockout_scope)
            raise
        services.ensure_can_login(user)
        services.record_login(user, user.phone, "mfa", True)
        log_action(user, "account.mfa_enabled", user)
        return Response({**auth_payload(user), "recovery_codes": codes}, status=status.HTTP_201_CREATED)


class MFAStatusView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        device = mfa.get_device(request.user)
        return Response({"required": mfa.required_for(request.user), "enabled": bool(device and device.is_confirmed),
                         "recovery_codes_left": len(device.recovery_hashes) if device and device.is_confirmed else 0})


class MFARecoveryCodesView(APIView):
    """Regenerates the recovery codes (the old ones stop working). Needs a current authenticator code."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "mfa"

    def post(self, request):
        codes = mfa.regenerate_recovery_codes(request.user, request.data.get("code", ""))
        log_action(request.user, "account.mfa_recovery_codes_regenerated", request.user)
        return Response({"recovery_codes": codes})


class MFAAwareTokenRefreshView(TokenRefreshView):
    """Refresh is refused for staff who have no authenticator (e.g. the admin role was granted after they logged in):
    the only way forward is a fresh login, which forces enrolment."""

    def post(self, request, *args, **kwargs):
        try:
            uid = RefreshToken(request.data.get("refresh", "")).get("user_id")
        except TokenError:
            uid = None
        user = User.objects.filter(pk=uid).first() if uid else None
        if user and mfa.required_for(user) and not mfa.is_enrolled(user):
            raise InvalidToken("Two-factor authentication must be set up; sign in again.")
        return super().post(request, *args, **kwargs)
