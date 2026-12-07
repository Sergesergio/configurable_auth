import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

COMPLETE = {
    "DJANGO_SECRET_KEY": "x" * 60,
    "DJANGO_ALLOWED_HOSTS": "auth.example.com",
    "OTP_HMAC_KEY": "otp-key",
    "API_KEY_HMAC_KEY": "api-key",
    "JWT_PRIVATE_KEY_B64": "YnVpbGQtb25seQ==",
}


def load_production_settings(overrides):
    env = {"PATH": os.environ["PATH"], **overrides}
    code = "import config.settings.production as s; print(s.TRUSTED_PROXY_COUNT, s.DEBUG)"
    return subprocess.run(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env={**env, "PYTHONPATH": str(ROOT)},
        capture_output=True,
        text=True,
        timeout=60,
    )


def test_production_starts_with_everything_configured():
    result = load_production_settings(COMPLETE)

    assert result.returncode == 0, result.stderr
    assert result.stdout.split() == ["1", "False"]


@pytest.mark.parametrize("missing", sorted(COMPLETE))
def test_production_refuses_to_start_without_a_required_secret(missing):
    settings = {name: value for name, value in COMPLETE.items() if name != missing}

    result = load_production_settings(settings)

    assert result.returncode != 0
    assert f"{missing} must be configured" in result.stderr
