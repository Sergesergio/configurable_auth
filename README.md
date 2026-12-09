# Configurable Auth Service

A reusable, multi-application authentication service built with Django. Each application that
integrates with it gets its own isolated population of users. People sign in without passwords,
using one-time codes sent to their email address or phone number. The service issues short-lived
signed access tokens and rotating refresh tokens, manages roles and permissions, and keeps an audit
trail of security events.

## What it gives you

- **Isolated applications.** Users, identities, sessions, tokens, roles and permissions all belong
  to one application. The same email address can exist in several applications.
- **Passwordless sign-in.** Email and phone one-time codes, with separate registration and login
  flows and optional linking of more identities later. New sign-in methods plug in through a small
  interface.
- **Safe tokens.** Access tokens are ES256 JWTs valid for 10 minutes that integrators verify offline
  with the published keys. Refresh tokens are opaque, used once and rotated, and reusing an old one
  ends the session.
- **Abuse protection.** Redis rate limits on every code request and verification, generic answers
  that never reveal whether an account exists, and limits that fail closed.
- **Roles and permissions** per application, carried inside the access token.
- **Account lifecycle.** Disable and re-enable (effective at once), export, and erase an account.
- **Audit trail** that never stores an email address or phone number, plus retention and scheduled
  clean-up jobs.
- **Operations built in.** Docker Compose for development and production, CI, deployment over SSH
  with approvals, automated backups with a tested restore.

## Quick start (local)

You need Docker with Compose and a shell (on Windows, use WSL and keep the project on the Linux
filesystem).

```bash
cp .env.example .env
# Put random values in DJANGO_SECRET_KEY and POSTGRES_PASSWORD. For example:
python3 -c "import secrets; print(secrets.token_urlsafe(48))"

docker compose up --build -d
docker compose exec web python manage.py migrate

# Create the key that signs access tokens, and restart the services that need it:
printf '\n' >> .env
docker compose exec -T web python manage.py generate_jwt_key >> .env
docker compose up -d --force-recreate web worker beat

# Create your first operator (a person who can use Django Admin):
docker compose exec web python manage.py createsuperuser
```

Then open:

- Django Admin: http://localhost:8000/admin/
- Swagger UI, every endpoint with Try it out: http://localhost:8000/v1/docs/
- The same API as an OpenAPI file (import it into Postman or generate a client): http://localhost:8000/v1/schema/
- Local mailbox for the codes the service emails: http://localhost:8025
- RabbitMQ management page (task queues; user `auth`, password from `RABBITMQ_PASSWORD`, default `auth_dev_password`): http://localhost:15672
- Health check: http://localhost:8000/health/

In the admin, add an **Application**, then add API keys for it under **Api keys**. The full key is
shown once, right after you save. Now follow the [integration guide](docs/integration-guide.md).

## Everyday commands

```bash
docker compose exec web python -m pytest -q          # tests
docker compose exec web ruff check . && docker compose exec web ruff format --check .
docker compose exec web python manage.py check
docker compose logs -f web worker                    # watch the logs
docker compose down                                  # stop (keeps your data volume)
```

Never run `docker compose down -v` on a stack whose data you want to keep: `-v` deletes volumes.

## How the code is organised

A modular monolith: one deployable Django application made of independent modules under `apps/`.

| Module | Responsibility |
|---|---|
| `applications` | Integrating applications and their API keys, API key authentication |
| `accounts` | End users of an application (no credentials), enable, disable, erase |
| `identities` | Emails and phone numbers, unique per application |
| `authentication` | Sign-in flows, one-time codes, rate limits, the sign-in method registry, most of the HTTP API |
| `sessions` | Signed-in periods, revocation |
| `tokens` | Access tokens (JWT), refresh tokens, published keys |
| `authorization` | Roles and permissions |
| `notifications` | Email and SMS delivery through replaceable adapters |
| `audit` | The append-only audit trail |
| `operators` | The people who run the service and use Django Admin |

Each module has `api`, `application`, `domain`, `infrastructure` and `tests`, and other modules may
only import its `public.py`. Tests enforce this. See [architecture](docs/architecture.md).

## Documentation

- [Integration guide](docs/integration-guide.md): how an application uses the service.
- [Error reference](docs/error-reference.md): status codes and what they mean.
- [Architecture](docs/architecture.md): modules, rules and how each feature works.
- [Deployment](docs/deployment.md): servers, secrets, releases, backups.
- [Runbook](docs/runbook.md): operating the service, rotating secrets, handling incidents.
- [Decision log](docs/decisions.md): the main choices and why they were made.

## Working on the code

Work in small branches and pull requests. CI runs Ruff, Django checks, a migration check, the tests,
Bandit, pip-audit and builds the Docker images. Run the same checks locally before you push:

```bash
docker compose exec web sh -c "ruff check . && ruff format --check . && python manage.py check && python manage.py makemigrations --check --dry-run && python -m pytest -q"
```
