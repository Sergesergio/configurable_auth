class InvalidTenant(Exception):
    """The tenant's name, slug or key kind is not acceptable."""


class TenantSlugTaken(Exception):
    """Another tenant already uses this slug."""
