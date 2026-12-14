# Paystack adapter

**Status:** design APPROVED by the BDFL, 4 December 2026 ([D42](https://github.com/Silokit/docs/blob/main/decisions.md#d42)); adoption track
([D38](https://github.com/Silokit/docs/blob/main/decisions.md#d38)) T2.1. Not built. **Test mode only**: a live Paystack key is refused while the real-money
gate is closed. Declaration: `fixtures/valid/payment__provider-adapter-declaration__paystack-test.json`.

Scope of version 0.1.0: South Africa, ZAR, card payments, refunds, and transfers to South African bank
accounts. Endpoints are from Paystack's public API documentation (read October 2026); every point
marked **to confirm** is not documented and must be checked in Paystack's test mode before the adapter
is called built.

## Port mapping

| Port operation | Paystack |
| --- | --- |
| `verify` | Header `x-paystack-signature`: HMAC-SHA512 of the raw body with the account's secret key, hex. Compared in constant time over the raw bytes, never re-encoded JSON. Paystack signs no timestamp, so replay protection is `provider_event_id_only` |
| `parse` | `event` and `data`. Acted on: `charge.success`; `refund.pending`, `refund.processing`, `refund.processed`, `refund.failed`; `transfer.success`, `transfer.failed`, `transfer.reversed`; `charge.dispute.create` (recorded for a chargeback case, never moves money by itself) |
| `startCollection` | `POST /transaction/initialize`: `amount` (subunit), `currency`, `reference` (the intent id), `email`, `callback_url`. Answers `data.authorization_url` |
| `collectionStatus` | `GET /transaction/verify/{reference}`: `data.status` (`success` → collected; `abandoned`, `failed` → failed; `ongoing`, `pending`, `processing`, `queued` → pending; `reversed` → a reversal finding), `data.amount`, `data.currency`, `data.fees` (provider fee) |
| `startRefund` | `POST /refund`: `transaction` (the collection reference), `amount` (subunit). Answers `data.status` (`pending`, `processing`, `processed`, `failed`) |
| `refundStatus` | The refund notifications, each confirmed by reading the collection again (`GET /transaction/verify/{reference}`). **To confirm:** a documented way to read one refund by our reference |
| `verifyDestination` | `POST /bank/validate` (South Africa only; Paystack charges per successful call): bank code, account number, holder name, account type, ID or registration document. Answers `data.verified` |
| `startPayout` | `POST /transferrecipient` (type `basa`, ZAR) once per destination, keeping only `recipient_code`; then `POST /transfer`: `source` `balance`, `amount`, `recipient`, `currency`, `reference` (the payout id, lowercase, 16–100 characters) For a supplier payout (D58) the destination is the payee account's `payout_code`, so no recipient is created here. |
| `payoutStatus` | `GET /transfer/verify/{reference}`: `success` → succeeded; `failed`, `abandoned`, `blocked`, `rejected` → failed; `reversed` → reversed; `pending`, `otp`, `received` → pending |
| `startCollection` with a split (D56) | `POST /transaction/initialize` with `subaccount` (the payee account's code), `transaction_charge` (the platform share, subunit) and `bearer` (`account` when the platform bears the provider fee, `subaccount` when the payee does, per D41's setting). One payee per collection (`max_payees` 1); several need a `split_code` (later) |
| `createPayeeAccount` | `POST /subaccount`: `business_name`, `settlement_bank` (bank code), `account_number`, `percentage_charge` 0 (the platform share is set per collection). Answers `data.subaccount_code`; only the code and the masked number are kept. `verified` when Paystack answers `data.is_verified`, else `pending`. **To confirm:** verification of South African subaccounts in test mode Since D58 it also calls `POST /transferrecipient` (type `basa`, the same bank details) and keeps the `recipient_code` as the payee account's `payout_code`, so supplier payouts never send bank details again. |
| `releaseShare`, `shareStatus` | **None documented.** A subaccount settles on its own schedule, so the declaration says `hold_and_release: none` and shares start `settling`. **To confirm (Rankini P1):** whether a subaccount's settlement can be held and released by API |
| Refund of a split collection | `POST /refund` refunds the whole transaction or part of it from the platform's balance; the payee's part, once settled, becomes a receivable (`refund_from_settled_share: platform_balance`). **To confirm:** how Paystack takes a refund from a subaccount that has not settled yet |

## Idempotency and unknown outcomes

- **Collections and transfers** carry our reference, which Paystack treats as unique, so a status can
  always be read by it.
- **Refunds have no idempotency key.** A refund whose outcome is unknown is never sent again; it is
  settled by its notification or by the collection's status, and reconciliation keeps money off until
  then.
- A `401` or `403` is a key problem: `unknown`, never "not found".
- **To confirm:** the answer for an unknown reference (`400` or `404` with `status: false` is read as
  not found).

## Deduplication

Paystack's notifications carry no event id. The adapter derives one: the event name with
`data.id` (collections), the refund's id (refunds), or the transfer code (transfers); otherwise a hash of
the raw body. **To confirm:** that these are stable across redeliveries.

## Settings the operator must make

- Transfers: **"Confirm transfers before sending" (OTP) off**, or automated payouts stay pending
  (Paystack abandons an unconfirmed transfer after 30 minutes).
- The webhook URL points at SiloKit's route for this provider account (`/webhooks/{endpoint_ref}`).
- Paystack publishes the addresses its notifications come from; the gateway may restrict the route to
  them, taking the list from Paystack's documentation at configuration time.

## Still to confirm in test mode

1. Whether `charge.success` carries `data.fees` (the fee booked comes from verify either way).
2. Whether a refund returns Paystack's fee on the original charge. Until confirmed: not returned.
3. Whether a transfer has a fee in its answer or notification. None is documented; the fee is
   configured per provider account until it is.
4. Whether a transfer reversed after `success` returns its fee.
5. The unit of `GET /balance` amounts (read as subunits, like every other Paystack amount).
6. Payment methods beyond cards in South Africa, each declared only once confirmed.
