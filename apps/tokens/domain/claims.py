from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AccessClaims:
    account_id: str
    application_id: str
    session_id: str
    token_id: str
    issued_at: datetime
    expires_at: datetime
    roles: tuple[str, ...] = ()
    permissions: tuple[str, ...] = ()
