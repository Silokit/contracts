Locked. Full Spec v12. Copy-paste this as `silokit-spec.md` to your agent. Agent starts with `silokit/contracts`.

---

SILOKIT SPEC v12 — FULL SPEC

*Tagline:* Vibe it. Silo keeps it safe.
*Identity:* Silo Kit, BDFL = Founder (You)
*License:* AGPLv3 + Commercial, App Exception
*Goal:* Vibe coder walks in 08:00 with idea, walks out 17:00 with full platform, live, with users, with money, with support, with domain, hosting, Cloudflare, Flutter, Web, WhatsApp, SMS, Escrow, Ledger, Wallet, Policy, Audit, Testers, Support, Promoters from Community. Never alone. Never leaves Silo Kit to launch.

---

1. WALK IN WITH IDEA, WALK OUT WITH FULL PLATFORM

- 08:00 Idea: "I want Faka market for Soweto"
- 08:15 `silokit create` — Skeleton works, tests pass
- 09:00 Customize in `src/MyApp/` — Catalog, Order, Fee, Policy, Escrow, all via Core
- 11:00 Modules — Install via Core: Domain, Legal, KYC, Support, Growth, Trust, Accounting, Gigs, Security
- 12:00 Live Agent — Readiness Check 32 items, Fix Agent fixes config
- 13:00 Domain — Buy `my-faka.co.za` from Admin, Cloudflare, DNS, SSL, Hosting, background
- 14:00 Deploy — 1-click from Admin, Own Hosting OR Silo Kit Cloud, Blue/Green, Canary, Rollback, all Frontends + Modules + Domain together
- 15:00 Test Live — Flutter, Web, WhatsApp, SMS, all same backend, same Silo
- 15:30 Gigs — Hire Testers, Support, Promoters from Community, R100, Escrow, Audit
- 16:00 Go Live — App Store, Legal, KYC, Payouts, all checked
- 17:00 First Real Order — Buyer pays, Escrow holds, Seller delivers, Buyer confirms, Escrow releases, Fee taken, Ledger written, Audit written
- Evening: Full Platform, with Support, Growth, Trust, Accounting, Sniffer Dog guarding

2. REPOS
Repo	Purpose
`silokit/contracts`	Source of truth. OpenAPI, JSON tests, Domain Contracts, Fee, Escrow, Ledger, Policy, Silo, Idempotency, Frontend Connection, Module, Domain, Gigs, Security. Agent starts HERE.
`silokit/php-sdk`	New Structure: `module-core`, `module-security`, `module-ecommerce`, `module-domain`, `module-launch`, `module-gigs`, `module-platform`, `module-frontend`, `module-deploy`, `module-clinic`, `module-stokvel`, etc.
`silokit/flutter-sdk`	Flutter SDK, same contracts, same Silo, same Policy
`silokit/react-sdk`	React / Web SDK
`silokit/java-sdk`	Java SDK
`silokit/python-sdk`	Python SDK
`silokit/node-sdk`	Node SDK
`silokit/go-sdk`	Go SDK
`silokit/templates`	Templates: Market, Stokvel, Clinic, Taxi, Church, Tutor, Bus, etc.
`silokit/modules`	Community Modules registry
`silokit/examples`	Examples: Faka Market, Stokvel App, Clinic App
`silokit/docs`	Docs, http://SKILL.md, http://AGENTS.md, Prompt Library
`silokit/mcp`	MCP Server for Coding Agent
`silokit/cli`	CLI: `silokit`
`silokit/cloud`	Silo Kit Cloud: Starter, Growth, Scale
`silokit/points-bot`	Auto Points Bot, open source, runs on Silo Kit Platform
3. LICENSE

- AGPLv3 for SDK, Platform, Modules (Core Modules), Templates (Core Templates)
- Commercial License: Paid, for closed-source, for SaaS without AGPL, for White Label
- App Exception: Vibe coder's App (in `src/MyApp/`, in `src/MyFaka/`) is NOT AGPL. Vibe coder owns App, can sell App, can close-source App, even if App uses Silo Kit SDK. Only SDK / Platform / Modules / Templates are AGPL. App is exception.
- FAQ: If you use Silo Kit SDK, you must open-source SDK changes, not App. If you use Silo Kit Cloud, you pay, you get Commercial. If you sell Module, you must follow Module Marketplace rules, 10-20% fee, with Audit.

4. CORE CONCEPTS — NEVER BREAK

- *PERSON:* Real human, with phone, email, name. One PERSON can have many PERSONAs.
- *PERSONA:* Role in a Silo. Buyer, Seller, Admin, Support, Expert, Tester, Promoter, etc. PERSONA = PERSON + SILO + ROLE. Policy checks PERSONA, never PERSON alone.
- *SILO:* Isolated tenant. `SILO-MY-FAKA-ZA`, `SILO-STOKVEL-ZW`, etc. All tables have `silo_id`. All queries filter by `silo_id`. Silo Leak = Critical, Sniffer Dog blocks, Audit, Alert. Silo = Shard. Silo can be moved, backed up, restored, deleted, with Audit.
- *HUB:* Global DB, for Auth, for Silo list, for Platform, for Marketplace, for Contributors, for Points. Hub never has money, never has Orders, never has Wallets. Hub only has PERSON, PERSONA, SILO, Module list, Domain list, etc.
- *POLICY:* Deny by default. PERSONA + SILO + ROLE + RESOURCE + ACTION = Allow / Deny. Policy checked on every API, every Admin, every Module, every Gig, every Expert, every Deploy. No Policy = Deny. Policy in code, in `Policy.php`, with tests, with Audit on Deny.
- *AUDIT:* Append-only. Who, when, what, request_id, silo_id, persona_id, ip, before_json, after_json, reason. Audit never deleted, never modified, never contains Secrets. Audit is source of truth for disputes, for fraud, for Pool, for Bounty.
- *Wallet:* User wallet, per PERSONA, per SILO, with balance, with currency, with status. Wallet balance = Sum(Ledger entries). Never update Wallet without Ledger. Never update Ledger without Audit.
- *Ledger:* Append-only double-entry. Every money move: Debit, Credit, Fee, Escrow Hold, Escrow Release, Payout, Refund, Bounty, Pool, Gig Fee, etc. Ledger = Wallets, always. Ledger checked hourly by Sniffer Dog. Mismatch = Attack Dog Mode ON, Freeze Payouts, Alert Admin, Audit, CRITICAL.
- *Escrow:* Money held by Silo Kit, not by Seller, not by Buyer, until Buyer confirms delivery, or Dispute resolved, or Timeout. Escrow only releases on verified webhook + Policy + Audit + Idempotency. Never on fake webhook. Never on fake confirmation.
- *Fee:* Platform fee, per Order, per Gig, per Module sale, per Domain sale, per Bounty, per Pool, etc. Fee in config, in `silokit.yaml`, with tests, with Audit. Fee never hidden.
- *Order:* Buyer + Seller + Catalog + Amount + Fee + Escrow + Status (Created, Paid, Shipped, Delivered, Confirmed, Disputed, Refunded, Completed, Cancelled). Order lifecycle in contracts, with tests, with Audit.
- *Never Raw Rule:* Never raw SQL, never raw http, never raw JWT, never raw Secrets, never raw Wallet, never raw Escrow, never raw Ledger, never raw Policy bypass. Always via Core facade, via Module Service, via Policy, via Audit, via Silo filter. CI fails if raw found. Live Agent blocks deploy if raw found. Sniffer Dog blocks Module if raw found.

5. TEMPLATES

- *Template:* Prebuilt App: Market, Stokvel, Clinic, Taxi, Church, Tutor, Bus, etc. Template changes Skeleton, changes Catalog, Order, Fee, Policy, Frontend, Modules, Domain, Launch, Gigs, etc. Vibe coder picks Template at `silokit create --template market`, gets Skeleton for Market, with tests passing.
- *Blank:* No Template, only Core, for custom App. Vibe coder builds from scratch, with Core, with Live Agent, with Modules.
- *Custom Template:* Vibe coder creates Template from App, sells Template in Marketplace, with 10-20% fee, with Reviews, with Support, with Audit.

6. SKELETON

`silokit create my-faka --template market --country ZA --frontend flutter,web,whatsapp`

- Skeleton works out of box, tests pass, Admin works, Live Agent works, Sniffer Dog works, Deploy works
- One place to edit: `src/MyApp/` — Catalog, Order, Fee, Policy, Escrow, Frontend, Modules, Domain, Launch, Gigs, etc. Never edit `vendor/silokit/`, never edit Core, never edit Module code directly. If you need custom, create Custom Module, or Custom Template, with Core facade.
- Preformatted: Code formatted, tests formatted, docs formatted, with http://SKILL.md, http://AGENTS.md, http://README.md, with Prompt Library
- Template changes Skeleton, Country changes Skeleton (ZA = PayFast, EcoCash, M-Pesa, POPIA, Zulu + English), Frontend changes Skeleton (Flutter vs Web vs WhatsApp)

7. AGENT DISCOVERY

