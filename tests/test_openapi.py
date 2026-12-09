import json
import re

from django.test import Client
from django.urls import URLPattern, URLResolver, get_resolver
from drf_spectacular.generators import SchemaGenerator

from config.openapi import SUMMARIES, TAG_NAMES

DOCS_ONLY = ("/v1/schema", "/v1/docs")


def schema():
    return SchemaGenerator().get_schema(request=None, public=True)


def operations(document):
    for path, methods in document["paths"].items():
        for method, operation in methods.items():
            if method in ("get", "put", "post", "patch", "delete"):
                yield method, path, operation


def normalized(path):
    return re.sub(r"\{[^}]+\}", "{}", path)


def routes(patterns=None, prefix=""):
    for pattern in get_resolver().url_patterns if patterns is None else patterns:
        piece = str(pattern.pattern)
        if isinstance(pattern, URLResolver):
            yield from routes(pattern.url_patterns, prefix + piece)
        elif isinstance(pattern, URLPattern):
            yield prefix + piece


def test_every_api_route_appears_in_swagger_ui():
    documented = {normalized(path) for path in schema()["paths"]}
    api_routes = set()
    for route in routes():
        if not route.startswith("v1/") or re.search(r"[\^$(]", route):
            continue
        path = "/" + re.sub(r"<(?:[^:>]+:)?([^>]+)>", r"{\1}", route)
        if not path.startswith(DOCS_ONLY):
            api_routes.add(normalized(path))

    missing = sorted(api_routes - documented)

    assert api_routes, "no /v1 routes were found"
    assert not missing, f"routes that Swagger UI does not show: {missing}"


def test_every_operation_is_grouped_named_and_lists_its_responses():
    problems = []
    for method, path, operation in operations(schema()):
        if operation.get("tags") and operation["tags"][0] not in TAG_NAMES:
            problems.append(f"{method.upper()} {path}: tag {operation['tags']}")
        if not operation.get("summary"):
            problems.append(f"{method.upper()} {path}: no summary")
        if len(operation.get("responses", {})) < 2:
            problems.append(f"{method.upper()} {path}: only one documented response")

    assert not problems, problems


def test_the_main_journeys_are_named_the_way_integrators_ask_for_them():
    document = schema()
    summaries = {(m, p): o.get("summary") for m, p, o in operations(document)}

    for key, wording in SUMMARIES.items():
        assert summaries.get(key) == wording, key


def test_swagger_ui_can_authorize_with_an_api_key_and_with_a_bearer_token():
    schemes = schema()["components"]["securitySchemes"].values()

    assert any(
        s.get("type") == "apiKey" and s.get("in") == "header" and s.get("name") == "X-API-Key"
        for s in schemes
    )
    assert any(s.get("type") == "http" and s.get("scheme") == "bearer" for s in schemes)


def test_error_responses_and_examples_are_documented():
    by_key = {(m, p): o for m, p, o in operations(schema())}

    assert {"400", "401", "429", "503"} <= set(by_key[("post", "/v1/login/verify")]["responses"])
    assert "409" in by_key[("post", "/v1/registration/verify")]["responses"]
    assert {"401", "403"} <= set(by_key[("get", "/v1/roles")]["responses"])
    assert {"401", "403", "409"} <= set(by_key[("post", "/v1/tenants")]["responses"])
    example = by_key[("post", "/v1/registration/verify")]["requestBody"]["content"][
        "application/json"
    ]["example"]
    assert example["kind"] == "email" and example["code"]


def test_swagger_ui_and_the_schema_are_served():
    client = Client()

    page = client.get("/v1/docs/")
    document = client.get("/v1/schema/", {"format": "json"})

    assert page.status_code == 200 and b"swagger-ui" in page.content.lower()
    assert document.status_code == 200
    assert json.loads(document.content)["openapi"].startswith("3.")
