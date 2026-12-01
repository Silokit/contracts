# SDK facade rule (D6)

This repository is framework-neutral. This rule is recorded here because it closes the v12.1.2
facade-compatibility check, and every SDK must follow it.

- **Mandatory capabilities** are direct facade members: `catalog`, `orders`, `security` (and
  others the Module Registry marks mandatory).
- **Optional modules** are reached through the registry: `kit.extension("domain")`. This is canonical.
- For v12 compatibility, SDKs also expose an **alias** per optional module (`$kit->domain` in PHP).
  It is equivalent to `extension("domain")`. When the module isn't installed, it fails locally with a
  typed SDK error (`ModuleNotInstalled` in PHP), with no server call, so no API error code is involved.
  It never auto-installs.
- Installing a module is privileged: `modules().install(...)` → `POST /modules/installations`, under
  Policy and Audit.
- The `siloId` passed to the facade constructor is a **requested** Silo. It is trusted only after the
  server-side resolver (Hub membership, then Silo Policy).
