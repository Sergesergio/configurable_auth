from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.applications.public import ApplicationNotFound
from apps.tenants.api.permissions import RequiresPlatformKey
from apps.tenants.api.serializers import (
    IssuedKeySerializer,
    KeyRequestSerializer,
    TenantCreatedSerializer,
    TenantInputSerializer,
    TenantSerializer,
)
from apps.tenants.application.tenants import get_tenant, issue_tenant_key, register_tenant
from apps.tenants.domain.exceptions import InvalidTenant, TenantSlugTaken

NO_STORE = {"Cache-Control": "no-store"}


def actor_of(request) -> str:
    return f"api_key:{request.auth.prefix}"


def bad_request(message):
    return Response({"detail": message}, status=status.HTTP_400_BAD_REQUEST, headers=NO_STORE)


def not_found():
    return Response({"detail": "Not found."}, status=status.HTTP_404_NOT_FOUND, headers=NO_STORE)


class TenantCreateView(APIView):
    permission_classes = [RequiresPlatformKey]

    @extend_schema(
        summary="Register a tenant (platform secret key)",
        description=(
            "Creates an isolated application with a first secret key and a first publishable key. "
            "The keys are shown once. Answers 409 if the slug is taken."
        ),
        request=TenantInputSerializer,
        responses={201: TenantCreatedSerializer},
    )
    def post(self, request):
        serializer = TenantInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            tenant = register_tenant(
                name=serializer.validated_data["name"],
                slug=serializer.validated_data["slug"],
                actor=actor_of(request),
            )
        except InvalidTenant as exc:
            return bad_request(str(exc))
        except TenantSlugTaken:
            return Response(
                {"detail": "This slug is already taken."},
                status=status.HTTP_409_CONFLICT,
                headers=NO_STORE,
            )
        body = {
            "id": tenant.id,
            "name": tenant.name,
            "slug": tenant.slug,
            "keys": {"secret": tenant.secret_key, "publishable": tenant.publishable_key},
        }
        return Response(
            TenantCreatedSerializer(body).data, status=status.HTTP_201_CREATED, headers=NO_STORE
        )


class TenantDetailView(APIView):
    permission_classes = [RequiresPlatformKey]

    @extend_schema(summary="Read a tenant (platform secret key)", responses=TenantSerializer)
    def get(self, request, tenant_id):
        try:
            application = get_tenant(tenant_id)
        except ApplicationNotFound:
            return not_found()
        body = {
            "id": str(application.id),
            "name": application.name,
            "slug": application.slug,
            "is_active": bool(getattr(application, "is_active", True)),
            "created_at": getattr(application, "created_at", None),
        }
        return Response(TenantSerializer(body).data, headers=NO_STORE)


class TenantKeyView(APIView):
    permission_classes = [RequiresPlatformKey]

    @extend_schema(
        summary="Issue another API key for a tenant (platform secret key)",
        description="The key is shown once.",
        request=KeyRequestSerializer,
        responses={201: IssuedKeySerializer},
    )
    def post(self, request, tenant_id):
        serializer = KeyRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            key = issue_tenant_key(
                tenant_id=tenant_id,
                kind=serializer.validated_data["kind"],
                name=serializer.validated_data["name"],
                actor=actor_of(request),
            )
        except ApplicationNotFound:
            return not_found()
        except InvalidTenant as exc:
            return bad_request(str(exc))
        body = {"kind": serializer.validated_data["kind"], "key": key}
        return Response(
            IssuedKeySerializer(body).data, status=status.HTTP_201_CREATED, headers=NO_STORE
        )
