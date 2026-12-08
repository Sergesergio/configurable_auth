"""Public interface of the tenants module.

Other modules may import only from this file.
"""

from apps.tenants.application.tenants import get_tenant, issue_tenant_key, register_tenant
from apps.tenants.domain.exceptions import InvalidTenant, TenantSlugTaken
from apps.tenants.domain.results import RegisteredTenant

__all__ = [
    "InvalidTenant",
    "RegisteredTenant",
    "TenantSlugTaken",
    "get_tenant",
    "issue_tenant_key",
    "register_tenant",
]
