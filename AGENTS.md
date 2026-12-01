# Instructions for agents

- This repository is the source of truth. SDKs follow it; they do not reinterpret it.
- Read `README.md`, `docs/conventions.md` and `docs/spec/` before editing.
- Never change an approved invariant, financial rule, security boundary, build order or public contract
  without a documented amendment and BDFL approval.
- Never remove a proposal tag or mark a proposal approved on your own. Approval is recorded only in
  `docs/amendments/*-decisions.md`; then the tag becomes `x-silokit-amendment(s)`, `amendment:` or
  `amended:F#`, and `tests/test_schemas.py` checks that it matches.
- Never claim a capability is implemented or tested because its contract exists.
- Never add floats for money, client-supplied prices, public journal posting, wildcard Silo scope or secrets.
- A contract change updates schemas, fixtures, vectors, the manifest and the changelog together. Run `pytest`.
