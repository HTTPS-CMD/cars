from rest_framework import serializers

from .models import Service, ServiceCategory


class ServiceCategorySerializer(serializers.ModelSerializer):
    services_count = serializers.IntegerField(read_only=True, required=False)
    workshops_count = serializers.IntegerField(read_only=True, required=False)

    class Meta:
        model = ServiceCategory
        fields = ["id", "name", "slug", "icon", "description", "sort", "is_active", "services_count", "workshops_count"]


class ServiceSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)
    maintenance_item_name = serializers.CharField(source="maintenance_item.name", read_only=True, default="")

    class Meta:
        model = Service
        fields = ["id", "category", "category_name", "name", "slug", "description", "default_duration_minutes", "maintenance_item",
                  "maintenance_item_name", "is_active"]
