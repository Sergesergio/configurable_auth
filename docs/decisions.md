# Decision log

The main choices behind the service, so the reasons are not lost. Each entry says what was decided and what it costs.

## Architecture

- **Modular monolith, not microservices.** One deployable application split into modules with clear owners, a public interface each,
  and tests that enforce the rules (layers, no cycles, no shared dumping-ground package). It is far simpler to run, and a module
  can be extracted later if there is a real need. Cost: modules share a database and a process.
- **Django ORM used directly in the application layer.** No repository layer, to avoid abstraction nobody needs. The infrastructure
  layer is for things outside the application (Redis, email, SMS, cryptography).
- **Cross-module data uses plain ids and string foreign keys.** Modules import only each other's `public.py`.

## Users and sign-in

- **Isolated application populations.** Uniqueness of an email or phone is enforced by a database constraint per application.
- **Operators and end users are different things.** Operators (Django Admin users, with passwords) live in `operators`; end users
  (`accounts`) hold no credentials at all.
- **Passwordless first.** Email and phone one-time codes: 6 digits, 10 minutes, single use, 5 attempts, stored only as a keyed hash
  bound to the application, purpose and target. Registration and login are separate flows. Cost: signing in depends on email and SMS delivery.
- **Pluggable sign-in methods** through a small interface and a registry, so a new method does not touch the flows.
- **Generic answers.** Code requests always answer 202 and every verification failure looks the same, so the service cannot be used
  to discover who is registered. Cost: errors are less specific for honest users.

## Tokens and sessions

- **Short-lived ES256 access tokens plus a published key set.** Integrators verify offline and the service is not in their request path.
  Cost: a revoked session or disabled account is still accepted by offline verifiers for up to 10 minutes. The service's own API checks the session every time.
- **Refresh tokens are opaque, hashed, used once and rotated, with reuse detection.** Reusing an old token ends the session.
  Cost: a client that loses a refresh response has to sign in again.
- **Roles and permissions inside the token** so decisions can be made offline. Cost: a role change reaches existing tokens within 10 minutes.

## Browsers, mobile apps and servers

- **Two key types.** Secret keys for servers; publishable keys that are safe to embed and can only start sign-in flows, refresh and sign out.
  CORS is open for `/v1/` because no cookies are used; protection comes from what a publishable key may do and from rate limits.

## Safety and privacy

- **Rate limiting is mandatory and fails closed.** If Redis is down, sensitive endpoints refuse rather than allow unlimited tries.
- **The audit trail stores no email addresses or phone numbers**, only a keyed fingerprint, and rate-limit rejections are not recorded (an attacker could fill the table).
  Rows are append-only, deleted only by the retention job (90 days).
- **Accounts can be disabled (reversible, effective at once), exported and erased.**

## Operations

- **Static files from the app container (WhiteNoise)**, images in GitHub Container Registry, deployment over SSH with docker compose,
  Caddy for HTTPS, approvals for production.
- **Backups on the server plus a documented off-server copy.** The server copy protects against mistakes, not against losing the server.
- **Every scripted step is verified before it is committed**: lint, format, the whole test suite, the same Bandit as CI, and a real run of the feature.

## Tenants, libraries and messaging

- **Tenants are applications, registered through the API by the platform application's secret key.** It reuses the existing key system
  instead of inventing a second credential, and it can be switched off by leaving one setting empty. Cost: there is no built-in
  self-service portal; one is built on top of the API.
- **django-allauth is not the engine for end users.** It expects its users to be the project's `AUTH_USER_MODEL` (here: operators), makes
  email unique across the whole database and has no notion of an application, which would break per-application isolation and
  rewrite the existing code. Its headless API covers signup, login, email verification, login by code, session, logout and JWT refresh, and
  we cover the same ground with our own endpoints. Where it does fit is the operators' own sign-in (multi-factor authentication for Django
  Admin) and, later, social login as a plug-in sign-in method.
- **Django REST Framework** is the API layer throughout.
- **RabbitMQ is the agreed message broker for Celery**, with Redis kept for rate limits and caching. **Kafka** is a possible future extension for
  streaming events to other systems; nothing depends on it today. RabbitMQ is implemented: it carries the Celery task messages in development and production; Redis keeps rate limits, caching and task results. RabbitMQ 4.3 and later need Kombu 5.7 or newer, which is pinned.
