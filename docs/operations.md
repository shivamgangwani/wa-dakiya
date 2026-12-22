# Operations and release evidence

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