- *SKILL.md:* In every Module, in Core, in Root. Tells Coding Agent: When to use this Module, How to use, What NOT to do, with examples, with tests. Agent reads http://SKILL.md before building.
- *AGENTS.md:* In every Module, in Core, in Root. Tells Coding Agent: Repo structure, How to run tests, How to run Live Agent, How to deploy, How to avoid raw, How to use Policy, Audit, Silo.
- *MCP:* MCP Server for Coding Agent, with tools: `silokit.create`, `silokit.module.install`, `silokit.domain.buy`, `silokit.deploy`, `silokit.security.scan`, `silokit.agent.check`, etc. Agent calls MCP, MCP calls Core, with Policy, Audit, Silo.
- *README For Agents:* http://README.md with section: "For Agents: Read http://SKILL.md, http://AGENTS.md, contracts/, then build in src/MyApp/, never edit vendor/, always run tests, always run Live Agent check, always run Sniffer Dog scan."
- *Package Metadata:* `composer.json` with `description`, `keywords`, `silokit` field: Module type, Template, Frontend, Country, etc. Agent reads metadata to find Module.
- *Prompt Library:* `docs/prompts/` — Prompts for Coding Agent: "Build Market App", "Add Escrow", "Add Domain", "Add Gigs", "Fix Security", etc. Vibe coder copies prompt, pastes to Coding Agent, Coding Agent builds with Core, with Tests, with Audit.
- *Check Before Build Rule:* Coding Agent must check `contracts/` before building, must check `SKILL.md` before building, must check `AGENTS.md` before building, must check `silokit.yaml` before building. If Agent builds without checking, Live Agent blocks, with Audit.

8. FRONTEND TEMPLATES

All prebuilt, all secure, all same backend, same Silo, Secure Connection, never raw http, never manual JWT, never manual X-Silo-Id.
Frontend	What It Is	How It Connects
**Web**	Blade / React, Admin + Storefront, with Catalog, Order, Wallet, Support, Growth, Trust, etc.	Via Core, via `SiloKit` JS SDK, with JWT, with Silo, with Policy, with Audit
**Flutter**	Flutter App, iOS + Android, with Catalog, Order, Wallet, Support, etc.	Via Flutter SDK, with JWT, with Silo, with Policy, with Audit, with Offline / Lightweight
**WhatsApp**	WhatsApp Bot, with Catalog, Order, Confirm, Dispute, Support, etc., in Zulu + English	Via WhatsApp Module, via WhatsApp API, with verified webhook, with Sniffer Dog, with Policy, Audit
**SMS**	SMS Bot, for feature phones, with Catalog, Order, Confirm, etc.	Via SMS Module, via SMS API, with verified webhook, with Sniffer Dog, with Policy, Audit
**Agents**	AI Agents, for Seller, Buyer, Support, etc., with Prompt Library, with Core	Via Agents Module, via MCP, via Core, with Policy, Audit, Silo
9. NEW STRUCTURE — ONE IMPORT — LOCKED v11.5

9.1 Folder Structure
silokit/php-sdk/
├── module-core/
│   ├── composer.json          # Requires: module-security, module-ecommerce, module-domain, module-launch, module-gigs, module-platform, module-frontend, module-deploy, all ^1.0, with tested combination
│   ├── src/Core/SiloKit.php   # Facade: $kit->catalog, $kit->security, $kit->domain, $kit->gigs, $kit->platform, $kit->launch, $kit->frontend, $kit->deploy
│   ├── src/Core/Agent/        # Live Agent lives HERE, in Core, because Live Agent configs ALL Modules
│   ├── config/, routes/, tests/
│   └── README.md, SKILL.md, AGENTS.md
├── module-security/           # Sniffer Dog, 12 Smells, Puppy / Guard / Attack Dog, Block, Freeze, Ban, etc.
├── module-ecommerce/          # Catalog, Order, Escrow, Ledger, Wallet, Fee, Policy, Audit, Silo, Idempotency
├── module-domain/             # Domain, Cloudflare, Registrar, DNS, SSL, Hosting, Renewal, Audit
├── module-launch/             # Legal, KYC, App Store, Support, Growth, Trust, Accounting, Translation, Onboarding, Beta
├── module-gigs/               # Community Gigs: Tester, Support, Promoter, Translator, Designer, Content, Beta User, with Escrow
├── module-platform/           # Platform Link, Experts, Help Desk, Dashboard, Marketplace, Community, Dogfood
├── module-frontend/           # Web, Flutter, WhatsApp, SMS, Agents, all prebuilt, all secure, via Core
├── module-deploy/             # Deploy: Own Hosting OR Silo Kit Cloud, Blue/Green, Canary, Rollback, Backup, Monitoring, via Core
├── module-clinic/             # Example Domain Module, same pattern
├── module-stokvel/            # Example Domain Module, same pattern
├── module-taxi/               # Future, same pattern
├── composer.json              # Root, for dev only, for CI, for tests, requires all modules
├── silokit.yaml               # Lists modules, with versions, with Live Agent status
└── README.md, SKILL.md, AGENTS.md, CONTRIBUTING.md, LICENSE, LICENSE-EXCEPTION.md
9.2 One Import Rule

Vibe coder imports ONLY `module-core`. Never imports other Modules directly.
composer.json:
{ "require": { "silokit/module-core": "^1.0" } }

use SiloKit\Core\SiloKit;
$kit = new SiloKit(siloId: 'SILO-MY-FAKA-ZA');
$kit->catalog->list();
$kit->orders->create([...]);
$kit->security->listThreats();
$kit->domain->buy('my-faka.co.za');
$kit->gigs->create([...]);
WRONG, CI fails, Live Agent blocks:
use SiloKit\Security\SnifferDog; // Never direct
composer require silokit/module-security // Never direct
9.3 Core Imports Modules, Decoupling

- Core is thin, orchestrator, does NOT contain Escrow, Security, Ecommerce, Domain logic. Core imports Modules, Modules contain logic.
- Security bug? Fix only `module-security`, test only `module-security`, release `module-security v1.0.1`, Core updates `composer.json` to `^1.0.1`, vibe coder runs `composer update silokit/module-core`, gets fix, with no risk to Ecommerce, Domain, Gigs.
- Adding New Module? Create `silokit/php-sdk/module-taxi/`, with `composer.json`, `src/Taxi/`, `migrations/`, `routes/`, `tests/`, `SKILL.md`, `AGENTS.md`, same pattern. Core adds `"silokit/module-taxi": "^1.0"` to `module-core/composer.json`, adds `$kit->taxi` to `SiloKit.php`, adds Taxi to `ServiceProvider.php`, adds Taxi to Live Agent, adds Taxi to config. Vibe coder runs `composer update silokit/module-core`, gets Taxi, with no new import.
- Testing: `cd module-security && vendor/bin/phpunit` (10 sec, only Security), `cd module-ecommerce && vendor/bin/phpunit` (20 sec, only Ecommerce), `cd module-core && vendor/bin/phpunit` (2 min, Core + All Modules, Frontend Connection, Day Test, Live Agent).
- Versioning: Each Module SemVer, Core pins tested combination, Vibe coder pins Core, no version conflict, no "Security v2 breaks Ecommerce v1", Core tested combination. Breaking change: Module v2, Core v2, with upgrade guide, with Live Agent warning, with no silent break.
- Circular Avoid: Modules must NOT require `module-core` full. Modules require `module-core-contracts` (light: Interfaces, DTOs, BaseModel, Policy, Audit, Silo, no logic). Core requires Modules full. No circular: Core → Modules → Contracts.
- If Module needs another Module (e.g. Stokvel needs Ecommerce for Escrow, Security for Sniffer Dog), Module requires that Module in its `composer.json`, with version, with Live Agent check, with Audit. Core resolves dependency tree, with composer, with CI check: "Circular dependency detected, fix Module".

9.4 Live Agent + Sniffer Dog In Structure

- Live Agent lives in `module-core/src/Core/Agent/`, because Live Agent configs ALL Modules, checks ALL Modules, fixes ALL Modules, blocks bad deploy for ALL Modules.
- Sniffer Dog lives in `module-security/src/Security/SnifferDog.php`, because Sniffer Dog is Security Module.
- Live Agent calls Sniffer Dog via Core facade: `$kit->security->scan()`, `$kit->security->listThreats()`, never direct import. Sniffer Dog does NOT call Live Agent code directly, to avoid circular. Sniffer Dog writes Audit, Live Agent reads Audit, shows in Admin.

10. DB SCHEMA

- Hub DB: `persons`, `personas`, `silos`, `modules`, `domains`, `contributors`, `points`, `bounties`, `pool`, etc. No money, no Orders, no Wallets.
- Silo DB: `catalogs`, `orders`, `wallets`, `ledgers`, `escrows`, `fees`, `audits`, `policies`, `domains`, `gigs`, `threats`, `blocked_ips`, `frozen_wallets`, etc. All with `silo_id`, all with `BaseModel`, all with `Policy`, `Audit`.
- Module tables: All with `silo_id`, all with `BaseModel`, all with `Policy`, `Audit`, all migrations only add, never drop, backward compatible.
- Ledgers append-only, Audits append-only, never deleted, never modified, never contain Secrets.

11. API CONTRACT

OpenAPI in `contracts/`, with all endpoints, with Policy, Silo, Audit, Idempotency, request_id.

