from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.api.client_ip import get_client_ip
from apps.applications.api.serializers import WhoAmISerializer


class WhoAmIView(APIView):
    @extend_schema(
        summary="Check your API key",
        description="Returns the application and key type for the key you sent, "
        "and the client IP address this service sees.",
        responses=WhoAmISerializer,
    )
    def get(self, request):
        client = request.user
        data = {
            "application": {
                "id": client.application.id,
                "slug": client.application.slug,
                "name": client.application.name,
            },
            "key_kind": client.api_key.kind,
            "client_ip": get_client_ip(request),
        }
        return Response(WhoAmISerializer(data).data)
