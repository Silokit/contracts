# Changelog

## Unreleased

- **Linked payer accounts, a person's wallet at a provider (D75, amendment v12.1.40; Rankini R29, gap G21).** `payment`
  0.6.0:
  - new schemas `payer-account` (`pyr_`, `linking`, `linked`, `refused`, `unlinked`; masked display, the provider's
    token never in the contract) and `create-payer-link-request` (the PERSON for their own PERSONA, with a return URL);
  - `create-intent-request` and `intent` gain `payer_account_id`, collected with the payer's approval on their own
    channel;
  - `provider-adapter-declaration` gains `payer_accounts` (`supported`, `link`, `balance_read`, `collect` push or
    redirect, the provider's own `top_up` and `cash_out`);
  - new state machine `payer-account`; the payment machines go to 0.6.0. It is additive: intents without a payer
    account mean what they meant. The balance is never in a contract or the Ledger.

- **Agents acting for a person, and MCP (D73, amendment v12.1.38; Rankini R20 DS2/DS3, gaps G4 and G7).**
  - `authentication` 0.5.0, delegation (AG1–AG8):
    - new schemas: `agent-client`, `agent-client-status`, `agent-client-registration-request` (RFC 7591, public
      clients), `authorization-request` (OAuth 2.1, PKCE S256), `delegation` (at most 30 days, live),
      `delegation-scope`, `delegation-revoke-reason` and `scope-name`;
    - `access-claims` for audience `agent` carry `act` (RFC 8693) and `scp`, with channel `agent`;
    - assurance `delegated`.
  - `common`:
    - `security-context.initiated_via` gains `agent`, with `agent_client_id` and `delegation_id` (required then,
      forbidden otherwise) and assurance `delegated`;
    - new ids `agc_` and `dlg_`.
  - `policy` 1.0.0-rc.4: a request with `initiated_via: agent` carries the `delegation` Core resolves (client status,
    scopes, what they cover).
  - New domain `mcp` 0.1.0: `tool` (action, resource type, scope, `read` or `write`; a write tool takes `request_id`).
  - `security/never-delegable.json` (AG5): money, sign-in and recovery, delegations, granting consent, erasure, admin.
  - New rules, with vectors `agents.json` and new `policy-evaluation` cases:
    - `policy.agent-client`: Core's checks before any rule;
    - `authentication.delegation`;
    - `mcp.tool-registration`.
  - `policy.initiated-via` gains `agent`. New error `SCOPE_NOT_GRANTED` (403). It is additive: requests without an
    agent mean what they meant.

- **Field disclosure by viewer (D71, amendment v12.1.36; Rankini R19 PO2, gap G10).** `policy` 1.0.0-rc.3: a rule may
  list `fields` (READ only), which it discloses on ALLOW or withholds on DENY, and `viewers`, the relations it applies
  to. A request may name its `viewer` (`relation`, `person_id`). A decision gives `fields` (`null`: all) and
  `withheld`. Rule `policy.field-disclosure` comes with vectors (`cases`, `disclosures`, `rule_validity`) and fixtures.
  New error `FIELD_WITHHELD` (403). It is additive: installed policies and requests without a viewer mean what they meant.

- **Append-only tables whose old rows expire (D70, amendment v12.1.35; Rankini R13 V4).** An application
  table that is `silokit_append_only` can be marked to expire rows older than a fixed period (at least 7 days, never
  shortened). Only Core's `AppendOnlyExpiry` deletes them, behind Policy `EXPIRE`, a Silo legal-hold check and an
  audit record. SiloKit's own append-only records are unchanged. Rule `application.append-only` gains the expiry, with vectors
  `keep_changes` and `expiry_deletes` (`append_only_keep_change`, `append_only_delete_allowed`);
  `application.migrations` allows `silokit_append_only_expires()`. Policy action `EXPIRE`.

- **Phones erased last (D68, settled while building).** Amendment v12.1.34 §5: at the Hub step module-auth
  retires a PERSON's phone bindings and keeps them, with the recovery email, until a final Hub step (eraser scope
  `hub_final`) that runs once every tombstone is applied. Silo erasers are given the PERSON's addresses so that they
  can match data kept only by fingerprint. No schema changes.

- **Images in over WhatsApp (D67, amendment v12.1.33; Rankini R5 K10).** `channels` 0.2.0: `inbound-type` and
  `inbound-content` gain `image` (claimed type JPEG, PNG or WebP, size or null, caption or null; never the provider's
  reference); new schema `inbound-media` (sniffed type, size, SHA-256); `settings.max_image_bytes` (1 KiB–16 MiB,
  default 5 MiB); `inbound-message.media_cleanup` (`none`, `pending`, `done`; Twilio images only). Error codes
  `MEDIA_UNAVAILABLE` (409) and `MEDIA_REFUSED` (422). Rule `channels.normalise` parses Meta's `image` and one Twilio
  image; new rules `channels.media-fetch` (`media_fetch_allowed`, `media_url_allowed`, `media_redirects_allowed`) and
  `channels.media-sniff` (`sniff_image`, `media_check`, `check_max_image_bytes`) with vectors. Policy `FETCH_MEDIA` on
  `inbound_message`. `InboundMessageReceived.v1` carries `type: image` only.

