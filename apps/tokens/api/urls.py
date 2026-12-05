from django.urls import path

from apps.tokens.api.views import JwksView

urlpatterns = [
    path(".well-known/jwks.json", JwksView.as_view(), name="api-jwks"),
]
