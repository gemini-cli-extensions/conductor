# Plan: Enforce Documentation & Wiki Updates in PRs (CON-62)

## Execution Mode

- **Mode:** `sequential`
- **Autonomous Goal (`/goal`):** `off`
- **Rationale:** Tightly coupled cross-skill protocol, rule, CI template, and test edits in a single repo.

## Phase 1: Rule & CI/PR Templates

- [x] Task 1.1: Create always-on agent rule `rules/conductor_docs_wiki_gate.md` (`<= 20` body lines)
- [x] Task 1.2: Create `skills/conductor-setup/assets/docs-gate/docs-check.yml`, `sync-wiki.yml`, and `PULL_REQUEST_TEMPLATE.md`

## Phase 2: Conductor Methodology & Skills

- [x] Task 2.1: Update `skills/conductor-setup/assets/workflow.md` (`Quality Gates`, `Finishing a Track`, `Definition of Done`, `## Documentation & Wiki PR Gate`)
- [x] Task 2.2: Update `skills/conductor-setup/SKILL.md` (`### 2.7` skip target, `### 2.8 Optional Documentation & Wiki PR Gate`, `## 3` staging scope)
- [x] Task 2.3: Update `skills/conductor-implement/SKILL.md` §4 (`Synchronize Project Documentation`) for user-facing docs & wiki
- [x] Task 2.4: Update `skills/conductor-review/SKILL.md`, `skills/linear-review/SKILL.md`, and `skills/github-review/SKILL.md` with High-severity Documentation & Wiki Gate checks
- [x] Task 2.5: Document Documentation & Wiki PR Gate in `README.md`

## Phase 3: Tests & Verification

- [x] Task 3.1: Add offline pytest suite `skills/conductor-setup/tests/test_docs_wiki_gate.py` (including 6-scenario subprocess execution of `docs-check.yml` logic)
- [x] Task 3.2: Run full test suite (`uv run --with pytest pytest skills/conductor-setup/tests`) and review gate