- `POST /api/v1/catalog`, `GET /api/v1/catalog`, `POST /api/v1/orders`, `GET /api/v1/orders/:id`, `POST /api/v1/orders/:id/confirm`, `POST /api/v1/orders/:id/dispute`, `POST /api/v1/orders/:id/refund`, `GET /api/v1/wallets/me`, `POST /api/v1/wallets/me/payout`, `POST /api/v1/comms/whatsapp`, `POST /api/v1/comms/sms`, `POST /api/v1/modules/install`, `GET /api/v1/modules`, `POST /api/v1/domains/buy`, `GET /api/v1/domains`, `POST /api/v1/gigs`, `GET /api/v1/gigs`, `GET /api/v1/security/threats`, `POST /api/v1/security/block-ip`, `POST /api/v1/security/freeze-wallet`, `POST /api/v1/security/rotate-secret`, `POST /api/v1/security/scan-module`, `POST /api/v1/security/attack-dog-mode`, `POST /api/v1/platform/link`, `GET /api/v1/platform/experts`, `POST /api/v1/platform/help`, etc.
- All with `Authorization: Bearer JWT`, `X-Silo-Id: SILO-...`, `Idempotency-Key: ...`, `X-Request-Id: ...`
- All with Policy check, Silo check, Audit write, Idempotency check, Rate Limit by Sniffer Dog.

12. DOMAIN CONTRACTS — JSON TESTS IN `contracts/`

- Fee: Fee = Amount * Fee% + Fixed, with tests, with Audit
- Escrow: Escrow Hold on Pay, Escrow Release on Confirm, Escrow Freeze on Dispute, Escrow Refund on Refund, with tests
- Ledger: Ledger = Wallets, Debit = Credit, with tests, with Audit
- Policy: Deny by default, Allow only if PERSONA + SILO + ROLE + RESOURCE + ACTION matches, with tests
- Silo Isolation: User in SILO-A cannot see SILO-B, with tests, Sniffer Dog blocks
- Idempotency: Same Idempotency-Key = Same Result, no double charge, no double Order, no double Payout, with tests
- Frontend Connection: Web, Flutter, WhatsApp, SMS all connect to same backend, same Silo, with JWT, with Silo, with Policy, with tests
- Module: Module Install, Module Uninstall, Module Update, Module Scan, with tests, with Audit
- Domain: Domain Buy, Domain Renew, Domain Transfer, DNS Change, SSL Renew, with tests, with Audit
- Gigs: Gig Create, Gig Apply, Gig Hire, Gig Do Task, Gig Approve, Gig Escrow Release, with tests
- Security: Silo Leak blocked, JWT Forgery blocked, Fake Webhook blocked, Brute Force blocked, with tests

13. CLI

`silokit create`, `silokit dev`, `silokit test`, `silokit module install`, `silokit module list`, `silokit domain buy`, `silokit domain list`, `silokit gigs list`, `silokit deploy`, `silokit admin`, `silokit backup`, `silokit restore`, `silokit secrets rotate`, `silokit agent check`, `silokit agent fix`, `silokit security scan`, `silokit security threats`, `silokit platform link`, `silokit platform experts`, etc. All with Policy, Audit, Silo.

14. TESTS

- Unit: Per Module, fast, isolated
- Integration: Core + Modules, with DB, with Queue, with Cache, with Audit
- Frontend Connection: Web, Flutter, WhatsApp, SMS all connect, with JWT, Silo, Policy
- E2E: Full Order flow: Create Catalog → Create Order → Pay → Escrow Hold → Deliver → Confirm → Escrow Release → Fee → Ledger → Audit → Payout
- Security: Silo Leak, JWT Forgery, SQL Injection, XSS, CSRF, Brute Force, Fake Webhook, Fake Admin, Money Fraud, Fake Signup, Secrets Leak, Module Attack, Domain Attack, DDoS, with Sniffer Dog
- JSON Tests: In `contracts/`, with Fee, Escrow, Ledger, Policy, Silo, Idempotency, Frontend, Module, Domain, Gigs, Security
- Scaling Tests: 100 Orders / min, 1000 Users, 10 Silos, with Queue, Cache, DB Replica, with no Ledger mismatch
- Day Test: Idea Morning → Full Platform Evening, with all steps, with Live Agent, Sniffer Dog, Domain, Deploy, Gigs, etc.
- Domain Test: Buy Domain, DNS, SSL, Hosting, Deploy, with Audit, with Live Agent
- Gigs Test: Post Gig, Apply, Hire, Do Task, Approve, Escrow Release, with Audit
- Security Test: All 12 Smells, with Puppy / Guard / Attack Dog Modes, with Block, Freeze, Ban, etc.

15. LIVE AGENT — LIVES IN SDK, IN `module-core`

Two Agents, never confuse:
- *Coding Agent:* Claude, Lovable, etc., builds Idea in `src/MyApp/`, with http://SKILL.md, http://AGENTS.md, contracts/, with Core facade. Coding Agent does NOT config Platform, does NOT deploy, does NOT fix config.
- *Live Agent:* Lives in SDK, in `module-core/src/Core/Agent/`, configs Platform, checks Readiness, fixes config, blocks bad deploy, helps vibe coder, with Admin, CLI, MCP, http://SKILL.md.

Live Agent 5 Jobs:
1. *Config Wizard:* Asks vibe coder: Template? Country? Frontend? Domain? Hosting? Payment? Comms? Gigs? Experts? etc., fills `silokit.yaml`, `.env`, `config/silo-kit.php`, with Vault, with Audit, with no Secrets in Git.
2. *Readiness Check (32 items):* Checks: Fee set? Escrow set? Ledger set? Policy set? Audit set? Silo set? JWT set? Secrets set? PayFast set? WhatsApp set? Domain set? SSL set? Hosting set? Frontend connected? Modules installed? Security Green? Sniffer Dog Green? Secrets rotated? Modules scanned? Domain OK? KYC set? Legal set? App Store set? Support set? Growth set? Trust set? Accounting set? Gigs set? Platform linked? Experts set? Backup set? Monitoring set? etc. If any fails, Live Agent says NOT READY, Deploy blocked, with Fix button, with Audit.
3. *Fix Agent:* Fixes config, with vibe coder approval: "Your PayFast key is missing, I will fix it for you? [Yes / No]", "Your Flutter connection is failing, I will fix JWT for you?", "Your Module is incompatible, update Module to v2.0.0?", with Audit, with Backup before fix.
4. *Admin:* Live Agent in Admin, with Chat: "Live Agent, why is my Order failing?", "Live Agent, why is my Domain not working?", "Live Agent, why is Sniffer Dog blocking my IP?", Live Agent checks Logs, Metrics, Errors, Audit, with fix, with Audit.
5. *CLI + MCP + http://SKILL.md:* Live Agent via CLI `silokit agent check`, `silokit agent fix`, via MCP for Coding Agent, via http://SKILL.md for Coding Agent, with Policy, Audit, Silo.

Live Agent Rules:
- Never edits Core, never edits Module code, never edits vendor/, only edits `src/MyApp/`, `silokit.yaml`, `.env`, `config/`, with Backup, with Audit.
- Never shows Secrets, never logs Secrets, never sends Secrets to Platform, never sends Secrets to Expert, with Sniffer Dog strip.
- Never deploys if NOT READY, never deploys if Sniffer Dog Red, never deploys if Ledger mismatch, never deploys if Security fail, with Audit, with Alert.
- Live Agent + Sniffer Dog together: Live Agent makes sure you go live safe. Sniffer Dog makes sure you stay live safe.

16. SCALING FROM DAY 1

- Silo = Shard, Silo can be moved, backed up, restored, deleted, with Audit
- Stateless: No session in memory, no file upload in memory, all in DB, Queue, Cache, with Silo filter
- Queue + Workers: Order create, Payment, Escrow, Ledger, Audit, Comms, Domain, Deploy, Gigs, Security, etc., all via Queue, with retry, with Audit, with Idempotency
- Cache: Never for money, never for Ledger, never for Wallet, never for Escrow, only for Catalog, Frontend, etc., with Silo filter, with TTL, with Audit on Cache clear
- 1 DB per Silo + Replica, Hub DB + Replica, with Backup, Restore, DR, with Audit
- Blue/Green + Canary + Rollback: Deploy Blue, Test Green, Canary 10% traffic, Rollback if errors, with Audit, with Live Agent check
- Observability: Logs, Metrics, Errors, Alerts, with Silo filter, with request_id, with Audit, with Live Agent check, with Sniffer Dog check
- Scaling Checklist: Silo Shard, Stateless, Queue, Cache, DB Replica, Blue/Green, Canary, Rollback, Observability, Backup, DR, Security, Sniffer Dog, Live Agent, all checked before Go Live, with Live Agent
- Scaling Numbers: 100 Orders / min, 1000 Users, 10 Silos, with Queue, Cache, DB Replica, with no Ledger mismatch, with no Audit loss, with no Silo leak, with Sniffer Dog Green

17. ADMIN

Admin Dashboard, with:
- Dashboard: GMV, Orders, Users, Wallets, Escrow, Fee, Payouts, Refunds, Disputes, Gigs, Domains, Modules, Security, etc., per Silo, per Day, per Month, with Audit
- Live Agent: Chat, Readiness Check, Fix, with Audit
- Deploy: Deploy button, with Blue/Green, Canary, Rollback, with Domain, with Modules, with Frontends, with Audit
- Modules: Install, Uninstall, Update, Scan, with Live Agent, Sniffer Dog, Audit
- Domain: Buy, Renew, Transfer, DNS, SSL, Hosting, with Audit, with Live Agent, Sniffer Dog
- Gigs: Post, Apply, Hire, Approve, Payout, with Escrow, Audit
- Catalog, Orders, Wallets, Users, System, Deploys, Alerts, Frontends, Launch, Security (Sniffer Dog), etc., all with Policy, Silo, Audit

18. DEPLOY — 1-CLICK FROM ADMIN

