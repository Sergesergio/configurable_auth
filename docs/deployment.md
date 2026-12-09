# Deployment

CD builds the production image on every push to `main`, publishes it to GitHub
Container Registry, then deploys staging and (after approval) production over SSH.
Deploy jobs stay OFF until `DEPLOY_ENABLED` is set (see "Turning deployments on").

## What you need to provide

| Item | Where it goes | Notes |
|------|---------------|-------|
| Staging VPS address | Environment `staging` secret `SSH_HOST` | Not created yet |
| Production VPS address | Environment `production` secret `SSH_HOST` | Not created yet |
| SSH user on each VPS | Secret `SSH_USER` | A dedicated deploy user, in the `docker` group |
| Deploy SSH private key | Secret `SSH_PRIVATE_KEY` | Separate key per environment; public half in the server's `authorized_keys` |
| Server host key line | Secret `SSH_KNOWN_HOSTS` | Output of `ssh-keyscan -t ed25519 <host>`; verify the fingerprint against your provider's console |
| Deploy directory on server | Environment variable `DEPLOY_PATH` | For example the deploy user's home subfolder |
| Domain for each environment | Environment variable `DEPLOY_DOMAIN` | DNS A record pointing at that VPS |
| Real `.env` on each server | `<DEPLOY_PATH>/.env` | Copy `.env.prod.example`, fill in; never commit |

## One-time server setup (each VPS)

1. Install Docker Engine and the Compose plugin (follow Docker's official instructions for your distribution).
2. Create a deploy user, add it to the `docker` group (this is root-equivalent, so protect the key), and add the public deploy key to its `~/.ssh/authorized_keys`.
3. Allow inbound 22, 80 and 443 only.
4. Create `DEPLOY_PATH`, then create `.env` in it from `.env.prod.example` with real values (strong random `DJANGO_SECRET_KEY` and `POSTGRES_PASSWORD`; `DOMAIN` and `DJANGO_ALLOWED_HOSTS` set to the environment's domain). Restrict it: `chmod 600 .env`.
5. Point the domain's DNS A record at the server before the first deploy, so Caddy can obtain a certificate.

## GitHub configuration

1. Settings -> Environments: create `staging` and `production`.
2. On `production`: enable **Required reviewers** and restrict deployment branches to `main`. This is the approval gate.
3. Add each environment's secrets (`SSH_HOST`, `SSH_USER`, `SSH_PRIVATE_KEY`, `SSH_KNOWN_HOSTS`) and variables (`DEPLOY_PATH`, `DEPLOY_DOMAIN`).
4. Recommended: protect `main` and require the CI checks to pass before merging, since CD builds whatever lands on `main`.

## Turning deployments on

Only after the steps above: Settings -> Secrets and variables -> Actions -> Variables ->
new repository variable `DEPLOY_ENABLED` = `true`. Until then deploy jobs are skipped.

## Rolling back

On the server, in `DEPLOY_PATH`, redeploy an earlier image tag (see the package's tag list on GitHub):

    export IMAGE_TAG=sha-<previous-commit>
    docker compose -f compose.prod.yaml up -d

## Known gaps

- No automatic migrations: the custom user model (`AUTH_USER_MODEL`) must be settled before the first production migration.
- No production email settings yet (added with the notifications module's email adapter).
- No database backups yet; set up before storing real data.
- Each server `.env` must define `OTP_HMAC_KEY` and `API_KEY_HMAC_KEY` (long random secrets that
  stay stable: changing them invalidates outstanding codes and all API keys) and, behind Caddy,
  `TRUSTED_PROXY_COUNT=1`.

## Migrations, first admin and backups

- **Migrations run in every deploy**, after the new image is pulled and before the new containers start
  (`manage.py migrate --noinput` in a one-off container). Old containers keep serving while it runs, so write
  migrations that are safe for the previous version of the code (add things first, remove them in a later
  release).
- **First admin (once per server).** After the first deploy, create the operator who can use Django Admin:

      cd <DEPLOY_PATH>
      export IMAGE_TAG=<the deployed tag>
      docker compose -f compose.prod.yaml run --rm --no-deps \
        -e DJANGO_SUPERUSER_EMAIL=you@example.com -e DJANGO_SUPERUSER_PASSWORD='a long passphrase' \
        web python manage.py createsuperuser --noinput

  Then change that password from the admin and clear it from your shell history.
- **Backups.** The `backup` service writes a verified, compressed dump (`auth-<timestamp>.dump`) to the
  `backups` Docker volume every `BACKUP_INTERVAL_SECONDS` (default daily) and keeps `BACKUP_RETENTION_DAYS`
  days (default 14). They live on the same server, which protects against mistakes and bad migrations but
  NOT against losing the server, so copy them off the machine regularly (object storage or another host).
  Treat dumps as sensitive: they contain email addresses and phone numbers.
- **Take a backup now:** `docker compose -f compose.prod.yaml run --rm --no-deps backup --once`
- **List backups:** `docker compose -f compose.prod.yaml run --rm --no-deps --entrypoint ls backup -l /backups`
- **Restore** (this replaces the database contents):

      docker compose -f compose.prod.yaml stop web worker beat
      docker compose -f compose.prod.yaml run --rm --no-deps --entrypoint /bin/sh backup \
        /scripts/restore.sh /backups/auth-<timestamp>.dump
      docker compose -f compose.prod.yaml up -d

  Rehearse a restore into a scratch database (`createdb restore_test`, then run the restore with
  `-e PGDATABASE=restore_test`) before you ever need it for real.
- **Logs** rotate automatically (10 MB x 5 files per container). **Resource limits** are set per service in
  `compose.prod.yaml`; raise them if your server is larger.
- **Weekly dependency audit** runs in GitHub Actions (`security-audit.yml`) and Dependabot opens update pull
  requests. In GitHub, protect `main` (Settings, Branches): require a pull request and the `Lint, test and
  security checks` and `Build Docker image` checks.

## Platform application and tenant registration

Tenants are registered through `POST /v1/tenants` with the secret key of a special "platform" application. To switch it on:

1. In Django Admin, add an Application named for example `Platform` and, under Api keys, a **secret** key for it. Copy the key when
   it is shown (once).
2. Put the application's id (shown in its admin page) in the server's `.env` as `PLATFORM_APPLICATION_ID=<id>` and restart
   `web`, `worker` and `beat`.
3. Keep the platform secret key only in the backend that provisions tenants. Leaving `PLATFORM_APPLICATION_ID` empty switches tenant
   registration off.

## RabbitMQ settings

The server's `.env` needs `RABBITMQ_USER` and `RABBITMQ_PASSWORD` (letters, digits, `-` and `_` only). `compose.prod.yaml` builds the broker address from
them, so a leftover `CELERY_BROKER_URL` in `.env` is ignored. The deploy starts RabbitMQ together with Postgres and Redis before it runs migrations.
