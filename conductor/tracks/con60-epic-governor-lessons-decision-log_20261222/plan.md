# Plan: Wire `lessons_store.py` and `decision_log.py` Anti-Loop Audit Trail into `skills/epic-governor/SKILL.md` (CON-60)

- **Linear:** [CON-60](https://linear.app/happy-stay-days/issue/CON-60/wire-lessons-storepy-and-decision-logpy-anti-loop-audit-trail-into)

## Execution Mode

- **Selected Mode:** `sequential`
- **Autonomous Goal (/goal):** `off`
- **Coupling Class:** `Tightly Coupled`
- **Scores:** Ambiguity `1` | Parallelism `1` | Horizon `1` | Rigor `2` | Oversight `2`
- **Rationale:** Tightly-coupled update to two fork-only files (`skills/epic-governor/SKILL.md` and `skills/epic-governor/tests/test_epic_governor_skill.py`) with explicit acceptance criteria and zero upstream-eligible file edits.
- **Escalation / Fallback:** Escalate to user if any acceptance criterion conflicts with existing `epic-governor` clauses or offline tests fail unexpectedly.

## Phase 1: TDD Red — Offline Clause & Multi-Table Subprocess Tests

- [x] Task 1.1: Confirm CON-42 precondition (`skills/epic-governor/SKILL.md` and `skills/epic-governor/tests/test_epic_governor_skill.py` exist) (0bb2d21)
- [x] Task 1.2: Add offline clause assertions and multi-table `.epic/<slug>.md` `decision_log.py` subprocess test to `skills/epic-governor/tests/test_epic_governor_skill.py` and run `pytest` to confirm TDD Red (0bb2d21)

## Phase 2: Wire `lessons_store.py` & `decision_log.py` into `skills/epic-governor/SKILL.md` (TDD Green)

- [x] Task 2.1: Wire 4-step plugin-relative lookup (with silent standalone fallback), `lessons_store.py effective --workspace . --format json` startup loading (`## 1`), and optional `Workflow lessons` brief block (`## 3`, `## 7.5`) into `skills/epic-governor/SKILL.md` (0bb2d21)
- [x] Task 2.2: Wire section-isolated `## ` ledger tables (`## Sub-issues`, `## Deployments`, `## Contracts & Questions`, `## Findings`, `## Decision Log` at EOF) in `## 6` and mandatory-signature action/rung-scoped `decision_log.py check-loop` + `append` exclusively in `.epic/<slug>.md` across `## 3`, `## 4`, `## 6`, and `## 7.5` (0bb2d21)
- [x] Task 2.3: Run full 5-dir `pytest` suite to confirm TDD Green and commit functional changes (0bb2d21)

## Phase 3: Verification, Plan Reconciliation & Close-Out

- [x] Task 3.1: Verify fork-only diff scope (`git diff --name-only <base_sha>...HEAD | grep -vE '^(conductor/|skills/epic-governor/)'` outputs zero lines) (0bb2d21)
- [x] Task 3.2: Reconcile `plan.md`, check documentation sync (`No-docs-needed reason`), and run `conductor-review` / `linear-review` close-out (0bb2d21)
