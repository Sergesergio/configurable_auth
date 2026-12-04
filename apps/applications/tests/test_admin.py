import re

import pytest
from django.urls import reverse

from apps.applications.public import authenticate_api_key, register_application

pytestmark = pytest.mark.django_db


def test_a_key_created_in_the_admin_is_shown_once_and_works(admin_client):
    application = register_application(name="Shop", slug="shop")

    response = admin_client.post(
        reverse("admin:applications_apikey_add"),
        {
            "application": str(application.id),
            "kind": "secret",
            "name": "backend",
            "expires_at_0": "",
            "expires_at_1": "",
            "_save": "Save",
        },
        follow=True,
    )

    text = "\n".join(str(message) for message in response.context["messages"])
    key = re.search(r"sk_[0-9a-f]{12}_[0-9a-f]{48}", text).group(0)
    assert authenticate_api_key(key).application.id == application.id
