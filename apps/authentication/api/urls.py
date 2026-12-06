from django.urls import path

from apps.authentication.api.account_views import (
    LinkOtpView,
    LinkVerifyView,
    MeView,
    SessionDetailView,
    SessionListView,
)
from apps.authentication.api.method_views import MethodListView
from apps.authentication.api.token_views import LogoutView, RefreshView
from apps.authentication.api.verify_views import LoginVerifyView, RegistrationVerifyView
from apps.authentication.api.views import LoginOtpView, RegistrationOtpView

urlpatterns = [
    path("methods", MethodListView.as_view(), name="api-methods"),
    path("registration/otp", RegistrationOtpView.as_view(), name="api-registration-otp"),
    path("registration/verify", RegistrationVerifyView.as_view(), name="api-registration-verify"),
    path("login/otp", LoginOtpView.as_view(), name="api-login-otp"),
    path("login/verify", LoginVerifyView.as_view(), name="api-login-verify"),
    path("token/refresh", RefreshView.as_view(), name="api-token-refresh"),
    path("logout", LogoutView.as_view(), name="api-logout"),
    path("me", MeView.as_view(), name="api-me"),
    path("identities/link/otp", LinkOtpView.as_view(), name="api-link-otp"),
    path("identities/link/verify", LinkVerifyView.as_view(), name="api-link-verify"),
    path("sessions", SessionListView.as_view(), name="api-sessions"),
    path("sessions/<uuid:session_id>", SessionDetailView.as_view(), name="api-session"),
]
