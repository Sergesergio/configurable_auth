# Integration guide

This guide is for the developer of an application that uses the service to sign its users in.
For the exact request and response shapes, open the interactive documentation at `/v1/docs/` of your
service; for status codes see the [error reference](error-reference.md).

Examples use `https://auth.example.com` as the service address.

## Concepts

- **Application.** Your product. An operator creates it in Django Admin. Everything below belongs to
  one application, and users of different applications never see each other.
- **Account.** One user of your application. It has no password. It is identified by one or more
  **identities** (an email address or a phone number) that the person has proven they control.
- **API keys.** Created by an operator for your application and shown once.
  - A **secret key** (`sk_...`) is for your servers only. Never put it in a browser or a mobile app.
  - A **publishable key** (`pk_...`) is safe to embed in browser and mobile apps. It can only start
    sign-in flows, refresh tokens and sign out. It cannot manage anything.
  - Send either one in the `X-API-Key` header.
- **Access token.** A signed JWT valid for 10 minutes. Send it as `Authorization: Bearer <token>`.
- **Refresh token.** An opaque value valid for 30 days that can be used exactly once to get a new pair.

## Endpoints at a glance

| Method and path | Needs | Purpose |
|---|---|---|
| `GET /v1/whoami` | API key | Check which application and key type your key belongs to |
| `GET /v1/methods` | API key | Which sign-in methods are enabled (`email`, `phone`) |
| `POST /v1/registration/otp` | API key | Ask for a code to register a new identity |
| `POST /v1/registration/verify` | API key | Check the code, create the account, sign in |
| `POST /v1/login/otp` | API key | Ask for a code to sign in |
| `POST /v1/login/verify` | API key | Check the code, sign in |
| `POST /v1/token/refresh` | API key | Exchange a refresh token for a new pair |
| `POST /v1/logout` | API key | End the session of a refresh token |
| `GET /v1/me` | Bearer token | The signed-in account, its identities, roles and permissions |
| `POST /v1/identities/link/otp` | Bearer token | Ask for a code to add another email or phone |
| `POST /v1/identities/link/verify` | Bearer token | Check the code and add the identity |
| `GET /v1/sessions` | Bearer token | The account's active sessions |
| `DELETE /v1/sessions/{session_id}` | Bearer token | Sign one session out |
| `GET /v1/.well-known/jwks.json` | nothing | Public keys for verifying access tokens |
| `GET /v1/roles` | Secret key | List your roles |
| `PUT /v1/roles/{name}` | Secret key | Create a role or replace its permissions |
| `DELETE /v1/roles/{name}` | Secret key | Delete a role |
| `GET /v1/accounts/{account_id}/roles` | Secret key | An account's roles and permissions |
| `PUT /v1/accounts/{account_id}/roles` | Secret key | Set exactly which roles an account holds |
| `GET /v1/accounts/{account_id}` | Secret key | Account summary |
| `POST /v1/accounts/{account_id}/disable` | Secret key | Disable an account (effective at once) |
| `POST /v1/accounts/{account_id}/enable` | Secret key | Enable it again |
| `GET /v1/accounts/{account_id}/export` | Secret key | Everything held about the account |
| `DELETE /v1/accounts/{account_id}` | Secret key | Erase the account and its personal data |

## Registering a new user

1. Ask for a code. The answer is always `202`, whether or not the address is already registered, so
   nobody can use this endpoint to find out who has an account.

```bash
curl -X POST https://auth.example.com/v1/registration/otp \
  -H "X-API-Key: $PUBLISHABLE_KEY" -H "Content-Type: application/json" \
  -d '{"kind": "email", "value": "ada@example.com"}'
```

2. The person receives a 6-digit code by email (or SMS for `"kind": "phone"`, with the number in
   international format such as `+16502532222`). The code works once and expires after 10 minutes.
3. Send the code back. On success you get `201`, the new account and a token pair:

```bash
curl -X POST https://auth.example.com/v1/registration/verify \
  -H "X-API-Key: $PUBLISHABLE_KEY" -H "Content-Type: application/json" \
  -d '{"kind": "email", "value": "ada@example.com", "code": "123456"}'
```

```json
{
  "account_id": "7b0f0c1e-...",
  "token_type": "Bearer",
  "access_token": "eyJ...",
  "access_token_expires_at": "2026-12-07T10:10:00Z",
  "refresh_token": "rt_...",
  "refresh_token_expires_at": "2027-01-06T10:00:00Z"
}
```

