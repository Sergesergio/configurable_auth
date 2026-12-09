# Architecture

Modular monolith: one deployable Django application, organised as independent modules
under `apps/`. Enforced by `tests/test_architecture.py`.

## Module layout

    apps/<module>/
        api/             DRF views, serializers, URLs (no business logic)
        application/     use cases and orchestration
        domain/          business rules and Django models (domain/models.py)
        infrastructure/  database access, Redis, SMTP/SMS adapters, external services
        tests/
        apps.py          Django AppConfig
        public.py        the ONLY file other modules may import

## Rules

1. Layer imports inside a module: api -> application, domain; application -> domain,
   infrastructure; infrastructure -> domain; domain -> nothing else.
2. A module imports another module only through `apps.<other>.public`.
3. No circular dependencies between modules.
4. No generic shared package (`common`, `shared`, `utils`, `helpers`, `core`).
5. External providers (email, SMS) are reached through adapters in `infrastructure/`.
6. Cross-module operations and database transactions are explicit in `application/` code.

## Notes

- The `sessions` module has Django label `auth_sessions` to avoid clashing with
  `django.contrib.sessions`.
- Extracting a module later should only require replacing its `public.py` with a client.
- Django discovers models through `apps/<module>/models.py`, which only re-exports the models
  defined in `domain/models.py`.
- Django Admin users live in the `operators` module (`operators.Operator` is
  `AUTH_USER_MODEL`). End users are `accounts.Account` rows scoped to an `applications.Application`
  and hold no credentials.
- Services use the Django ORM directly; there is no repository layer. `infrastructure/` is for
  Redis, email, SMS and other external systems.
- Generated migrations are excluded from Ruff.
- Identities (email or phone) are rows in `identities.Identity`, unique per
  (application, kind, normalized value) by a database constraint. Emails are lowercased; phone
  numbers are stored as E.164 and must be entered in international format.
- Module dependencies so far: identities -> accounts -> applications.
- Notifications: `domain/ports.py` defines `EmailSender` and `SmsSender`; adapters live in
  `infrastructure/`. The active adapter is chosen by `NOTIFICATIONS_EMAIL_SENDER` and
  `NOTIFICATIONS_SMS_SENDER` settings, so switching provider is a settings change.
  Email uses SMTP settings (Mailpit in development); SMS has no real provider yet.
- Rate limiting (mandatory, Redis): `authentication/domain/ports.py` defines `RateLimiter`; the
  fixed-window Redis adapter (`infrastructure/rate_limit.py`) sets the counter and its expiry in
  one transaction. Keys are keyed HMACs so no email, phone or IP is stored in Redis. OTP requests
  are limited per identity (per application) and per client IP; `issue_otp` requires `client_ip`.
  If Redis is unreachable the limiter fails closed (`RateLimiterUnavailable`).
- API keys (`applications.ApiKey`): `sk_...` secret keys for servers, `pk_...` publishable keys
  that are safe to embed in browser and mobile apps and may only call end-user flows. Only an
  HMAC hash (`API_KEY_HMAC_KEY`) is stored; the full key is shown once. DRF authenticates every
  `/v1` request from `X-API-Key`; the authenticated application is `request.user`.
- Client IP: behind a proxy the address is taken `TRUSTED_PROXY_COUNT` entries from the right of
  `X-Forwarded-For`; only secret keys may declare an end-user IP (`X-End-User-IP`).
- CORS is open (`*`) for `/v1/` because the API uses no cookies; protection comes from keys,
  restricted publishable-key permissions and rate limits.
- Access tokens (to come) are signed JWTs valid for 10 minutes; refresh tokens rotate.
- Code requests: `POST /v1/registration/otp` and `POST /v1/login/otp` answer an identical 202 whether
  or not the identity exists. IP, identity, per-application and resend-cooldown limits are enforced
  first, on every path. A Celery task then decides whether to send (a new identity for registration,
  an existing one for login); the code itself is generated in the worker and never travels in task
  arguments.
