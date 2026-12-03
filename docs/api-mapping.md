# v12 API names → contract paths (D18)

The v12 product spec (§11) lists verb-style endpoints. **The paths in `openapi/v1/` are canonical.**
v12 verbs survive as SDK method names. They are not separate endpoints.

| v12 endpoint | Contract operation | Notes |
| --- | --- | --- |
| `POST /catalog`, `GET /catalog` | `POST /products`, `GET /products` | |
| `POST /orders`, `GET /orders/:id` | `POST /orders`, `GET /orders/{order_id}` | |
| — | `POST /orders/{order_id}/ship` | Optional step (D17) |
| — | `POST /orders/{order_id}/deliver` | |
| `POST /orders/:id/confirm` | `POST /orders/{order_id}/confirm` | |
| `POST /orders/:id/dispute` | `POST /escrows/{escrow_id}/disputes` | Disputes live on Escrow (D17) |
| `POST /orders/:id/refund` | `POST /refunds` | Refunds have their own lifecycle |
| `GET /wallets/me` | `GET /wallets/{wallet_id}` | A projection of the Ledger |
| `POST /wallets/me/payout` | `POST /payouts` | |
| `POST /modules/install` | `POST /modules/installations` | Privileged: Policy + Audit |
| `POST /domains/buy` | `POST /domains`; read one with `GET /domains/{domain_id}` | DNS changes go through `/changes` |
| `POST /domains/:id/dns` | `POST /changes` + `POST /changes/{change_id}/approval` | Sensitive change |
| `POST /gigs` | `POST /gigs` | |
| `POST /gigs/:id/complete`, `/approve` | `POST /gigs/{gig_id}/submissions`, `/approval` | |
| (none in v12) | `POST /gigs/{gig_id}/publication`, `/applications`, `/applications/{application_id}/withdrawal`, `/assignment`, `/funding`, `/start`, `/rejection`, `/refund-agreement`, `/disputes`, `/cancellation` | Contract-author: hiring with consent and paying through escrow (rules `gig.*`) |
| `POST /security/block-ip`, `/freeze-wallet` | `POST /security/freezes` | Scope selects the target |
| unfreeze | `POST /security/freezes/{freeze_id}/lift` | Only someone with authority can lift |
| deploy | `POST /changes` → approval → `GET /deployments/{deployment_id}` | Deployment Controller executes |

## Not yet in the contracts (added at their gate)

| v12 endpoint | Gate |
| --- | --- |
| `GET /security/threats`, `POST /security/scan-module`, `/rotate-secret`, `/attack-dog-mode` | 2 (`module-security`) |
| `POST /comms/whatsapp`, `/comms/sms` | 4 (`module-frontend`) |
| `POST /platform/link`, `GET /platform/experts`, `POST /platform/help`, `GET /platform/dashboard` | 3 (`module-platform`) |
| `POST /domains/renew`, `/domains/transfer` | 3 (`module-domain`) |
| List endpoints: `GET /modules`, `GET /domains`, `GET /gigs` | With their modules (1, 3, 3) |
