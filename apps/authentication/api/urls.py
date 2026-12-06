from django.urls import path

from apps.authentication.api.token_views import LogoutView, RefreshView
from apps.authentication.api.verify_views import LoginVerifyView, RegistrationVerifyView
from apps.authentication.api.views import LoginOtpView, RegistrationOtpView

urlpatterns = [
    path("registration/otp", RegistrationOtpView.as_view(), name="api-registration-otp"),
    path("registration/verify", RegistrationVerifyView.as_view(), name="api-registration-verify"),
    path("login/otp", LoginOtpView.as_view(), name="api-login-otp"),
    path("login/verify", LoginVerifyView.as_view(), name="api-login-verify"),
    path("token/refresh", RefreshView.as_view(), name="api-token-refresh"),
    path("logout", LogoutView.as_view(), name="api-logout"),
]
