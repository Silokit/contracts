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
phone sign-in, purpose-bound codes, sessions, devices and recovery; `auth_ref` provider `silokit:phone`). The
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
   user authenticated, not when the request arrived.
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

- Read or write SiloKit tables directly, or open its own connections to Silo databases.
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
