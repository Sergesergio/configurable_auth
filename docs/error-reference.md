# Error reference

Errors are JSON. Most have a single message:

```json
{"detail": "Invalid or expired code."}
```

Validation problems list the fields that were wrong:

```json
{"kind": ["This sign-in method is not available."], "value": ["This field is required."]}
```

## Status codes

| Code | Meaning | Where you see it |
|---|---|---|
| 200, 201, 202, 204 | Success. 202: a code request was accepted (it says nothing about whether a code was sent). 204: done, no body. | |
| 400 | The request is invalid, or a code or role is not acceptable. | Validation, code verification, roles |
| 401 | Missing or wrong credentials. | API key, bearer token, refresh token |
| 403 | A publishable key was used on an endpoint that needs a secret key. | Role and account management |
| 404 | The thing does not exist or is not yours. | Accounts, roles, sessions |
| 409 | Conflict: the identity already belongs to an account. | Registration verify, identity linking verify |
| 429 | Rate limited. Wait for the number of seconds in `Retry-After`. | Code requests, verification, refresh |
| 503 | The service refuses rather than risk being unsafe (the rate-limit store is down, or the token signing key is not configured). Try again later. | Code requests, verification, refresh, JWKS |

## Why some answers are deliberately vague

- **Code requests always answer 202** and verification failures always answer the same `400`. This is so
  nobody can use the service to discover which email addresses or phone numbers are registered.
  A code that is wrong, expired, already used, locked after too many attempts, for the other flow, for another
  application, or for an identity that does not exist all look identical.
- **404 for another application's data.** An account, role or session that exists in a different
  application is reported as not found.

## By endpoint

| Endpoint | Codes |
|---|---|
| `GET /v1/whoami` | 200, 401 |
| `GET /v1/methods` | 200, 401 |
| `POST /v1/registration/otp`, `POST /v1/login/otp` | 202, 400 (invalid kind or value), 401, 429, 503 |
| `POST /v1/registration/verify` | 201, 400 (invalid input or code), 401, 409, 429, 503 |
| `POST /v1/login/verify` | 200, 400 (invalid input or code), 401, 429, 503 |
| `POST /v1/token/refresh` | 200, 400 (missing field), 401 (invalid, used, expired or revoked token), 429, 503 |
| `POST /v1/logout` | 204, 400 (missing field), 401 (API key), 429, 503 |
| `GET /v1/me`, `GET /v1/sessions` | 200, 401 (bearer token missing, invalid, expired or session ended) |
| `DELETE /v1/sessions/{session_id}` | 204, 401, 404 |
| `POST /v1/identities/link/otp` | 202, 400, 401, 429, 503 |
| `POST /v1/identities/link/verify` | 201, 400, 401, 409, 429, 503 |
| `GET /v1/.well-known/jwks.json` | 200, 503 |
| `GET /v1/roles` | 200, 401, 403 |
| `PUT /v1/roles/{name}` | 200, 400 (invalid name or permissions), 401, 403 |
| `DELETE /v1/roles/{name}` | 204, 401, 403, 404 |
| `GET /v1/accounts/{account_id}/roles` | 200, 401, 403, 404 |
| `PUT /v1/accounts/{account_id}/roles` | 200, 400 (unknown role, too many roles), 401, 403, 404 |
| `GET /v1/accounts/{account_id}`, `.../export` | 200, 401, 403, 404 |
| `POST /v1/accounts/{account_id}/disable`, `.../enable` | 200, 401, 403, 404 |
| `DELETE /v1/accounts/{account_id}` | 204, 401, 403, 404 |

A `401` carries a `WWW-Authenticate` header: `ApiKey` when the API key is the problem and
`Bearer realm="api"` for bearer tokens.

## Handling the common ones

- **`400` while entering a code:** show "That code is not valid or has expired" and offer to send a new
  one. Do not say which of the reasons it was; you cannot know.
- **`429`:** wait for `Retry-After` seconds. For code requests, also tell the user to check for the
  earlier message before asking again.
- **`401` on refresh:** the session is over; send the user to sign in again.
- **`401` on an API call that worked a minute ago:** the access token expired (refresh it) or the
  session was ended or the account disabled (sign in again).
- **`409` on registration:** the address is already registered; send the user to sign in.
- **`503`:** retry with a delay. If it persists, tell the operator (see the [runbook](runbook.md)).

## Tenants and the current session

| Endpoint | Codes |
|---|---|
| `GET /v1/session` | 200, 401, 404 |
| `DELETE /v1/session` | 204, 401 |
| `POST /v1/tenants` | 201, 400 (invalid name or slug), 401, 403 (not the platform's secret key, or tenant registration is off), 409 (slug taken) |
| `GET /v1/tenants/{tenant_id}` | 200, 401, 403, 404 |
| `POST /v1/tenants/{tenant_id}/keys` | 201, 400 (invalid kind), 401, 403, 404 |
