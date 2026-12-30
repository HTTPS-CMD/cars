"""Expose every project model in Django admin (database browser for the platform owner).

Models that already have a hand-written ModelAdmin (e.g. accounts.User) keep it; the rest get a generic one with search and filters.
Runs last because `apps.administration` is the last project app in INSTALLED_APPS.
"""
from django.apps import apps
from django.contrib import admin
from django.db import models

_SEARCHABLE = (models.CharField, models.TextField, models.EmailField, models.SlugField)
_FILTERABLE = (models.BooleanField, models.DateField, models.DateTimeField)


def _generic_admin(model):
    fields = [f for f in model._meta.concrete_fields]
    names = [f.name for f in fields]
    display = ["__str__"] + [n for n in names if n not in ("id", "password")][:5]
    search = [f.name for f in fields if isinstance(f, _SEARCHABLE) and f.name != "password"][:5]
    filters = [f.name for f in fields if isinstance(f, _FILTERABLE) or (isinstance(f, models.CharField) and f.choices)][:5]
    raw_ids = [f.name for f in fields if isinstance(f, models.ForeignKey)]
    attrs = {
        "list_display": display,
        "search_fields": search,
        "list_filter": filters,
        "raw_id_fields": raw_ids,
        "list_per_page": 50,
        "show_full_result_count": False,
    }
    if "created_at" in names:
        attrs["date_hierarchy"] = "created_at"
        attrs["ordering"] = ["-created_at"]
    if "password" in names:
        attrs["exclude"] = ["password"]
    return type(f"{model.__name__}Admin", (admin.ModelAdmin,), attrs)


for config in apps.get_app_configs():
    if not config.name.startswith("apps."):
        continue
    for model in config.get_models():
        if model._meta.abstract or model._meta.proxy or admin.site.is_registered(model):
            continue
        admin.site.register(model, _generic_admin(model))

admin.site.site_header = "مدیریت پایگاه‌داده CARS"
admin.site.site_title = "CARS DB"
admin.site.index_title = "جدول‌ها"
