# Contract conventions (spec 4.3)

| Topic | Convention |
| --- | --- |
| Versioning | Semantic versions per domain (`x-silokit-version`); API major in the path (`/v1`) |
| Errors | `application/problem+json`; codes in `schemas/common/error-codes.json` |
| Currency and precision | Registry scale; integer minor units as strings, up to 18 digits; no floats |
| Rounding | Fees half-up; splits by largest remainder |
| Timestamps | RFC 3339 UTC with `Z` |
| Timezones | IANA names, for display and business calendars only |
| Pagination | Opaque cursor; `limit` 1–200, default 50 |
| Request and correlation IDs | `req_` and `cor_` ULIDs in `X-Request-Id`, `X-Correlation-Id` |
| Idempotency | `Idempotency-Key` on every API mutation. Scope: Hub or Silo, principal, operation. Hash: SHA-256 of RFC 8785 JSON of `{operation, path_params, body}` |
| Webhooks | Exempt from `Idempotency-Key`; use provider-event and business-effect deduplication |
| Validation | JSON Schema with `format` checks, plus the rules in `conformance/README.md` |
| Absent values | In records, `null` means explicitly absent |
| Security context | `schemas/common/security-context.schema.json`, established server-side |
| Compatibility and deprecation | `compatibility/POLICY.md` |