- Own Hosting: Hetzner, AWS, DigitalOcean, Contabo, Custom, Local, with Nginx, SSL, DB, Queue, Cache, with Live Agent, Sniffer Dog, Audit, with Backup, Restore, Monitoring
- Silo Kit Cloud: Starter (1 Silo, 100 Users, R99 / month), Growth (5 Silos, 1000 Users, R499 / month), Scale (Unlimited Silos, Unlimited Users, R1999 / month), with Domain, Hosting, Cloudflare, SSL, Backup, Monitoring, Support, with Audit, with No Lock-In (Export Silo, Deploy Own Hosting, with Audit)
- Deploy All Together: All Frontends + Modules + Domain + Gigs + Security + Launch, in one Deploy, with Blue/Green, Canary, Rollback, with Audit, with Live Agent check
- No Lock-In: Vibe coder can export Silo, deploy Own Hosting, with Audit, with no data loss, with no domain loss, with no Secrets loss

19. INFRA

- Hardware: Hetzner, AWS, DigitalOcean, Contabo, Custom, Local, with CPU, RAM, Disk, Network, with Monitoring
- Routing: Nginx, Cloudflare, LB, with SSL, WAF, Rate Limit, DDoS, with Sniffer Dog, Audit
- LB: Load Balancer, with Health Check, with Silo filter, with Audit
- DB: PostgreSQL / MySQL, with Replica, Backup, Restore, DR, with Audit, with Silo Shard
- Queue: Redis / SQS, with Workers, Retry, Audit, Idempotency
- Cache: Redis, with Silo filter, TTL, Audit, never for money
- Secrets: Vault, with Rotate, with Audit, with Sniffer Dog strip, never in Git, never in Logs, never in Audit, never in API, never in Platform, never in Expert
- Security: WAF, Rate Limit, DDoS, Bot, with Cloudflare, Sniffer Dog, Audit, with Attack Dog Mode
- DR: Backup daily, Restore in 1 hour, DR test quarterly, with Audit, with Live Agent check
- Observability: Logs, Metrics, Errors, Alerts, with Silo filter, request_id, Audit, Live Agent, Sniffer Dog

20. WHY SILOKIT, NOT SUPABASE / MEDUSA / STRIPE / ETC.
Feature	Supabase / Medusa / Stripe	Silo Kit
Escrow	No, guess, lose money	Yes, built-in, tested, with Ledger, Fee, Policy, Audit, Idempotency
Ledger	No, guess, lose money	Yes, built-in, append-only, double-entry, with Audit
Silo Isolation	No, guess, leak	Yes, built-in, all tables silo_id, with Sniffer Dog, Policy, Audit
Policy	No, guess, leak	Yes, built-in, Deny by default, PERSONA + SILO + ROLE + RESOURCE + ACTION, with Audit
Audit	No, guess, no dispute proof	Yes, built-in, append-only, with request_id, silo_id, persona_id, ip, before, after
Frontend	Web only, or guess Flutter, WhatsApp, SMS	Yes, Web, Flutter, WhatsApp, SMS, Agents, all prebuilt, all secure, same backend
Modules	No, or random GitHub, no safety	Yes, Modules Marketplace, with Live Agent, Sniffer Dog, Policy, Audit, 1-click Install
Domain	No, GoDaddy + Cloudflare dashboard, manual	Yes, Domain Module, Buy from Admin, Cloudflare, DNS, SSL, Hosting, background, on deploy
Deploy	SSH + git pull + migrate + Nginx + SSL, manual, breaks	Yes, 1-click from Admin, Own Hosting OR Silo Kit Cloud, Blue/Green, Canary, Rollback
Legal	No, Lawyer R5000, or no Terms	Yes, Legal Module, Terms, Privacy, Refund, POPIA, Zulu + English, Live Agent fills
KYC + Payouts	No, PayFast rejects, no bank	Yes, KYC + Payouts Module, KYC Wizard, Payouts, VAT, Fraud, test payout, with Audit
App Store	No, Apple rejects, Google rejects	Yes, App Store Module, Listing, Screenshots, Data Safety, Submission checklist, Live Agent check
Support	No, answer WhatsApp 100 times, burn out	Yes, Support Module + Community Gigs, Support Dashboard, FAQ Bot, Auto-replies, Dispute flow, Hire Support R100 / day, Escrow
Growth	No, build, 0 users	Yes, Growth Module, SEO, WhatsApp Broadcast, Referral, Share, Analytics, Landing Page
Trust	No, Buyer doesn't trust Seller	Yes, Trust Module, Verified Badge, Reviews, Escrow Explanation in Zulu
Accounting	No, Excel, SARS comes	Yes, Accounting Module, Daily GMV, Fee, Payouts, VAT, Export, Bank reconciliation, via Ledger
Testers	No, beg on WhatsApp, no one tests	Yes, Community Gigs, Hire Testers R100, Escrow, Audit, Rating, 1 day
Experts	No, Google, no one, or scam	Yes, Platform Experts, Core, Module, Frontend, Launch, Hire with Escrow, Audit, Revoke, linked to deployed SDK
Help When Stuck	StackOverflow, Discord, no one knows your code	Yes, Platform Link, Expert sees Logs, Metrics, Errors, Live Agent checks, fixes, with Escrow, Scopes, Expiry, Audit
Community	Alone, solo	Yes, Platform Community, Forum, Marketplace, Experts, Jobs, Gigs, Courses, Office Hours
Contributors	Open source, free labour, no pay, no credit	Yes, Contributor Benefits, Pool 12 months with decay, Bounties, Free Commercial, Free Cloud, Reputation, Governance, Irrevocable CLA, Fork Right
Security	Firewall, once, forget, money stolen	Yes, Sniffer Dog, Active, 12 Smells, Puppy / Guard / Attack Dog, Block, Freeze, Ban, Audit, never sleeps
One-Stop Workshop	No, 10 tabs open, 10 tools	Yes, One-Stop Workshop, Walk In With Idea, Walk Out With Full Platform, Never Leave Silo Kit
21. MONEY MODEL

- Self-host AGPL: Free, with AGPL, with Community Support, with Docs, with http://SKILL.md, http://AGENTS.md
- Commercial: Paid, for closed-source, for SaaS without AGPL, for White Label, with Support, with Updates, with Audit
- Cloud: Starter R99 / month, Growth R499 / month, Scale R1999 / month, with Domain, Hosting, Cloudflare, SSL, Backup, Monitoring, Support, with No Lock-In
- Templates Marketplace: 10-20% fee, with Reviews, Support, Audit, with Author 80-90%
- Modules Marketplace: 10-20% fee, with Reviews, Support, Audit, with Author 80-90%, with Sniffer Dog scan, Live Agent check
- Domain Fee: Domain price + R50 fee, with Registrar, Cloudflare, SSL, Hosting, with Audit
- Gigs Fee: 10% fee, with Escrow, Audit, with Worker 90%, Platform 10%
- Enterprise Support: Paid, for Bank, Telco, Government, with SLA, with Audit, with Experts
- Frontend Marketplace: 10-20% fee, with Reviews, Support, Audit

22. CONTRIBUTOR BENEFITS + IRREVOCABLE CLA + POOL — LOCKED

*CLA:* Irrevocable for life. Once contributor signs CLA, contributor cannot revoke CLA, cannot take back code, cannot delete code, cannot stop Silo Kit from using code. Contributor keeps copyright, Silo Kit gets irrevocable license to use, sell, modify, distribute code, with AGPL + Commercial. Contributor can fork, can use code elsewhere, with AGPL, with Fork Right. CLA in `CONTRIBUTING.md`, with signature, with Audit, with no revocation.

*7 Ways Contributors Benefit:*
1. Money: Bounties, Pool share, Module sale 80-90%, Template sale 80-90%, Gigs 90%, Experts 90%
2. Free Commercial + Free Cloud: Contributor (1 merged PR) = Free Commercial 1 year, 1 project, Badge, Name in http://CONTRIBUTORS.md, Pool points. Regular Contributor (5 PRs, or 1 major feature) = Free Commercial 1 year, unlimited, Free Cloud Growth 1 year, Pool share, Vote on Features, Review PRs, Mentor. Maintainer (3+ months, good reviews, good tests, good comms) = Free Commercial forever, Free Cloud Scale forever, Pool share higher, Can merge PRs, Can decide Roadmap with BDFL, Reference Letter, Portfolio, Intro to Jobs.
3. Reputation: Badge, Name in http://CONTRIBUTORS.md, Portfolio on http://silokit.dev/contributors, Reviews, Ratings, with Audit
4. Learning: Learn Escrow, Ledger, Policy, Audit, Silo, Security, Domain, Deploy, with Mentors, Courses, Office Hours, with Live Agent, Sniffer Dog
5. Governance: Vote on Features, Review PRs, Decide Roadmap with BDFL, with Pool, with Audit
6. Bounties: Bounty Issues with label `bounty`, with amount R100-R5000, with Pay in 7 days, with Escrow, Audit, with Auto Points Bot
7. Ownership: Pool share, Module ownership, Template ownership, with Fork Right, with Irrevocable CLA, with no take-back

*Pool:* 12 Months, Decay: Quarter 0: 100%, Quarter 1: 75%, Quarter 2: 50%, Quarter 3: 25%, Quarter 4: 0%. Entitlement: 12 months from merge. Maintenance extends: Maintainer who maintains Module for 1 quarter gets new Points, with new 12-month clock. Pool calculation quarterly, on 1st day of quarter, with Revenue (Commercial + Cloud), with Total Points (with decay), with Share = Your Points / Total Points * Pool Revenue, with Transparent report, with WhatsApp to all Contributors, with BDFL approval, with Payout in 7 days, with Ledger, Audit.

