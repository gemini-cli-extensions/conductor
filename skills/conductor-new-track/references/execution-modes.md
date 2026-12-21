# Execution Modes & Harness Capability Reference

> **Strictly On-Demand Reference:** Load this file **only on-demand** during `conductor-new-track` §2.3 execution-mode planning or dispatch/template lookup. **Never** add this file to default skill context loads (`conductor-implement`, `conductor-new-track` §1.2/§2.1, `conductor-review`, `conductor-status`, or `goldfish-review`).

This reference maps the canonical execution modes and orthogonal `/goal` modifier defined in `skills/conductor-setup/assets/workflow.md` (`## Execution Mode Selection`) onto Antigravity and other supported harnesses, defines the `epic-governor` ↔ Conductor bridge contract, provides a reusable pre-flight triage template, and supplies copy-pasteable `plan.md` examples for each mode.

---

## 1. Harness Capability Mapping & Graceful Fallbacks

Canonical tracked modes stored in `plan.md` under `## Execution Mode` -> `Selected Mode` are:
- `sequential`
- `swarm`
- `epic-governor`

Composing orthogonally with any tracked mode are:
- **Autonomous Goal (/goal):** `off` | `on` (defaults to `off`)
- **Autonomy Policy:** `learning` | `autonomous` (optional; placed directly below `- **Autonomous Goal (/goal):**` in `plan.md` when present — see `workflow.md` `### Graduated Autonomy & Hard Escalation Boundary`)

> **Greenfield-Only `/teamwork` Boundary:** `/teamwork` is reserved strictly for greenfield projects with no epic or Conductor track yet. Tracked work routes exclusively across `sequential`, `epic-governor`, and `swarm` (optionally paired with `Autonomous Goal (/goal): on`). Any legacy `plan.md` containing `Selected Mode: teamwork` or `teamwork [skip-interview]` (including `/teamwork` aliases) must be re-routed to one of the three canonical tracked modes (`sequential`, `epic-governor`, or `swarm`)—`conductor-new-track` and `conductor-implement` never hand off to `/teamwork`.

When reading `plan.md`, `conductor-implement` normalizes common aliases (`Orchestrator` -> `sequential`, `/swarm` -> `swarm`, `/goal` -> `Autonomous Goal (/goal): on`) and pauses with a single-choice confirmation before running any non-sequential, legacy (`teamwork` / `teamwork [skip-interview]`), or unrecognized mode.

### Capability Matrix

| Canonical Mode / Modifier | Antigravity | Claude Code | Cursor | Gemini CLI |
| :--- | :--- | :--- | :--- | :--- |
| **`sequential`** | **Orchestrator** (model selector + `conductor-implement`) | Sequential `conductor-implement` in main session | Sequential `conductor-implement` in main Agent/Composer thread | Sequential `conductor-implement` in main CLI session |
| **`swarm`** | **`/swarm`** (disjoint worker board + verifier ratio + channel/landing plan) | Task/Agent subagents with isolated git worktrees (or fallback to `sequential`) | Background Agents / parallel worktrees (or fallback to `sequential`) | Extension subagents with disjoint file scopes (or fallback to `sequential`) |
| **`epic-governor`** | **`epic-governor`** skill (in-session after confirmation; wave-ordered sub-issue orchestration; requires parent epic track in `conductor/tracks/*/metadata.json`) | Parent-epic coordinator using Task/Agent subagents per wave (or fallback to `sequential` per sub-issue track) | Sequential/worktree execution per sub-issue track under the parent epic `plan.md` | Extension subagent per wave or `sequential` per sub-issue track |
| **`Autonomous Goal (/goal)`** | **`/goal`** (native `/goal` top-level prefix; composes with `/conductor-implement <track_id>` or `/swarm ...` for unattended runs) | Not native — use host background/scheduled check-ins or standard mode execution | Not native — use host background/scheduled check-ins or standard mode execution | Not native — use host background/scheduled check-ins or standard mode execution |

### User-Invoked Slash Command Rule

