# Framework integrations

**Status:** APPROVED by the BDFL, 4 December 2026 ([D42](https://github.com/Silokit/docs/blob/main/decisions.md#d42)); adoption track
([D38](https://github.com/Silokit/docs/blob/main/decisions.md#d38)) T1.1. No integration exists yet; the first is `Silokit/symfony-bundle`.

A framework integration connects an application built on a web framework (Symfony first; Laravel or
others later) to SiloKit Core. It is an **adapter**: it holds no Policy, Audit, Ledger or Silo logic of its
own, and Core never depends on it. This page is the service contract every integration follows.
Framework-specific details (service names, configuration keys) belong to each integration's README.

## 1. Authentication hand-off

The application authenticates its own users, its own way (passwords, one-time codes, social sign-in), or
through `module-auth`, which does the same hand-off ([D52](https://github.com/Silokit/docs/blob/main/decisions.md#d52):
phone sign-in, purpose-bound codes, sessions, devices and recovery; `auth_ref` provider `silokit.phone`). The
integration turns the result into the contract's `identity/authenticated-principal`, which Core then
resolves (spec 3.3).

1. **Who is signed in.** The application gives the integration its user's stable identifier and how they
   signed in. The integration forms an `auth_ref`:
   - `provider`: `app:<application-id>` for the application's own accounts, or the identity provider's
     name where SiloKit should know it (for example `google`);
   - `subject`: the application's stable, opaque user identifier. Never an email address or phone number.
2. **Which PERSON.** The integration finds the PERSON by `findPersonByAuthRef` (rule identity.lookup), as
   the application's integration **service principal**, never as the user.
3. **First sign-in.** If there is none, the integration creates the PERSON (`createPerson`, with that
   `auth_ref`) and the PERSONAs the application's onboarding grants (`createPersona`), each with an
   idempotency key derived from the `auth_ref`, so a retry or a race creates one PERSON. A second sign-in
   method for the same user is linked with `linkAuthRef` (rule identity.auth-ref-unique).
4. **Assurance.** `authentication_assurance` is what the application actually verified:
   `single_factor`, `multi_factor`, or `phishing_resistant`. Never more. `authenticated_at` is when the
   user authenticated, not when the request arrived. Through `module-auth`, a phone code alone is
   `single_factor`; a phone code with a passkey (user verification required) is `phishing_resistant` (D65).
   An audience and channel may require an assurance in `auth.sessions`; module-auth then refuses a session
   below it with `ASSURANCE_REQUIRED`, and never raises a session in place: a higher assurance is a new sign-in.
5. **Services and jobs.** Background work authenticates as a service principal (`kind: service`), never
   as a user.

## 2. Silo context per request

1. The integration passes `X-Silo-Id` (or the application's own choice of Silo) to Core as a **request**,
   never as proof (spec 3.2).
2. Core's resolver establishes the immutable `SiloContext`. Money and admin actions ask for a live
   membership check (F7). A resolution failure ends the request with Core's error; the integration never
   retries it under another Silo.
3. The context lives for one request or one job and is never stored, shared between requests, or put in
   a session.
4. Every business unit of work runs through Core's Silo transaction for that context.

## 3. Authorization

The application calls Core's authorizer (Policy + Audit) for every sensitive action, with the resource,
action and attributes. The integration may offer a framework-native way to do it (an attribute, a voter,
a middleware), which must call Core and nothing else. A framework role, guard or permission never
replaces a Policy decision.

## 4. Headers, idempotency and errors

- `X-Request-Id`, `X-Correlation-Id` and `Idempotency-Key` follow `docs/conventions.md` and are passed to
  Core unchanged; the integration never invents an idempotency key for a client's mutation.
- Core's errors are `application/problem+json` with contract codes. An application may map them to its
  own error format **at its own edge**, keeping the code's meaning; it never turns a denial into a
  success, or an unknown outcome into a failure.

## 5. Events

The integration may provide a broker publisher for Core's outbox using the framework's message bus
(rule event.broker-delivery). Consumers it registers deduplicate by `event_id` and commit their receipt
with their effect.

## 6. What an integration must not do

- Read or write SiloKit tables, a module's tables or another application's directly, or open its own
  connections to Silo databases (the application's own tables are reached through Core's unit of work, §8).
- Hold secrets in code or configuration files; it reads them through Core's vault references.
- Cache membership, Policy decisions or Silo resolution beyond what Core itself allows.
- Depend on Core internals that are not public interfaces.
- Add a dependency on the framework to Core, contracts or any module.

## 7. Conformance

An integration conforms when its own test suite shows, against a real Core:
1. one PERSON per `auth_ref` under concurrent first sign-ins;
2. no request reaches business code without a resolved `SiloContext`;
3. a Policy denial through the framework-native path is denied and audited;
4. an application error mapping keeps every contract code's meaning;
5. outbox messages reach the bus at least once, and a duplicate delivery has no second effect.

An application with its own tables (§8) also shows, against a real Core:
6. its rows commit and roll back with their audit records and outbox events;
7. under one Silo's context, no statement sees or writes another Silo's application rows;
8. UPDATE and DELETE on an append-only table fail.
9. an idempotent unit of work (§8 point 8) run twice with the same key and request has one effect and returns the
   same result; a changed request under the key is `IDEMPOTENCY_CONFLICT`; a failed attempt leaves no record.

## 8. Application tables

Approved with [D53](https://github.com/Silokit/docs/blob/main/decisions.md#d53) (amendment v12.1.20). An
application keeps its own business records (orders, their events, its own identifiers) in the Silo
databases, beside SiloKit's, in the same transactions (spec 3.2).

1. **Id.** `silokit.yaml` names the application's `id`. It is the same value as the integration's
   application id (auth_refs `app:<id>`). It names the migrations' namespace `app:<id>` and the database
   prefix `<id>_`, and is never `silokit`, a SiloKit module's name, or one of those followed by `_` (rule
   application.tables).
2. **Migrations.** `application.migrations` names a directory of `NNNN_name.sql` files. Core's operations run
   them on each Silo placement in namespace `app:<id>` (rule application.migrations):
   - They are add-only, as every SiloKit migration is.
   - Every object they create starts with `<id>_`.
   - They name nothing outside that prefix, other than `silokit_current_silo()`, `silokit_protect_table()`
     `silokit_append_only()` and `silokit_append_only_expires()` (D70) on the application's own tables.
   - They never set the Silo, grant or revoke, or create schemas, extensions or roles.
   - Every table they leave has `silo_id` and Core's forced Silo isolation (`silokit_protect_table`).
   There are no application migrations in the Hub; data that spans Silos goes in a `platform` Silo.
3. **Unit of work.** Application code reaches its tables only inside Core's Silo unit of work for a resolved
   `SiloContext` (the same one modules use). The transaction's connection is the approved adapter for the
   application's own tables (spec §2.10). Inside it:
   - row-level security is set to the context's Silo;
   - Policy is read in the transaction;
   - audit records and outbox events commit or roll back with the rows.
4. **Append-only.** A table that must never change after insert calls `silokit_append_only()`, which refuses
   UPDATE, DELETE and TRUNCATE whatever the grants (rule application.append-only). An operational log can
   also call `silokit_append_only_expires(table, at_column, keep)` (D70): rows older than `keep` (at least 7
   days, never shortened) may then be deleted, but only by Core's `AppendOnlyExpiry`. That port checks Policy
   `EXPIRE` and the Silo's legal holds first, and audits the count. Evidence tables are never marked.
5. **Policy and audit.** The application authorizes its operations through the unit of work, on resource
   types that start with `<id>_`, and records audit for them itself. Core does not audit application SQL.
6. **Events.** The application's events go through the transaction's outbox with `producer: app:<id>` and
   scope `silo`. Their types are not SiloKit's catalogued ones, and the application owns their schemas (rule
   application.events).
7. **Erasure and restore.** A Silo restore covers the application's tables. When PERSON erasure is built, an
   application whose tables hold `person_id` registers an eraser as modules do.
8. **Idempotency.** Approved with [D55](https://github.com/Silokit/docs/blob/main/decisions.md#d55) (amendment
   v12.1.22). A unit of work that must have one effect per client request runs through
   `SiloWork::runIdempotent($context, $operation, $key, $request, $work)`:
   - Its operation is named `app:<id>:<name>`. Its record is keyed by the Silo, the context's principal, the
     operation and the key's hash; an application acting as its integration principal puts the person in the
     key or the request.
   - The record is claimed, the work run, and its result stored and committed in the unit's one transaction
     (rule idempotency.atomic-completion). A duplicate replays the stored result without running the work; a
     concurrent one waits for the first. A changed request under the key is `IDEMPOTENCY_CONFLICT`.
   - A failed or refused attempt rolls back with its claim, so the key runs again.
   - The work returns a JSON document, and the first call and every replay return it decoded the same way. It
     holds identifiers and statuses, never a grant, token or code.
   - Only work whose every effect is in the Silo's database. A call to a provider keeps claim, call, complete
     and reconciliation.
   - Records are kept 90 days after completion (rule idempotency.retention).