- **Erasing a PERSON (D68, amendment v12.1.34; adoption track T1.5).** `identity` 1.0.0-rc.4: `erasure.tombstones`
  (the Hub's and one per Silo, each with scope and `applied_at`); schemas `erasure-report` (counts per kind, never
  personal data) and `person-legal-hold`; Hub events `PersonErasureOrdered` and `PersonErased`; error
  `ERASURE_UNAVAILABLE` (503). `module` 1.0.0-rc.3: the manifest's `personal_data`. Rule `identity.erasure` gains
  the order and apply steps, the guards and the overdue signal (`person_erasure_order`, `erasure_status`,
  `erasure_overdue`) with vectors.

- **Phone match (D66, amendment v12.1.32; Rankini R5 K13).** `authentication` 0.4.0: schemas `phone-match-request`
  (E.164 phone, 1–1,000 distinct candidate PERSON ids, application purpose, optional asker) and `phone-match`
  (`matched_person_id` or null); rule `authentication.phone-match` (`check_phone_match`, `phone_match_limit`,
  `phone_match`) with vectors; `auth.limits` gains `phone_match_per_asker_hour` (20), `phone_match_per_phone_hour`
  (30) and `phone_match_per_silo_hour` (2,000), hourly windows in `LIMIT_WINDOWS`. Policy `MATCH_PHONE` on `auth_phone`.

- **Passkeys (D65, amendment v12.1.28; Rankini G17).** `authentication` 0.3.0: assurance `phishing_resistant`; session
  method `code_and_passkey` with its `passkey_id` (the schema ties method to assurance); `session-request.passkey_grant`;
  `session-lifetime.assurance`; new schemas `passkey`, `passkey-id`, `passkey-status`, `passkey-challenge-id`,
  `passkey-grant-token`, `passkey-enrollment-token`, `passkey-registration-options`, `passkey-registration-response`,
  `passkey-assertion-request`, `passkey-assertion-options`, `passkey-assertion-response`, `passkey-grant`,
  `passkey-enrollment`, `passkey-config`. Error code `ASSURANCE_REQUIRED` (401). Hub events `PasskeyRegistered`,
  `PasskeyRevoked`, `PasskeySuspended`; `SessionStarted.method` gains `code_and_passkey`. Reserved actions `auth.passkey.register` and `auth.passkey.revoke` (`step_up`).
  Rules `authentication.passkey-registration`, `-assertion`, `-enrollment`, `-config` and
  `authentication.session-assurance`, with reference functions and vectors from a software authenticator with published
  test keys (`conformance/reference/passkey_vectors.py`); the reference verifies signatures with `cryptography`
  (now in `requirements-dev.txt`). framework-integration §1 point 4.

**Assistant-initiated actions (D64, amendment v12.1.31, approved).** Adoption track, front (D40; Rankini G18,
R8 N7). Every valid document stays valid.
- `common/security-context` gains optional `initiated_via` (`direct` or `assistant`; absent means `direct`), set by
  the application's integration, never from client input.
- Rule `policy.initiated-via`: `security.*` attributes come from the security context only, so Policy rules can test
  `security.initiated_via`; a caller's own attribute of that name is replaced. Audit records carry the field in
  `security_context` when it is `assistant` (earlier records and hashes unchanged).
- Policy vectors: rules `r4`, `r5` and four cases; fixtures: security contexts with and without the field (valid),
  an unknown value (invalid).

**Send to a PERSON (D62, amendment v12.1.29, approved).** Adoption track, front (D40; Rankini R5 K6 steps 6–7).
A request that was refused is now accepted; every valid request and record stays valid.
- **`communications` 0.3.0 → 0.4.0**: `send-request.recipient_person_id` (SMS and WhatsApp), exactly one of it and
  `recipient`; `message.recipient_person_id` (optional, null for email). The PERSON's phone is found through
  `module-auth` at send and again at delivery and never returned, stored or sealed.
- Rule `communications.person`, reference `person_reachable`, vectors `communications.json` `persons`; rules
  `communications.sealing` and `communications.erasure` cover person-addressed messages.
- State machine `message` 0.4.0: `sending → given_up` on `recipient_unavailable` (guard `person_addressed`).
- Error code `RECIPIENT_UNAVAILABLE` (409). Policy `SEND` on `message` gains the attribute `recipient_kind`.
- Fixtures: send requests to a PERSON by WhatsApp and SMS (valid); address and PERSON together, neither, email to a
  PERSON, a non-PERSON id (invalid); message records to a PERSON (valid) and an email one (invalid).