- **`/swarm` and `/goal` are user-invoked slash commands.** Neither `conductor-new-track` nor `conductor-implement` may silently auto-invoke `/swarm` or `/goal`, and tracked work never hands off to `/teamwork`.
- In Antigravity, `sequential` and `epic-governor` run in-session after confirmation, whereas any handoff to `/swarm` or `Autonomous Goal (/goal): on` outputs an exact ready-to-paste top-level command referencing `plan.md` and the linked tracker issue or parent epic (or `spec.md`), reminds the user of the required review gate, and includes the **Return Step** and **Finishing a Track** close-out checklist:
  - `swarm` (with `/goal` `off`): `/swarm ...`
  - `sequential` or `epic-governor` with `Autonomous Goal (/goal): on`: `/goal /conductor-implement <track_id>` (always top-level `/goal` first; never nest `/goal` inside another command)
  - `swarm` with `Autonomous Goal (/goal): on`: `/goal /swarm ...`
- **Return Step (mandatory on every external handoff):**
  `When execution completes, run /conductor-implement <track_id> to reconcile plan.md and close out via conductor-review.`

### Graceful Fallback Rules (Hosts Lacking Multi-Agent Commands)

When the active harness lacks `/swarm`, `/goal`, or `epic-governor`:

1. **Preserve the Plan Structure & Checkboxes:** Keep the `## Execution Mode` metadata block (including `Autonomous Goal (/goal): off | on`) and all `- [ ]` task checkboxes in `plan.md` intact so `conductor-status` and `conductor_reconcile.py` continue to track completion accurately.
2. **Fallback for `swarm`:**
   - If the host supports subagents + git worktrees (e.g., Claude Code Task/Agent subagents, Cursor worktrees, Gemini CLI subagents), lock the `Shared Contract` first, launch one subagent per disjoint slice enforcing `Owned Files / Scope` and `Must Not Touch`, run an independent verifier check over diffs/tests, and land changes sequentially to the target branch.
   - If the host does not support parallel subagents/worktrees, ask the user via single-choice confirmation to override `plan.md` to `sequential` (recording `Override: sequential` under `## Execution Mode`) and execute each slice phase-by-phase using `conductor-implement`.
3. **Fallback for `epic-governor`:**
   - First verify the parent epic track exists in `conductor/tracks/*/metadata.json`.
   - Execute each wave's sub-issues (`(PREFIX-YYY)` / `(#N)`) sequentially via `conductor-implement` or host-native subagents in wave order, running an integration/seam check between waves.
4. **Fallback for `Autonomous Goal (/goal)`:**
   - On hosts without native `/goal` (Claude Code, Cursor, Gemini CLI), **do not** emit a `/goal` slash command. Instead, continue with standard mode execution (`sequential`, `epic-governor`, or the `swarm` fallback above) using host background/scheduled check-ins where available, and keep every `plan.md` task and Done Gate intact.
   - On every host (with or without `/goal`), unattended continuation **never** auto-waives `Done policy`, unapproved production deploys, destructive operations, or `epic-governor` Section 5 product decisions (`Decide` / `Stop now`).
5. **Universal Close-Out Invariant (No Bypass):** Regardless of host or fallback path, every track must finish with `### Finishing a Track`:
   - All `plan.md` checkboxes ticked (`[x]`)
   - Quality gates passing (tests, coverage, lint/types, and project changelog entry where applicable)
   - Final review gate run (`conductor-review`, `linear-review`, or `github-review`)
   - Linked issue / `tracks.md` status updated per `Done policy` (`explicit` vs `on-merge`)
   - Track directory archived to `conductor/archive/<track_id>/` (when `Done policy` permits closing in tracker-backed mode, or in file-based mode) and `conductor/product.md` checked/updated if capabilities changed or an epic closed.

### epic-governor ↔ Conductor Bridge Contract

When `epic-governor` orchestrates a Conductor-tracked parent epic, both sides honor this contract so child work and parent close-out stay synchronized without duplicating reviews:

1. **Parent Epic Track Prerequisite:** A parent epic track must exist in `conductor/tracks/*/metadata.json` linking the parent epic (`"linear": "PREFIX-XXX"` or `"github": "owner/repo#N"`).
2. **Ledger Metadata (`.epic/<slug>.md`):** The governor ledger records at its header:
   - `Epic track:` `conductor/tracks/<dir_name>/plan.md` (or `none`)
   - `Review gate verified SHA:` `<gate_sha>` (the exact integration or rebased HEAD SHA verified by the `epic-governor` review gate)
   - `Final test suite:` `<command>` — `<result>`
   - `Epic status:` (`building` | `review gate` | `closing` | `done`)
3. **Child Sub-Issue & Plan Ownership (`epic-governor`):**
   - `epic-governor` owns child sub-issue dispatch, per-issue + epic seam review passes, PR creation, and child sub-issue tracker close-out (`Done policy`-compliant status/comments).
   - Before pushing, `epic-governor` ticks completed child tasks in the parent epic's `conductor/tracks/<track_id>/plan.md` as `- [x] <7-char-sha>`, leaving any parked sub-issues or parent close-out tasks unticked (`- [ ]`).
4. **Parent Epic Close-Out Ownership (`conductor-implement` / `conductor-review`):**
   - When returning to `/conductor-implement <track_id>` (or running `conductor-review` directly), Conductor reads `.epic/<slug>.md` and checks non-`conductor/` deltas since `<gate_sha>` via:
     `git diff --name-only <gate_sha> HEAD -- . ':!conductor'` (ignoring uncommitted `.epic/` ledger files when evaluating working-tree cleanliness).
   - If the diff is empty (all implementation code matches `<gate_sha>` and `Final test suite:` passed), `conductor-review` deduplicates code review and focuses on parent-epic close-out and any post-gate delta files.
   - `conductor-implement` / `conductor-review` update the parent epic issue status per `Done policy`, run `### Finishing a Track`, archive the parent epic track to `conductor/archive/<track_id>/` **only when zero non-close-out parked `[ ]` tasks remain** (and `Done policy` permits closing), and set `Epic status: done` in `.epic/<slug>.md`.
5. **Lessons & Supervisor Decision Log:**
   - When `lessons_store.py` is resolved from the Conductor plugin (`../conductor-learn/scripts/lessons_store.py`), `epic-governor` loads `effective` active lessons at startup as precedents constrained by Section 5 product escalations, `Done policy`, and the 5-clause Hard Escalation Boundary (`workflow.md` `### Graduated Autonomy & Hard Escalation Boundary`).
   - `epic-governor` records automated retries, nudges, and escalations **exclusively** in `## Decision Log` inside `.epic/<slug>.md` via `decision_log.py` (using `effective.autonomy_mode` when `project_configured` is `true`, else `autonomous`, without duplicating into `<track_dir>/decisions.md`), checking `check-loop` before any automated worker/CI retry.

---

## 2. Pre-Flight Triage Template (Copy-Pasteable)

Use this template during `conductor-new-track` §2.3 (or before scaling any non-trivial task) to classify write-set coupling, score the 5-axis rubric (`workflow.md` `## Execution Mode Selection`), and populate `## Execution Mode` in `plan.md`:

```markdown
# Task Pre-Flight Triage: <Title>

## 1. Outcome & Verification
- **Goal:** <Concrete artifact, behavior, or state when finished>
- **Done Gate:** <Exact test, lint, build, or benchmark commands proving completion>
- **Non-Goals:** <Explicitly out of scope>

## 2. Unknowns & Constraints
- **Open Decisions:** <Unresolved product/architecture questions, or "None">
- **Constraints:** <Compatibility, security, deadlines, quota budget>

## 3. Decomposition & Coupling
- **Work Units:**
  1. <Unit A> — touches: `<paths>`
  2. <Unit B> — touches: `<paths>`
  3. <Unit C> — touches: `<paths>`
- **Coupling Class:** `Disjoint` | `Interface-Coupled` | `Tightly Coupled`
- **Shared Contract:** <Frozen interfaces/schemas/invariants workers must obey, or "N/A">

## 4. Mode Decision (workflow.md 5-Axis Rubric, 1–3 Scale)
- **Scores:** Ambiguity `_` | Parallelism `_` | Horizon `_` | Rigor `_` | Oversight `_`
- **Selected Mode:** `sequential` | `swarm` | `epic-governor`
- **Autonomous Goal (/goal):** `off` | `on`
- **Autonomy Policy:** `learning` | `autonomous` *(optional; omit if unconfigured)*
- **Rationale:** <1–2 sentences explaining why this mode (and `/goal` setting) fits and why alternatives do not>
- **Escalation / Fallback:** <Mid-flight re-routing trigger/action or host fallback, e.g. "`swarm -> sequential` if hot-file contention emerges; fallback to sequential `conductor-implement` if `/swarm` unavailable">
```