A wrong, expired, used or locked code all give the same `400`. If someone registered that address
while the code was outstanding you get `409`.

## Signing an existing user in

Same shape: `POST /v1/login/otp` then `POST /v1/login/verify` with `kind`, `value` and `code`. The
verify step answers `200` with the same token pair. Signing in never creates an account: for an
address nobody registered, the request still answers `202`, no code is sent, and verifying fails
with `400`.

## Keeping the user signed in

Access tokens last 10 minutes. Before one expires, or when you get a `401`, exchange the refresh token:

```bash
curl -X POST https://auth.example.com/v1/token/refresh \
  -H "X-API-Key: $PUBLISHABLE_KEY" -H "Content-Type: application/json" \
  -d '{"refresh_token": "rt_..."}'
```

You get a new access token **and a new refresh token**. Always store the new one: each refresh token
works once. If an old one is sent again (for example because it was stolen), the whole session is
ended and the user has to sign in again.

Be careful with retries: if you send a refresh request and lose the response, the old token is
already used. Treat a `401` on refresh as "sign in again".

Sign out with `POST /v1/logout` and the refresh token. It always answers `204`.

## Calling the account endpoints

Send the access token as a bearer token:

```bash
curl https://auth.example.com/v1/me -H "Authorization: Bearer $ACCESS_TOKEN"
```

`GET /v1/me` returns the account, its verified identities, its roles and its permissions.

**Adding another email or phone.** `POST /v1/identities/link/otp` and `POST /v1/identities/link/verify`
work like registration, with the bearer token. If the address already belongs to an account, the
verify step answers `409`.

**Sessions.** `GET /v1/sessions` lists the active sessions (the current one is marked), and
`DELETE /v1/sessions/{session_id}` signs one out.

## Verifying access tokens in your own backend

Access tokens are ES256 JWTs. Your server can check them without calling this service, using the
public keys at `/v1/.well-known/jwks.json` (cache them; they are served with a 5 minute cache hint).
Check the signature, the expiry, the issuer (the value of `JWT_ISSUER` configured on the service)
and that the audience (`aud`) is **your application's id**.

```python
import jwt

jwks = jwt.PyJWKClient("https://auth.example.com/v1/.well-known/jwks.json")


def verify(token: str):
    key = jwks.get_signing_key_from_jwt(token)
    return jwt.decode(
        token,
        key.key,
        algorithms=["ES256"],
        audience="YOUR-APPLICATION-ID",
        issuer="https://auth.example.com",
    )
```

```javascript
import { createRemoteJWKSet, jwtVerify } from "jose";

const jwks = createRemoteJWKSet(new URL("https://auth.example.com/v1/.well-known/jwks.json"));

export async function verify(token) {
  const { payload } = await jwtVerify(token, jwks, {
    issuer: "https://auth.example.com",
    audience: "YOUR-APPLICATION-ID",
  });
  return payload;
}
```

Claims: `sub` is the account id, `aud` your application id, `sid` the session id, `roles` and
`permissions` are lists, plus `iss`, `iat`, `exp` and `jti`.

**What offline checking cannot know.** If a session is revoked or an account is disabled, a token
you verify offline stays valid until it expires, at most 10 minutes. If you need an instant answer,
call `GET /v1/me` with the token: the service checks the session on every call.

## Roles and permissions

You define roles and give them to accounts from your server with a secret key.

```bash
# Define a role (replaces its permissions if it exists):
curl -X PUT https://auth.example.com/v1/roles/editor \
  -H "X-API-Key: $SECRET_KEY" -H "Content-Type: application/json" \
  -d '{"description": "Writes posts", "permissions": ["posts.read", "posts.write"]}'

# Give an account exactly these roles:
curl -X PUT https://auth.example.com/v1/accounts/$ACCOUNT_ID/roles \
  -H "X-API-Key: $SECRET_KEY" -H "Content-Type: application/json" \
  -d '{"roles": ["editor"]}'
```

Role names are lowercase (`editor`, `billing-admin`). Permission codes are lowercase and may use
`.`, `:`, `_` and `-` (`posts.write`). An account holds up to 20 roles. A role change reaches new
access tokens immediately and existing tokens when they are refreshed (within 10 minutes).

## Managing accounts from your server

With a secret key:

- `GET /v1/accounts/{account_id}` shows the status, identities, roles and number of active sessions.
- `POST /v1/accounts/{account_id}/disable` and `.../enable` switch an account off and on. A disabled
  account's sessions stop working at once and it cannot sign in. It is reversible.
