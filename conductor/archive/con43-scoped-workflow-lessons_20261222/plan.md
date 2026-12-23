# Plan: Scoped Workflow Lessons, Habit Scan, Graduated Autonomy & Supervisor Decision Logs (CON-43)

- **Linear:** [CON-43](https://linear.app/happy-stay-days/issue/CON-43/scoped-workflow-lessons-habit-scan-graduated-autonomy-and-supervisor)

## Execution Mode

- **Selected Mode:** `epic-governor`
- **Autonomous Goal (/goal):** `off`
- **Coupling Class:** `Interface-Coupled`
- **Scores:** Ambiguity `1` | Parallelism `2` | Horizon `3` | Rigor `3` | Oversight `2`
- **Rationale:** Parent epic spanning 6 sub-issues across 4 dependency waves (`CON-45`, `CON-46`, `CON-48`, `CON-49`, `CON-52` already Done; fork-only `CON-60` remaining).
- **Shared Contract:** Two-tier `lessons.md` schema, 4-step plugin-relative lookup, and 8-column `## Decision Log` table format in `lessons_store.py` / `decision_log.py`.
- **Escalation / Fallback:** Implement remaining single sub-issue `CON-60` directly in `sequential` mode via its sub-issue track.

## Wave 1: Core Scripts & Policy Contracts

- [x] Task: Implement `lessons_store.py` and `decision_log.py` with unit tests (CON-45 — Done)
- [x] Task: Define `Autonomy Policy`, Hard Escalation Boundary, and Same-Stop Anti-Loop Rule in `workflow.md` and `execution-modes.md` (CON-46 — Done)

## Wave 2: `conductor-learn` Skill & Lifecycle Wiring

- [x] Task: Create `conductor-learn` skill and offline assertions (CON-48 — Done)
- [x] Task: Wire lessons loading, autonomy prompts, and decision logging into core skills and Antigravity rule (CON-49 — Done)

## Wave 3: Upstream Documentation & Guards

- [x] Task: Document `conductor-learn`, scoped lessons, and graduated autonomy in `README.md` with cross-skill test guards (CON-52 — Done)

## Wave 4: Fork-Only `epic-governor` Wiring

- [x] Task: Wire `lessons_store.py` and `decision_log.py` anti-loop audit trail into fork-only `skills/epic-governor/SKILL.md` (CON-60) (0bb2d21)

## Close-Out

- [x] Task: Reconcile parent epic `CON-43` and close out (sub-issues Done, PRs #10 and #15 merged; follow-ups CON-65, CON-66)
