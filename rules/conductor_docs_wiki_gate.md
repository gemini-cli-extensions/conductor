---
trigger: always_on
alwaysApply: true
description: Require documentation and wiki updates (or a maintainer no-docs-needed justification) before opening, approving, or merging pull requests.
---

# Conductor: documentation and wiki PR gate

Applies whenever preparing, reviewing, or merging a pull request in any repository.

- Before opening a PR or marking it ready for review, check whether code or behavior changes require updates to project documentation (`README.md`, `docs/`, and `conductor/product.md` when present) and configured wiki sources (check `.github/workflows/sync-wiki.yml`, `.github/workflows/docs-check.yml`, `conductor/workflow.md`, or `wiki/`).
- Update affected documentation and wiki files in the same PR so reviews and CI validate them together.
- If a change genuinely needs no documentation or wiki update (e.g., pure internal refactor or CI tweak), add a non-empty `No-docs-needed reason: <explanation>` line to the PR description and tell the user a maintainer must apply the `no-docs-needed` label.
- Do not merge or recommend merging a PR while required documentation/wiki updates are missing or the `docs-check` CI check is failing.
