from django.urls import path

from . import views

urlpatterns = [
    path("profile/", views.ProfileView.as_view()),
    path("dashboard/", views.DashboardView.as_view()),
    path("expenses/", views.ExpensesView.as_view()),
    path("favorites/", views.FavoritesView.as_view()),
]
