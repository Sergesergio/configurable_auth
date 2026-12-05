from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.renderers import JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.tokens.api.serializers import JwksSerializer
from apps.tokens.application.access_tokens import get_jwks
from apps.tokens.domain.exceptions import SigningKeyNotConfigured


class JwksView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    renderer_classes = [JSONRenderer]

    @extend_schema(
        summary="Public keys for verifying access tokens",
        description="Tokens are ES256 JWTs. Pick the key whose kid matches the token header.",
        responses=JwksSerializer,
    )
    def get(self, request):
        try:
            jwks = get_jwks()
        except SigningKeyNotConfigured:
            return Response(
                {"detail": "Signing key is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        return Response(jwks, headers={"Cache-Control": "public, max-age=300"})
