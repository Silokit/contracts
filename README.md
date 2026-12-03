# silokit/contracts

The source of truth for Silo Kit SDKs, modules and integrations. *Vibe it. Silo keeps it safe.*

**Version 0.2.0 — draft for review. Not frozen.** Built from the approved v12.1.1 specification,
reviewed against the v12 product specification, with the BDFL's v12.1.2 decisions of 1 Dec 2026.

## Read this first

- **The spec names the domains, folders and rules. Field-level design here is new**: fields, ID
  formats, error codes, endpoints, event payloads, fee rounding and most lifecycles. Review it as
  design work, not as approved specification.
- **v12.1.2:** F5, F7, F8, F9 and F10 are **approved** and tagged as amendments. F1, F4 and F6 stay
  tagged as proposals ([decisions](docs/amendments/v12.1.2-decisions.md)). Domains with open
  proposals are 0.x. F2 (fees) and F3 (chargebacks) were approved on 3 Dec 2026 and change the Escrow
  invariant to include `fee_allocated` and `reversed`.
- **Contracts prove nothing about an implementation.** All 26 proof tests are `implementation_required`.
- **No real money.** Nothing here enables or authorizes live financial operations.

## Status

See [`compatibility/manifest.yaml`](compatibility/manifest.yaml).

| Status | Meaning | Domains |
| --- | --- | --- |
| release_candidate | No open proposal; awaiting review and first implementation | Identity, PERSONA, Module, Audit, Event, Order, Policy, Idempotency, Escrow, Fee, Ledger, Wallet |
| awaiting_amendment | Depends on an open v12.1.2 item | SILO (F4), Payment (F1), Security (F1, F4, F6) |
| preliminary | Not required until a later gate | Domain, Gigs, Deployment, Frontend connection, Readiness |

## Layout

| Path | Contents |
| --- | --- |
| `openapi/v1/` | HTTP API (OpenAPI 3.1) |
| `schemas/` | JSON Schema 2020-12: `common` plus 20 domains |
| `events/` | Event payload schemas and catalogue |
| `state-machines/` | Lifecycles; each transition names its source |
| `conformance/` | Behaviour vectors, non-schema rules, proof-test matrix |
| `fixtures/` | Golden valid and invalid documents (synthetic) |
| `compatibility/` | Version manifest and compatibility policy |
| `security/` | Security rules and never-log list |
| `docs/` | Specifications (v12, v12.1.1), conventions, v12.1.2 proposals and decisions, API mapping, SDK facade rule |

## Validate

```bash
python3 -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt
pytest
```

See [conventions](docs/conventions.md) and [contributing](CONTRIBUTING.md).
