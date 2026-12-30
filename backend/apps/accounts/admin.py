from django.contrib import admin

from .models import LoginHistory, User, UserRole


class RoleInline(admin.TabularInline):
    model = UserRole
    extra = 0


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["phone", "first_name", "last_name", "status", "date_joined"]
    search_fields = ["phone", "first_name", "last_name"]
    list_filter = ["status"]
    inlines = [RoleInline]
    exclude = ["password"]


admin.site.register(LoginHistory)
