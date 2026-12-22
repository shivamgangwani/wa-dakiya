# HTTP and message contract · proposed v1

Prefix /api/v1. Scoped bearer keys, HTTPS, JSON, ISO 8601 UTC timestamps, E.164 numbers, cursor pagination, request IDs and per-application limits. Return errors with code, human detail, field errors and request_id. Use 401 for invalid credentials, 403 for permission denial, 404 for invisible objects, 409 for conflicts, 422 for validation and 429 with Retry-After for throttling.

| Route | Operations |
| --- | --- |
| /messages | POST direct send, GET filtered history |
| /messages/{id} | GET state, POST to /cancel or /retry subpaths |
| /events | POST event, GET /events/{id} for result |
| /contacts | POST upsert by phone, GET search, PATCH /contacts/{id} and POST /contacts/{id}/consent |
| /templates and /phone-numbers | GET available options |
| /conversations | GET accessible threads, POST /conversations/{id}/messages for replies |
| /analytics/usage and /analytics/costs | GET reports |
| /health | GET minimal liveness without credentials, protect diagnostic details |

## Equivalent examples

POST /messages with Idempotency-Key dispatch-1234

```json
{"sender":"num_demo","to":"+12025550123","template":"order_dispatched","language":"en","parameters":{"reference":"1234"},"priority":"normal","expires_in":172800}
```

POST /events with the same business key as an alternative integration path

```json
{"sender":"num_demo","name":"order.dispatched","language":"en","contact":{"phone":"+12025550123","external_id":"party_18"},"properties":{"dispatch_id":"1234"}}
```

Configure reference from properties.dispatch_id in the dashboard. Missing mapping, missing variable or ambiguous sender fails before queuing. Resolve explicit sender or a single configured default. Store immutable resolved parameters and mapping version. Revalidate current template compatibility before sending.

Require Idempotency-Key for send and event submission. Uniqueness spans both paths per application, including rotated keys. Compare canonical route and payload hash. Identical replay returns original receipt, different requests conflict. Retain keys at least through terminal state plus the documented replay period. Atomic creation returns 202 only after commit, including id, status, created_at, scheduled_at and message_id for events. Poll for current state.

## Transmission

Queued or scheduled → processing → accepted → sent → delivered → read. Persist provider events even when intermediate states are missing. Do not regress on late receipts. Record failures independently and flag contradictory outcomes. Cancel only before claim. Permit retry only on confirmed eligible failures. Track expired, suppressed, cancelled, failed and unknown separately.

Use scheduled_at as earliest time. Apply event then template then global weekly schedule by precedence. Use opening inclusive and closing exclusive. Handle overnight ranges and daylight-saving changes. Expiry wins over retries. Urgent bypass requires explicit permission. Recheck availability, consent, service window and expiry before each attempt.

Retry confirmed transient rejections with capped exponential backoff, jitter and provider guidance. Never auto-resend ambiguous timeouts. Persist an attempt before I/O. Reconcile unknown results from trustworthy correlation or require operator review. Store the operator decision and duplicate risk.

## Webhooks

Verify Meta challenge and signed raw POST body. Durably store verified receipts before acknowledging. Split batches, deduplicate each event, tolerate receipts arriving before API responses and quarantine malformed items. No network work in the request handler beyond persistence.

Expose message.accepted/sent/delivered/read/failed/expired/cancelled/suppressed/received/unknown, contact.created/updated/opted_in/opted_out and conversation.opened/assigned/resolved as individual event names. Deliver at least once. Use stable event ID, timestamp, type and data. Sign timestamp plus raw body with endpoint secret, publish verification fixtures and replay tolerance. Retry transient failures, log sanitized outcomes and allow authorized replay with original event ID. Restrict destinations to safe HTTPS addresses, revalidate resolved addresses on connect and reject redirects to private networks.

## Provider verification before live work

Record the tested Graph API version, permissions, subscribed fields, template components, media limits, error classification and current policy checks. Record fixture provenance without customer content. Recheck before each provider upgrade.

- https://developers.facebook.com/documentation/business-messaging/whatsapp/overview
- https://business.whatsapp.com/policy
- https://business.whatsapp.com/products/platform-pricing
