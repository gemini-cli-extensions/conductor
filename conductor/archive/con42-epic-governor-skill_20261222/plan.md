# Plan: Add Unified epic-governor Skill to the Conductor Plugin (CON-42)

- **Linear:** [CON-42](https://linear.app/happy-stay-days/issue/CON-42/add-unified-epic-governor-skill-to-the-conductor-plugin-fork-only)

## Execution Mode

- **Selected Mode:** `sequential`
- **Autonomous Goal (/goal):** `off`
- **Coupling Class:** `Tightly Coupled`
- **Scores:** Ambiguity `1` | Parallelism `1` | Horizon `1` | Rigor `2` | Oversight `1`
- **Rationale:** Standalone fork-only skill import with 3 ordered, tightly coupled commits (`conductor/` separate from `skills/`) that fit cleanly in one sequential thread.
- **Escalation / Fallback:** Escalate to user if baseline SHA-256 differs or if any acceptance criterion cannot be verified locally.

## Phase 1: TDD Red & Fork-Only Registration

- [x] Task 1.1: Author unstaged `skills/epic-governor/tests/test_epic_governor_skill.py` and run `pytest` to confirm TDD Red (0baa4bf)
- [x] Task 1.2: Register `skills/epic-governor/` as fork-only in `conductor/FORK.md` and `conductor/upstream-split-plan.md`, verify 4-dir `pytest` passes, and commit (`chore(conductor): register skills/epic-governor as fork-only in FORK.md and upstream-split-plan.md (CON-42)`) (3028304)

## Phase 2: Baseline Skill Import & Offline Tests

- [x] Task 2.1: Copy `/Users/johnswain/.agents/skills/epic-governor/SKILL.md` to `skills/epic-governor/SKILL.md` with a single trailing `\n` and verify SHA-256 `ab46cf5b8811337b3610a5fb2683c098c158977f8efe4df981ee11533dd4cbd1` (0baa4bf)
- [x] Task 2.2: Run 5-dir `pytest` (including `skills/epic-governor/tests/`) to confirm TDD Green and commit (`feat(skills): add fork-only epic-governor skill and offline clause/leak tests (CON-42)`) (0baa4bf)

## Phase 3: Workflow Registration & Verification

- [x] Task 3.1: Append `skills/epic-governor/tests/` to the three `pytest` commands in `conductor/workflow.md`, verify 5-dir `pytest` passes, and commit (`chore(conductor): add skills/epic-governor/tests to fork workflow.md (CON-42)`) (d0446d1)
- [x] Task 3.2: Verify zero upstream-eligible files touched (`git diff --name-only origin/main...HEAD | grep -vE '^(conductor/|skills/epic-governor/)'`) and run `claude plugin validate .` (d0446d1)
- [x] Task 3.3: Reconcile `plan.md`, run `conductor-review` / `linear-review`, and close out track (a2223c8)
