# Product requirements · v1

An external application owns business events and customer relationships. waDakiya handles transmission, delivery evidence, consent, replies and cost estimates. No mandatory external service beyond Meta. A developer can explore all core workflows offline.

## Administration

Use a restrained developer dashboard with keyboard navigation, compact tables, visible filters, empty states and detail views. Setup collects administrator, timezone, weekly hours and sender defaults. Guide the operator through Meta credentials, permission checks, callback verification, number discovery, template sync and an explicit test send to an allowlisted number. Show the failed step and an actionable remedy. Never echo a saved secret.

Sync templates manually and periodically. Show status, category, language, header, body, footer, variables and sample previews. Validate named or positional parameters and supported media. Only approved, available templates may transmit. Authoring stays in Meta.

Only the dashboard edits event mappings. Select event, sender, locale, template, source fields, hours, priority and expiry. Preview with synthetic data before enabling. One enabled mapping per event, sender and locale. No YAML, mapping API or executable expressions. Record the editor and version.

## Customers

One contact per normalized E.164 number across the installation. Multiple contacts may share an indexed external ID. Preserve arbitrary JSON metadata. Administrators choose fields, captions and order for display. No schema builder. Support manual creation, inbound upsert, API, labels, export, deletion and CSV import with column mapping, dry run, row errors and explicit duplicate handling. Do not infer consent from imports.

Record grants and withdrawals with purpose, source, effective time, actor and evidence reference. Global suppression overrides purpose grants. An explicit verified regrant is required to clear a withdrawal. Match configurable stop keywords as whole normalized messages. Preserve incoming messages and route ambiguous requests to staff. Check consent on enqueue and immediately before send. A customer enquiry permits an eligible service response within its window, never general enrolment. Block automated sends under global suppression.

## Inbox

Desktop shows a conversation list, thread and contact panel. At 360 CSS pixels use separate screens with sticky composer, large controls, accessible focus and preserved list position. Keep customer replies and private notes visually distinct, with separate submit actions. Surface offline, pending, failed and retry states. Poll incrementally when visible and back off when hidden. Never jump to the bottom while reading older messages.

Search history and filter by unread, assigned, unassigned, open and resolved. Store read positions per user. Reopen resolved threads on inbound messages. Include saved replies, assignment history, agent attribution, labels and private notes. Support images, video, voice/audio, documents, locations, contacts, reactions and quoted replies within provider capabilities. Preserve unsupported inbound types as labelled placeholders. Offer native outbound actions only after capability verification.

Show remaining service time per sender and contact. At 24 hours since the last customer message switch to approved templates. Enforce server-side at transmission. Never extend the window on employee replies.

## Access

| Role | Scope |
| --- | --- |
| Administrator | All settings, credentials, employees, display fields and audit |
| Manager | All conversations, assignments, contacts, consent, templates, event mappings and reporting |
| Agent | Assigned threads, replies, notes and permitted contact fields only |
| Developer | Delegated API scopes, technical logs, webhook settings and dashboard event mappings |

Combine granted roles. Default deny. Apply object filters to search, exports, attachments, counters and direct URLs. Developer access alone confers no inbox access. Limit webhook subscriptions to delegated data scopes.

### Foundation access

Use `/login/` for the dashboard. Active superusers bootstrap Administrator access. Other users need an explicit role, including Django staff. A user with any grant can see their own role list. Only Administrators can open `/dashboard/settings/`, change the installation timezone, replace a credential, grant or revoke roles and read the latest 50 audit events. Grants combine and take effect on the next request. Django admin remains a separate tool for provisioning users.

The business timezone defaults to UTC. Changes use IANA names and leave stored timestamps in UTC. Role, timezone and credential changes commit together with their audit events. Each event records the actor and time, plus the affected user and role or the old and new timezone when applicable. Credential events contain no credential value.

## Reporting

Filter by dates, sender, template, application, category and destination market. Show counts by status, queue depth and age, failures by cause, delivery latency and daily/monthly spend. Use submitted cohorts for delivery rates and delivered cohorts for observed reads. Show denominators and incomplete receipt coverage. Export CSV. Separate free, charged and unknown pricing. Never present an estimate as an invoice.

## Deferred

Campaigns, bulk sends, segmentation, automated replies beyond consent handling, bots, AI, catalogues, interactive builders, buttons/lists, Flows, CRM, n8n, additional SDKs, PWA and push. Reconsider other channels only as a separate product decision. No multi-business tenancy or unofficial WhatsApp transports.
