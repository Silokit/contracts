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
