import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from rest_framework.test import APIClient

from apps.applications.public import ApiKeyKind, create_api_key, register_application
from apps.audit.public import AuditEvents, find_events
from apps.authentication.application.methods import available_kinds, get_method
from apps.authentication.application.otp_request import deliver_requested_otp
from apps.authentication.application.verification_flows import complete_login, complete_registration
from apps.authentication.domain.exceptions import ProofInvalid, UnknownMethod
from apps.authentication.tests.fake_methods import PASSPHRASE, SharedSecretEmailMethod
from apps.identities.public import find_account_id

pytestmark = pytest.mark.django_db

IP = "203.0.113.10"
SHARED = "apps.authentication.tests.fake_methods.SharedSecretEmailMethod"
BROKEN = "apps.authentication.tests.fake_methods.BrokenDeliveryMethod"


@pytest.fixture(autouse=True)
def prepared(settings):
    SharedSecretEmailMethod.requests.clear()
    key = ec.generate_private_key(ec.SECP256R1())
    settings.JWT_PRIVATE_KEY_PEM = key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ).decode()
    settings.JWT_KEY_ID = "test-key"
    settings.JWT_RETIRED_PUBLIC_JWKS = []


def make_app():
    return register_application(name="Shop", slug="shop")


def test_the_enabled_methods_come_from_settings(settings):
    assert available_kinds() == ["email", "phone"]

    settings.AUTH_METHODS = ["apps.authentication.application.otp_methods.EmailOtpMethod"]

    assert available_kinds() == ["email"]
    assert get_method("email").kind == "email"


def test_a_kind_without_a_method_is_unknown():
    with pytest.raises(UnknownMethod):
        get_method("fax")


def test_a_new_method_plugs_in_without_touching_the_sign_in_flows(settings):
    settings.AUTH_METHODS = [SHARED]
    application = make_app()
    arguments = {"application_id": application.id, "kind": "email", "client_ip": IP}

    registered = complete_registration(value="Ada@Example.com", code=PASSPHRASE, **arguments)
    with pytest.raises(ProofInvalid):
        complete_registration(value="bob@example.com", code="wrong", **arguments)
    signed_in = complete_login(value="ada@example.com", code=PASSPHRASE, **arguments)

    found = find_account_id(application_id=application.id, kind="email", value="ada@example.com")
    assert str(found) == registered.account_id == signed_in.account_id
    [failed] = find_events(event=AuditEvents.REGISTRATION_FAILED, application_id=application.id)
    assert failed.metadata == {"reason": "invalid_code"}


def test_a_new_method_works_through_the_http_api_too(settings):
    settings.AUTH_METHODS = [SHARED]
    application = make_app()
    key = create_api_key(
        application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="browser"
    ).key
    body = {"kind": "email", "value": "ada@example.com", "code": PASSPHRASE}

    wrong = APIClient().post(
        "/v1/registration/verify", {**body, "code": "wrong"}, format="json", HTTP_X_API_KEY=key
    )
    right = APIClient().post("/v1/registration/verify", body, format="json", HTTP_X_API_KEY=key)
    phone = APIClient().post(
        "/v1/registration/verify", {**body, "kind": "phone"}, format="json", HTTP_X_API_KEY=key
    )

    assert wrong.status_code == 400
    assert right.status_code == 201
    assert phone.status_code == 400  # "phone" is not enabled in this configuration


def test_challenges_are_delegated_to_the_method(settings):
    settings.AUTH_METHODS = [SHARED]
    application = make_app()

    deliver_requested_otp(
        application_id=application.id,
        kind="email",
        value="new@example.com",
        purpose="registration",
    )

    assert SharedSecretEmailMethod.requests == [
        (str(application.id), "new@example.com", "registration")
    ]


def test_a_delivery_failure_is_contained(settings):
    settings.AUTH_METHODS = [BROKEN]
    application = make_app()

    deliver_requested_otp(
        application_id=application.id,
        kind="email",
        value="new@example.com",
        purpose="registration",
    )


def test_the_methods_endpoint_lists_what_is_enabled(settings):
    application = make_app()
    key = create_api_key(
        application_id=application.id, kind=ApiKeyKind.PUBLISHABLE, name="browser"
    ).key

    response = APIClient().get("/v1/methods", HTTP_X_API_KEY=key)
    anonymous = APIClient().get("/v1/methods")

    assert response.status_code == 200
    assert response.json() == {"methods": ["email", "phone"]}
    assert anonymous.status_code == 401
