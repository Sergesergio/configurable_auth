# ruff: noqa: E501
"""Post-processing of the OpenAPI schema that Swagger UI shows.

It keeps the documentation organised and complete without touching a single view: operations are grouped
into tags, the main journeys are named the way integrators ask for them, every endpoint lists the error
responses it can return, and the endpoints that take a body get a ready-to-send example.
"""

TAGS = [
    {
        "name": "Service",
        "description": "Check which application your API key belongs to and which sign-in methods are enabled.",
    },
    {
        "name": "Sign-in",
        "description": (
            "Create an account or sign in with a one-time code sent by email or SMS. Every sign-in here is "
            "passwordless: ask for a code, then send it back."
        ),
    },
    {
        "name": "Tokens",
        "description": "Exchange a refresh token for a new pair, and sign out with a refresh token.",
    },
    {
        "name": "Signed-in user",
        "description": (
            "Calls made with the user's access token (use the Bearer authorization): the profile, the current "
            "session, other sessions and linking another email or phone."
        ),
    },
    {
        "name": "Keys",
        "description": "The public keys your backend uses to verify access tokens offline. No authorization needed.",
    },
    {
        "name": "Roles and permissions",
        "description": "Define roles and give them to accounts. Needs a secret API key.",
    },
    {
        "name": "Account management",
        "description": "Read, disable, enable, export and erase accounts. Needs a secret API key.",
    },
    {
        "name": "Tenants",
        "description": "Register tenants (isolated applications) and issue their keys. Needs the platform's secret API key.",
    },
]

TAG_NAMES = [tag["name"] for tag in TAGS]

SUMMARIES = {
    ("post", "/v1/registration/otp"): "Create an account: request a code",
    ("post", "/v1/registration/verify"): "Verify sign-up: confirm the code",
    ("post", "/v1/login/otp"): "Start login: request a passwordless login code",
    ("post", "/v1/login/verify"): "Verify login: confirm the passwordless code",
    ("post", "/v1/tenants"): "Register a tenant",
    ("get", "/v1/session"): "Get the current session",
    ("post", "/v1/token/refresh"): "Refresh the authentication token",
    ("post", "/v1/logout"): "Log out",
}

DESCRIPTION_NOTES = {
    ("post", "/v1/login/otp"): (
        "\n\nThis is both the 'start login' and the 'request passwordless login code' call: all sign-in is passwordless. "
        "It always answers 202, whether or not the address is registered."
    ),
    ("post", "/v1/login/verify"): (
        "\n\nThis is both the 'verify login' and the 'verify passwordless login' call. Signing in never creates an account."
    ),
}

EXAMPLES = {
    ("post", "/v1/registration/otp"): {"kind": "email", "value": "ada@example.com"},
    ("post", "/v1/registration/verify"): {
        "kind": "email",
        "value": "ada@example.com",
        "code": "123456",
    },
    ("post", "/v1/login/otp"): {"kind": "email", "value": "ada@example.com"},
    ("post", "/v1/login/verify"): {"kind": "email", "value": "ada@example.com", "code": "123456"},
    ("post", "/v1/token/refresh"): {"refresh_token": "rt_paste_the_refresh_token_here"},  # nosec B105 - placeholder example shown in the API docs
    ("post", "/v1/logout"): {"refresh_token": "rt_paste_the_refresh_token_here"},  # nosec B105 - placeholder example shown in the API docs
    ("post", "/v1/identities/link/otp"): {"kind": "email", "value": "ada.work@example.com"},
    ("post", "/v1/identities/link/verify"): {
        "kind": "email",
        "value": "ada.work@example.com",
        "code": "123456",
    },
    ("put", "/v1/roles/{name}"): {
        "description": "Writes posts",
        "permissions": ["posts.read", "posts.write"],
    },
    ("put", "/v1/accounts/{account_id}/roles"): {"roles": ["editor"]},
    ("post", "/v1/tenants"): {"name": "Acme Shop", "slug": "acme-shop"},
    ("post", "/v1/tenants/{tenant_id}/keys"): {"kind": "secret", "name": "second-server"},
}

ERROR_DESCRIPTIONS = {
    400: "The request is invalid, or a code or role is not acceptable. (A wrong, expired or used code always looks the same.)",
    401: "Missing or invalid credentials.",
    403: "This endpoint needs a secret API key (or the platform's secret key).",
    404: "Not found, or it belongs to another application.",
    409: "Conflict: the identity or slug is already taken.",
    429: "Rate limited. Wait for the number of seconds in the Retry-After header.",
    503: "Refused for safety: the rate-limit store or the token signing key is unavailable. Try again later.",
}

ERROR_SCHEMA = {
    "type": "object",
    "properties": {"detail": {"type": "string"}},
    "required": ["detail"],
}


def tag_for(path: str):
    if path in ("/v1/whoami", "/v1/methods"):
        return "Service"
    if path.startswith(("/v1/registration/", "/v1/login/")):
        return "Sign-in"
    if path.startswith("/v1/token/") or path == "/v1/logout":
        return "Tokens"
    if path.startswith(("/v1/me", "/v1/session", "/v1/identities/")):
        return "Signed-in user"
    if path.startswith("/v1/.well-known/"):
        return "Keys"
    if path.startswith("/v1/roles") or path.endswith("/roles"):
        return "Roles and permissions"
    if path.startswith("/v1/tenants"):
        return "Tenants"
    if path.startswith("/v1/accounts/"):
        return "Account management"
    return None


def error_codes_for(method: str, path: str, tag: str) -> list[int]:
    if tag == "Service":
        return [401]
    if tag == "Sign-in":
        return [400, 401, 429, 503] + ([409] if path == "/v1/registration/verify" else [])
    if tag == "Tokens":
        return [400, 401, 429, 503]
    if tag == "Keys":
        return [503]
    if tag == "Signed-in user":
        codes = [401]
        if path.startswith("/v1/identities/"):
            codes += [400, 429, 503] + ([409] if path.endswith("/verify") else [])
        if (path == "/v1/session" and method == "get") or "{" in path:
            codes.append(404)
        return codes
    codes = [401, 403]
    if "{" in path:
        codes.append(404)
    if method in ("put", "post"):
        codes.append(400)
    if path == "/v1/tenants" and method == "post":
        codes.append(409)
    return codes


def polish_schema(result, generator, request, public):
    """drf-spectacular post-processing hook: see the module docstring."""
    result.setdefault("components", {}).setdefault("schemas", {}).setdefault("Error", ERROR_SCHEMA)
    for path, operations in result.get("paths", {}).items():
        tag = tag_for(path)
        for method, operation in operations.items():
            if method not in ("get", "put", "post", "patch", "delete") or not isinstance(
                operation, dict
            ):
                continue
            if tag:
                operation["tags"] = [tag]
            if (method, path) in SUMMARIES:
                operation["summary"] = SUMMARIES[(method, path)]
            note = DESCRIPTION_NOTES.get((method, path))
            if note and note not in (operation.get("description") or ""):
                operation["description"] = (operation.get("description") or "") + note
            if tag:
                responses = operation.setdefault("responses", {})
                for code in error_codes_for(method, path, tag):
                    responses.setdefault(
                        str(code),
                        {
                            "description": ERROR_DESCRIPTIONS[code],
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Error"}
                                }
                            },
                        },
                    )
            example = EXAMPLES.get((method, path))
            if example:
                for media in operation.get("requestBody", {}).get("content", {}).values():
                    media["example"] = example
    result["tags"] = TAGS
    return result
