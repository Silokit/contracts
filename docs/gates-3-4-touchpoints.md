# Gate 3 / Gate 4 touchpoints (D29)

**Status: DRAFT, contract-author design; readiness questions decided by the BDFL (§4, D35).** Not approved specification. Domains
`readiness`, `domain` and `deployment` are `preliminary`.

[v12.1.7](amendments/v12.1.7-d29-gates-3-4-parallel.md) (D29) lets Gate 3 and Gate 4 be built at the
same time, on one condition: they meet only through contracts defined first. There are two meeting
points. This note explains the contracts for both, so each side can build and test against the
contract without waiting for the other.

| Touchpoint | Producer (Gate 3) | Consumer (Gate 4) | Contract |
| --- | --- | --- | --- |
| Readiness checks | Readiness runner, with checks registered by `module-launch`, `module-domain` and others | `module-deploy`: a production deploy needs a `ready` report | `schemas/readiness/*`, rules `readiness.*` |
| Domain connection | `module-domain`: points a hostname at a deployment | `module-deploy`: asks to connect; repoints on rollback | `schemas/domain/connection*`, `state-machines/domain-connection.v1.yaml`, rules `domain.*` |

Neither side depends on the other's code. Both depend on `module-core-contracts` only (§5.3).

## 1. Readiness

The spec's foundations:
- **P15:** readiness is proven by evidence-based checklists, never by an estimated percentage.
- **v12:** the Live Agent runs the 32-item check; if any item fails it says NOT READY and the deploy
  is blocked.
- **Gate 3** delivers readiness checks.

The design has three parts:

- **Checks are registered, not hard-coded.** A module registers each check it owns with a
  `check-definition`. The definition gives the check's key (for example `domain.dns_ok`), whether it
  blocks a deploy, which environments it applies to, and which of the v12 32 items it implements.
  New modules add checks without anyone editing a central list.
- **A report is bound to what it checked.** Each report covers one Silo, one environment and one
  `artifact_digest`. It has an expiry and a digest over its own contents, and it is audited. A
  rebuilt artifact needs a new report.
- **Unknown blocks.** A check that can't run (timeout, adapter down) reports `unknown`, and a blocking
  `unknown` blocks exactly as `failed` does. The schema makes a `ready` verdict with a failed or
  unknown blocking check invalid, and makes a `not_ready` verdict without a stated cause invalid too.
  A `passed` result must carry evidence.

`module-deploy` only reads reports. It can't create, edit or override one (rule `readiness.writer`).
A production deployment records the `readiness_report_id` it started on, so the audit trail shows
which evidence let it through.

## 2. Domain connection

Gate 4's acceptance test: "a test application is deployed, connected to a domain and rolled back
successfully". The connection is its own record, so neither module reaches into the other's tables:

```
requested ──point──▶ pointing ──verified──▶ connected ──disconnect──▶ disconnected
    │                   │   ▲                  │
    └──failure──▶ failed ◀──┘   └───repoint─────┘
                  │  └─retry─▶ requested
                  └─disconnect─▶ disconnected
```

- **Moving to `pointing`** needs three things: the domain is `active`, the deployment is `succeeded`,
  and there is an approved DNS change (a sensitive change, v12.1.1 §11.3).
- **Moving to `connected`** needs an issued certificate (schema-enforced) and the hostname actually
  serving that deployment.
- **Rollback repoints, never disconnects.** Before a deployment reaches `rolled_back`, every connected
  hostname points at `previous_deployment_id` (new guard `connected_domains_repointed`). The
  rollback's own approved change covers the repoint, so a rollback never waits for a second approval.
- At most one live connection exists per hostname and environment.

## 3. Gigs pay through escrow (Gate 3 → Gate 2)

Gate 3's acceptance test: a user "hires a tester, approves work and processes a simulated payment".
`module-gigs` depends only on `module-core-contracts`, but the escrow lives inside `module-ecommerce`
(the financial engine, D31 C3). So gigs needs a port, `Escrow\ConditionalEscrows`, which the
financial engine implements.

The port is deliberately narrow. Inside the financial engine, order code builds release evidence and
asserts facts such as `funding_verified: true`. A separate module must never be able to do that. Gigs
names only the escrow, the gig and an idempotency key. The engine then:
- builds the evidence from its own records;
- refuses when the escrow belongs to a different gig (new field `escrow.gig_id`) or when the approver
  isn't the escrow's payer.

| Gig step | Money (financial engine) |
| --- | --- |
| `assign` | The client accepts one worker's own application (rule `gig.consent`: nobody becomes a payee without applying). Opens the escrow: payer the client, payee that worker, expected the gig price, `gig_id` set. The worker can't be the client |
| `start` | Allowed only when the escrow is `HELD` (funded through a payment intent) |
| `approve` (client) | Releases the full held amount with `delivery_condition_met` evidence in the same transaction. If the release is refused (freeze, recovery pause, Policy), the approval rolls back |
| Dispute | Opened on the escrow. The gig follows the outcome: `RELEASED` → `approved`, `SETTLED_SPLIT` → `settled` (new terminal state), `REFUNDED` → `cancelled` |
| `cancel` | Needs no escrow, or one that is `CANCELLED`, `EXPIRED` or `REFUNDED`. Now possible from every non-terminal state, so a rejected gig can end |

Fees on gigs wait on F2, the same as orders.

## 4. Decisions (BDFL, 3 Dec 2026, D35)

1. **Core's Live Agent runs readiness checks and issues the report** (v12; v12.1.1 §11.2). Modules
   register checks; `module-launch` provides most of them. `generated_by` stays `readiness-runner`.
2. **A production report is valid for 1 hour** (`expires_at`).
3. **Only production deploys need a `ready` report.** Staging and development may deploy without one
   (`readiness_report_id: null`).
4. **Which of the v12 32 items block** is set by each check's `blocking` flag; the mapping of the 32
   items to checks arrives with `module-launch`.

## 5. Not covered here

- Endpoints: `POST /readiness/runs`, `GET /readiness/reports/{report_id}`, `POST /domain-connections`,
  `GET /domain-connections/{connection_id}` are in the OpenAPI. Repointing on rollback is internal to
  `module-deploy` → `module-domain` (`DomainConnections::repoint`), not a public endpoint.
- Hosting adapters, DNS provider adapters and certificate issuance: these are internal to each module.
