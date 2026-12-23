# Operations and release evidence

## Local Compose installation

Follow the [setup instructions](../README.md) for a new installation. Compose rejects missing or empty `DJANGO_SECRET_KEY` and `PGPASSWORD` before startup. Keep the generated file private and backed up. Use `docker compose config --quiet` because the full configuration includes secrets. Changing the password in the file alone does not update an initialized PostgreSQL role.

PostgreSQL stores data in the project’s `pgdata` volume. After PostgreSQL is ready, web applies migrations and collects admin assets into a shared volume before starting Gunicorn. A failed setup command stops web startup. Caddy and the mock worker wait for web liveness. Only Caddy publishes a port. Web, worker and database use an internal network without an external route. No provider integration is enabled.

Check `docker compose ps` and `GET /api/v1/health` for liveness. Stop with `docker compose down` and resume from the same directory with `docker compose up --wait`. Preserve the project name, secrets and volumes. Adding `--volumes` deletes users and other database data.

M1.2 adds no schema changes. Back up persistent databases before upgrades. To roll back this stack, stop Compose without deleting volumes and run the previous compatible code against the same database. Restore a matching backup if the schema is incompatible.

### Upgrade from M1.2

Back up PostgreSQL first. Keep the original secrets and project name. To enable synthetic credential writes, generate a separate 32-byte random key with `openssl rand -hex 32` and save it privately as `CREDENTIAL_KEY` in the existing `.env`. Keep a protected backup separate from the database. A missing or malformed key disables writes with HTTP 503. Changing this key without re-encrypting the data makes existing ciphertext unreadable. No live connection or key rotation is provided.

Run `docker compose up --build --wait`. The new migrations add role grants, audit events, business settings and an encrypted installation credential. Existing staff receive no automatic grants. Use a superuser to assign roles. Deactivate accounts referenced by audit records instead of deleting them.

To roll back, stop the stack and restore the pre-upgrade backup with the matching code and secrets. Reversing the migrations drops the new data, including audit history. The earlier dashboard uses staff-only access, so review staff flags before reopening it.

### Upgrade from M1 to M2.1

Back up PostgreSQL and run `docker compose up --build --wait`. The new tables start empty. [Demo seeding](../README.md#seed-the-offline-demo) is opt-in and uses the internal network with no provider calls. Only mock business accounts are supported. PostgreSQL rejects updates and deletes on consent records, so record a withdrawal as a new event.

Reversing the M2.1 migrations drops the sender, contact, consent, template and message data, including the consent protection trigger. Restore the matching backup and code for rollback.

### Upgrade from M2.1

Back up PostgreSQL and run `docker compose up --build --wait`. The migrations add application, hashed API key and receipt tables and a verification flag on consent records. Earlier grants remain effective unless withdrawn. Earlier records are never assumed to be verified regrants. Run the updated seed command only after migration.

Use `issue_api_key APPLICATION --scope messages:send` through the management CLI and capture stdout privately as shown in the [README](../README.md). Repeat `--scope` for additional permissions. Issuing another key keeps existing keys active. Add `--rotate` to revoke all prior keys of that application when issuing the replacement. Keep the application name stable for retries. No plaintext token is recoverable from the database.

Reversing these migrations removes key hashes, consent verification flags and replay protection while leaving messages behind. Restore the matching backup and code instead of accepting retries against an empty receipt table.

### Upgrade from M2.2

Back up PostgreSQL and run `docker compose up --build --wait`. Migration `messaging.0002_mock_history` seeds one initial history event for each existing message. The worker automatically processes eligible queued and scheduled mock messages, including existing submissions. Issue a key with `messages:read` to poll status. Rolling back the migration drops attempt and history tables. Restore the matching backup and code to recover the pre-upgrade state.

The worker completes each local simulation in one database transaction. No network transport or external credentials are used. For a deterministic scenario on an isolated demo stack, stop the worker with `docker compose stop worker`, submit a fresh message, then run `docker compose exec web python manage.py runworker --once --scenario reversed`. This processes the oldest due message. Other choices are `success`, `duplicate` and `rejection`. Resume normal processing with `docker compose start worker`. For local development outside Compose use `uv run python manage.py runworker` in a separate shell with the same environment.

## Deployment gates

M1 must document fresh Compose installation, generated secrets, migrations, admin creation and health checks. Demo defaults to mock with no real provider egress. Test mode allows only explicitly authorized recipients. Live requires deliberate administrator activation. Separate credentials, queued jobs and destinations by mode. Never promote demo jobs into live mode.

Before release validate encrypted credential storage with keys outside the database, key rotation, CSRF, secure cookies, permission boundaries, upload restrictions, webhook validation, outbound network restrictions, redacted logs and retention. Disable telemetry by default. Exercise disk pressure, restart recovery, bounded logs and graceful shutdown.

Back up PostgreSQL and private media consistently. Store encryption keys separately and test restore on a clean host. Verify message counts, media access and paused jobs before re-enabling transmission. Document upgrade, rollback and migration compatibility. Keep sending disabled during disaster recovery until uncertain sends are reconciled.

## Capacity experiment

Target one 1 GB VPS including OS, Docker, PostgreSQL, Caddy, web and worker. Seed 25,000 contacts, 500,000 messages and three numbers. Simulate ten active inbox users, 2,000 submissions per day and a 10 requests/s burst. Use a deterministic local provider simulator with callbacks and an external load driver.

Provisional test settings: 24 hours including one 60-second burst within the daily total. Record CPU, OS, disk, swap, dataset distribution, versions, latency percentiles, peak host memory, queue age, callback lag and database size. Require no OOM kill, lost committed messages or duplicate transmissions in the controlled success run. Require queue recovery within five minutes after burst with a healthy simulator. Report retries and unknowns separately in fault runs. These are targets, not measured performance or Meta throughput guarantees.

## Reference migration

Keep the business application outside this repository. Its transactional outbox records one dispatch event with stable ID, number, external party ID, PIN and link. Treat the PIN and link as secrets. Map fields in the dashboard, reproduce local sending hours and verify consent evidence. Verify incumbent number ownership, portability, approved templates and billing before cutover.

Compare mock output with the existing system without sending twice. Pilot allowlisted recipients. Switch one cohort at a time with exactly one active sender path per dispatch. Reconcile pending and uncertain sends before switching back. Keep provider rollback available until receipts, costs and inbox operation are accepted. Recheck the planned June–July 2027 pilot and October 2027 subscription deadline with the owner.
