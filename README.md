# waDakiya

A self-hosted WhatsApp Business messaging service and mobile-first shared inbox for developers, small businesses and agencies. One business per installation, multiple sending numbers. Only the official Meta Cloud API in production.

**Stage M0 · specification only.** There is no running server yet. The first implementation task is M1.1. No public licence has been granted.

## Start a development session

Open this directory in Codex and give it this instruction.

> Read AGENTS.md and implement M1.1 only. Run the specified checks, report evidence and limitations, and leave M1.2 for a separate review.

- [Product and permissions](docs/product.md)
- [Architecture decisions and data model](docs/architecture.md)
- [API and delivery contract](docs/contract.md)
- [Operations, performance and migration](docs/operations.md)
- [Ordered implementation backlog](specifications/README.md)
- [Release restrictions](LICENSING.md)

Run `python3 tests/check_spec.py` to check the planning files. Product behaviours in the milestones are acceptance criteria for future automated tests. The checker only validates planning structure and links.

## First demonstration

A developer seeds an offline instance, submits a dispatch notification twice with one key, sees one message delivered, simulates a customer reply and reads it on a phone. Build the outbound part by M2 and the mobile reply path by M6. Keep the demo free of real credentials and customer data.
