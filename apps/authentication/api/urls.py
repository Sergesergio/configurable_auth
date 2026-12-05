from django.urls import path

from apps.authentication.api.token_views import LogoutView, RefreshView
from apps.authentication.api.views import LoginOtpView, RegistrationOtpView

urlpatterns = [
    path("registration/otp", RegistrationOtpView.as_view(), name="api-registration-otp"),
    path("login/otp", LoginOtpView.as_view(), name="api-login-otp"),
    path("token/refresh", RefreshView.as_view(), name="api-token-refresh"),
    path("logout", LogoutView.as_view(), name="api-logout"),
]