**WhatsApp in and out (D60, amendment v12.1.27, approved).** Adoption track, front (D40; Rankini's gap G1, R5 K2).
- New domain **`channels` 0.1.0**: `connection` (one provider number per Silo; secrets as vault references; `test`
  or `live`), `create-connection-request`, `connection-change-request`, `provider` (`meta`, `twilio`),
  `inbound-message` (sender masked and fingerprinted, never in clear), `inbound-type`, `inbound-status`,
  `inbound-content` (text, reply, location, unsupported), `handoff` (what the application's handler receives,
  with a D52 channel assertion), `settings` (flood cap, retention), `window`.
- Common ids `chn_` (connection) and `inb_` (inbound message).
- **`communications` 0.2.0 → 0.3.0**: channel `whatsapp`; `whatsapp-content` (text, buttons, list, template) and
  `whatsapp-template` (registration; marketing not accepted); `send-request.connection_id` (required for WhatsApp,
  null otherwise); `message` gains optional `connection_id`, `rendered_as` and `delivery_error`. Existing email and
  SMS requests and records stay valid.
- State machines: new `inbound-message` 0.1.0; `message` 0.3.0 adds `sending → given_up` on `window_closed`.
- Error code `WHATSAPP_WINDOW_CLOSED`. Event `InboundMessageReceived` v1.
- OpenAPI: `/channels/connections` (create, read, pause, resume, templates), `/channels/inbound/{inbound_id}`,
  `/channels/settings`, and the unauthenticated provider webhook `/webhooks/channels/{connection_id}` (GET for
  Meta's handshake, POST for messages and statuses).
- Rules `channels.*` and `communications.whatsapp-*`, with references and vectors `channels.json`. The Twilio
  vectors include Twilio's documented example and agree with Twilio's own `RequestValidator`.
- Corrected while building (16 Dec 2026): `create-connection-request.webhook_url` may contain `{connection_id}`
  once, filled in by the server before it stores the connection (Twilio signs the exact URL, and the id is not
  known before creation); `format: uri` dropped there for the placeholder, the pattern still requires https.
- Corrected while building (16 Dec 2026): rules `channels.flood`, `channels.sender-order` and `communications.whatsapp-window`
  compare timestamps as times, to the microsecond (sender order compared them as text), as `common/timestamp` allows six decimals (the reference read whole seconds only);
  vectors with fractional times.

**Platform-only collections (D59, amendment v12.1.25, approved).** Adoption track, front (D40; Rankini's online
onboarding fee, R4 H5). A request that was refused is now accepted; every valid intent stays valid.
- `payment` 0.4.0 → **0.5.0**:
  - `create-intent-request.split` and `split-plan.requested` may be empty: the platform share is then the whole
    amount;
  - an intent with `service_ref` now requires `split` (S4: an empty plan is always explicit). *Migration:* a
    request with `service_ref` and no `split` was already refused by the engine; send `split: []` for a
    platform-only collection.
- Rule `split.plan`: no shares returns the whole amount as the platform share and skips the provider's
  `split_collection` declaration; vectors `split.json` gain three plans and two refunds.
- Fixtures: `create-intent-request` platform-only (valid) and service without split (invalid); `intent`
  platform-only.

**Supplier payouts by a service principal (D58, amendment v12.1.24, approved).** Adoption track T2.4, front
(D40; Rankini's runner payouts, R3 E10).
- `payment` 0.3.0 → **0.4.0**:
  - `payout` gains `source` (`wallet`, `platform`), `payee_account_id`, `basis` and `netted`; `wallet_id` is null
    for a platform payout. Every payout now carries `source` (existing withdrawals: `wallet`).
  - New `payout-basis`, `create-supplier-payout-request`, `create-supplier-payouts-request` (1–100, each on its
    own), `supplier-payout-results`, `evidence-supplier-payout`.
  - `payee-account` gains `payout_code` (null where the provider needs none).
  - The adapter declaration gains optional `payout` (`supported`, `needs_recipient`).
- Error code `PAYOUT_BASIS_PAID`.
- Events: `PayoutRequested` v2 (source, payee account, basis, netted); `PayoutCompleted` v1 gains optional
  `source`, `payee_account_id`, `basis`; new `PayoutFailed`.
- OpenAPI: `POST /supplier-payouts` and `/supplier-payouts/batch` (action `PAY_SUPPLIER`).
- Rules `payout.supplier`, `payout.basis-once`, `payout.netting`, `payout.platform-funds`, `payout.provider-call`,
  with references and vectors `payout.json`.
- Provider port: `createPayeeAccount` returns `payout_code`; the engine calls `startPayout` once, after
  `submitted` commits. Paystack registers the transfer recipient with the payee account.

**Collections split at the provider (D56, amendment v12.1.23, approved).** Adoption track, front (D40;
Rankini's gap G16). Additive: every existing intent, account and declaration stays valid.
- `payment` 0.2.0 → **0.3.0**:
  - intents pay an order, an escrow, or the application's own `service_ref` (`intent.service_ref`, `intent.split`);
    `create-intent-request` takes `service_ref`, `amount` and `split` instead of `order_id`;
  - new `split-plan`, `split-share` (machine `split-share.v1`), `release-share-request`, `split-refund-request`,
    `payee-account`, `create-payee-account-request`, `receivable`, `create-receivable-request`;
  - the adapter declaration gains optional `split_collection` (absent: no splits).
- `ledger` 1.0.0-rc.2 → **1.0.0-rc.3**: account purposes `agent_clearing`, `payee_share`, `payee_receivable`.
- Common identifiers `pya_`, `shr_`, `rcb_`; error codes `SPLIT_NOT_SUPPORTED`, `PAYEE_ACCOUNT_REQUIRED`,
  `RECEIVABLE_OVERDUE`.
- Events (Silo): `PayeeAccountVerified`, `SplitShareChanged`, `ReceivableOpened`, `ReceivableCollected`.
- OpenAPI: `/payee-accounts`, `/split-shares/{share_id}` and `/release`, `/payment-intents/{id}/split-refunds`,
  `/receivables` and `/write-off`.
- Rules `split.plan`, `split.custody`, `split.share-state`, `split.refund`, `receivable.netting`,
  `receivable.overdue`, `payee-account.verified`, with references and vectors `split.json`.
- Provider port: `createPayeeAccount`, `releaseShare`, `shareStatus`; the Paystack declaration takes one
  subaccount per collection and cannot hold a share (`hold_and_release: none`) until confirmed in test mode.
- Corrected while building (14 Dec 2026): the `split.custody` journal debits `custody` (platform share) and
  `agent_clearing` (shares) and credits `payee_share`, netted `payee_receivable` and revenue (the approved text
  credited `custody`, an asset, with incoming money); `split-plan.shares` may be empty (netting took every share,
  as vectors `split.json` already said); `refund.source` gains `split_collection`.

**Idempotency inside an application's unit of work (D55, amendment v12.1.22, approved).** Adoption track
T1.3, front (D40; Rankini's gap G15). Additive; no schema or domain version changes.
- Rule `idempotency.atomic-completion` adds the atomic form: a failed or refused attempt leaves no record, and a
  concurrent duplicate waits for the first and replays it. Reference `atomic_attempt`, vectors
  `idempotency.json` `atomic_cases`.
- `docs/framework-integration.md` §8 point 8 "Idempotency" (`SiloWork::runIdempotent`, operations
  `app:<id>:<name>`); §7 conformance point 9.

**Reading, replacing and removing a recovery email (D54, amendment v12.1.21, approved).** Adoption track,
front (D40; Rankini's gap G14). Additive, except that replacing an existing email now needs a code to the phone.
- `authentication` 0.1.0 → **0.2.0**:
  - `getRecoveryEmail` (`GET /auth/persons/{person_id}/recovery-email`): masked email, fingerprint, verified time;
  - `removeRecoveryEmail` (`POST /auth/recovery-email/remove`), with `recovery-email-remove-request` and
    `recovery-email-removed`;
  - `recovery-email-request` gains optional `step_up_grant`, needed when an email is already set.
  *Migration:* callers replacing an existing recovery email send a `step_up` grant.
- Action `auth.recovery_email.remove` reserved for `step_up`; `auth.recovery_email.set` also accepts `step_up`.
- Events (Hub): `RecoveryEmailChanged`, `RecoveryEmailRemoved`. Fingerprints only.
- Rules `authentication.recovery-email-masked`, `authentication.recovery-email-change`, with reference
  `recovery_email_change` and vectors.

**Application tables in the Silo databases (D53, amendment v12.1.20, approved).** Adoption track, front (D40;
Rankini's gap G13). Additive.
- `module` 1.0.0-rc.1 → **1.0.0-rc.2**: `silokit-config` gains optional `application.id` and
  `application.migrations` (which needs `id`). Every existing `silokit.yaml` stays valid.
- Rules `application.tables`, `application.migrations`, `application.append-only`, `application.events`, with
  reference functions (`check_application_id`, `application_statement_violations`,
  `application_table_violations`, `check_application_event`) and vectors (`conformance/vectors/application.json`).
- `docs/framework-integration.md`: new §8 "Application tables"; §6 names modules' and other applications'
  tables; §7 conformance points 6–8.

**Phone sign-in, purpose-bound codes, sessions, devices and recovery (D52, amendment v12.1.19, approved).**
Adoption track, front (D40; Rankini's gap G6). Additive.
- New domain `authentication` **0.1.0** (preliminary, Gate 4): identifiers (`chl_`, `ses_`, `arc_`, `aus_`,
  grants `grt_`, refresh tokens `rft_`), `fingerprint`, `phone`, `purpose` (built-ins and `<application>:<name>`),
  `channel`, `audience`, `assurance`, `delivery`, `binding`, `challenge-target`, `challenge-request`, `challenge`,
  `verify-request`, `grant`, `consume-grant-request`, `consumed-grant`, `session-request`, `channel-assertion`,
  `assertion-session-request`, `session`, `token-pair`, `sign-in`, `refresh-request`, `revoke-request`,
  `access-claims`, `device`, `answer-request`, `new-device-mode`, `phone-binding`, `recovery-email-request`,
  `recovery-email`, `recovery-request`, `recovery`, recovery step and decision requests, `code-policy`, `limits`,
  `session-lifetime`.
- State machines `challenge`, `session`, `account-recovery`.
- Events (Hub): `PhoneVerified`, `PhoneBindingMoved`, `ChallengeIssued`, `ChallengeFailed`, `ChallengeLocked`,
  `SessionStarted`, `SessionRevoked`, `RefreshReuseDetected`, `NewDeviceSignIn`, `DeviceDisowned`,
  `RecoveryRequested`, `RecoveryApproved`, `RecoveryRejected`, `RecoveryCompleted`. None carries a code, grant,
  token, phone or email.
- API under `/auth/*` (tag Authentication), called by the application's integration service principal.
- Rules `authentication.*` with reference functions (`auth_key`, `auth_fingerprint`, `code_hash`, `token_hash`,
  `code_from_bytes`, `binding_digest`, `check_challenge_target`, `challenge_after_attempt`, `target_state`,
  `window_admits`, `check_code_policy`, `consume_grant`, `access_token`, `verify_access`, `refresh_outcome`,
  `suspicious`, `session_start`, `answer_allowed`, `recovery_decide`, `phone_auth_ref`) and vectors.
- `docs/framework-integration.md` §1: an application may authenticate through `module-auth`.

**Settings per place (D51, amendment v12.1.18, approved).** Adoption track, front (D40; Rankini's gap G5).
- `configuration` 0.1.0 → **0.2.0**: new `scope-type`, `scope-ref` (`<scope_type>:<id>`) and `overrides`;
  `layer` and `override-layer` gain `scope`; `definition` gains `scope_type` (with `scope` in
  `overridable_at` exactly when named; never on a `secret_ref`); `setting`, `version`, `set-request`,
  `clear-request` and `rollback-request` gain optional `scope`. *Migration:* breaking only for consumers that
  switch on `layer`: they meet `scope` only when a definition declares a `scope_type`. Callers that never name a
  scope see no change.
- API: `scope` query parameter on `listSettings`, `getSetting` and `listSettingVersions`; new
  `listSettingOverrides` (`GET /settings/{key}/overrides`). Policy: `setting` gains the attribute `scope`.
- Event `SettingChanged.v2` (layer and place; still no value). `SettingChanged.v1` keeps its old layer enum,
  and producers still publish it for Silo-layer changes during the migration.
- Rules `configuration.layers`, `configuration.history`, `configuration.sensitive` (the digest binds the
  place; a Silo-layer digest is unchanged) and new `configuration.scope`; reference `scope_ref`,
  `applies_to`, `change_layer`, `next_setting_version`, and `resolve_setting` and `setting_change_digest`
  with an optional scope; vectors `scope_refs`, `change_layers`, `next_versions` and more resolutions,
  definitions and digests.

**Translations and localization (D50, amendment v12.1.17, approved).** Adoption track, front (D47). Additive.
- New `common/locale` (BCP 47 subset, canonical case).
- New domain `localization` **0.1.0** (preliminary, Gate 4): `namespace` (`silokit` reserved; modules use
  `silokit.<module>`), `message-key`, `message`, `catalogue` (one file per namespace and locale),
  `direction`, `resolution-source`, `supported-locales`, `resolution-input`, `resolution`, `format-request`.
- `identity` 1.0.0-rc.2 → **1.0.0-rc.3**: `person` gains optional `preferred_locale`; new
  `set-preferred-locale-request`. *Migration:* none for readers; writers that echo a PERSON keep the field.
- `communications` 0.1.0 → **0.2.0**: `message` and `send-request` gain optional `locale` (not sealed).
  *Migration:* implementations accept and store it; until then it is dropped.
- API: `setPreferredLocale` (`PUT /persons/{person_id}/preferred-locale`, Gate 4). The `Error` response
  documents `Content-Language`.
- Rules `localization.*`; reference `canonical_locale`, `check_supported`, `parse_accept_language`, `negotiate`,
  `resolve_locale`, `locale_direction`, `fallback_chain`, `message_key`, `catalogue_file_name`,
  `message_arguments`, `check_catalogues`, `lookup`, `render_simple`, `format_money`, `format_integer`,
  `format_datetime`, with vectors `conformance/vectors/localization.json`. Formatting vectors are the output of
  ICU 71.1 (CLDR 41): 252 money, 60 integer and 192 date and time cases in 12 locales, all reproduced by the
  reference from CLDR data with integer arithmetic.
- Tests: the domain count is 24; the schema tests read files as UTF-8.

**Configuration and secrets (D48, amendment v12.1.16, approved).** Adoption track T3.3. Additive.
- New domain `configuration` **0.1.0** (preliminary, Gate 4): `key` (reserved owners silokit, core,
  security, ledger, payment), `layer`, `override-layer`, `value-type` (no floating point), `value`,
  `definition`, `setting`, `version`, `set-request`, `clear-request`, `rollback-request`, `secret-status`,
  `set-secret-request`, `clear-secret-request`. ID `stv_`.
- API (tag Configuration): `listSettings`, `getSetting`, `setSetting`, `clearSetting`, `rollbackSetting`,
  `listSettingVersions`, `getSecretStatus`, `setSecret`, `clearSecret`. No operation returns a secret value.
  Policy: `READ` and `CONFIGURE` on `setting` and on `secret`.
- Event `SettingChanged.v1`: never the value.
- `deployment` 0.2.0 → **0.3.0**: change type `configuration` (D48 G6). *Migration:* implementations of the
  sensitive-change register accept the new type; until they do, changes to sensitive settings are refused.
- Rules `configuration.*`; reference `setting_key`, `check_definition`, `check_value`, `resolve_setting`,
  `setting_change_digest`, `secret_key`, `secret_associated_data`, `secret_fingerprint`, `reveal_allowed`,
  with vectors `conformance/vectors/configuration.json`.
- Tests: the domain count is 23.

**Outbound email and SMS (D46, amendment v12.1.15, approved).** Adoption track T3.2. Additive.
- New domain `communications` **0.1.0** (preliminary, Gate 4): `channel` (email, sms), `category`
  (transactional, operational; no marketing), `purpose`, `status`, `email-content`, `sms-content`,
  `send-request`, `message` (masked recipient and keyed fingerprint only), `settings`; state machine
  `message`. ID `msg_`.
- API (tag Communications): `sendMessage` (`POST /messages`, 202), `getMessage`, `setCommunicationSettings`.
  The worker that delivers queued messages is a service contract, not an endpoint.
- Events `MessageSent.v1`, `MessageClosed.v1`: never a recipient or content.
- Rules `communications.*`; reference `normalise_recipient`, `mask_recipient`, `recipient_fingerprint`,
  `seal_key`, `seal_associated_data`, `cap_admits`, `retry_delay`, with vectors
  `conformance/vectors/communications.json`.
- Tests: the domain count is 22.

**Object storage (D44, amendment v12.1.13, approved).** Adoption track T3.1. Additive.
- New domain `storage` **0.1.0** (preliminary, Gate 4): `object`, `key`, `subject-ref`, `content-type`,
  `status`, `store-id`, `store` (providers `local`, `s3`, `gcs`; credentials are vault references),
  `write-request`, `retention-request`, `current-store-request`; state machine `storage-object`.
- API (tag Storage): `storeObject` (`POST /storage/objects`, multipart: JSON `metadata` plus the bytes),
  `findStorageObject` (exact key), `getStorageObject`, `readStorageObject` (`…/content`),
  `deleteStorageObject`, `extendStorageRetention`, `setCurrentStore`.
- Events `StorageObjectStored.v1`, `StorageObjectDeleted.v1` (never content). ID `obj_`.
- Error code `STORAGE_UNAVAILABLE` (503, retryable).
- Rules `storage.*`; reference `storage_key`, `storage_path`, `storage_write`, `storage_delete`,
  `storage_retention`, with vectors `conformance/vectors/storage.json`.
- Tests: the domain count is 21; a multipart request's JSON `metadata` part is checked for server-owned
  fields like a JSON body.

**Service escrow and provider fees (D41, amendment v12.1.12, approved).** Adoption track T2.2 and T2.3.
Breaking for strict consumers; migration notes below.
- `escrow` 1.0.0-rc.1 → **1.0.0-rc.2**: an escrow may serve a **service** (`service`, new schema
  `service`), run by the application's operator: `createServiceEscrow`, `recordServiceDelivery`,
  `releaseService`, `refundService` (`/service-escrows…`), with requests `service-create-request`,
  `service-delivery-request`, `service-release-request`, `service-refund-request`. New required
  `service` and `provider_fee_policy_id` on the escrow; `provider_fee`, `provider_fee_allocated`,
  `provider_fee_unreturned` in amounts; `provider_fee` on legs (zero on refunds). Escrow, escrow-leg,
  dispute and provider-reversal lifecycles become 1.0.0-rc.2 (no transition changes).
  *Migration:* escrow producers add `service: null`, `provider_fee_policy_id: null` and the three
  amounts (`"0"`); leg producers add `provider_fee` (zero).
- `order` 1.0.0-rc.2 → **1.0.0-rc.3**: products are `fixed` or `payer_chosen` (`pricing_mode`, `maximum`,
  `step`; the price is the minimum of a payer-chosen product). *Migration:* product producers add
  `pricing_mode: fixed`, `maximum: null`, `step: null`. Product requests are unchanged unless they opt in.
- `fee` 1.0.0-rc.1 → **1.0.0-rc.2**: `provider-fee-policy` and `setProviderFeePolicy`. ID `pfp_`.
- `ledger` 1.0.0-rc.1 → **1.0.0-rc.2**: account purpose `provider_fee_clearing`.
- `payment` 0.1.0 → **0.2.0**: `provider_fee` on the intent (null until verified). *Migration:* intent
  producers add it.
- Rules `service.*`, `product.payer-chosen`, `provider-fee.*`; reference `provider_fee_legs` with
  vectors.

**Adoption track T1 (D38), approved (D42).** Contracts for integrating an
existing application: the hand-off from its own sign-in, the missing Hub operations, and Policy
installation. Additive only.
- `identity` 1.0.0-rc.1 → **1.0.0-rc.2**: `findPersonByAuthRef` (`GET /persons`, exact match only),
  `linkAuthRef` (`POST /persons/{person_id}/auth-refs`), `orderPersonErasure`
  (`POST /persons/{person_id}/erasure`, `erasure-request`, `erasure`). Rules `identity.auth-ref-unique`,
  `identity.lookup`, `identity.erasure`.
- `persona`: `listPersonas` (`GET /personas`, context Silo, paginated). No schema change.
- `policy` 1.0.0-rc.1 → **1.0.0-rc.2**: installing a document goes through a `security_policy` sensitive
  change. `installPolicy` (`POST /policy/documents`), `getActivePolicy` (`GET /policy/active`),
  `getPolicyInstallation`; schemas `install-request`, `installation`, and `rule` (the document's rule,
  extracted; the document's shape is unchanged); state machine `policy-document`. Rule `policy.install`.
- Rules `idempotency.atomic-completion` (T1.3) and `event.broker-delivery` (T1.4).
- `docs/framework-integration.md`: the service contract for framework integrations (T1.1), the Symfony
  bundle first.
- Tests run on Windows too (portable schema reference and fixture paths).

**Adoption track T2.1 (D38), approved (D42).** No schema change.
- `docs/providers/adapter-port.md`: the whole provider adapter port. Today's collection operations, plus
  refunds, payouts, destination checks and the provider fee in a collection's status; never resending an
  unknown outcome; secrets by vault reference.
- `docs/providers/paystack.md` and the declaration fixture `payment__provider-adapter-declaration__paystack-test`:
  Paystack in test mode for South Africa (ZAR, cards, refunds, bank transfers), with the points to
  confirm in Paystack's test mode listed.

**F2 and F3 approved (BDFL, 3 Dec 2026).** Tags in amendment form; `escrow`, `fee`, `ledger`, `wallet`
graduate to **1.0.0-rc.1** release candidates (escrow-leg, dispute and provider-reversal lifecycles
too; no transition changes).
- F2 collection: `fee/entitlement.collection_status` adds `collected`, with `collection_journal_id`
  and `platform_wallet_id` (required non-null when collected). Rule `fee.collection`.
  *Migration:* entitlement producers add both fields (null while outstanding).
- F3 transition table completed: a failed leg whose returned funds cover a shortfall and empty the
  escrow can now end in any terminal state the terminal rule gives (`RELEASE_PENDING → RELEASED,
  SETTLED_SPLIT`; `REFUND_PENDING → REFUNDED, SETTLED_SPLIT`). Without them, such a leg failure could
  not be recorded.
- F3: rules `chargeback.shortfall` (payee bears it as a receivable, platform loss as backstop) and
  `chargeback.unfundable` (cancel, re-approve).
- Amendment v12.1.8: SK-ARCH-13 modules placed at Gates 4 and 5, the Application Platform milestone,
  and the SDKs (steps 11, 12, 16) out of Gate 5. No contract change.
- Readiness decisions (D35): Live Agent runs checks; 1 h production reports; production only.
  Endpoints `POST /readiness/runs`, `GET /readiness/reports/{report_id}`, `POST /domain-connections`,
  `GET /domain-connections/{connection_id}`.

**Gate 3 / Gate 4 touchpoints (D29), draft.** Contract-author design for the two interfaces Gate 3 and
Gate 4 share, defined before either side uses them. See `docs/gates-3-4-touchpoints.md`.
- New domain `readiness` 0.1.0 (preliminary, Gate 3): check definition, check result, report, run
  request. A `ready` verdict is impossible with a failed or unknown blocking check (schema-enforced).
- `domain` 0.1.0 → 0.2.0: domain connection (`connection`, `connect-request`, `domain-connection`
  state machine). A connection can't be `connected` without an issued certificate.
- `deployment` 0.1.0 → 0.2.0: `readiness_report_id`, required non-null in production. New guards:
  `ready_report_for_artifact` on start, `connected_domains_repointed` on rollback.
  *Migration:* producers of deployment records add `readiness_report_id` (null outside production).
- **Gigs pay through escrow (Gate 3 → Gate 2).** `gigs` 0.1.0 → 0.2.0: escrow guards on `assign`,
  `start` and `approve`; disputes settle the gig through its escrow (new terminal `settled`); a gig can
  be cancelled from any open state once its funds are resolved. `escrow` 0.2.0 → **0.3.0**: new
  required `gig_id` (null for orders); an escrow serves at most one order or gig. Rules `gig.*`.
  *Migration:* escrow producers add `gig_id: null`; lifecycle versions for escrow, escrow-leg, dispute
  and provider-reversal become 0.3.0 (no transition changes).
- **Hiring with consent (gigs 0.2.0).** Gig applications (`application`, `apply-request`,
  `assign-request`, `gig-application` state machine, ID `gap_`): a worker is assigned only by
  accepting their own application (rule `gig.consent`), so nobody becomes an escrow payee without
  applying. `fund-request` and ten gig endpoints (publish, apply, withdraw, assign, fund, start,
  reject, agreed refund, dispute, cancel).
- IDs `rdy_` (readiness report) and `dcn_` (domain connection). Events `DomainConnected`,
  `ReadinessEvaluated`. Conformance rules `readiness.*`, `domain.connection`, `domain.rollback`.

- Docs: amendment v12.1.3 (`docs/amendments/v12.1.3-p2-polyrepo.md`) approved: each PHP SDK package
  lives in its own repository (amends v12.1.1 P2). No contract change.

## 0.2.0 — 2026-12-01 (draft)

BDFL decisions on v12.1.2 and the v12 compatibility review. See `docs/amendments/v12.1.2-decisions.md`.

**Approved amendments (F5, F7, F8, F9, F10).** Proposal tags become `x-silokit-amendment(s)`,
`amendment:` (event catalogue) or `amended:F#` (transition sources); vector key `proposals` becomes
`amendments`. No shape change.
- `policy` and `idempotency`: no open proposals left. 0.1.0 → **1.0.0-rc.1**, `release_candidate`.
- `silo` (F4 open), `escrow` (F2, F3 open), `security` (F1, F4, F6 open): 0.1.0 → **0.2.0**.

**Order (D17), 1.0.0-rc.1 → 1.0.0-rc.2. Breaking for strict consumers.**
- New status `shipped` (`paid → shipped → delivered`; `shipped → cancelled` when fully refunded or
  reversed). `paid → delivered` stays valid.
- New `POST /orders/{order_id}/ship` (`shipOrder`, action `SHIP`).
- *Migration:* clients that validate the order `status` enum must accept `shipped`. Order status is
  fulfilment only; disputed and refunded are derived from Escrow, Dispute and Refund records.

**F6 decided, not yet applied to shapes.** On self-hosted installations the installation owner holds
platform security authority and approves live money in place of the BDFL. Wording is updated in
`security/freeze`, `security/real-money-enablement` and `security/README.md`. The enablement schema
still requires both approvals until legal review.

**Docs.** Added `docs/spec/silokit-v12.md` (product spec), `docs/api-mapping.md` (D18: v12 verbs →
contract paths) and `docs/sdk-facade.md` (D6: `extension()` canonical, property alias). Proposal
statuses are added to `v12.1.2-proposed.md`, and the facade compatibility check is closed.

**Fixtures and tests.** Added a valid `shipped` order and an invalid stored-`disputed` order. New
tests: amendment tags must be approved and no longer open; amended F9 transitions; order shipping;
state-machine version equals domain version. Aligned `outbox-message` to its domain (1.0.0-rc.1);
it was inconsistent in 0.1.0. Escrow, dispute, escrow-leg, provider-reversal, silo, freeze and
idempotency-record machines follow their domains.

## 0.1.0 — 2026-11-30 (draft)

- First contract set: common types, all 19 domains, events, state machines, OpenAPI 3.1,
  conformance vectors, golden fixtures and CI.
- Includes unapproved v12.1.2 proposals F1–F10, tagged.
