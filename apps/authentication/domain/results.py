import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class IssuedOtp:
    challenge_id: uuid.UUID
    expires_at: datetime


@dataclass(frozen=True)
class VerifiedOtp:
    application_id: uuid.UUID
    kind: str
    value: str
    purpose: str
