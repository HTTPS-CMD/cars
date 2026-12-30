from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers

from common.permissions import Roles
from common.validators import mask_identifier, normalize_phone, validate_image_upload

from .models import LoginHistory, OTPCode, User


class PhoneField(serializers.CharField):
    def to_internal_value(self, data):
        from django.core.exceptions import ValidationError

        try:
            return normalize_phone(super().to_internal_value(data))
        except ValidationError as exc:
            raise serializers.ValidationError(exc.messages[0]) from exc


class UserSerializer(serializers.ModelSerializer):
    roles = serializers.SerializerMethodField()
    full_name = serializers.CharField(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    national_code_masked = serializers.SerializerMethodField()
    workshop = serializers.SerializerMethodField()
    supplier = serializers.SerializerMethodField()
    profile_completed = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id", "phone", "first_name", "last_name", "full_name", "email", "city", "avatar", "status", "status_display",
            "phone_verified", "referral_code", "roles", "national_code_masked", "workshop", "supplier", "profile_completed",
            "date_joined", "last_login",
        ]
        read_only_fields = ["id", "phone", "status", "phone_verified", "referral_code", "date_joined", "last_login", "avatar"]

    def get_roles(self, obj):
        return obj.role_codes

    def get_national_code_masked(self, obj):
        return mask_identifier(obj.national_code, 3)

    def get_workshop(self, obj):
        if not obj.has_role(*Roles.WORKSHOP_ROLES):
            return None
        from apps.workshops.services import get_user_workshop

        ws = get_user_workshop(obj)
        return {"id": ws.id, "name": ws.name, "verification_status": ws.verification_status, "slug": ws.slug} if ws else None

    def get_supplier(self, obj):
        if not obj.has_role(*Roles.SUPPLIER_ROLES):
            return None
        from apps.suppliers.services import get_user_supplier

        sp = get_user_supplier(obj)
        return {"id": sp.id, "name": sp.company_name, "verification_status": sp.verification_status, "slug": sp.slug} if sp else None


class ProfileUpdateSerializer(serializers.ModelSerializer):
    avatar = serializers.ImageField(required=False, allow_null=True, validators=[validate_image_upload])

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "city", "national_code", "avatar"]
        extra_kwargs = {"national_code": {"write_only": True}}

    def validate_national_code(self, value):
        if value and (not value.isdigit() or len(value) != 10):
            raise serializers.ValidationError("کد ملی باید ۱۰ رقم باشد.")
        return value


class OTPRequestSerializer(serializers.Serializer):
    phone = PhoneField()
    purpose = serializers.ChoiceField(choices=OTPCode.Purpose.choices)


class RegisterSerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.CharField(max_length=8)
    first_name = serializers.CharField(max_length=80)
    last_name = serializers.CharField(max_length=80)
    account_type = serializers.ChoiceField(choices=[(r, r) for r in Roles.SELF_REGISTERABLE])
    password = serializers.CharField(required=False, allow_blank=True, write_only=True, min_length=8)
    business_name = serializers.CharField(required=False, allow_blank=True, max_length=150)
    city = serializers.CharField(required=False, allow_blank=True, max_length=80)
    referral_code = serializers.CharField(required=False, allow_blank=True, max_length=12)


class PasswordLoginSerializer(serializers.Serializer):
    phone = PhoneField()
    password = serializers.CharField(write_only=True)


class OTPLoginSerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.CharField(max_length=8)


class PasswordResetSerializer(serializers.Serializer):
    phone = PhoneField()
    code = serializers.CharField(max_length=8)
    new_password = serializers.CharField(write_only=True, min_length=8)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True, required=False, allow_blank=True)
    new_password = serializers.CharField(write_only=True, min_length=8)

    def validate(self, attrs):
        user = self.context["request"].user
        if user.has_usable_password() and not user.check_password(attrs.get("current_password") or ""):
            raise serializers.ValidationError({"current_password": "رمز عبور فعلی نادرست است."})
        validate_password(attrs["new_password"], user)
        return attrs


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()


class LoginHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = LoginHistory
        fields = ["id", "method", "success", "ip_address", "user_agent", "created_at"]


class MFATokenSerializer(serializers.Serializer):
    mfa_token = serializers.CharField(max_length=512)


class MFACodeSerializer(MFATokenSerializer):
    code = serializers.CharField(max_length=32)
