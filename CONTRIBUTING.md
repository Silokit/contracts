# Contributing

**Not yet open to external contributions.** The spec requires legal review and a published CLA first.
Pull requests cannot be merged until then.

Rules that will apply:
- Nobody approves their own work. Financial and security changes need two independent reviewers.
- The founder bootstrap exception (spec 13.1.1) never applies to contributors, and is not approval.
  Label such merges `pending-independent-review`.
- Include fixtures (valid and invalid) and update the manifest and changelog.
- Follow `compatibility/POLICY.md`. Run `pytest`.
- Use synthetic data only. Never include secrets or personal data.
