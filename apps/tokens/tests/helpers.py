import time
import uuid

from cryptography.hazmat.primitives.asymmetric import ec

from apps.accounts.public import create_account
from apps.applications.public import register_application
from apps.sessions.public import create_session


def new_key():
    return ec.generate_private_key(ec.SECP256R1())


def make_session():
    tag = uuid.uuid4().hex[:8]
    application = register_application(name=f"Tokens {tag}", slug=f"tokens-{tag}")
    account = create_account(application_id=application.id)
    return create_session(account_id=account.id, user_agent="tests")


def forged_payload(settings) -> dict:
    """A well-formed claim set, so only the signature or algorithm can make it invalid."""
    now = int(time.time())
    return {
        "iss": settings.JWT_ISSUER,
        "sub": str(uuid.uuid4()),
        "aud": str(uuid.uuid4()),
        "sid": str(uuid.uuid4()),
        "jti": str(uuid.uuid4()),
        "iat": now,
        "exp": now + 600,
    }


def make_account():
    application = register_application(name="Shop", slug="shop")
    return create_account(application_id=application.id)