- `GET /v1/accounts/{account_id}/export` returns everything held about the account (for data-access
  requests). The export is recorded in the audit trail.
- `DELETE /v1/accounts/{account_id}` erases the account, its identities, sessions and tokens, and removes
  personal data from its audit history. It cannot be undone.

An account of another application is always reported as not found.

## Using the service from a browser or a mobile app

- Use a **publishable key** and call the service directly; no backend of yours is needed in the middle.
- Cross-origin requests are allowed for `/v1/` (the API uses no cookies). Browsers may send the
  `X-API-Key`, `Authorization` and `Content-Type` headers and use `GET`, `POST` and `DELETE`.
- A publishable key can be copied from your page, so its protection is what it is allowed to do and
  the rate limits, not secrecy. Keep secret keys on servers.
- Store the refresh token carefully (in a mobile keystore, or in memory for a web app) and prefer
  short-lived access tokens in memory.

When you call the sign-in endpoints from your own server on behalf of a user, send the user's IP
address in `X-End-User-IP` together with your **secret** key, so rate limits apply to the user and
not to your server. The header is ignored for publishable keys.

## Rate limits

Defaults (the operator can change them): at most 5 code requests per hour for the same address, 20 per
hour per client IP and 1000 per hour for your whole application, one code request per minute for the
same address and purpose, 300 verification attempts per hour per client IP, 600 refreshes per hour per
client IP, and 5 wrong attempts per code. When a limit is hit you get `429` with a `Retry-After`
header in seconds. If the rate-limit store is down the service refuses with `503` rather than
letting requests through.

## Checklist before you go live

- Secret keys only on servers, publishable keys in client code.
- Verify access tokens against your application id and issuer.
- Treat `401` on a refresh as "sign in again", and always store the newest refresh token.
- Handle `429` by waiting for `Retry-After`, and show a neutral message for `400` on code entry.
- Ask the operator to configure your real email or SMS provider before launch.

## The current session

`GET /v1/session` (bearer token) describes the session the token belongs to: its id, the account and application ids, when it
started and the user agent. `DELETE /v1/session` signs out of that one session; the account's other sessions keep working. It is
the bearer-token counterpart of `POST /v1/logout`, which uses the refresh token.

## Tenants (platform provisioning)

A tenant is an application with its own isolated users. Tenants are registered by the platform itself, using the **secret key of the
platform application**. The platform application is an ordinary application that an operator creates once and names in the
`PLATFORM_APPLICATION_ID` setting; while that setting is empty, tenant registration is switched off. A self-service sign-up page for
tenants is built on top of this: its backend holds the platform key and calls these endpoints.

```bash
curl -X POST https://auth.example.com/v1/tenants \
  -H "X-API-Key: $PLATFORM_SECRET_KEY" -H "Content-Type: application/json" \
  -d '{"name": "Acme Shop", "slug": "acme-shop"}'
```

The answer is `201` with the tenant `id`, its `slug` and its first two keys, **shown once**:

```json
{"id": "5d1c...", "name": "Acme Shop", "slug": "acme-shop",
 "keys": {"secret": "sk_...", "publishable": "pk_..."}}
```

- `POST /v1/tenants` registers a tenant. A slug uses lowercase letters, digits and `-` (up to 50 characters) and some words are
  reserved. A slug that is taken gives `409`.
- `GET /v1/tenants/{tenant_id}` reads a tenant.
- `POST /v1/tenants/{tenant_id}/keys` issues another key (`{"kind": "secret"}` or `{"kind": "publishable"}`), shown once.

Every registration and key issue is recorded in the audit trail with the platform key as the actor.

## Trying the API in Swagger UI

Every endpoint is listed in Swagger UI at `/v1/docs/` of your service, grouped as Service, Sign-in, Tokens, Signed-in user, Keys, Roles and
permissions, Account management and Tenants. Each one shows what it needs, the responses it can return (including the errors, see the
[error reference](error-reference.md)) and a ready-to-send example.

1. Press **Authorize**. Enter your API key for the key scheme, and an access token for the Bearer scheme. The browser remembers them while the
   tab stays open.
2. Open an endpoint, press **Try it out**, adjust the example and press **Execute**.
3. A sign-in journey: `registration/otp` (or `login/otp`), read the code from the email, `registration/verify` (or `login/verify`), copy the
   `access_token` from the answer into the Bearer box, then try `/v1/me` and `/v1/session`.

The same description is available as an OpenAPI file at `/v1/schema/`, which you can import into Postman or use to generate a client.
