from django.urls import path

from apps.applications.api.views import WhoAmIView

urlpatterns = [
    path("whoami", WhoAmIView.as_view(), name="api-whoami"),
]
