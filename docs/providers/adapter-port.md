# Payment provider adapters

**Status:** APPROVED by the BDFL, 4 December 2026 ([D42](https://github.com/Silokit/docs/blob/main/decisions.md#d42)); adoption track
([D38](https://github.com/Silokit/docs/blob/main/decisions.md#d38)) T2.1. Today `module-ecommerce` has the collection half of this port
(`ProviderAdapter`: `verify`, `parse`, `startCollection`, `collectionStatus`) and one adapter, `TestProvider`.

An adapter connects the financial engine to one payment provider. It is the only place a provider's API
or SDK appears (spec 6.1). It holds no money logic: it never decides that money moved, it reports what
the provider's API says, and the engine applies it with Policy, evidence and the Ledger.

## Declaration

Every adapter publishes a `payment/provider-adapter-declaration`: per payment method, what counts as
authenticated confirmation, final settlement and remaining reversal risk, and what evidence releases,
withdrawals and refunds need (spec 6.7). An adapter whose `mode` is `live` is refused while the
real-money gate is closed (`REAL_MONEY_BLOCKED`, spec 19).

## Operations

Every call to a provider happens **outside** any database transaction. Every status read returns
`unknown` rather than guess; `unknown` is never a failure.

| Operation | What it does | Outcomes |
| --- | --- | --- |
| `verify(rawBody, headers, secret, now)` | Checks the provider's signature over the raw bytes, and replay protection | `passed`, `failed`, `not_supported` for each |
| `parse(rawBody)` | Reads what a notification **claims** (never proof of anything) | a provider event, or rejected |
| `startCollection(intent)` | Starts collecting an intent's amount, with the intent's own reference | the provider reference |
| `collectionStatus(account, reference)` | Reads a collection from the provider's API | `collected`, `pending`, `failed`, `unknown`, with amount, currency, collection time, custody, and the **provider fee** where the provider reports it |
| `startRefund(account, collectionReference, amount, refundReference)` | Asks the provider to refund part or all of a collection | `accepted`, `refused` (definite), `unknown` |
| `refundStatus(account, refundReference)` | Reads a refund | `succeeded`, `pending`, `failed`, `unknown` |
| `verifyDestination(account, destination)` | Checks that a payout destination exists and belongs to the named holder, where the provider can | `verified`, `not_verified`, `not_supported`, `unknown` |
| `startPayout(account, destination, amount, payoutReference)` | Sends money from the provider balance to a verified destination | `accepted`, `refused` (definite), `unknown` |
| `payoutStatus(account, payoutReference)` | Reads a payout | `succeeded`, `pending`, `failed`, `reversed`, `unknown` |
| `createPayeeAccount(account, destination, holder)` | Creates or checks a payee's own account at the provider, for split shares (D56) and supplier payouts (D58) | `verified` with the provider's code, its `payout_code` where the provider needs a payout recipient, and a masked display; `pending`, `refused`, `not_supported`, `unknown` |
| `releaseShare(account, collectionReference, share)` | Releases a held share, where the declaration says `hold_and_release: api` | `accepted`, `refused` (definite), `unknown` |
| `shareStatus(account, collectionReference, share)` | Reads a share | `held`, `settling`, `settled`, `reversed`, `unknown` |

**Splits (D56).** When an intent has a split, `startCollection` sends it in the provider's own form, and the
declaration's `split_collection` says what the provider can do: how many payees, whether a share can be held
and released by API, and whether a settled share can be refunded from the platform's balance. A split intent
to a provider without `split_collection` is refused (`SPLIT_NOT_SUPPORTED`). A payee's share is never in the
platform's custody: the provider pays it to the payee's own account.

**Supplier payouts (D58).** A payout from the platform's own money (`payout.source` `platform`) goes to a
verified payee account. Where the declaration's `payout.needs_recipient` is true, `createPayeeAccount` also
registers the payee as the provider's payout recipient and returns its `payout_code`, which `startPayout` then
uses as the destination. The **engine** calls `startPayout` itself, once, after the payout is `submitted` and that
has committed, and reads `unknown` outcomes with `payoutStatus`; it never sends a payout twice. Wallet
withdrawals take the same path. A declaration without `payout` (or `supported: false`) refuses payouts.

## Rules

1. **References are ours.** Collections, refunds and payouts carry SiloKit's own reference (the intent,
   refund or payout id), so a status can always be read by it.
2. **Never sent twice.** An operation whose outcome is `unknown` is never started again. It is settled
   by reading its status, or by a verified notification, and reconciliation keeps money off until it is
   (spec 6.5.4). Where the provider has no idempotency for an operation, the declaration says so.
3. **A notification only asks for a check.** A verified notification makes the engine read the status
   from the API; the API's answer is the evidence (spec 6.7).
4. **Amounts are the provider's.** Amount and currency come from the API and must match the record;
   a mismatch is a reconciliation finding, never corrected in place.
5. **Provider fees are reported, not computed.** `collectionStatus` reports the fee the provider took,
   where its API gives one; the adapter never estimates it. (How the fee is borne: proposal v12.1.12.)
6. **Secrets by reference.** Keys come from the vault (`secret-ref`), per provider account; never from
   code, configuration files or logs. Error text from the provider is scrubbed before it is logged.
7. **Destinations are never stored in clear.** Account numbers go to the provider and are not kept; the
   adapter keeps the provider's recipient code and a masked display form.
