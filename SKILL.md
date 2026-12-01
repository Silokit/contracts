---
name: silokit-contracts
description: Use when implementing or changing anything that consumes Silo Kit contracts.
---

1. Pin a contracts version and check `compatibility/manifest.yaml` for status and open proposals.
2. Take shapes from `schemas/`, operations from `openapi/v1/`, lifecycles from `state-machines/`.
3. Enforce every rule in `conformance/README.md` and every transition guard.
4. Run the golden fixtures and vectors in your own test suite.
5. If a contract seems wrong or incomplete, open an issue. Do not work around it locally.
6. Follow `AGENTS.md`.
