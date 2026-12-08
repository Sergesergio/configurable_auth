from django.urls import path

from apps.tenants.api.views import TenantCreateView, TenantDetailView, TenantKeyView

urlpatterns = [
    path("tenants", TenantCreateView.as_view(), name="api-tenant-create"),
    path("tenants/<uuid:tenant_id>", TenantDetailView.as_view(), name="api-tenant"),
    path("tenants/<uuid:tenant_id>/keys", TenantKeyView.as_view(), name="api-tenant-keys"),
]
