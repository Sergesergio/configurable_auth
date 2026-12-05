from django.urls import path

from apps.authentication.api.views import LoginOtpView, RegistrationOtpView

urlpatterns = [
    path("registration/otp", RegistrationOtpView.as_view(), name="api-registration-otp"),
    path("login/otp", LoginOtpView.as_view(), name="api-login-otp"),
]
