**Linear:** [CON-34](https://linear.app/happy-stay-days/issue/CON-34/upgrade-conductor-implement-into-unified-epic-and-issue-lifecycle)

# Plan: Upgrade conductor-implement into Unified Epic & Issue Lifecycle Controller (CON-34 Epic Track)

## Execution Mode
- **Coupling Class:** `Interface-Coupled` across waves (`CON-35` freezes execution-mode policy, `/goal` modifier, Return Step, and bridge contracts before Wave 2; `CON-36`/`CON-37` edit disjoint `SKILL.md` files with disjoint test additions in `test_skill_text.py`; `CON-38` consumes Waves 1–2; `CON-39` finalizes README & cross-skill guards)
- **Selected Mode:** `epic-governor`
- **Scores:** Ambiguity `1` | Parallelism `2` | Horizon `3` | Rigor `3` | Oversight `2`
- **Rationale:** Parent Linear epic spanning 5 tracked sub-issues (`CON-35`..`CON-39`) across 4 dependency waves, with shared cross-skill contracts, an external user-global skill update (`epic-governor/SKILL.md`), and per-issue plus epic seam review gates.
- **Shared Contract:** Tracked modes are strictly `sequential`, `epic-governor`, and `swarm` plus orthogonal `Autonomous Goal (/goal): off | on` (`/teamwork` is greenfield-only); `CON-9`, `CON-29`, `CON-31`, `CON-32`, and `CON-33` invariants hold (no `tech-stack-log.md` in default loads; `execution-modes.md` referenced on-demand only after `### 2.1a` in `conductor-new-track`); `.epic/<slug>.md` records `Epic track:`, `Review gate verified SHA:`, and `Final test suite:`; full offline `pytest` exits 0 after every wave.
- **Escalation / Fallback:** On hosts without `epic-governor`, execute sub-issues sequentially in wave order via `conductor-implement` with an explicit seam check after each wave; keep fork-local `conductor/` commits separate from plugin product commits per `conductor/FORK.md`.

**Full Test Command:**
`uv run --with pytest pytest skills/conductor-setup/tests/ skills/conductor-setup/assets/github/tests/ skills/conductor-setup/assets/linear/tests/`

## Wave 1: Execution-Mode Policy, `/goal` Modifier & Antigravity Rule (CON-35) [checkpoint: 0cbdb64]

*Waits for: none.*

- [x] Task: Update offline pytest guards in `skills/conductor-setup/tests/test_workflow_template.py` and `skills/conductor-setup/tests/test_skill_text.py` (TDD Red) (CON-35) (`0cbdb64`)
- [x] Task: Align `skills/conductor-setup/assets/workflow.md` (`## Execution Mode Selection`), `skills/conductor-new-track/references/execution-modes.md`, and `rules/conductor_antigravity.md` with `sequential` / `epic-governor` / `swarm`, greenfield-only `/teamwork`, `Autonomous Goal (/goal)`, Return Step, and the `epic-governor` ↔ Conductor bridge contract (CON-35) (`0cbdb64`)
- [x] Task: Run full offline `pytest` suite and verify no `SKILL.md` or `conductor/workflow.md` files were modified (CON-35) (`0cbdb64`)
- [x] Task: Phase Verification & Checkpoint (Refer to workflow.md) (`0cbdb64`)

## Wave 2: Sub-Flow Planning & Epic-Governor / Review Bridge — Parallel Sub-Issues (CON-36, CON-37) [checkpoint: 1eafb99]

*Waits for: `CON-35`. Note: `CON-36` and `CON-37` modify disjoint `SKILL.md` files; coordinate their disjoint test updates in `skills/conductor-setup/tests/test_skill_text.py` during Wave 2 integration, and apply the unversioned external `/Users/johnswain/.agents/skills/epic-governor/SKILL.md` backup + edit in the governor/human step rather than a disposable worker worktree.*

### Phase 2A: `conductor-new-track` Sub-Flow & `/goal` Support (CON-36)

- [x] Task: Update `test_new_track_skill_covers_execution_modes_and_checkboxes` in `skills/conductor-setup/tests/test_skill_text.py` (TDD Red) (CON-36) (`1eafb99`)
- [x] Task: Implement Caller-Provided Issue/Epic Fast Path, Legacy Triage-Only Sub-Flow, `Autonomous Goal (/goal)`, greenfield-only `/teamwork` boundary, and sub-flow return handoff in `skills/conductor-new-track/SKILL.md` (preserving `execution-modes.md` strictly after `### 2.1a` and zero `tech-stack-log.md` mentions) (CON-36) (`1eafb99`)
- [x] Task: Run full offline `pytest` suite to verify `CON-36` green (CON-36) (`1eafb99`)

### Phase 2B: `epic-governor` ↔ `conductor-review` Bridge & Gate-SHA Dedupe (CON-37)

- [x] Task: Add `test_review_skill_supports_epic_governor_gate_sha_dedupe` in `skills/conductor-setup/tests/test_skill_text.py` (TDD Red) (CON-37) (`93abc12`)
- [x] Task: Implement `.epic/*.md` gate-SHA fast-path verification, delta-only review, `:!.epic` dirty-tree exclusion, parked-task archive guard, and `Epic status: done` transition in `skills/conductor-review/SKILL.md` (preserving `CON-9`, `CON-29`, and `CON-32` invariants) (CON-37) (`93abc12`)
- [x] Task: Back up (`/tmp/epic-governor.SKILL.md.bak`) and update external `/Users/johnswain/.agents/skills/epic-governor/SKILL.md` (§1, §6, §7.7, §8) in the governor/human step and verify all 6 required anchors via `grep -E` (CON-37) (`93abc12`)
- [x] Task: Run full offline `pytest` suite and verify Wave 2 seam integration across `CON-35`..`CON-37` (CON-37) (`1eafb99`)
- [x] Task: Phase Verification & Checkpoint (Refer to workflow.md) (`1eafb99`)

## Wave 3: Unified Lifecycle Controller in `conductor-implement` & Branch Carve-Out (CON-38) [checkpoint: a55f66a]

*Waits for: `CON-35`, `CON-36`, `CON-37`.*

- [x] Task: Update `test_implement_skill_checks_execution_mode_and_confirms_override` and add `test_stay_on_current_branch_allows_confirmed_epic_governor` in `skills/conductor-setup/tests/test_skill_text.py` (TDD Red) (CON-38) (`a55f66a`)
- [x] Task: Implement unified target intake, auto track creation, post-execution close-out resume, legacy `teamwork` refusal/re-route, `/goal` active-turn guard, `epic-governor` / `swarm` / `sequential` dispatch, plan reconciliation, and canonical `conductor-review` close-out in `skills/conductor-implement/SKILL.md` (zero mentions of `execution-modes.md` or `tech-stack-log.md`) (CON-38) (`a55f66a`)
- [x] Task: Add explicit `epic-governor` Option 1 branch-authorization carve-out to `skills/stay-on-current-branch/SKILL.md` (CON-38) (`a55f66a`)
- [x] Task: Run full offline `pytest` suite to verify `CON-38` green (CON-38) (`a55f66a`)
- [x] Task: Phase Verification & Checkpoint (Refer to workflow.md) (`a55f66a`)

## Wave 4: README, Cross-Skill Test Guards & 5-Scenario Dry-Run Walkthrough (CON-39) [checkpoint: 92e9b59]

*Waits for: `CON-35`, `CON-36`, `CON-37`, `CON-38`.*

- [x] Task: Update `test_readme_documents_execution_mode_selection` and add `test_no_tracked_teamwork_handoff_across_skills` in `skills/conductor-setup/tests/test_skill_text.py` (TDD Red) (CON-39) (`92e9b59`)
- [x] Task: Update targeted `README.md` sections (`Features`, `Execution Mode Selection`, `Implement the Track`, `Commands Reference`) preserving untouched prefixes and `CON-31`/`CON-32`/`CON-33` anchors (CON-39) (`92e9b59`)
- [x] Task: Run full offline `pytest` suite, run `grep -E` bridge verification on `/Users/johnswain/.agents/skills/epic-governor/SKILL.md`, and record the 5-scenario dry-run walkthrough checklist in the `CON-39` finish comment / PR body (CON-39) (`92e9b59`)
- [x] Task: Phase Verification & Checkpoint (Refer to workflow.md) (`92e9b59`)

## Close-out

- [x] Task: Run review gate (`linear-review` per sub-issue plus epic seam pass, then `conductor-review` parent-epic close-out) and resolve any findings (`78a7d1d`)
- [x] Task: Run **Finishing a Track** checks (all boxes `[x]`, full offline `pytest` & quality gates, update **CON-34** status per `Done policy` (`on-merge`), archive track to `conductor/archive/con34-unified-implement-controller_20261210/` once eligible, and check/update `conductor/product.md`) (`7bb4697`)
