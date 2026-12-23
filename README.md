# waDakiya

A self-hosted WhatsApp Business messaging service and mobile-first shared inbox for developers, small businesses and agencies. One business per installation, multiple sending numbers. Only the official Meta Cloud API in production.

**M2 complete.** The local Compose stack runs Django, Gunicorn, Caddy, PostgreSQL and a mock delivery worker. No public licence has been granted.

## Run locally with Docker Compose

Use Docker Compose v2 and OpenSSL. From the repository root, generate secrets once for a new installation. The subshell refuses to overwrite an existing `.env`. Exported shell variables take precedence over this file, so start in a clean shell.

```sh
(
  set -euC
  umask 077
  key=$(openssl rand -hex 48)
  password=$(openssl rand -hex 32)
  credential_key=$(openssl rand -hex 32)
  printf 'DJANGO_SECRET_KEY=%s\nPGPASSWORD=%s\nCREDENTIAL_KEY=%s\n' "$key" "$password" "$credential_key" > .env
)
docker compose config --quiet
docker compose up --build --wait
docker compose exec web python manage.py createsuperuser
curl -fsS http://127.0.0.1:8080/api/v1/health
```

Sign in at [Django admin](http://127.0.0.1:8080/admin/login/). Caddy exposes HTTP on loopback only. Set `WEB_PORT` in `.env` to change port 8080. See [operations](docs/operations.md) for startup, persistence and rollback.

### Sign in with least privilege

1. As the bootstrap superuser, [add a user](http://127.0.0.1:8080/admin/accounts/user/add/) with a password. Leave staff, superuser and Django permissions unchecked.
2. Open [business settings](http://127.0.0.1:8080/dashboard/settings/), select that user and grant only Agent. Confirm the grant appears in the audit history.
3. In a private window, [sign in](http://127.0.0.1:8080/login/) as the Agent. The dashboard shows Agent and direct access to business settings returns 403.

Use synthetic credentials only. For an existing M1.2 database, read the [upgrade notes](docs/operations.md) before starting.

Run `sh tests/check_compose.sh` to verify a clean installation with Docker, Python 3, OpenSSL and curl. It uses a random project name, synthetic secrets and an ephemeral loopback port, then removes the test containers and volumes.

## Seed the offline demo

After Compose starts, run the command twice to check repeatability.

```sh
docker compose exec web python manage.py seed_demo
docker compose exec web python manage.py seed_demo
```

For local development after migration, use `uv run python manage.py seed_demo`. On a fresh database the command creates one mock account, sender `num_demo` (+12025550100), contact `party_18` (+12025550123), synthetic utility consent grant and approved English `order_dispatched` template. Both phone numbers use the fictional 555-01xx range.

The second run keeps the same records. It preserves consent withdrawals and disabled templates. A conflicting contact at the demo number aborts the transaction. No credential or message is created.

## Submit a mock message twice

After seeding, run this in a private shell with tracing disabled. The management command emits a new bearer token once. The example keeps it out of the command line and uses the default loopback port.

```sh
token=$(docker compose exec -T web python manage.py issue_api_key demo --scope messages:send --scope messages:read)
for attempt in 1 2; do
  receipt=$(printf 'Authorization: Bearer %s\n' "$token" | curl -fsS -H @- \
    -H 'Content-Type: application/json' -H 'Idempotency-Key: dispatch-1234' \
    -d '{"sender":"num_demo","to":"+12025550123","template":"order_dispatched","language":"en","parameters":{"reference":"1234"},"priority":"normal","expires_in":172800}' \
    http://127.0.0.1:8080/api/v1/messages)
  printf '%s\n' "$receipt"
done
id=$(printf '%s' "$receipt" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
for poll in 1 2 3 4 5; do
  result=$(printf 'Authorization: Bearer %s\n' "$token" | curl -fsS -H @- \
    "http://127.0.0.1:8080/api/v1/messages/$id")
  printf '%s\n' "$result"
  printf '%s' "$result" | python3 -c 'import json,sys; sys.exit(json.load(sys.stdin)["status"] != "delivered")' && break
  sleep 1
done
unset token
```

Both submissions return the same queued receipt. The status lookup shows one simulated delivery. Changing the reference while reusing the key returns 409. This example uses Python 3 and curl. No provider calls occur. See the [API contract](docs/contract.md) for scopes and replay rules.

To simulate a later read, run `docker compose exec web python manage.py simulate_receipt "$id" read`. Repeating the same receipt leaves the history unchanged. For all four receipt scenarios and a fresh exit check, run `sh tests/check_compose.sh`.

## Local development with uv

Install uv and use a disposable PostgreSQL 17 database. For example, with Docker running and port 5432 free, run the following in one shell.

```sh
uv sync --locked
export DJANGO_SECRET_KEY="$(uv run python -c 'import secrets; print(secrets.token_urlsafe(50))')"
export CREDENTIAL_KEY="$(uv run python -c 'import secrets; print(secrets.token_hex(32))')"
export PGHOST=127.0.0.1 PGPORT=5432 PGDATABASE=wadakiya PGUSER=postgres
export PGPASSWORD="$(uv run python -c 'import secrets; print(secrets.token_urlsafe(32))')"
docker run --rm -d --name wadakiya-dev -p 127.0.0.1:5432:5432 \
  -e POSTGRES_DB="$PGDATABASE" -e POSTGRES_PASSWORD="$PGPASSWORD" postgres:17
until docker exec wadakiya-dev pg_isready -h 127.0.0.1 -U postgres -d wadakiya; do sleep 1; done
uv run python manage.py migrate
uv run python manage.py createsuperuser
uv run python manage.py runserver
```

Visit [health](http://127.0.0.1:8000/api/v1/health) for public liveness or [dashboard](http://127.0.0.1:8000/dashboard/) to sign in. Use the same role setup as Compose on port 8000.

Stop the development server with Ctrl+C. With the same environment, run the checks below. The database user needs permission to create a test database. Pytest blocks Python network sockets. PostgreSQL uses libpq. No Meta credentials are needed.

```sh
python3 tests/check_spec.py
uv run ruff check .
uv run python manage.py check
uv run pytest
```

When finished, `docker stop wadakiya-dev` discards the database, including all users. For a persistent database, back up before migrating. Reversing the initial accounts migration drops user data and affects dependent migrations.

## Project documentation

- [Product and permissions](docs/product.md)
- [Architecture decisions and data model](docs/architecture.md)
- [API and delivery contract](docs/contract.md)
- [Operations, performance and migration](docs/operations.md)
- [Ordered implementation backlog](specifications/README.md)
- [Release restrictions](LICENSING.md)

Run `python3 tests/check_spec.py` to check the planning files. Product behaviours in the milestones are acceptance criteria for future automated tests. The checker only validates planning structure and links.

## First demonstration

A developer seeds an offline instance, submits a dispatch notification twice with one key, sees one message delivered, simulates a customer reply and reads it on a phone. M2 covers the outbound part. The mobile reply path is planned for M6. Keep the demo free of real credentials and customer data.
