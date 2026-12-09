# Runbook

How to operate the service. For first-time server setup and releases see [deployment](deployment.md).
In the commands below, run them in the deploy directory on the server, and set `IMAGE_TAG` first
(`export IMAGE_TAG=<the deployed tag>`). Use `docker compose -f compose.prod.yaml` on a server and plain
`docker compose` on your laptop. `docker compose ... exec web` runs a command inside the running app container.

## Daily and weekly checks

- The uptime monitor on `https://<domain>/health/` is green.
- `docker compose -f compose.prod.yaml ps` shows every service `healthy` (beat has no health check and shows `running`).
- The newest backup is recent: `docker compose -f compose.prod.yaml run --rm --no-deps --entrypoint ls backup -l /backups`.
  Make sure a copy of it also exists off the server.
- Disk space: `df -h` and `docker system df`.
- Skim the audit trail in Django Admin (Audit events) for spikes of `login.failed`, `registration.failed` or any
  `refresh.reuse_detected`.
- Review the dependency pull requests Dependabot opens.

## Releasing and rolling back

A merge to `main` builds the image and, once deployments are enabled, deploys staging then production
(production waits for an approval). A deploy pulls the image, runs migrations in a one-off container, then restarts the services.

To roll back to an earlier image:

```bash
export IMAGE_TAG=sha-<previous commit>
docker compose -f compose.prod.yaml up -d
```

Migrations are not undone by a rollback, which is why migrations must stay compatible with the previous release.
If a bad migration damaged data, restore from a backup (below).

## Secrets: what each one does and what rotating it costs

| Secret | What it protects | Effect of changing it |
|---|---|---|
| `OTP_HMAC_KEY` | Hashes of one-time codes and rate-limit keys | Codes issued before the change stop working and counters reset. Do it at a quiet time. |
| `API_KEY_HMAC_KEY` | Hashes of API keys | **Every API key stops working.** Only do this after a compromise, and then create new keys for each application. |
| `JWT_PRIVATE_KEY_B64` and `JWT_KEY_ID` | Signing of access tokens | Rotate with the procedure below; done correctly nobody is signed out. |
| `DJANGO_SECRET_KEY` | Django Admin sessions and the audit fingerprints | Operators must sign in again, and new audit events can no longer be matched with old ones by fingerprint. |
| `POSTGRES_PASSWORD` | The database | Change it in the database and in `.env`, then restart (below). |
| Email and SMS provider credentials | Delivery of codes | Update `.env` and restart `web`, `worker` and `beat`. |

**Rotate the token signing key without signing anyone out:**

1. Fetch the current public key: `curl https://<domain>/v1/.well-known/jwks.json` and copy the single entry in `keys`.
2. Generate a new key: `docker compose -f compose.prod.yaml run --rm --no-deps web python manage.py generate_jwt_key`.
   Put the printed line in `.env` as the new `JWT_PRIVATE_KEY_B64`, set a new `JWT_KEY_ID` (for example `key-2`), and set
   `JWT_RETIRED_PUBLIC_JWKS` to a JSON list containing the entry you copied: `[{"kty": "EC", ...}]`.
3. Deploy (or `docker compose -f compose.prod.yaml up -d --force-recreate web worker beat`).
4. After at least 15 minutes (the 10 minute token lifetime plus the 5 minute key cache) remove the retired entry and deploy again.

**Change the database password:**

```bash
docker compose -f compose.prod.yaml exec postgres psql -U <user> -d <db> -c "ALTER USER <user> PASSWORD '<new>'"
# edit POSTGRES_PASSWORD in .env, then:
docker compose -f compose.prod.yaml up -d --force-recreate web worker beat backup
```

## Backups and restore

See [deployment](deployment.md) for how backups work and the restore commands. A backup you have never restored is a hope, not a
backup: rehearse a restore into a scratch database after any change to the backup setup.

## Incident playbooks

**An API key was leaked.** In Django Admin, open the key under Api keys and set a revoked time. It stops working at once. Create
a replacement and give it to the integrator. A leaked *secret* key is serious (it can manage roles and accounts): check the
audit trail for `role.*` and `account.*` events by that key (the actor is `api_key:<prefix>`). A leaked *publishable* key is
low impact: it is meant to be public.

**A refresh token was reused (`refresh.reuse_detected` events).** The service already ended that session. One event can be a
buggy client that retried a request; many events for one account suggest theft. Disable the account if you suspect it
(Admin: Accounts, action "Disable selected accounts"), investigate with the audit trail, then enable it again.