*Points Table:* Typo / Docs: 5, Small Bug Fix: 20, Medium Feature / Bug Fix: 50, Money Bug Fix (Escrow, Ledger, Wallet, Policy, Audit): 100, Security Fix (Critical): 200, Major Feature: 200, Small Feature: 50, Review PR: 10, Maintain Module 1 Quarter: 50, etc. Points in `points.yaml`, with Bot, with Audit, with no human guess.

*Ladder:* User → Contributor (1 merged PR) → Regular Contributor (5 PRs, or 1 major feature) → Maintainer (3+ months, good reviews, tests, comms) → Core Maintainer (maintains Core, with BDFL approval) → BDFL (You, final veto on money code, final decision on Release, Governance)

*CONTRIBUTING.md must have:* CLA, Pool, Decay, Points, Bounties, Benefits, Ladder, Code of Conduct, How to Contribute, How to Test, How to Review, How to Release, with Audit.

23. GOVERNANCE / RELEASE / COMMUNITY

- BDFL: You, final veto on money code, final decision on Release, Governance, with Audit
- Release: SemVer, with Changelog, with Tests, with Live Agent check, with Sniffer Dog scan, with Audit, with No Breaking Change without Major Version, with Upgrade Guide, with Live Agent warning
- Community: GitHub, Discord, WhatsApp, X, TikTok, YouTube, with Forum, Marketplace, Experts, Jobs, Gigs, Courses, Office Hours, all in Platform, with PERSONA, SILO, Policy, Audit
- http://Security.md: How to report security bug, with Bounty, with Audit, with No Public Disclosure before Fix, with Sniffer Dog, Live Agent

24. MODULES — MAGENTO PRINCIPLE, FIXED FOR MONEY

*7 Module Types:* Core, Domain, Payment, Comms, Frontend, Template, Launch, Gigs, Platform, Security, Deploy, etc.
*Module Structure:* `composer.json`, `src/`, `database/migrations/`, `routes/api.php`, `tests/`, `README.md`, `SKILL.md`, `AGENTS.md`, `points.yaml`, `.github/workflows/points.yaml`, all same pattern as `module-security`, `module-ecommerce`.
*Module Rules:* Never Edit Core, Never Raw, Silo Safe, Policy + Audit, Backward Compatible (migrations only add, never drop), Tests (Unit + Integration + Security), Live Agent check, Versioning (SemVer), Sniffer Dog scan before Install, with Audit.
*Module Inclusion Two Ways:* Core (bundled, in `module-core/composer.json`, with tested combination, with Live Agent, with Sniffer Dog) vs User Project (via `silokit module install`, via Core, with Live Agent, Sniffer Dog, Audit, with `composer.json` update, with `SiloKit.php` facade update). Both via Core, never direct import.
*Which Way To Choose:* If Module is needed by all Templates (Security, Ecommerce, Domain, Launch, Gigs, Platform, Frontend, Deploy) → Core. If Module is needed by one Template (Stokvel, Clinic, Taxi, Church) → User Project, via Core install, with Marketplace.
*Module Install (1-Click):* Admin → Modules → Install → Live Agent checks compatibility → Sniffer Dog scans Module code → Policy checks → Audit writes → Module installed → Tests run → Deploy → Live Agent checks Readiness → Go Live, with Audit.
*Module Marketplace:* Free / Paid, Reviews, Support, Audit, with Author 80-90%, Platform 10-20%, with Sniffer Dog scan, Live Agent check, with Bounty, Pool, with Contributor Benefits.
*Magento Mistakes To Avoid:* No Core rewrite, No raw, No Silo leak, No Policy bypass, No Secrets in Module, No vendor/ edit, No breaking change without Major Version, No Module without Tests, No Module without http://SKILL.md, http://AGENTS.md, No Module without Audit, with Live Agent, Sniffer Dog, with Audit.
*Module + Template + Core fit:* Template uses Core, Core uses Modules, Modules use Contracts, never Modules use Core, never Template edits Core, never Vibe Coder edits Module code directly, always via Core facade, with Policy, Audit, Silo.

25. WORDPRESS LEVEL + FUTURE-PROOF

