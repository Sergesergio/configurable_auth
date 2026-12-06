class InvalidRoleDefinition(Exception):
    """A role name, permission code or role assignment is not acceptable."""


class UnknownRoles(Exception):
    """One or more role names do not exist in the application."""

    def __init__(self, roles):
        super().__init__("Unknown roles: " + ", ".join(roles))
        self.roles = list(roles)
