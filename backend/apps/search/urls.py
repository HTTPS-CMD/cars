from django.urls import path

from . import views

urlpatterns = [path("", views.UnifiedSearchView.as_view()), path("history/", views.SearchHistoryView.as_view())]
