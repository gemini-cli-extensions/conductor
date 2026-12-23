# Plan: Optimize `epic-governor` Routing, Harness Mappings, Reviews and Sweep Coordination (CON-63)

- **Linear:** [CON-63](https://linear.app/happy-stay-days/issue/CON-63)

## Execution Mode

- **Selected Mode:** `sequential`
- **Autonomous Goal (/goal):** `off`
- **Coupling Class:** `Tightly Coupled`
- **Scores:** Ambiguity `1` | Parallelism `1` | Horizon `2` | Rigor `2` | Oversight `2`
- **Rationale:** Two fork-only files (`skills/epic-governor/SKILL.md` and its test module) whose sections cross-reference each other, with explicit acceptance criteria.
- **Escalation / Fallback:** Escalate to the user if an acceptance criterion conflicts with a CON-42 or CON-60 clause, or with the live T3 tool surface.

## Phase 1: TDD Red

- [x] Task 1.1: Add offline CON-63 clause tests and the functional `_scan_epics` + `decision_log.py summary` ledger test; confirm they fail (268d95c)

## Phase 2: Update `skills/epic-governor/SKILL.md` (TDD Green)

- [x] Task 2.1: Harness mappings (expanded Antigravity, new T3 Code) (268d95c)
- [x] Task 2.2: Governor target, unified role/tier/effort table, wave plan header, escalation ladders (`## 0`, `## 2`, `## 4`, `## 5`, `## 7.4`, `## 7.5`) (268d95c)
- [x] Task 2.3: Review deduplication, tiered reviewers and delta re-reviews (`## 4`, `## 7.3`, `## 7.5`) (268d95c)
- [x] Task 2.4: Local waking children vs. remote sessions, and Conductor Sweep coordination (`## 1`, `## 2`, `## 3`, `## 6`, `## 8`) (268d95c)
- [x] Task 2.5: 12-column ledger, un-backticked header lines, final report telemetry (`## 6`, `## 8`) (268d95c)

## Phase 3: Verification & Close-Out

- [x] Task 3.1: Run the full 5-dir `pytest` suite, the fork-only diff-scope check and `claude plugin validate .` (268d95c)
- [x] Task 3.2: Reconcile `plan.md`, record the docs decision, and run `conductor-review` / `linear-review` close-out (01b9d78)

## Phase: Review Fixes

- [x] Task: Apply review suggestions (01b9d78)

## Implementation Notes

- T3's PR-watch tool is `watch_pull_request` in the live tool list, not `pull_request_watch` as the issue says. The skill uses the live name and lists the other as an alias.
- No-docs-needed reason: Fork-only epic-governor routing and T3/AGY mapping update; upstream-eligible README.md intentionally untouched per conductor/FORK.md
