from dataclasses import dataclass


@dataclass(frozen=True)
class RegisteredTenant:
    id: str
    name: str
    slug: str
    secret_key: str
    publishable_key: str
