from rest_framework import serializers

from .models import Campaign, Coupon, LoyaltyAccount, LoyaltyTransaction, Referral


class CouponSerializer(serializers.ModelSerializer):
    discount_type_display = serializers.CharField(source="get_discount_type_display", read_only=True)
    applies_to_display = serializers.CharField(source="get_applies_to_display", read_only=True)
    issuer_name = serializers.SerializerMethodField()

    class Meta:
        model = Coupon
        fields = ["id", "code", "title", "issuer_type", "issuer_name", "workshop", "supplier", "discount_type", "discount_type_display", "value",
                  "max_discount", "min_purchase", "applies_to", "applies_to_display", "starts_at", "ends_at", "usage_limit", "per_user_limit",
                  "used_count", "is_active", "created_at"]
        read_only_fields = ["issuer_type", "workshop", "supplier", "used_count"]

    def get_issuer_name(self, obj):
        return obj.workshop.name if obj.workshop_id else obj.supplier.company_name if obj.supplier_id else "CARS"

    def validate_code(self, v):
        v = v.strip().upper()
        if not v.replace("-", "").isalnum():
            raise serializers.ValidationError("کد فقط می‌تواند شامل حروف لاتین، عدد و خط تیره باشد.")
        return v

    def validate(self, attrs):
        if attrs.get("discount_type") == "percent" and not 1 <= attrs.get("value", 0) <= 100:
            raise serializers.ValidationError({"value": "درصد تخفیف باید بین ۱ تا ۱۰۰ باشد."})
        if attrs.get("starts_at") and attrs.get("ends_at") and attrs["ends_at"] <= attrs["starts_at"]:
            raise serializers.ValidationError({"ends_at": "تاریخ پایان باید بعد از شروع باشد."})
        return attrs


class LoyaltyTxSerializer(serializers.ModelSerializer):
    class Meta:
        model = LoyaltyTransaction
        fields = ["id", "points", "reason", "description", "created_at"]


class LoyaltySerializer(serializers.ModelSerializer):
    tier_display = serializers.CharField(source="get_tier_display", read_only=True)
    transactions = serializers.SerializerMethodField()

    class Meta:
        model = LoyaltyAccount
        fields = ["points", "lifetime_points", "tier", "tier_display", "transactions"]

    def get_transactions(self, obj):
        return LoyaltyTxSerializer(obj.transactions.all()[:50], many=True).data


class ReferralSerializer(serializers.ModelSerializer):
    referred_name = serializers.CharField(source="referred.full_name", read_only=True)

    class Meta:
        model = Referral
        fields = ["id", "referred_name", "status", "rewarded_at", "created_at"]


class CampaignSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    audience_display = serializers.CharField(source="get_audience_display", read_only=True)
    coupon_code = serializers.CharField(source="coupon.code", read_only=True, default="")

    class Meta:
        model = Campaign
        fields = ["id", "title", "message", "coupon", "coupon_code", "audience", "audience_display", "send_sms", "status", "status_display", "starts_at",
                  "ends_at", "sent_at", "recipients_count", "created_at"]
        read_only_fields = ["status", "sent_at", "recipients_count"]
