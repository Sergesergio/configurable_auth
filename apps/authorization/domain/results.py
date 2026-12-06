from dataclasses import dataclass


@dataclass(frozen=True)
class AccountAuthorization:
    roles: tuple[str, ...]
    permissions: tuple[str, ...]