*WordPress Level:* WordPress = Plugins + Themes + Community + Marketplace + Easy Install + Easy Update + Easy Contribute. Silo Kit = Modules + Templates + Community + Marketplace + Easy Install + Easy Update + Easy Contribute, but for Money, with Escrow, Ledger, Policy, Audit, Silo, Security, with Live Agent, Sniffer Dog, with No Core Rewrite, with No Raw, with No Silo Leak, with No Policy Bypass, with Tests, with Audit.
*Future-Proof 6 Principles:* Contracts (OpenAPI, JSON tests, never break), Agent-First (SKILL.md, http://AGENTS.md, MCP, Prompt Library, Check Before Build), Frontend-Agnostic (Web, Flutter, WhatsApp, SMS, Agents, all same backend), Money Doesn't Change (Escrow, Ledger, Fee, Policy, Audit, Silo, Idempotency, never change, with tests), Templates + Modules Grow (New Templates, New Modules, with Core, with Marketplace, with Contributors), No Lock-In (Export Silo, Deploy Own Hosting, with Audit, with no data loss).
*What Could Kill Silo Kit:* Core rewrite, Raw code, Silo leak, Policy bypass, Secrets leak, Ledger mismatch, No Tests, No Audit, No Live Agent, No Sniffer Dog, No Contributors, No Community, No Marketplace, No One-Stop Workshop, with BDFL veto, with Live Agent block, with Sniffer Dog block, with CI fail, with Audit.

26. DOMAIN MODULE — LOCKED

Buy from Admin, Cloudflare, DNS, SSL, Hosting, in background, on deploy.

- Admin → Domain → Buy → Enter domain `my-faka.co.za` → Live Agent checks availability → Vibe coder pays Domain price + R50 fee → Registrar buys domain → Cloudflare sets DNS → SSL auto-renew → Hosting sets Nginx → Deploy sets Frontend → Live Agent checks Readiness → Go Live, with Audit, with Sniffer Dog watching DNS, SSL, Transfer.
- API: `POST /api/v1/domains/buy`, `GET /api/v1/domains`, `POST /api/v1/domains/renew`, `POST /api/v1/domains/transfer`, `GET /api/v1/domains/:id/dns`, `POST /api/v1/domains/:id/dns`, with Policy, Silo, Audit, Idempotency.
- Deploy + Domain: Deploy 1-click includes Domain, Cloudflare, DNS, SSL, Hosting, all together, with Blue/Green, Canary, Rollback, with Audit.
- Rules: Domain changes require Admin 2FA, Policy, Audit, OTP to Admin phone, Email to Admin. DNS change: Sniffer Dog Alert "DNS changed, was it you? [Yes / No]", with before, after, request_id, silo_id. Domain transfer: Freeze 24h, Alert Admin, Require 2FA, OTP, Audit. SSL: Sniffer Dog checks expiry 30d, 7d, 1d, Alert, Auto-renew, Audit.
- Structure: `module-domain/`, with `src/Domain/Domain.php`, `Cloudflare.php`, `Registrar.php`, `database/migrations/`, `routes/api.php`, `tests/`, `README.md`, `SKILL.md`, `AGENTS.md`, same pattern as Security, Ecommerce.

27. LAUNCH MODULES — 7 MODULES — LOCKED
Module	What It Does	API / Admin
**Legal**	Terms, Privacy, Refund, POPIA, in Zulu + English, Live Agent fills, 1 click	Admin → Launch → Legal, with Terms, Privacy, Refund, POPIA, with Audit
**KYC + Payouts**	KYC Wizard, Payouts, VAT, Fraud, test payout, with Audit	Admin → Launch → KYC, with KYC, Payouts, VAT, Fraud, test payout
**App Store**	Listing, Screenshots, Data Safety, Submission checklist, Live Agent check	Admin → Launch → App Store, with Listing, Screenshots, Data Safety, Checklist
**Support + Dispute**	Support Dashboard, FAQ Bot, Auto-replies, Dispute flow, Hire Support R100 / day, Escrow	Admin → Launch → Support, with Dashboard, FAQ Bot, Auto-replies, Dispute, Gigs
**Growth**	SEO, WhatsApp Broadcast, Referral, Share, Analytics, Landing Page	Admin → Launch → Growth, with SEO, Broadcast, Referral, Share, Analytics, Landing
**Trust**	Verified Badge, Reviews, Escrow Explanation in Zulu	Admin → Launch → Trust, with Badge, Reviews, Escrow Explanation
**Accounting**	Daily GMV, Fee, Payouts, VAT, Export, Bank reconciliation, via Ledger	Admin → Launch → Accounting, with GMV, Fee, Payouts, VAT, Export, Reconciliation
Plus: Catalog AI, Translation (Zulu, Xhosa, Sotho, etc.), Beta (Beta Users via Gigs), Onboarding (Seller Onboarding, Buyer Onboarding), Offline / Lightweight (Flutter Offline, SMS Offline), all with API, Admin, Live Agent, Audit.

28. COMMUNITY GIGS — LOCKED

*7 Gig Types:* Tester, Support, Promoter, Translator, Designer, Content, Beta User.
*How It Works:* Post → Apply → Hire → Do Task → Approve → Escrow Releases → Reputation.
- Post: Vibe coder posts Gig in Admin → Gigs → Post, with Task, Price R100, Deadline 1 day, with Escrow Hold, Audit.
- Apply: Community member applies, with Profile, Rating, Reviews, with Policy, Audit.
- Hire: Vibe coder hires, with Escrow Hold, Audit, with WhatsApp to Worker.
- Do Task: Worker does Task, uploads proof, with Audit, with Sniffer Dog check (No Fake Work, Phone verified, Device fingerprint).
- Approve: Vibe coder approves, with [Approve / Reject], with Audit. If Reject, Dispute flow, Support, Audit.
- Escrow Releases: On Approve, Escrow releases to Worker Wallet, Fee 10% to Platform, Ledger written, Audit written, with WhatsApp to Worker.
- Reputation: Worker gets Rating, Review, Badge, with Audit, with Pool points if Worker is Contributor.
*API:* `POST /api/v1/gigs`, `GET /api/v1/gigs`, `POST /api/v1/gigs/:id/apply`, `POST /api/v1/gigs/:id/hire`, `POST /api/v1/gigs/:id/complete`, `POST /api/v1/gigs/:id/approve`, with Policy, Silo, Audit, Idempotency.
*Rules:* Gig Worker must be Phone verified, Device fingerprint, Rate Limit, No Fake Work, No Fake Reviews, Sniffer Dog checks, Audit, with Escrow, with Support flow.
*Admin:* Admin → Gigs → Post, Apply, Hire, Approve, Payout, with Escrow, Audit, with Live Agent.

29. SILO KIT PLATFORM — SDK + PLATFORM — LOCKED

Platform runs on SDK, Dogfood. Platform = Silo Kit App, built with Silo Kit SDK, with Core, Modules, Frontend, Deploy, Domain, Gigs, Security, Live Agent, Sniffer Dog, all dogfood.

*5 Things In One:*
1. Community: Forum, Marketplace, Experts, Jobs, Gigs, Courses, Office Hours, all in one, with PERSONA, SILO, Policy, Audit
2. Marketplace: Templates, Modules, Frontends, Domains, Gigs, Experts, with Reviews, Support, Audit, with 10-20% fee
3. Experts: Directory, Core, Module, Frontend, Launch, Hire with Escrow, Audit, Revoke, linked to deployed SDK
4. Help Desk: Link deployed SDK to Platform, 1 click, with Scopes, Expiry, Revoke, Audit, Expert sees Logs, Metrics, Errors, Live Agent checks, fixes, with Escrow
5. Dashboard: Vibe coder Dashboard, with all deployed SDKs, with GMV, Orders, Users, Wallets, Escrow, Fee, Payouts, Security, Domain, Gigs, etc., per Silo, per Day, per Month, with Audit

*Platform Links With Deployed SDKs:* Opt-In, Scopes (Logs, Metrics, Errors, Config, No Secrets, No Money, No Wallets, No Escrow, No Ledger, unless explicitly approved), Expiry (1 hour, 1 day, 7 days, with auto-expire), Revoke (1 click, with Audit, with Sniffer Dog), Audit (who, when, what, request_id, silo_id, persona_id, ip, before, after), No Secrets Ever (Sniffer Dog strips Secrets from Logs, Audit, API, Platform, Expert view, always).
*Experts (6 Types):* Core Experts, Module Experts, Frontend Experts, Launch Experts, Security Experts (Sniffer Dog), Domain Experts, all with Profile, Rating, Reviews, Price, with Hire via Platform, with Escrow, Audit, Revoke, linked to deployed SDK.
*Platform Features:* Platform Link Token, Scopes, Expiry, Revoke, Audit, No Secrets, Experts, Help Desk, Dashboard, Marketplace, Community, Dogfood, with Policy, Silo, Audit, with Live Agent, Sniffer Dog.
*Platform API:* `POST /api/v1/platform/link`, `GET /api/v1/platform/experts`, `POST /api/v1/platform/help`, `GET /api/v1/platform/dashboard`, etc., with Policy, Silo, Audit, Idempotency.
*Platform Is Dogfood:* Platform itself uses Silo Kit SDK, with Core, Modules, Frontend, Deploy, Domain, Gigs, Security, Live Agent, Sniffer Dog, with Audit, with Pool, Bounty, Contributors, with Auto Points Bot.

30. ONE-STOP WORKSHOP — LOCKED

Vibe coder does not need to leave Silo Kit to launch. Before, vibe coder needed to leave for: Domain, Cloudflare, Legal, KYC, App Store, Support, Growth, Testers, Experts, Help. Now vibe coder does all inside Silo Kit, inside SDK, inside Platform, with Live Agent, Modules, Gigs, Experts.

*One-Stop Test:* If vibe coder has to leave Silo Kit to launch, Silo Kit failed that step.
- No GoDaddy tab open
- No Cloudflare dashboard tab open
- No Hetzner dashboard tab open
- No Nginx config open
- No StackOverflow tab open for Escrow
- No WhatsApp group begging "Please test my app"
- No Lawyer email for Terms
- No App Store rejection email with no fix
- No Excel for Accounting
Only Silo Kit tabs open: Admin, Live Agent, Modules, Domain, Gigs, Platform, Experts, Deploy, Go Live. If vibe coder opens another tab to launch, that tab should become a Silo Kit Module, or Silo Kit Platform feature, in next version.

*What Vibe Coder Still Does Outside (Honest):* Idea, Business (talks to sellers, buyers, sets price, strategy), Pay for Domain / Hosting / Gigs / Experts (Silo Kit makes payment safe via Escrow, Audit, but vibe coder still pays small fee), Custom Legal / Tax (Silo Kit gives Legal starter, Accounting starter, KYC starter, 90%, not 100% for Bank, Telco, Government, with custom legal, tax, vibe coder still needs lawyer, accountant).

31. SECURITY MODULE — ACTIVE SNIFFER DOG — LOCKED v11.4

*Name:* `silokit/module-security`, Core Module, bundled in SDK, always ON, cannot be uninstalled, cannot be disabled in Production. Admin: Security → Sniffer Dog. CLI: `silokit security`. Tagline: Vibe it. Silo keeps it safe. Sniffer Dog keeps it safe from thieves.

*12 Smells:*
1. Silo Leak: User in SILO-A tries to see SILO-B, via header, query, JWT → 403, Audit, Alert, Block IP 10 min, Freeze session
2. JWT Forgery / Token Theft: Steal, replay, forge, expired, from another Silo → Check signature, expiry, Silo, PERSONA, device, IP, Refresh rotation, Revoke on logout, Audit. If reused from different IP + device in 1 min → Block, Revoke, Alert, Re-login with OTP
3. SQL Injection / XSS / CSRF: `'; DROP TABLE wallets; --` in Catalog, Search, WhatsApp, Review → Validate input, prepared statements, escape output, via BaseModel, Blade, Flutter SDK, WAF, Cloudflare WAF, Audit. If detected → Block, Audit, Alert, Ban IP if repeated
4. Brute Force OTP / Login: 1000 OTPs, 1000 passwords → Rate Limit: 5 OTP / 10 min, lock 30 min, CAPTCHA, Alert. 10 failed logins → Lock account, WhatsApp: "Someone tried to login, was it you? [Yes / No]"
5. Fake Webhook: Fake PayFast "Payment succeeded, release Escrow", Fake WhatsApp, Fake SMS → Verify Signature for every webhook, PayFast, WhatsApp, SMS, Cloudflare, Registrar. If invalid → Reject, Audit, Alert, Block IP, Never release Escrow on fake webhook. Escrow only on verified webhook + Policy + Audit + Idempotency
6. Fake Admin / Fake Support / Fake Expert: Fake Admin, Support, Expert, tries refund, payout, see Secrets → Policy: PERSONA + SILO + ROLE + RESOURCE + ACTION, Deny by default. If Buyer tries Refund, Policy denies, Audit, Alert. Secrets never in API, Logs, Audit, Platform, Expert, Sniffer Dog strips Secrets
7. Money Fraud: 100 fake Orders, fake Catalog, fake Buyer, Seller, payout R100k, refund R100k → Velocity: 10 Orders / 1 min from same IP / PERSONA / device = Freeze, Alert, Require OTP, Admin approval. Payout > R10k = Admin approval, 2FA, Audit. Refund > R1k = Support approval, Audit. Escrow Freeze on suspicious Order, Support flow, Audit
8. Fake Signup / Bot / Fake Review / Fake Gig: Bot 1000 fake accounts, fake reviews, fake Gigs, fake Promoter, referral credit → Phone verification for Signup, Review, Gig, Promoter. Device fingerprint, IP check, Rate Limit: 3 signups / IP / hour, 1 Review / Order, 1 Gig / Worker / task, Audit. If Bot → Block IP, Device, Delete fake accounts, Refund referral, Audit, Alert
9. Secrets Leak: Commit `.env` with PayFast key to Git, log Secret, put Secret in Audit, send Secret to Platform, Expert → Scan Git on every push, scan Logs, Audit, API, for Secrets pattern `sk_live_`, `payfast_`, etc. If Secret in Git → Alert "Secret in Git, rotate now", Live Agent rotates Secret, removes from Git history, saves new Secret in Vault, Audit, Block Deploy until rotated. If Secret in Logs → Strip, Audit, Alert
10. Module Attack: Malicious Module tries edit Core, leak Silo, steal Wallet, bypass Policy, read Secrets → Module Install check: Live Agent + Sniffer Dog scan Module code, for raw SQL, raw Wallet, raw Escrow, raw Secrets, raw http, vendor/ edit, Core rewrite, Silo leak. If fail → Cannot install, Marketplace rejects, Live Agent blocks deploy, Audit, Alert. Module runs with Policy, Audit, Silo filter, No Secrets access, unless explicitly asks, with Vibe Coder approval, Audit
11. Domain Attack: Hijack Domain, change DNS, transfer Domain, fake SSL, fake Cloudflare → Domain changes require Admin 2FA, Policy, Audit, OTP to Admin phone, Email to Admin. DNS change → Alert "DNS changed, was it you? [Yes / No]", with before, after, request_id, silo_id. Transfer → Freeze 24h, Alert Admin, Require 2FA, OTP, Audit. SSL: Check expiry 30d, 7d, 1d, Alert, Auto-renew, Audit
12. DDoS / Bot / Rate Limit: 10,000 requests / 1 min, to `/api/v1/orders`, `/api/v1/wallets/me`, `/login` → Rate Limit per Silo, IP, PERSONA, endpoint: 100 / min per IP, 10 Orders / min per PERSONA, 5 OTP / 10 min per phone, with Cloudflare Rate Limit, WAF, LB Rate Limit, Audit. If DDoS → Block IP, CAPTCHA, Alert Admin, Scale Servers, Audit, Live Agent: "DDoS detected, I blocked 10 IPs, scaled to 3 Servers, app still live"

*Modes:*
- Puppy Mode (Dev / Staging): Barks, does not bite. Logs warning, shows in Admin, `silokit agent check`, but does not block, freeze, ban. Vibe coder can test, make mistakes, learn.
- Guard Dog Mode (Production): Barks, bites, blocks, freezes, bans. Blocks Silo leak, fake webhook, brute force, freezes suspicious Order, Wallet, bans IP, revokes JWT, alerts Admin, Audit.
- Attack Dog Mode (Emergency): Admin clicks "Attack Dog Mode" in Admin, or Live Agent triggers automatically if: Escrow mismatch, Ledger mismatch, 10+ Silo leaks / 1 min, 100+ fake webhooks / 1 min, DDoS, Domain hijack. Attack Dog Mode: Freeze all Payouts, Freeze all Refunds, Freeze all New Orders, Require Admin 2FA for every Admin action, Block all IPs except Admin IP, Alert all Admins via WhatsApp + SMS + Email, Audit everything, Live Agent: "Attack Dog Mode ON, I froze Payouts, I blocked IPs, I will keep app safe until you say OFF". Vibe coder clicks "Attack Dog Mode OFF" with Admin 2FA, Audit, reason, Sniffer Dog goes back to Guard Dog.

*Admin:* Admin → Security → Sniffer Dog: Status Green / Yellow / Red, Threats (Smell, IP, PERSONA, Silo, Time, Action, Audit, request_id, Fix, "Was it you? [Yes / No]"), Blocked IPs (Unblock, Policy, Audit), Frozen Wallets / Orders (Unfreeze, Policy, Audit, Support flow), Secrets (Last Rotated, Rotate, Live Agent check, Audit, "Secret in Git" alert), Modules (Sniffer Dog scan Passed / Failed, Scan, Audit), Domain (DNS changes, SSL, Transfer lock, Audit), Logs (Search by IP, PERSONA, Silo, request_id, No Secrets, Audit), Settings (Rate Limit, OTP attempts, Payout threshold, Refund threshold, Attack Dog Mode ON / OFF, Policy, Audit)

*Sniffer Dog + Live Agent:* Live Agent configs Platform, checks Readiness, fixes config, blocks bad deploy. Sniffer Dog guards Platform, sniffs threats, blocks attacks, freezes money, alerts Admin. Live Agent friendly, helps vibe coder. Sniffer Dog fierce, bites thief. Both in SDK, Admin, CLI, with Audit.

*API:* `$kit->security->listThreats()`, `$kit->security->blockIp()`, `$kit->security->freezeWallet()`, `$kit->security->unfreezeWallet()`, `$kit->security->rotateSecret()`, `$kit->security->scanModule()`, `$kit->security->attackDogMode()`, REST: `GET /api/v1/security/threats`, `POST /api/v1/security/block-ip`, `POST /api/v1/security/freeze-wallet`, `POST /api/v1/security/rotate-secret`, `POST /api/v1/security/scan-module`, `POST /api/v1/security/attack-dog-mode`, with Policy, Silo, Audit.

*Rules:*
1. Always ON In Production, cannot be disabled in Production. Puppy in Staging, Guard in Production, Attack in Emergency, never OFF in Production. If vibe coder tries disable in Production, Live Agent blocks, Audit, Alert.
2. Never Sleeps, checks every request, webhook, login, Order, Payout, Deploy, Module install, Domain buy, Gig hire, Expert access, with <10ms overhead, Cache, Queue for Audit, never slows Order create >500ms.
3. Audit Everything, every Block, Freeze, Ban, Revoke, Rotate, Scan, Attack Dog ON / OFF, with request_id, silo_id, persona_id, ip, before, after, reason. No silent action.
4. No False Positives Without Appeal, user can appeal "Was it you? [Yes / No]", via WhatsApp, SMS, Email, OTP, Admin approval, Unblock, Audit. If Sniffer Dog freezes real Order, Buyer / Seller can dispute, Support flow, Audit, Unfreeze if Support approves.
5. Secrets Never In Logs, Sniffer Dog strips Secrets from Logs, Audit, API, Platform, Expert, always. If Secret appears, strip, alert, rotate.
6. Module Scan Before Install, every Module must pass Sniffer Dog scan: No raw, No Core rewrite, No Silo leak, No Secrets without approval, No Policy bypass. If fail, cannot install, Marketplace rejects, Live Agent blocks deploy.
7. Domain + Cloudflare + WAF, Sniffer Dog works with Cloudflare WAF, Rate Limit, DDoS, Bot, via Domain Module, Audit, Live Agent check.

*Sniffer Dog + Other Modules:* Escrow (Freeze on fraud, Audit, Support), Ledger (Check Ledger = Wallets hourly, if mismatch, Attack Dog ON, Freeze Payouts, Alert, Audit, CRITICAL), Policy (Enforce Policy, Deny by default, Audit deny, Alert on repeated deny), Audit (Write to Audit, Audit immutable, Sniffer Dog cannot delete / modify Audit), Domain (Watch DNS, SSL, Transfer, OTP, 2FA, Audit), Gigs (Check Gig worker, Phone verified, No Fake Work, Rating, Audit), Platform (Check Platform Link Token, Scopes, Expiry, Revoke, Audit, No Secrets to Platform, Expert), Live Agent (Check Sniffer Dog status in Readiness: "Sniffer Dog: Green, 0 threats, 0 blocked IPs, 0 frozen Wallets, Secrets rotated 2 days ago, Modules scanned, Domain OK", If Red, NOT READY, Deploy blocked).

32. CONTRIBUTORS CLEAN — ONE MODULE = ONE OWNER — LOCKED

- One Module = One Repo Folder = One Owner = One Maintainer. Contributor never touches Core unless Core Maintainer. Contributor never touches other Module unless Maintainer of that Module. No cross-module PR, CI fails, Reviewer rejects.
- One Module = One Test Suite = Fast, Isolated. Security tests 10 sec, Ecommerce 20 sec, Domain 15 sec, Core + All Modules 2 min. If Security test fails, Ecommerce still green, Domain still green, Core still green with old Security version.
- One Module = One Bounty = One Pool Points = Clear Pay. Fix Security Critical → Bounty R1000, Pool 200 points, to Security contributor, not to everyone. Build Taxi Module → Bounty R2000, Pool 200 points, to Taxi author, with 80-90% sale if Paid.
- One Module = One http://SKILL.md + One http://AGENTS.md = Coding Agent knows what to do, with no cross-module confusion.
- One Module = One Release = No Upgrade Hell. Module v1.0.1, Core v1.3.1 with Module ^1.0.1, Vibe coder `composer update silokit/module-core`, gets fix, with no need to update other Modules, with no version conflict. Breaking change: Module v2, Core v2, with upgrade guide, Live Agent warning, no silent break.
- Contributor Ladder Per Module: Contributor to One Module (1 merged PR) → Regular Contributor to One Module (5 PRs, or 1 major feature) → Maintainer of One Module (3+ months, good reviews, tests, comms) → Core Maintainer → BDFL. Contributor can be Maintainer of Security, but not Maintainer of Ecommerce, with no need to be expert in Ecommerce.

33. AUTO POINTS BOT — ON PR MERGE, AUTOMATED — LOCKED v11.6

*Rule: No human awards points. Bot awards points. Human only reviews PR, approves PR, merges PR. Bot does rest.*

*Flow:* Contributor opens PR to `module-security` → Maintainer reviews, approves, merges → GitHub webhook `pull_request.closed` + `merged == true` → Points Bot wakes up, in 1 minute → Bot reads PR title, description, labels, files, tests, module, author, reviewer, merged_at, size, type → Bot calculates Points, with `points.yaml`, with no human, with Audit → Bot writes `points.json` (append-only), `CONTRIBUTORS.md` (update Points, Total, Last Contribution, Expiry), `CHANGELOG.md` (add entry, Points, author), Audit (who, when, Points, reason, request_id, silo_id) → Bot comments on PR: "Merged. Points awarded: 100 points, for Security Bug Fix (Critical), to @thabo, with 12-month decay, expiry: 2027-11-28, Pool share: Next quarter, see http://CONTRIBUTORS.md. Thank you, Thabo. Vibe it. Silo keeps it safe." → Bot sends WhatsApp to Thabo, with same → Bot sends WhatsApp to BDFL, with same, no action needed → Contributor sees Points in 1 minute, not 1 month.

*`points.yaml` — In Every Module Repo:*
version: 1.0
module: module-security
maintainer: security-maintainer
rules:
    - label: "typo" / points: 5 / reason: "Typo / Docs Fix"
    - label: "docs" / points: 5 / reason: "Docs Fix"
    - label: "bugfix-small" / points: 20 / reason: "Small Bug Fix"
    - label: "bugfix-medium" / points: 50 / reason: "Medium Feature / Bug Fix"
    - label: "bugfix-money" / points: 100 / reason: "Money Bug Fix (Escrow, Ledger, Wallet, Policy, Audit)"
    - label: "security-critical" / points: 200 / reason: "Security Fix (Critical)"
    - label: "feature-major" / points: 200 / reason: "Major Feature"
    - label: "feature-small" / points: 50 / reason: "Small Feature"
size_check:
  min_lines_for_major: 100
  max_lines_for_typo: 20
  flag_if_mismatch: true
tests_required: true
tests_must_pass: true
money_tests_required_if_label_in: ["bugfix-money", "security-critical", "feature-major"]
min_reviewers: 1
reviewer_must_be_maintainer: true
money_code_requires_2_reviewers: true
decay:
  quarter_0: 100
  quarter_1: 75
  quarter_2: 50
  quarter_3: 25
  quarter_4: 0
entitlement_months: 12
bounty:
  auto_pay_if_label: "bounty"
  pay_within_days: 7
  pay_via: "PayFast / EcoCash / M-Pesa / Bank"
  split_if_multiple_authors: "50/50, or as agreed in PR description"
*Bot Steps:*
1. Trigger: Webhook PR merged → Bot wakes up, with PR ID, Module, Author, Reviewers, Labels, Files, Tests, Size.
2. Validate: Tests passed? Reviewers >= min? Reviewer is Maintainer? Money code has 2 reviewers? PR has label? If no label, Bot comments: "PR merged, but no Points label, Maintainer must add label: typo / docs / bugfix-small / bugfix-medium / bugfix-money / security-critical / feature-major / feature-small, then Bot will award Points in 1 minute." Bot does NOT guess Points without label. Maintainer adds label, Bot re-runs, awards Points.
3. Calculate: Bot reads `points.yaml`, finds label → Points, e.g. `security-critical` → 200 points. Bot checks size: If PR is `feature-major` but only 10 lines, Bot flags, asks Maintainer to confirm with reason, Audit, else Bot awards Points but with flag.
4. Award: Bot writes `points.json` (append-only), `CONTRIBUTORS.md`, `CHANGELOG.md`, Audit, never deletes old Points, only appends new Points, with decay from merge date.
5. Notify: Bot comments on PR, sends WhatsApp / Email to Contributor, BDFL + Maintainer, with Points, decay, expiry, Pool share, Badge, Free Commercial status.
6. Bounty: Bot checks if linked Issue has `bounty` label, with amount, e.g. R1000. If yes, Bot creates Bounty Payout task, in Platform, with Escrow, Audit, Deadline 7 days, with Contributor Wallet, PayFast / EcoCash / M-Pesa / Bank. Bot sends WhatsApp to BDFL: "Bounty R1000 to Thabo, due in 7 days, Approve payout? [Yes / No]". BDFL clicks Yes, Bot pays, with Ledger, Audit, WhatsApp to Thabo.
7. Pool: Bot calculates Pool share quarterly, automatically, on 1st day of quarter, with Points + Decay, with Revenue (Commercial + Cloud), with Transparent report, with `CONTRIBUTORS.md` update, with WhatsApp to all Contributors: "Pool Q4: R10k, Total Points: 500, Your Points: 100 (with decay 75), Your Share: R1500, Payout in 7 days, Approve? [Yes / No]". BDFL clicks Yes, Bot pays, with Ledger, Audit, WhatsApp to Contributor.

*What Bot Does NOT Do:* Bot does NOT review PR. Human Maintainer reviews, checks code, tests, security, Live Agent, approves, merges. Bot only awards Points after merge, with label, with rules. Bot does NOT decide Points without label. Bot does NOT override Maintainer. If Maintainer says "This PR is 200 points, but label says 50, I want 200", Maintainer must change label to `feature-major` before merge, with reason, Audit, Bot will award 200. If Maintainer merges with wrong label, Maintainer can add correction PR, with reason, BDFL approval, Audit, Bot will award correction Points, with Audit, transparent: "Correction: +150 points, reason: Maintainer mis-labeled, BDFL approved". Bot does NOT pay Bounty without BDFL approval. Bot creates Bounty Payout task, BDFL approves, Bot pays. If BDFL doesn't approve in 7 days, Bot alerts BDFL, Contributor, Audit, reason.

*Anti-Gaming:* Contributor opens 10 tiny PRs, each 1 line, each `bugfix-small`, to get 200 points, with no real work. Bot checks size, tests, review, files, linked Issue. If PR is 1 line, no test, no Issue, Bot flags: "PR too small, no test, no Issue, Maintainer must confirm, with reason". Maintainer must confirm, with reason, Audit, else Bot awards 0 points, with comment: "PR merged, but no Points, because no test, no Issue, no real fix, see http://points.yaml". Contributor merges own PR, without Maintainer review, to get Points. Bot checks: Reviewer must be Maintainer, min 1 reviewer, money code needs 2 reviewers. If no Maintainer review, Bot awards 0 points, with comment: "PR merged, but no Maintainer review, no Points, Maintainer must review, with Audit". Contributor copies code, claims as own, with no disclosure. Bot checks: PR description must disclose AI / StackOverflow / etc., if code from elsewhere, with license compatible with AGPL + Commercial. If no disclosure, Maintainer rejects PR, Bot awards 0 points.

*Bot In Every Module Repo:* Bot is GitHub Action, in `.github/workflows/points.yaml`, in every Module repo: `module-core`, `module-security`, `module-ecommerce`, `module-domain`, `module-launch`, `module-gigs`, `module-platform`, `module-frontend`, `module-deploy`, `module-stokvel`, etc., all same Bot, all same `points.yaml` (with Module name, Maintainer, Points rules per Module, with same decay, same entitlement). Bot is open source, in `silokit/points-bot`, with tests, docs, no secrets, Audit, no human bias. Bot runs on Silo Kit Platform, with Silo Kit SDK, with Escrow, Ledger, Wallet, Policy, Audit, with dogfood: Points Bot itself is a Silo Kit Module, with Points, Audit, Bounty, Contributor Pool.

34. DAY TEST — IDEA MORNING → FULL PLATFORM EVENING — LOCKED

08:00 Idea → 08:15 Create → 09:00 Customize → 11:00 Modules → 12:00 Live Agent → 13:00 Domain → 14:00 Deploy → 15:00 Test Live → 15:30 Gigs → 16:00 Go Live → 17:00 First Real Order → Evening Full Platform. If any step requires leaving Silo Kit, that step fails Day Test, becomes Module / Platform feature in next version.

35. BUILD ORDER

1. `silokit/contracts` — OpenAPI, JSON tests, Domain Contracts, Fee, Escrow, Ledger, Policy, Silo, Idempotency, Frontend, Module, Domain, Gigs, Security
2. `silokit/php-sdk/module-core` — Core, Live Agent, Facade, Config, Routes, Tests
3. `silokit/php-sdk/module-security` — Sniffer Dog, 12 Smells, Modes, Admin, API, Rules
4. `silokit/php-sdk/module-ecommerce` — Catalog, Order, Escrow, Ledger, Wallet, Fee, Policy, Audit
5. `silokit/php-sdk/module-domain` — Domain, Cloudflare, Registrar, DNS, SSL, Hosting
6. `silokit/php-sdk/module-launch` — Legal, KYC, App Store, Support, Growth, Trust, Accounting, Translation, Onboarding, Beta
7. `silokit/php-sdk/module-gigs` — Community Gigs
8. `silokit/php-sdk/module-platform` — Platform Link, Experts, Help Desk, Dashboard, Marketplace, Community
9. `silokit/php-sdk/module-frontend` — Web, Flutter, WhatsApp, SMS, Agents
10. `silokit/php-sdk/module-deploy` — Deploy, Own Hosting, Cloud, Blue/Green, Canary, Rollback
11. `silokit/flutter-sdk` — Flutter SDK, same contracts
12. `silokit/react-sdk` — React / Web SDK
13. `silokit/docs` — Docs, http://SKILL.md, http://AGENTS.md, Prompt Library
14. `silokit/mcp` — MCP Server
15. `silokit/modules` — Community Modules: Stokvel, Clinic, Taxi, Church, Tutor, Bus, etc.
16. `silokit/java-sdk`, `python-sdk`, `node-sdk`, `go-sdk` — Other SDKs, same contracts
17. `silokit/cloud` — Silo Kit Cloud
18. `silokit/points-bot` — Auto Points Bot

---

*End Spec v12. Locked.*

Agent: Start with `silokit/contracts`. Then `silokit/php-sdk/module-core`. Then `module-security`, `module-ecommerce`, etc. Never break: PERSON, PERSONA, SILO, HUB, POLICY, AUDIT, Wallet, Ledger, Escrow, Fee, Order, Never Raw. Vibe it. Silo keeps it safe. Sniffer Dog keeps it safe from thieves.