**A user's account is compromised or must be cut off now.** Disable the account (Admin action, or `POST /v1/accounts/{id}/disable`
with a secret key). Its sessions stop working at once, including access tokens, as far as this service is concerned. Offline
verifiers in the integrator's backend accept an already-issued token for up to 10 minutes.

**Sign everyone out.** Rotate the signing key without keeping the old one (steps 1 to 3 above, skipping the retired entry). Every
access token stops verifying at once, and refresh then issues tokens with the new key. To also end every session, revoke them in
Admin (Sessions, filter by application, select all, action "Revoke selected sessions").

**Users report no codes arrive.** Check the logs for `Challenge delivery failed`:
`docker compose -f compose.prod.yaml logs --since 1h worker | grep -i "delivery failed"`. Usually the email or SMS provider is down or its
credentials changed. Codes are only sent for an identity that makes sense (a new identity for registration, an existing one for login),
and a request for the same address within a minute is refused with `429`.

**Everything returns 503 on code requests, verification or refresh.** The rate limiter fails closed when Redis is unreachable.
Check `docker compose -f compose.prod.yaml ps redis` and its logs, and restart it if needed. Requests that do not use the limiter keep working.

**`/v1/.well-known/jwks.json` returns 503.** `JWT_PRIVATE_KEY_B64` is missing or invalid. Production refuses to start without it, so
this usually follows a bad edit of `.env` and a restart.

**The disk is full.** Logs rotate (10 MB x 5 per container) and dangling images are pruned on deploy. Look at `docker system df`,
the `backups` volume and the Postgres volume. Do not delete volumes by hand.

**A bad migration or accidental data loss.** Stop `web`, `worker` and `beat`, restore the most recent good backup (see
[deployment](deployment.md)), then start them. You lose what was written after that backup.

## Looking things up

```bash
# What happened to one account (replace the id):
docker compose -f compose.prod.yaml exec web python manage.py shell -c "
from apps.audit.public import find_events
for e in find_events(account_id='<account id>'):
    print(e.created_at, e.event, e.outcome, e.actor, e.metadata)
"

# Run the housekeeping jobs by hand:
docker compose -f compose.prod.yaml exec web python manage.py shell -c "
from apps.audit.application.retention import purge_old_events
from apps.authentication.application.housekeeping import purge_expired_challenges
from apps.tokens.application.housekeeping import purge_expired_refresh_tokens
print(purge_old_events(), purge_expired_challenges(), purge_expired_refresh_tokens())
"
```

An email address or phone number is never stored in the audit trail, only a fingerprint. To find the events about one
address, compute its fingerprint in the shell with `apps.audit.domain.fingerprint.target_fingerprint(application_id, kind, value)`
(this module is internal to the service, so use it only in a shell) and filter on `target_fingerprint` in Admin.

## Routine maintenance

- Keep the server patched and Docker current.
- Merge Dependabot updates after CI passes; read the changelog for anything touching authentication.
- Once a quarter, rehearse a restore and review who has access to Django Admin and to the servers.
- Keep at least one operator you trust besides yourself.

## RabbitMQ (the task broker)

Celery sends its messages (for example "email this one-time code") through RabbitMQ. Redis is still used for rate limits, caching and task results.

- **Is it healthy?** `docker compose -f compose.prod.yaml ps rabbitmq` should say `healthy`.
- **How many messages are waiting?**
  `docker compose -f compose.prod.yaml exec rabbitmq rabbitmqctl list_queues name messages consumers`.
  The queue called `celery` should have at least one consumer (the worker). A `messages` number that keeps growing means the worker is
  down or too slow: check `docker compose -f compose.prod.yaml logs --since 30m worker`.
- **If RabbitMQ is down**, requests that need to send a message (code requests) fail until it is back; everything else keeps working. Messages
  that were already queued survive a restart because the data lives on the `rabbitmq_data` volume.
- **Change the password:** edit `RABBITMQ_PASSWORD` in `.env`, then
  `docker compose -f compose.prod.yaml exec rabbitmq rabbitmqctl change_password "$RABBITMQ_USER" '<new password>'` and
  `docker compose -f compose.prod.yaml up -d --force-recreate web worker beat`. Use letters, digits, `-` and `_` only (the password goes into a URL).
- **Upgrading RabbitMQ** (the version is pinned in `compose.prod.yaml`): read the release notes first, upgrade one minor version at a time, and
  keep Kombu at the version pinned in `pyproject.toml` or newer, because RabbitMQ 4.3 and later reject the control queues that older Kombu declares.
- **Kafka** is not used. It remains a possible future extension for streaming events to other systems.
