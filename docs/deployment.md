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