---

## 3. Concrete `plan.md` Examples by Mode

Every example below preserves `- [ ]` task checkboxes (`_OPEN_TASK_RE = r"^\s*- \[( |~)\]"`) for `conductor-status` and `conductor_reconcile.py`, includes the `## Execution Mode` metadata block, and closes with `### Finishing a Track` checks.

### 3.1 `sequential` Example

```markdown
**Linear:** [CON-42](https://linear.app/example/issue/CON-42)

# Plan: Fix OAuth Token Refresh Race Condition

## Execution Mode

- **Selected Mode:** `sequential`
- **Autonomous Goal (/goal):** `off`
- **Coupling Class:** `Tightly Coupled`
- **Scores:** Ambiguity `1` | Parallelism `1` | Horizon `1` | Rigor `1` | Oversight `1`
- **Rationale:** Single-module fix touching one shared auth client file and its test suite; parallel authors would collide on the same lock/refresh loop.
- **Shared Contract:** `AuthClient.getToken()` must deduplicate concurrent refresh calls and preserve existing error types.
- **Escalation / Fallback:** `sequential -> swarm` only if investigation uncovers >= 3 unrelated modules; default `conductor-implement` on all hosts.

## Phase 1: Reproduction & Fix

- [ ] Task: Write failing concurrency test reproducing duplicate refresh calls in `tests/auth_client.test.ts`
- [ ] Task: Implement single-flight promise deduplication in `src/auth/client.ts`
- [ ] Task: Run test suite and verify >80% coverage for `src/auth/client.ts`
- [ ] Task: Phase Verification & Checkpoint (Refer to workflow.md)

## Close-out

- [ ] Task: Run review gate (`conductor-review` / `linear-review` / `github-review`) and resolve any findings
- [ ] Task: Run **Finishing a Track** (`workflow.md` `### Finishing a Track`) checks (all boxes `[x]`, quality gates & changelog entry check, update issue status per `Done policy`, archive to `conductor/archive/<track_id>/` when `Done policy` permits, check `conductor/product.md`)
```

### 3.2 `swarm` Example

```markdown
**GitHub:** [owner/repo#108](https://github.com/owner/repo/issues/108)

# Plan: Add Export Formatters (CSV, Parquet, JSONL)

## Execution Mode

- **Selected Mode:** `swarm`
- **Autonomous Goal (/goal):** `off`
- **Coupling Class:** `Interface-Coupled` (shared `Exporter` interface frozen in Phase 1; formatter modules `Disjoint` in Phase 2)
- **Scores:** Ambiguity `1` | Parallelism `2` | Horizon `2` | Rigor `2` | Oversight `2`
- **Rationale:** Requirements and `Exporter` contract are clear, yielding 3 disjoint formatter + test slices plus an independent verifier.
- **Shared Contract:** All formatters implement `Exporter.write(rows, stream)` in `src/export/types.ts` (frozen before fan-out); no worker modifies `src/export/types.ts` or `src/export/registry.ts` during Phase 2.
- **Escalation / Fallback:** `swarm -> sequential` if shared streaming helpers require simultaneous edits to `src/export/types.ts`; host fallback uses subagents/worktrees per slice or single-choice override to `sequential`.

## Shared Contract & Worker Roster

- **Verifier Ratio:** 1 independent `verifier` for 3 authors (`1:3`).
- **Channel Plan:** Single coordination channel (4 workers total across 1 area; split into separate area channels only if >8 workers or >=2 independent areas).
- **Integration / Landing Plan:** Authors commit on isolated `share` workspaces, post `[done]` with test output; `verifier` audits diffs against `Exporter` contract and runs full suite before sequential fast-forward/merge onto the active branch.

| Worker Name | Owned Files / Scope | Must Not Touch | Workspace Mode | Done Condition |
| :--- | :--- | :--- | :--- | :--- |
| `csv-author` | `src/export/csv.ts`, `tests/export/csv.test.ts` | `src/export/types.ts`, `parquet.*`, `jsonl.*` | `share` | CSV unit tests pass, `[done]` posted |
| `parquet-author` | `src/export/parquet.ts`, `tests/export/parquet.test.ts` | `src/export/types.ts`, `csv.*`, `jsonl.*` | `share` | Parquet unit tests pass, `[done]` posted |
| `jsonl-author` | `src/export/jsonl.ts`, `tests/export/jsonl.test.ts` | `src/export/types.ts`, `csv.*`, `parquet.*` | `share` | JSONL unit tests pass, `[done]` posted |
| `verifier` | Read-only diff audit + integration test run | All source files (`src/**`, `tests/**`) | `inherit` | Contract compliance & full test suite verified |

## Phase 1: Contract Lock (`sequential` pre-fan-out)

- [ ] Task: Freeze `Exporter` interface and error contract in `src/export/types.ts`
- [ ] Task: Phase Verification & Checkpoint (Refer to workflow.md)

## Phase 2: Parallel Formatter Slices (`swarm`)

- [ ] Task: (`csv-author`) Write failing tests and implement `src/export/csv.ts`
- [ ] Task: (`parquet-author`) Write failing tests and implement `src/export/parquet.ts`
- [ ] Task: (`jsonl-author`) Write failing tests and implement `src/export/jsonl.ts`
- [ ] Task: (`verifier`) Audit worker diffs, verify contract invariants, and run full test suite
- [ ] Task: Register all three formatters in `src/export/registry.ts` and verify end-to-end export integration tests
- [ ] Task: Phase Verification & Checkpoint (Refer to workflow.md)

## Close-out

- [ ] Task: Run review gate (`conductor-review` / `linear-review` / `github-review`) and resolve any findings
- [ ] Task: Run **Finishing a Track** (`workflow.md` `### Finishing a Track`) checks (all boxes `[x]`, quality gates & changelog entry check, update issue status per `Done policy`, archive to `conductor/archive/<track_id>/` when `Done policy` permits, check `conductor/product.md`)
```

### 3.3 `epic-governor` Example

> **Prerequisite:** Before handing off to `epic-governor`, confirm the parent epic track exists at `conductor/tracks/<epic_track_dir>/metadata.json` pointing to the parent epic (`"linear": "PREFIX-100"` or `"github": "owner/repo#100"`).

```markdown
**Linear:** [CON-100](https://linear.app/example/issue/CON-100)

# Plan: Billing Webhook Pipeline v2 (Epic Track)

## Execution Mode

- **Selected Mode:** `epic-governor`
- **Autonomous Goal (/goal):** `off`
- **Coupling Class:** `Interface-Coupled` across waves (`CON-101` freezes schema before `CON-102`/`CON-103` parallel wave)
- **Scores:** Ambiguity `2` | Parallelism `3` | Horizon `3` | Rigor `3` | Oversight `2`
- **Rationale:** Parent epic spans 4 tracked sub-issues with wave dependencies and cross-issue seam verification.
- **Shared Contract:** `WebhookEvent` v2 schema frozen in `CON-101` before Wave 2 sub-issues start; each sub-issue owns disjoint modules.
- **Escalation / Fallback:** `epic-governor -> sequential` if remaining work collapses to one module or host lacks sub-issue orchestration; execute sub-issue tracks sequentially per wave via `conductor-implement` with an explicit seam check after each wave.

## Wave 1: Schema & Signature Verification (CON-101)

- [ ] Task: Define `WebhookEvent` v2 schema and signature verification contract (CON-101)
- [ ] Task: Verify contract tests and publish schema fixtures for Wave 2 (CON-101)
- [ ] Task: Phase Verification & Checkpoint (Refer to workflow.md)

## Wave 2: Event Processors — Parallel Disjoint Sub-Issues (CON-102, CON-103)

- [ ] Task: Implement invoice event processor and idempotency tests (CON-102)
- [ ] Task: Implement refund event processor and retry backoff tests (CON-103)
- [ ] Task: Run cross-wave integration / seam check across `CON-101`..`CON-103`
- [ ] Task: Phase Verification & Checkpoint (Refer to workflow.md)

## Wave 3: Observability & Docs (CON-104)

- [ ] Task: Add webhook lag metrics, dashboard alerts, and `README.md` migration notes (CON-104)
- [ ] Task: Phase Verification & Checkpoint (Refer to workflow.md)

## Close-out

- [ ] Task: Run review gate (`linear-review` / `github-review` / `conductor-review`) across sub-issues and epic seams
- [ ] Task: Run **Finishing a Track** (`workflow.md` `### Finishing a Track`) checks (all boxes `[x]`, quality gates & changelog entry check, update **CON-100** status per `Done policy`, archive to `conductor/archive/<track_id>/` when `Done policy` permits, update `conductor/product.md` for new billing capabilities)
```

### 3.4 epic-governor with Autonomous Goal (/goal): on Example

> **`/goal` Composition Rule:** Use `Autonomous Goal (/goal): on` with `epic-governor` (or `sequential` / `swarm`) when requirements and Done Gates are locked and unattended overnight execution is desired. Enabling `/goal` **never** auto-waives `Done policy`, production deploys, destructive operations, or `epic-governor` Section 5 (`Decide` / `Stop now`) decisions.

```markdown
**Linear:** [CON-200](https://linear.app/example/issue/CON-200)

# Plan: Multi-Tenant Row-Level Isolation Migration (Epic Track)

## Execution Mode

- **Selected Mode:** `epic-governor`
- **Autonomous Goal (/goal):** `on`
- **Autonomy Policy:** `autonomous`
- **Coupling Class:** `Interface-Coupled`
- **Scores:** Ambiguity `1` | Parallelism `3` | Horizon `3` | Rigor `3` | Oversight `3`
- **Rationale:** Locked multi-wave migration across sub-issues requiring formal per-issue and epic seam review gates with unattended overnight persistence under `/goal`.
- **Shared Contract:** Every repository query must require `TenantContext`; zero cross-tenant reads permitted under integration test suite.
- **Escalation / Fallback:** `epic-governor -> sequential` if remaining migrations contend on one core repository module; on hosts without native `/goal`, omit the `/goal` prefix and run `epic-governor` (or sequential wave fallback) with host check-ins while honoring all Section 5 and `Done policy` stops.

## Wave 1: Tenant Context Middleware (`CON-201`)

- [ ] Task: Write failing auth-context propagation and missing-tenant rejection tests (`CON-201`)
- [ ] Task: Implement `TenantContext` middleware and request scoping (`CON-201`)
- [ ] Task: Phase Verification & Checkpoint (Refer to workflow.md)

## Wave 2: Data Access Layer & RLS Policies (`CON-202`, `CON-203`)

- [ ] Task: Write failing cross-tenant isolation tests for `orders`, `invoices`, and `audit_logs` (`CON-202`)
- [ ] Task: Add PostgreSQL RLS policies and update repository queries to require `TenantContext` (`CON-203`)
- [ ] Task: Run cross-wave integration and migration up/down suite on local fixture DB
- [ ] Task: Phase Verification & Checkpoint (Refer to workflow.md)

## Close-out

- [ ] Task: Confirm `.epic/<slug>.md` records `Epic track:`, `Review gate verified SHA:`, and `Final test suite:`, then return via `/conductor-implement <track_id>` to run `conductor-review` (`linear-review` / `github-review`) delta verification
- [ ] Task: Run **Finishing a Track** (`workflow.md` `### Finishing a Track`) checks (all boxes `[x]`, quality gates & changelog entry check, update **CON-200** status per `Done policy`, archive to `conductor/archive/<track_id>/` when zero non-close-out parked `[ ]` tasks remain and `Done policy` permits, set `Epic status: done` in `.epic/<slug>.md`, check `conductor/product.md`)
```
