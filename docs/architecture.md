# Architecture decisions

## ADR 01 · One deployment per business

Django modular monolith, Ninja REST API, Django templates, HTMX, Bootstrap 5 and vanilla JS. Gunicorn serves HTTP behind Caddy. Docker Compose runs web, worker, PostgreSQL and proxy. Use uv, Ruff, pytest-django and GitHub Actions. Pin compatible versions at M1. No Redis, Celery or Node runtime. SDK is a separate Python package in this repository using HTTP only.

## ADR 02 · Persistence and ownership

| Domain | Records and constraints |
| --- | --- |
| accounts | User, role grants, audit trail. Set custom user before first migration |
| connections | BusinessAccount, unique provider PhoneNumber ID, encrypted Credential |
| contacts | Contact unique phone, nonunique external ID, JSON metadata, Label, append-only ConsentRecord |
| templates | TemplateVersion keyed by account, provider template, locale and revision |
| events | EventDefinition, versioned EventMapping and EventOccurrence with at most one outbound message |
| messaging | Message, MessageAttempt, MessageStatusEvent and Media. Unique provider message ID per sender when present |
| inbox | Conversation unique by sender and contact, Assignment, InternalNote, SavedReply, ReadPosition unique by user and thread |
| scheduling | Weekly business hours, timezone and overrides |
| developers | Application, hashed APIKey, sanitized request log and IdempotencyRecord |
| jobs | BackgroundJob with due time, priority, lease owner, fencing token, attempts and expiry |
| webhooks | Inbound receipt, deduplicated event, subscriber endpoint and per-event delivery |
| analytics | Effective-dated rate, message cost revision and rebuildable daily totals |

Index jobs by runnable state and due time, conversations by assignee and last activity, messages by conversation and time plus ID. Use UTC internally and IANA zones for business schedules. Public IDs are opaque. Use decimal monetary values with currency.

## ADR 03 · Durable work

Write domain changes and outbox jobs in one transaction. Claim small batches using FOR UPDATE SKIP LOCKED. Commit before network I/O. Fence completions by lease token. Recover stale jobs only when safe. A crashed worker after marking transmission started leaves an uncertain outcome for reconciliation. Prioritise urgent jobs with bounded fairness for older work. Use one worker process initially and bound media buffers and database connections.

## ADR 04 · Media

Default to a private persistent filesystem volume. Optional S3-compatible backend behind the same interface. Validate type, size and authorization. Stream uploads and downloads. Use opaque object keys and expiring access. Configure retention separately for media, messages and technical logs. Cleanup removes bytes and leaves a tombstone. Report failed deletions and retry. Exercise both backends with synthetic files.
