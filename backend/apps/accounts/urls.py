from django.urls import path

from . import views

urlpatterns = [
    path("otp/request/", views.OTPRequestView.as_view()),
    path("register/", views.RegisterView.as_view()),
    path("login/", views.PasswordLoginView.as_view()),
    path("login/otp/", views.OTPLoginView.as_view()),
    path("token/refresh/", views.MFAAwareTokenRefreshView.as_view()),
    path("logout/", views.LogoutView.as_view()),
    path("password/reset/", views.PasswordResetView.as_view()),
    path("password/change/", views.ChangePasswordView.as_view()),
    path("mfa/verify/", views.MFAVerifyView.as_view()),
    path("mfa/setup/", views.MFASetupView.as_view()),
    path("mfa/confirm/", views.MFAConfirmView.as_view()),
    path("mfa/status/", views.MFAStatusView.as_view()),
    path("mfa/recovery-codes/", views.MFARecoveryCodesView.as_view()),
    path("ws-ticket/", views.WSTicketView.as_view()),
    path("me/", views.MeView.as_view()),
    path("login-history/", views.LoginHistoryView.as_view()),
]
