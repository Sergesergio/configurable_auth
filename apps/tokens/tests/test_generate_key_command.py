import base64
from io import StringIO

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from django.core.management import call_command


def test_the_generate_key_command_prints_a_usable_key():
    out = StringIO()

    call_command("generate_jwt_key", stdout=out, stderr=StringIO())

    line = out.getvalue().strip()
    assert line.startswith("JWT_PRIVATE_KEY_B64=")
    pem = base64.b64decode(line.split("=", 1)[1])
    key = serialization.load_pem_private_key(pem, password=None)
    assert isinstance(key, ec.EllipticCurvePrivateKey)
    assert key.curve.name == "secp256r1"
