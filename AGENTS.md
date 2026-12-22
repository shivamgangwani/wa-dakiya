# Working in waDakiya

Read README.md, docs/architecture.md, the relevant domain contract and the assigned milestone. Use specifications/README.md for ordering. If asked to continue, pick the earliest unchecked task with completed dependencies. Stop at that task's boundary unless assigned a larger scope.

1. Inspect git status, preserve unrelated edits and outline the observable behaviour. Resolve conflicts in favour of the owner's latest decision and record any contract change.
2. Translate each acceptance case into a failing automated test where feasible. Use PostgreSQL for locking and constraints, frozen clocks for scheduling and synthetic fixtures for customer data. No live Meta calls in CI. Mock mode must deny outbound provider traffic.
3. Implement the smallest complete change. Keep HTTP handlers thin, put invariants in services and database constraints. All entry points use the same authorization and send policy. No business-specific code, broker, JS application server or new infrastructure without a documented decision.
4. Review migrations and rollback implications. Do not log bodies, tokens, PINs or signed URLs. Never publish, push, provision services or send live messages as part of routine development.
5. Run python3 tests/check_spec.py and relevant tests. From M1.1 run uv run ruff check ., uv run pytest and uv run python manage.py check. From M1.2 check migration drift and Compose configuration too.
6. Update affected contracts, mark only verified tasks complete and record test evidence in the change description. Report skipped checks, risks and next task. Do not claim live interoperability from mocks.

A milestone passes only when every task and its exit check pass. Never mark a hardware target met from a laptop benchmark. No licence selection or publication without owner approval.
