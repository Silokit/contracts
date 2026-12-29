# Security contracts

Normative rules shared by all SDKs and modules. Schemas are in `schemas/security/`.

- **Deny by default.** Missing Policy, unverifiable membership or unavailable required Audit fails closed.
- **Silo context.** Server-established, immutable per request. `X-Silo-Id` is a routing hint.
- **Connection pools.** Set context per transaction; reset or discard on return; use database safeguards (such as row-level security) where supported.
- **Webhooks.** Verify signatures over raw bytes. No financial effect until every check passes.
- **Never log.** See `never-log.json`.
- **Never delegable.** An agent acting for a person never pays, moves money, signs in, changes recovery, delegates, grants consent or erases (D73 AG5). See `never-delegable.json`.
- **Modules.** Reviewed, signed, pinned and scanned. Signing is not a sandbox.
- **Live money.** Blocked unless a valid enablement record matches the running release.
  This cannot stop a person who modifies self-hosted code. On a self-hosted installation the
  installation owner holds platform security authority and approves live money in place of the BDFL
  (F6, decided 2026-12-01; legal review pending, so the enablement schema still requires both approvals).

## Principal threats for implementers to test

| Threat | Required control |
| --- | --- |
| Caller swaps Silo ID | Trusted resolver; membership and Policy checks |
| Pooled connection keeps another tenant's context | Per-transaction context; reuse tests |
| Webhook replayed or sent to another Silo's endpoint | Route, signature, account, intent, amount and dedup checks |
| Double spend | Locks or serializable isolation; uniqueness constraints |
| Retry after provider timeout pays twice | Unknown state blocks a second movement |
| Restore undoes a revocation, freeze or deletion | Control journal replay (F4) |
| Audit tail removed | Signed checkpoints in independent storage |
