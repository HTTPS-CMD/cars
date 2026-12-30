from rest_framework import serializers

from .models import Subscription, SubscriptionPlan


class PlanSerializer(serializers.ModelSerializer):
    audience_display = serializers.CharField(source="get_audience_display", read_only=True)

    class Meta:
        model = SubscriptionPlan
        fields = ["id", "code", "name", "audience", "audience_display", "description", "price", "duration_days", "features", "max_branches", "max_staff",
                  "max_products", "featured_listing", "commission_discount_bp", "is_active", "sort"]


class SubscriptionSerializer(serializers.ModelSerializer):
    plan = PlanSerializer(read_only=True)
    status_display = serializers.CharField(source="get_status_display", read_only=True)
    owner_name = serializers.SerializerMethodField()

    class Meta:
        model = Subscription
        fields = ["id", "plan", "owner_name", "status", "status_display", "starts_at", "ends_at", "auto_renew", "created_at"]

    def get_owner_name(self, obj):
        return obj.workshop.name if obj.workshop_id else obj.supplier.company_name if obj.supplier_id else (obj.user.full_name if obj.user_id else "")
