from rest_framework import serializers

from .models import Review, ReviewReport


class ReviewSerializer(serializers.ModelSerializer):
    author_name = serializers.SerializerMethodField()
    target_name = serializers.SerializerMethodField()
    status_display = serializers.CharField(source="get_status_display", read_only=True)

    class Meta:
        model = Review
        fields = ["id", "author_name", "workshop", "supplier", "product", "repair_order", "appointment", "order", "target_name", "rating", "title",
                  "comment", "status", "status_display", "response", "responded_at", "created_at"]
        read_only_fields = ["status", "response", "responded_at", "workshop", "supplier"]

    def get_author_name(self, obj):
        name = obj.author.first_name or "کاربر"
        return f"{name} {obj.author.last_name[:1]}." if obj.author.last_name else name

    def get_target_name(self, obj):
        if obj.product_id:
            return obj.product.name
        if obj.workshop_id:
            return obj.workshop.name
        if obj.supplier_id:
            return obj.supplier.company_name
        return ""


class ReviewReportSerializer(serializers.ModelSerializer):
    review_comment = serializers.CharField(source="review.comment", read_only=True)

    class Meta:
        model = ReviewReport
        fields = ["id", "review", "review_comment", "reason", "status", "created_at"]
