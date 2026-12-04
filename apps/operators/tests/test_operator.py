import pytest
from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction

from apps.operators.domain.models import Operator

pytestmark = pytest.mark.django_db


def test_auth_user_model_is_operator():
    assert get_user_model() is Operator


def test_create_superuser_sets_flags_and_normalizes_email():
    operator = Operator.objects.create_superuser("Admin@Example.COM", "pw-for-tests-123")

    assert operator.email == "admin@example.com"
    assert operator.is_staff and operator.is_superuser
    assert operator.check_password("pw-for-tests-123")


def test_operator_email_is_unique_regardless_of_case():
    Operator.objects.create_user("ops@example.com", "pw-for-tests-123")

    with pytest.raises(IntegrityError), transaction.atomic():
        Operator.objects.create_user("OPS@example.com", "pw-for-tests-123")