- Refresh tokens (`tokens` module): opaque `rt_...` values with 256 bits of randomness, stored only as
  a SHA-256 hash, valid for 30 days and usable exactly once. Every refresh rotates the token inside one
  transaction. Presenting an already-used token revokes the whole session (reuse detection).
  `POST /v1/token/refresh` and `POST /v1/logout` live in the `authentication` module, which applies the
  per-IP rate limit and the application check (a token only works with its own application's API key).
- Verify endpoints (`authentication` module): `POST /v1/registration/verify` checks the code, then creates
  the account, its verified identity and a session in one transaction and returns tokens (201, or 409 if the
  identity was registered in the meantime). `POST /v1/login/verify` checks the code and opens a session; it
  never creates an account. The code is verified in its own transaction first so wrong guesses are always
  counted. Every wrong, expired, used or wrong-purpose code gives the same 400. Verification is also
  limited per client IP.
- Account endpoints (`authentication` module): `Authorization: Bearer <access token>` is authenticated by
  `AccessTokenAuthentication`, which also checks the session is still active, so revoking a session takes
  effect at once. `GET /v1/me` returns the account and its identities. `POST /v1/identities/link/otp` and
  `/link/verify` add and verify another email or phone (a code is only sent for an identity that does not
  exist yet, and the request answers 202 either way; an identity owned by another account gives 409 at the
  verify step, which is safe because the caller just proved they own it). `GET /v1/sessions` lists the
  account's active sessions and `DELETE /v1/sessions/{id}` signs one out. CORS allows the Authorization
  header and DELETE for browsers.
- Audit trail (`audit` module): an append-only `AuditEvent` table written through
  `apps.audit.public.record_event`, which is best effort (it never raises and writes in its own
  savepoint). Events: code requests, registration, login, identity linking, session revocation,
  refresh-token reuse, and API key creation or revocation. Each row records who (`account:<id>`,
  `operator:<id>` or `system`), the application, account and session, the client IP and a small flat
  metadata dict. An email or phone number is never stored: only a keyed one-way fingerprint, so events about
  the same address can still be correlated. Rate-limit rejections are deliberately not recorded, because an
  attacker could otherwise fill the table. Rows are shown read-only in Django Admin and deleted only by the
  retention job (`AUDIT_RETENTION_DAYS`, 90 by default). `audit` depends on no other module.
- Housekeeping (Celery Beat, see `CELERY_BEAT_SCHEDULE`): expired one-time codes (1 day after expiry),
  expired refresh tokens (7 days after expiry) and old audit events are deleted in batches.
- Roles and permissions (`authorization` module): a `Role` belongs to one application and holds a list of
  permission codes (lowercase, for example `posts.write`); a `RoleAssignment` gives an account a role, and
  the account and role must be in the same application. An account's permissions are the union of its
  roles' permissions. Access tokens carry `roles` and `permissions` claims, and `GET /v1/me` shows them, so
  integrators can decide offline; a change reaches new tokens at once and existing ones within 10 minutes
  (the next refresh). Integrators manage roles with a SECRET API key only (`GET /v1/roles`,
  `PUT`/`DELETE /v1/roles/{name}`, `GET`/`PUT /v1/accounts/{id}/roles`); publishable keys get 403.
  Operators can also edit roles in Django Admin. Every change is audited.
- What a publishable key may call: request and verify codes, refresh and sign out. Everything that manages
  data (roles today) needs a secret key; account endpoints need the user's bearer token.
- Sign-in methods (`authentication` module): the flows never talk to email or SMS directly. They ask a
  registry (`AUTH_METHODS` in settings) for the method that handles an identity kind, through the small
  `AuthMethod` interface in `domain/methods.py`: `normalize(value)`, `request(application, value, purpose)`
  to start a challenge, and `verify(application, value, purpose, proof)` which returns the proven identity or
  raises `ProofInvalid`. Email and phone one-time codes are two plug-ins (`otp_methods.py`) that share the
  existing code engine. Rate limits, the audit trail, sessions, tokens, roles and the HTTP API are
  unchanged by what method proved the identity. `GET /v1/methods` lists what is enabled.
  To add a method: (1) write a class with `kind`, `normalize`, `request` and `verify`; (2) list it in
  `AUTH_METHODS`; (3) if it proves a new KIND of identity, teach the `identities` module that kind
  (its choices and normalization). Failures must raise `ProofInvalid` (or `ChallengeDeliveryFailed` when a
  provider is down) so every method gets the same generic answers.
- Account lifecycle (`accounts` and `authentication` modules): an account is `active` or `disabled`.
  `sessions.get_active_session` refuses a session whose account is disabled, and every access-token check
  and refresh goes through it, so disabling takes effect at once everywhere and is reversible. Integrators use
  a SECRET key: `GET /v1/accounts/{id}` (summary), `POST .../disable`, `POST .../enable`,
  `GET .../export` (everything held, for data-access requests; the export is audited) and
  `DELETE /v1/accounts/{id}` (erasure). Erasure deletes the account row, and database cascades remove its
  identities, sessions, refresh tokens and role assignments; it also deletes one-time-code rows for its email
  addresses and phone numbers and scrubs the IP address and fingerprint from its audit events (the events
  stay, without identifying anyone), then records `account.erased`. Operators can do the same in Django
  Admin. An account of another application is always reported as not found.
- Messaging (RabbitMQ): Celery publishes tasks to RabbitMQ (`amqp://`), Redis is kept for rate limits, caching and task results. The compose
  files set `CELERY_BROKER_URL` for web, worker and beat themselves. Kombu is pinned to 5.7 or newer for RabbitMQ 4.3 and later. Kafka is a
  possible future extension and nothing depends on it.
