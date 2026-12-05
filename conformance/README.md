# Conformance

An SDK conforms to a pinned contracts version when it:

1. Accepts every `fixtures/valid` document and rejects every `fixtures/invalid` one.
2. Produces the stated result for every case in `conformance/vectors`.
3. Allows only transitions listed in `state-machines`. Guards must be enforced by the SDK.
4. Passes the implementation proof tests listed in `proof-tests.yaml`.

`reference/rules.py` keeps the vectors self-consistent. It is not an SDK and has no storage,
concurrency or authorization. Passing this repository's tests says nothing about any implementation.

## Rules schemas cannot express

Implementations must enforce these.

| Rule | Requirement |
| --- | --- |
| money.single-currency | All amounts in one object use one currency unless it is a journal or FX record |
| ledger.balance | Debits equal credits per currency; line currency is the account's currency; all accounts belong to the journal's Silo |
| ledger.fx | A conversion balances each currency through `fx_clearing` accounts and records rate and source |
| order.totals | `line_total = quantity × unit_price`; `total` is the sum of line totals |
| fee.cumulative | Fee for a release leg = fee on cumulative released gross minus fees already charged; fixed, minimum and maximum apply to the cumulative figure; refunds carry no fee; a leg whose fee is not below its gross is rejected |
| allocation.remainder | Largest remainder; ties to the bytewise-lowest key |
| escrow.invariant | See `schemas/escrow/amounts.schema.json`; one leg in flight at a time |
| evidence.independence | `independent_approver` differs from `submitted_by` |
| review.independence | The two reviewers differ from each other and from the author; both verdicts are `approved`; commit and digest match the running release; reviews cover financial and security areas |
| freeze.reversal | The reverser has authority for the scope and is not in `subject_principal_ids` |
| idempotency.retention | `retain_until` is at least 90 days after `completed_at`; business uniqueness constraints outlive it |
| change.digest | `approval.proposal_digest` equals the digest being executed; approver is not the proposer |
| recovery.order | No operation is enabled while a required check is not `passed` |
| audit.chain | RFC 8785 hash chain, contiguous sequence, verified against signed checkpoints |
| readiness.binding | A production deployment starts only on a `ready` report for the same Silo, environment and `artifact_digest`, not expired at start, whose `report_digest` verifies. Any new artifact needs a new report. The deployment records `readiness_report_id` |
| readiness.unknown | A check that cannot run reports `unknown`, which blocks like `failed`. No check passes by default, on timeout or on adapter error |
| readiness.writer | Only the readiness runner writes reports; `module-deploy` reads them and cannot create, edit or override one. A blocked deploy is audited with the report's blocking failures |
| readiness.coverage | A report includes a result for every registered check whose `environments` include the report's environment. A missing result is `unknown` |
| domain.connection | `point` needs the domain `active`, the deployment `succeeded` and an approved DNS change; `connected` needs an issued certificate and the hostname serving that deployment. At most one non-terminal connection per hostname and environment |
| domain.rollback | A rollback repoints every connected hostname to `previous_deployment_id` before the deployment reaches `rolled_back`; it never disconnects them |
| gig.escrow | Assigning a worker opens the gig's escrow through the financial engine: payer the client, payee the worker, expected the gig price, `escrow.gig_id` the gig. The worker is never the client. Work starts only when the escrow is `HELD` |
| gig.approval-releases | Approval by the client releases the full held amount with `delivery_condition_met` evidence, `condition_ref` the gig, in the same transaction; if the release is refused (freeze, recovery pause, Policy), the approval rolls back |
| gig.release-binding | The financial engine builds release and refund evidence from its own records. `module-gigs` names only the escrow, the gig and the idempotency key; the engine refuses when `escrow.gig_id` differs or the approver is not the escrow's payer |
| gig.money-follows-escrow | Disputes, refunds and splits live on the escrow. The gig follows: `RELEASED` → `approved`, `SETTLED_SPLIT` → `settled`, `REFUNDED` → `cancelled`. A gig never holds a balance |
| gig.consent | A worker is assigned only by accepting their own `submitted` application; the applicant is the caller's persona and is never the client. Accepting one application declines the others; closing the gig declines all that are still submitted |
| fee.collection | A fee entitlement is collected only by one journal from `fee_payable` into the platform's wallet in the same Silo, recorded on the entitlement. It leaves that wallet only through the ordinary payout flow and its withdrawal evidence. Fees are never taken from held funds or from another Silo |
| chargeback.shortfall | A confirmed reversal larger than what is held records the excess as `shortfall`: a `reversal_receivable` owned by the escrow's payee. It is collected from the payee's available wallet balance, never making it negative; what remains can be written off to the platform's `loss` account only by an approved, audited decision. A failed in-flight leg's returned funds cover shortfall first |
| chargeback.unfundable | An approved leg that a reversal leaves without held funds is cancelled with result `unfundable`. Paying it again needs a new approval, new evidence and a new leg; it is never partly paid |
| identity.auth-ref-unique | An authentication reference (`provider`, `subject`) belongs to at most one PERSON in the Hub. Creating a PERSON or linking a reference that already belongs to another PERSON is refused (`VALIDATION_FAILED`); linking one the PERSON already has changes nothing |
| identity.lookup | `findPersonByAuthRef` answers only an exact (`provider`, `subject`) match, to a principal allowed `READ` on `person` with action class administrative (an application's integration service principal). A missing reference is `RESOURCE_NOT_FOUND`; there is no listing or partial search |
| identity.erasure | Erasure is refused while the PERSON has unsettled funds, an open dispute or a legal hold in any Silo. It writes a `person_data` tombstone in the Hub and in every Silo where the PERSON holds or held a PERSONA, durably before anything is erased; tombstones are re-applied after a restore. Ledger, escrow and audit records are never deleted: their personal fields are de-identified (`retain_restricted` where the retention plan says so). The PERSON ends `erased` and its PERSONAs `revoked` |
| policy.install | A new document is `proposed` with a `security_policy` sensitive change bound to its `document_digest` (RFC 8785 of the document). It becomes `active` only when that change is authorized for the same digest by an approver who is not the proposer (change.digest), with a version above the active one; in the same transaction the previous active document becomes `superseded`. At most one active document per Silo. A Silo with no active document denies everything. A Silo's first document is installed by a platform operator acting in the platform-owned Silo |
| idempotency.atomic-completion | The idempotency record's completion (status and stored result) commits in the same transaction as the operation's business effect: neither is ever visible without the other |
| event.broker-delivery | A broker publisher delivers outbox messages at least once, in `sequence` order per aggregate. A message is `published` only after the broker acknowledges it. Consumers deduplicate by `event_id` and commit their receipt with their effect |
| service.binding | An escrow serves exactly one order, gig or service. A service escrow's `service_ref` is fixed once set |
| service.operator | Only the escrow's operator (the application service principal that created it) records delivery, releases and refunds a service escrow, each under Policy (`DELIVER`, `RELEASE`, `REFUND` on `escrow`) and audited. Neither party can release or refund it; both can open a dispute |
| service.amount | A service escrow's expected amount is the product's price; for a payer-chosen product it is `chosen_amount`, which must be at least the price (minimum), at most `maximum` when set, and the minimum plus a whole number of `step`s. No other caller-supplied amount is accepted |
| product.payer-chosen | A payer-chosen product is used only by service escrows; an order line for one is refused |
| service.payer | A service escrow's payer is a PERSONA. A payer without an account is a guest PERSON (`auth_ref` provider `app-guest:<application>`) with a `guest` PERSONA (D41 P2) |
| service.hold | Recording delivery sets `delivered_at` and `release_after = delivered_at + hold_seconds` on every escrow of the service. A release is refused before `release_after`, while a dispute is open, or before delivery |
| service.expiry | An escrow not delivered by `expires_at` can only be refunded |
| service.together | Escrows with the same `service_ref` (a top-up is another escrow) are released or refunded together in one transaction: if any is refused (freeze, recovery pause, Policy, dispute), none moves |
| provider-fee.reported | The provider fee is what the provider's API reports for the collection; an adapter never estimates it. Custody receives the collection net of it, and it is posted to `provider_fee_clearing`; the escrow is funded with the full amount the payer paid |
| provider-fee.bearer | A Silo's provider fee policy (`platform` or `payee`) is versioned and never edited; each escrow is pinned to the policy in force at its creation. Borne by the platform, the fee is cleared from the platform's wallet in that Silo when the escrow settles |
| provider-fee.allocation | Borne by the payee, each succeeded release leg carries `provider_fee` = the fee on the cumulative released share of what was funded (pro rata, half up) minus what earlier legs carried; see `conformance/vectors/fee-and-allocation.json`. Platform fee plus provider fee is below the leg's gross. Refund legs carry none |
| provider-fee.unreturned | A refund returns everything held to the payer. The part of the provider fee that refunded money carried and the provider keeps is `provider_fee_unreturned`, owed by the bearer: from the payee, a receivable collected from their available balance without making it negative, with the platform's `loss` account as backstop (D32); from the platform, an expense from its wallet |
| storage.key | An object's `key` is the application's name for it, unique among the Silo's `stored` objects (a replaced object is `deleting` while its successor holds the key). It is metadata: it never reaches a provider, a file system path or another Silo. See `conformance/vectors/storage.json` |
| storage.path | Content is stored at `silos/<silo_id>/<object_id>` in the object's store, built from the two ids after checking their formats. Nothing the caller supplies appears in a provider path |
| storage.write | The bytes reach the server, which refuses more than the Silo's size limit (a Silo setting, default 20 MiB), a declared type outside the caller's accepted list, and any mismatch between the declared type and the type recognised from the first bytes (PNG, JPEG, GIF, WEBP, PDF), either way. The server computes size and SHA-256 and picks the store; the caller never supplies them. Content is written before its metadata commits, so a failure may leave unreferenced content but never metadata without content. Writing a key that exists stores a new object and deletes the old one (`StorageObjectDeleted`, reason `replaced`) in the metadata transaction. Writes take an `Idempotency-Key`; Policy `WRITE` on `storage_object` |
| storage.read | Bytes are handed over only after their SHA-256 matches the object's. A mismatch is refused with `STORAGE_UNAVAILABLE` and audited. Policy `READ` on `storage_object`, with `owner_persona_id` and `subject_ref` as attributes. Deleted objects are `RESOURCE_NOT_FOUND` |
| storage.private | No adapter sets a public ACL, makes a bucket public or returns a provider URL. Files are served by the application from its own host |
| storage.store | Each object records the store it was written to and is always read from it. Changing the Silo's current store (administrative, audited) affects only new writes |
| storage.delete | Policy `DELETE`. Refused (`INVALID_TRANSITION`) while `retain_until` is in the future. The object becomes `deleting`, the content is removed, then it becomes `deleted` with `deleted_at`; the metadata row stays. If the provider fails, the object stays `deleting` and removal is retried; the caller is not failed |
| storage.retention | `retain_until` is set at write or later only under Policy `RETAIN` (administrative), only to a future time and never earlier than its current value |
| storage.erasure | Silo erasure deletes every object of the Silo. PERSON erasure (identity.erasure) deletes the objects owned by the PERSON's PERSONAs; objects held by `retain_until` stay, recorded in the erasure's retention plan |
| storage.unavailable | A store that is missing, misconfigured or failing fails only the operation that needs it, with `STORAGE_UNAVAILABLE`. Nothing is built at boot |
| storage.audit | Writes, deletes, retention changes, current-store changes and refused reads (Policy or integrity) are audited. Successful reads are not |
| communications.recipient | Email addresses are trimmed and lowercased; SMS numbers must already be E.164. Records, events, audit, logs and errors carry only the masked form (email: first character, `***@`, first character of the domain, `***.`, the last domain label; SMS: `+`, the first two digits, a `*` per hidden digit, the last two) and the fingerprint `hmac-sha256:` HMAC-SHA256 of `<channel>:<normalised>` under a vault key. See `conformance/vectors/communications.json` |
| communications.sealing | Recipient and content are sealed together, always (D46 C3), with XChaCha20-Poly1305 under HKDF-SHA256(vault secret, empty salt, info `silokit.communications.seal.v1:<silo_id>`, 32 bytes), with the RFC 8785 JSON of `message_id`, `silo_id`, `channel`, `purpose`, `expires_at` and `key_id` as associated data. A sealed part that cannot be opened closes the message `dropped`. Previous keys stay readable until their messages close |
| communications.queue | `sendMessage` checks the request, seals it and stores the message `queued` in the caller's unit of work, then returns; it never calls a provider. The worker sends outside any unit of work and records the outcome in another. A message left `sending` past its lease is retried as a failed attempt |
| communications.marketing | Category `marketing` is refused (`VALIDATION_FAILED`) until consent, preferences and suppression are contracted |
| communications.cap | When the worker first claims a message, it counts the messages already admitted for the same fingerprint and channel on the current UTC day; at the Silo's `daily_cap` (default 10) the message closes `suppressed` without a provider call. Retries do not count again. The sender is told nothing different |
| communications.expiry | A message is never sent after `expires_at`; it closes `expired` |
| communications.retry | After failed attempt *n* (1–4) the next attempt is due 240 × 2^(n−1) seconds later; after the 5th the message closes `given_up`. An unclear provider answer counts as a failure: delivery is at least once |
| communications.retention | When a message closes, its sealed part is erased in the same transaction. The record is removed after the Silo's `retention_days` (default 90) |
| communications.erasure | PERSON erasure sets `recipient_masked` and `recipient_fingerprint` to `erased` on that PERSON's messages (matched by fingerprint) and closes their open messages `dropped` |
| communications.transport | Providers are reached only through the channel's transport, named by a DSN held in the vault. The `log` transport (development) writes the masked recipient and the content to a local file and is refused in production |
| communications.audit | Sends, give-ups, drops, cap suppressions and settings changes are audited; each delivery is recorded on its message. None carries a recipient or content |
