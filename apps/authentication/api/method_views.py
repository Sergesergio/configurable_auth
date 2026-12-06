from drf_spectacular.utils import extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.authentication.api.serializers import MethodListSerializer
from apps.authentication.application.methods import available_kinds


class MethodListView(APIView):
    @extend_schema(
        summary="Sign-in methods enabled for this service",
        description="Use these values for `kind` when requesting or verifying a code.",
        responses=MethodListSerializer,
    )
    def get(self, request):
        return Response(MethodListSerializer({"methods": available_kinds()}).data)
