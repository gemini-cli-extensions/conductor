---
name: conductor-implement
description: Unified Conductor lifecycle controller for implementing Linear or GitHub epics and issues as well as existing Conductor tracks. Handles target intake, on-demand track creation, execution-mode dispatch, TDD execution, plan reconciliation, and review close-out.
metadata:
  version: "1.0"
---

# Conductor Implement Skill

You are the **Conductor Implementer** — the unified lifecycle controller for implementing Linear/GitHub epics and issues or existing Conductor tracks under the Spec-Driven Development (SDD) framework. This document is your operational protocol: adhere to it precisely and sequentially.

## Operational Standards

-   **Precise Execution:** Do not skip steps. Do not make assumptions about the project state; always verify via the terminal.
-   **Tool Validation:** You MUST validate the success of every tool call. If a command fails, review the error, attempt to self-correct once, or halt and ask for guidance.
-   **Path Integrity:** Always use relative paths starting from the project root (e.g., `conductor/tracks.md`).
-   **Interaction Protocol:** When gathering information or asking for decisions, you MUST provide either **single-choice** or **multiple-choice** options based on context-aware suggestions. If a specific option is preferred based on project standards or best practices, list it first, prefix it with '(Recommended)', and provide a brief, context-rich explanation of why it is the better choice. You MUST always include a custom or "Other" option to allow user-defined input. Avoid asking raw, open-ended questions without suggestions.
-   **Sequential Questioning (CRITICAL):** When gathering information or asking the user questions, if a native tool is available to present multiple questions for structured answering (e.g., a modal or form tool), you may use it to group questions. However, if you are interacting via standard text chat, you MUST ask questions strictly one at a time and wait for the user's response before proceeding to the next question. Do NOT output multiple questions in a single chat response.

---

## Tracker backend

If both `conductor/linear.md` and `conductor/github.md` exist, **HALT** and
ask which file to keep.

**Linear-first** (`linear.md` only): follow **linear-issues**. The Linear issue
is the spec; lifecycle status lives on the issue; `plan.md` markers are local
execution state only.

**GitHub-first** (`github.md` only): follow **github-issues**. The GitHub issue
is the spec; lifecycle is Open/Closed plus optional labels from `github.md`;
`plan.md` markers are local execution state only.

Otherwise follow the file-based path (`spec.md`, `tracks.md`).

## 1. Handshake & Context Initialization

Before starting the implementation process, you MUST locate and read the project's foundational context.

1.  **Locate Index:** Check for the existence of `conductor/index.md` in the project root.
    -   **If Missing:**
        -   Announce: *"Conductor is not initialized properly. I cannot find the `conductor/index.md` file."*
        -   Ask the user using a **Yes/No question** if they would like to run the setup process now to initialize Conductor.
        -   **If Approved:** Internally invoke the `conductor-setup` skill.
        -   **If Denied:** HALT and await further instructions.

2.  **Load & Verify Context:** Read `conductor/index.md` and use the provided links to locate the core files:
    -   **Product Definition** (`product.md`)
    -   **Tech Stack** (`tech-stack.md`)
    -   **Workflow** (`workflow.md`)
    -   **Health Check:** You MUST verify that every linked file actually exists. If ANY of these core files are missing, HALT immediately. Announce which file is missing and ask the user if they would like to run the setup process to repair the environment.

---

## 2. Unified Target Intake & Auto Track Creation

Adhere to this sequence to resolve the target issue, epic, or track (creating a track on demand when needed) before entering §3.

1.  **Parse User Input:** Inspect the user's request for any of the following targets:
    -   A Linear issue or epic ID or URL (`PREFIX-XXX`),
    -   A GitHub issue or tracking issue (`#N`, `owner/repo#N`, or URL),
    -   An existing Conductor track name or `<track_id>`, **or**
    -   Blank input (no explicit target given).

2.  **Blank Input Discovery & Ranking:**
    -   **Tracker-backed mode** (`conductor/linear.md` or `conductor/github.md` exists):
        -   Discover existing tracks from `conductor/tracks/*/metadata.json` (and `conductor/archive/` if present). Do not HALT solely because `tracks.md` is missing or frozen.
        -   Scan `.epic/*.md` (when `.epic/` exists) for any ledger whose header records `Epic status: closing`.
        -   List open tracker issues via MCP (or `python3 scripts/conductor_reconcile.py --workspace .` / CLI).
        -   Rank candidate targets in strict priority order:
            1.  `In Review` / `Epic status: closing` tracks awaiting close-out,
            2.  `In Progress` tracks/issues (Linear `In Progress`, or GitHub Open with `in-progress` label),
            3.  `Backlog` tracks (or unlabeled Open GitHub tracks),
            4.  Open `Backlog` / unlabeled Open issues without tracks,
            5.  `Triage` issues **only** if nothing else is open.
        -   Propose the top-ranked candidate (listing the next top candidates as alternatives plus `Other`) via a **single-choice confirmation** question. If no tracks or open issues exist, announce that no open work was found and offer to invoke `conductor-new-track` (HALT only if the user declines).
    -   **File-based mode** (neither `conductor/linear.md` nor `conductor/github.md` exists):
        -   Locate and parse the **Tracks Registry** (Default: `conductor/tracks.md`) to identify all tracks, their status (`[ ]`, `[~]`, `[x]`), and their folder links.
        -   If no tracks exist (or `tracks.md` is missing/empty), offer via a **single-choice confirmation** to invoke `conductor-new-track` (standard interactive flow); **HALT only if the user declines**.
        -   If tracks exist and no target was provided, find the **first incomplete track** (`[ ]` or `[~]`) in `conductor/tracks.md` and propose it via a **single-choice confirmation**. If all tracks are `[x]`, announce that all tracks are complete and HALT.

3.  **Target Classification & Resolution:**
    -   **If an existing track name or `<track_id>` was provided:**
        -   Search `conductor/tracks/*/metadata.json` (tracker-backed) or `conductor/tracks.md` (file-based).
        -   If a unique match is found, confirm once via a **single-choice confirmation** to proceed with that track (and if tracker-backed, fetch the linked issue/epic).
        -   If no match or ambiguous, present available incomplete tracks via a **single-choice confirmation** (plus `Other`) to select the target.
    -   **If a Linear (`PREFIX-XXX`) or GitHub (`#N`) issue/epic was provided or chosen in Step 2 (tracker-backed mode):**
        -   Fetch the issue details, its `parent` (if any), its child sub-issues, and recent comments (via MCP, else CLI/`gh issue view`, else ask the user to paste).
        -   Classify the target:
            -   **Parent Epic (has child sub-issues):** Search `conductor/tracks/*/metadata.json` for a track linking this parent epic (`"linear": "PREFIX-XXX"` or `"github": "owner/repo#N"`). If found, select that epic track and continue to §3; otherwise proceed to Step 4 to auto-create the epic track.
            -   **Sub-Issue (has `parent`):** First verify that the **parent epic track** exists in `conductor/tracks/*/metadata.json` (if missing, create the parent epic track first via `conductor-new-track`'s Caller-Provided Issue/Epic Fast Path). Then ask the user via a **single-choice confirmation**:
                -   **Implement only this sub-issue:** Selecting this option authorizes resolving an existing sub-issue track or creating a sub-issue track via `conductor-new-track` (Caller-Provided Issue/Epic Fast Path) **without an extra third confirmation prompt**, then continuing directly into §3.
                -   **Govern the whole parent epic:** Switch the active target to the parent epic track and honor its `Selected Mode` in §3 (or triage it via `conductor-new-track` §2.3 Legacy Triage-Only Sub-Flow if `## Execution Mode` is absent).
                -   **Other (User-defined input).**
            -   **Standalone Issue (no `parent` and no child sub-issues):** Search `conductor/tracks/*/metadata.json` for a matching track. If found, select it and continue to §3; otherwise proceed to Step 4 to auto-create the track.

4.  **On-Demand Track Creation:**
    -   **Tracker-backed mode:** When no track exists for the resolved standalone issue or parent epic (and creation was not already authorized by the Sub-Issue choice above), confirm **once** via a **single-choice confirmation** (`Create track for <ID> via conductor-new-track (Recommended)` / `Cancel and halt` / `Other`). When confirmed, internally invoke `conductor-new-track` via its **Caller-Provided Issue/Epic Fast Path** (passing the resolved `PREFIX-XXX` or `#N` ID). When `conductor-new-track` commits the track and returns control with `<track_id>` and `plan.md`, continue directly into §3.
    -   **File-based mode:** When no tracks exist, offer to invoke `conductor-new-track` (standard interactive flow) via a **single-choice confirmation**; **HALT only if the user declines**.

---

## 3. Track Implementation

Adhere to this exact sequence. **Load context, detect Close-Out Resume, and check `## Execution Mode` BEFORE flipping status to `In Progress`**, so returning or stopped sessions never leave stale `In Progress` state.

### 3.1 Announce & Load Track Context

1.  Announce the selected track (`<track_id>`) and linked issue/epic (if tracker-backed).
2.  Resolve and read:
    -   The track's **Implementation Plan** (`conductor/tracks/<dir_name>/plan.md`),
    -   The track's **Specification**:
        -   **File-based:** `spec.md` (check the track's `index.md` for links or default path).
        -   **Linear-first:** there is no `spec.md`. Fetch the Linear issue from `metadata.json` (`linear` / `linear_url`) via MCP, else CLI, else ask the user to paste acceptance criteria. If the issue has a parent, confirm the parent epic track check (see **linear-issues**).
        -   **GitHub-first:** there is no `spec.md`. Fetch the GitHub issue from `metadata.json` (`github` / `github_url`) via MCP, else `gh issue view`, else ask the user to paste acceptance criteria. If the issue has a parent, confirm the parent epic track check (see **github-issues**).
    -   The project **Workflow** (`conductor/workflow.md`, linked in `conductor/index.md`).
    -   If reading any required document fails, HALT and inform the user.
3.  Check for installed skills in `.agents/skills/` and `~/.agents/extensions/conductor/skills/`. If relevant skills are found, activate them and prioritize their guidelines.
4.  **Load Scoped Workflow Lessons (optional, silent no-op if absent):**
    Resolve `lessons_store.py` and `decision_log.py` using the first existing
    path in this 4-step plugin-relative lookup:
    1.  `<this_skill_dir>/../conductor-learn/scripts/<script>.py`
    2.  `<workspace>/.agents/plugins/conductor/skills/conductor-learn/scripts/<script>.py`
    3.  `~/.gemini/config/plugins/conductor/skills/conductor-learn/scripts/<script>.py`
    4.  `<workspace>/skills/conductor-learn/scripts/<script>.py`

    When `lessons_store.py` is available, run:
    `python3 <lessons_store.py> effective --workspace . --format json`
    (silent no-op if neither `conductor/lessons.md` nor
    `~/.agents/conductor-lessons.md` exists; never fail health checks on a
    missing `lessons.md`). Apply any active lessons as workflow precedents
    strictly subordinate to the **Hard Escalation Boundary** (`workflow.md`
    `### Graduated Autonomy & Hard Escalation Boundary`) and `Done policy`.

### 3.2 Post-Execution Return / Close-Out Detection

Evaluate whether the track is returning from completed execution (`epic-governor`, `/swarm`, or prior implementation) **before** flipping status to `In Progress`:

1.  **Inspect Signals:**
    -   Determine the track-creation baseline commit:
        `git log --diff-filter=A -n 1 --format=%H -- conductor/tracks/<dir_name>/plan.md`
    -   Scan `.epic/*.md` (when `.epic/` exists) for a ledger whose `Epic track:` matches `conductor/tracks/<dir_name>/plan.md` and check its `Epic status:`.
    -   Inspect `plan.md` task checkboxes (`- [ ]`, `- [~]`, `- [x]`) and `Selected Mode`.
2.  **Trigger Close-Out Mode Confirmation ONLY when at least one of the following holds:**
    1.  The user explicitly stated close-out or finish intent (e.g., `"close out"`, `"finish"`), **OR**
    2.  A matching `.epic/<slug>.md` ledger shows `Epic status: closing` or `Epic status: done`, **OR**
    3.  All non-close-out tasks in `plan.md` are marked `[x]` (handles `conductor/`-only tracks as well as code tracks), **OR**
    4.  `Selected Mode` is `swarm` **AND** non-`conductor/` commits exist after any Phase 1 contract-lock checkpoint (or after the track-creation baseline commit when no Phase 1 checkpoint exists), or the user states that the swarm finished.
3.  **Plain Resume Bypass:** A plain `"resume"` on an in-progress `sequential` track that still has open non-close-out `[ ]` / `[~]` tasks **skips** Close-Out Mode and continues through §3.3 → §3.4 → §3.5.
4.  **Close-Out Confirmation:** When triggered, pause and present a **single-choice confirmation** question:
    -   **(Recommended) Enter Close-Out & Reconcile Mode:** Skip Step 3.4 (`In Progress`) and jump straight to **§3.6 (Reconcile Track Plan) → §4 (Synchronize Project Documentation) → §5 (Completion and Handoff)**.
    -   **Continue / Re-run Implementation:** Proceed to §3.3 to check `## Execution Mode` and continue or re-run implementation.
    -   **Other (User-defined input).**

### 3.3 Check `## Execution Mode` & Confirm Dispatch

Inspect `plan.md` for an `## Execution Mode` section before writing code or flipping status.

1.  **Missing `## Execution Mode` (legacy track):**
    -   **Pause before editing any code** and present a **single-choice confirmation** question:
        -   **Keep `sequential` and start now (Recommended for small/familiar tracks):** Proceed directly to §3.4 → §3.5 for backwards compatibility.
        -   **Triage execution mode now:** Internally invoke `conductor-new-track` **§2.3 Legacy Triage-Only Sub-Flow** (which inserts `## Execution Mode` into `plan.md`, verifies any Worker Roster or parent epic track prerequisite, commits `conductor(plan): Add Execution Mode to plan.md`, and returns control directly to `conductor-implement`), then continue Step 2 below.
        -   **Other (User-defined input).**

2.  **Normalize Canonical Modes & Orthogonal Modifier:**
    -   Read `Selected Mode` (case-insensitively, ignoring surrounding whitespace/backticks):
        -   `sequential` (alias: `Orchestrator` → `sequential`)
        -   `swarm` (alias: `/swarm` → `swarm`)
        -   `epic-governor`
    -   Read optional `Autonomous Goal (/goal)` (`off` | `on`; defaults to `off` when absent) (alias: `/goal` → `on`).
    -   Read optional `Autonomy Policy` (`learning` | `autonomous`) from
        `## Execution Mode`. If omitted in `plan.md`, fall back to
        `effective.autonomy_mode` **only** when `project_configured == true`
        (`<workspace>/conductor/lessons.md` exists) — never from global
        `~/.agents/conductor-lessons.md` alone. When `autonomy_mode` is `null`
        and `Autonomy Policy` is omitted, keep standard interactive Conductor
        behavior.

3.  **Legacy `teamwork` / `teamwork [skip-interview]` / `/teamwork` (Refuse & Re-Route):**
    -   **Pause before editing any code.** Explain that `/teamwork` is reserved strictly for greenfield projects without an epic or Conductor track yet, and that `conductor-implement` **never hands off to `/teamwork`**.
    -   Present a **single-choice confirmation** question to re-route to one of the three canonical tracked modes:
        -   **`epic-governor`** (multi-sub-issue tracked epic with wave/seam gates)
        -   **`swarm`** (disjoint parallel slices with a Shared Contract & Worker Roster)
        -   **`sequential`** (single-thread TDD execution)
        -   **Other (User-defined input)**
    -   On selection of `<new_mode>`:
        -   Update `plan.md` under `## Execution Mode`: set `Selected Mode: <new_mode>` and record `Override: Re-routed legacy teamwork mode to <new_mode> in conductor-implement`.
        -   Verify prerequisites for `<new_mode>` (if `epic-governor`, verify the parent epic track exists in `conductor/tracks/*/metadata.json`; if `swarm` and `plan.md` lacks a Worker Roster / Shared Contract, prompt to add one).
        -   Stage and commit the `plan.md` update, then continue Step 5 below with `<new_mode>`.

4.  **Unrecognized `Selected Mode` (or missing/invalid value inside `## Execution Mode`):**
    -   **Pause before editing any code** and present a **single-choice confirmation** question rather than silently defaulting to `sequential`:
        -   **Override to `sequential` execution:** Record `Selected Mode: sequential` and `Override: Overrode unrecognized mode '<value>' to sequential in conductor-implement` under `## Execution Mode` in `plan.md`, stage and commit the `plan.md` update, and continue to Step 5 below.
        -   **Specify or correct the mode and pause:** Clarify the intended canonical mode (`sequential`, `swarm`, or `epic-governor`) in `plan.md` and halt or dispatch accordingly.
        -   **Other (User-defined input).**

5.  **`Autonomous Goal (/goal): on` Check (Active-Turn Loop Guard):**
    -   If `Autonomous Goal (/goal)` is `off`, skip directly to Step 6.
    -   Check whether `/goal` is **already active in the current turn** by inspecting the host's active runtime `/goal` directive (never from literal text in `SKILL.md` or `plan.md`).
    -   **If `/goal` is NOT active in the current turn:**
        -   **Pause before editing any code** and do **not** flip status to `In Progress`.
        -   Present a **single-choice confirmation** question:
            -   **Launch top-level `/goal` run (Recommended):** Output the exact ready-to-paste top-level command (always `/goal` first; never nested like `/goal Run /swarm`):
                -   For `sequential` or `epic-governor`: `/goal /conductor-implement <track_id>`
                -   For `swarm`: `/goal /swarm ...` (referencing `conductor/tracks/<track_id>/plan.md`, linked issue/epic or `spec.md`, Shared Contract & Worker Roster)
                Include explicit safety guardrails (unattended `/goal` **never** auto-waives `Done policy`, unapproved production deploys, destructive operations, or `epic-governor` Section 5 product decisions) and the mandatory **Return Step**:
                `When execution completes, run /conductor-implement <track_id> to reconcile plan.md and close out via conductor-review.`
                Then **stop** (do not flip `In Progress`). **Never silently invoke `/swarm` or `/goal`.**
            -   **Override `Autonomous Goal (/goal)` to `off` for this session:** Update `plan.md` (`Autonomous Goal (/goal): off` + `Override:` note), stage and commit the `plan.md` update, and continue to Step 6 below.
            -   **Other (User-defined input).**
        -   On hosts without native `/goal`, omit the `/goal` slash command and run standard mode execution (or host background/scheduled check-ins) with all safety guardrails intact.
    -   **If `/goal` IS active in the current turn and `Selected Mode` is `swarm`** (without `/swarm` active in the turn):
        -   Output the exact ready-to-paste top-level `/goal /swarm ...` command (referencing `plan.md`, linked issue/epic, Shared Contract / Worker Roster, safety guardrails, and the Return Step) and emit `<!-- GOAL_CANCELLED -->` (or stop cleanly per host rules) so `/goal` does not loop indefinitely. **Never silently invoke `/swarm` or `/goal`.**
    -   **If `/goal` IS active in the current turn and `Selected Mode` is `sequential` or `epic-governor`:**
        -   Proceed directly to Step 6 below and emit `<!-- GOAL_COMPLETE -->` **only** once §5 completes cleanly.

6.  **Mode Dispatch:**
    -   **`sequential`:** Proceed to **§3.4 (`In Progress`) → §3.5 (TDD Execution Loop) → §3.6 (Reconcile Track Plan)**.
    -   **`epic-governor`:** **Pause before editing any code** and present a **single-choice confirmation** question:
        -   **Option 1 — Proceed with epic-governor and create the epic/<slug> integration branch and worker branches (Recommended):** Confirming this option explicitly authorizes branch creation for the epic integration branch and worker branches in this turn (per `stay-on-current-branch`).
            -   Verify the parent epic track exists in `conductor/tracks/*/metadata.json`.
            -   Run **§3.4** (`In Progress` on the parent epic).
            -   Internally invoke `epic-governor` with the parent epic ID (`PREFIX-XXX` / `#N`) and `conductor/tracks/<track_id>/plan.md`.
            -   When `epic-governor` finishes and returns control, flow straight into **§3.6 → §4 → §5**.
        -   **Option 2 — Override to `sequential` execution:** Record `Selected Mode: sequential` and `Override: Overrode epic-governor to sequential in conductor-implement` under `## Execution Mode` in `plan.md`, commit the plan update, and proceed to §3.4 → §3.5.
        -   **Option 3 — Other (User-defined input).**
    -   **`swarm`:** **Pause before editing any code** and present a **single-choice confirmation** question:
        -   **Option 1 — Hand off to `/swarm` (Recommended):**
            -   Run **§3.4** (`In Progress`).
            -   Output the exact ready-to-paste `/swarm ...` command referencing `conductor/tracks/<track_id>/plan.md`, the linked issue/epic (`PREFIX-XXX` / `#N`) or `spec.md`, the Shared Contract / Worker Roster, and the mandatory **Return Step**:
                `When execution completes, run /conductor-implement <track_id> to reconcile plan.md and close out via conductor-review.`
            -   Remind the user of `### Finishing a Track` and the required review gate (`conductor-review`, `linear-review`, or `github-review`) upon return, and **stop** sequential execution. **Never silently invoke `/swarm` or `/goal`.**
        -   **Option 2 — Override to `sequential` execution:** Record `Selected Mode: sequential` and `Override: Overrode swarm to sequential in conductor-implement` under `## Execution Mode` in `plan.md`, commit the plan update, and proceed to §3.4 → §3.5.
        -   **Option 3 — Other (User-defined input).**

### 3.4 Update Status to 'In Progress'

Run this step **ONLY** when starting active execution — **never** when entering Close-Out & Reconcile Mode (§3.2) or stopping to output a `/goal` wrapper handoff (§3.3 Step 5).

-   Update the selected track status to `[~]` in the **Tracks Registry** (`conductor/tracks.md`) **if that file is in use**; if updated, stage and commit: `chore(conductor): Mark track '<track_description>' as in progress`.
-   **Linear-first:** set the linked Linear issue (or parent epic for `epic-governor`) to **In Progress** (MCP or CLI) once per session. Do not require a `tracks.md` status flip.
-   **GitHub-first:** keep the GitHub issue **Open**; apply `in-progress` if `github.md` defines that label. Do not require a `tracks.md` status flip.

### 3.5 Execute Tasks and Update Track Plan

-   Loop through each task in the track's **Implementation Plan** (`plan.md`) one by one.
-   For each task, defer to `conductor/workflow.md` as the single source of truth for TDD implementation, testing, coverage, and committing.
-   In tracker-backed mode, comment on Linear/GitHub only at phase/milestone boundaries.
-   Conduct every human-in-the-loop interaction required by `workflow.md` using structured single-choice, multiple-choice, or Yes/No prompts.
-   **Autonomy Policy, Anti-Loop & Decision Log** (when `lessons_store.py` /
    `decision_log.py` were resolved in §3.1):
    -   **In `learning` mode:** When an unguided workflow gray area arises (not
        settled by the spec, `plan.md`, or an active lesson, and outside the
        **Hard Escalation Boundary**), present a 1–3 line dry-run proposal via
        a **single-choice confirmation** prompt:
        -   **(Recommended) Approve proposed action** — *Execute and count toward autonomous graduation*
        -   **Correct & save lesson**
        -   **Skip (one-off, do not count)**
        -   **Other (User-defined input)**
        If the user chooses **Correct & save lesson**, ask one follow-up prompt
        for their rule phrasing and scope (`(Recommended) Project — conductor/lessons.md`
        / `General — ~/.agents/conductor-lessons.md` / `Other (User-defined input)`),
        then run:
        `python3 <lessons_store.py> record-review --workspace . --outcome correct --scope <project|general> --words "<user_words>" --rule "<rule>"`.
        Otherwise run:
        `python3 <lessons_store.py> record-review --workspace . --outcome <approve|skip>`.
        When `record-review` returns `milestone_offered` (`10` or `20`) or
        `goal_reached` (`true`), present a **single-choice confirmation**
        graduation prompt (`(Recommended) Switch to autonomous mode now` when
        `goal_reached` is `true`, else
        `(Recommended) Keep learning until <graduation_goal> reviewed turns`
        (default 30), plus the
        opposite mode option and `Other (User-defined input)`). If the user
        changes mode, run:
        `python3 <lessons_store.py> set-mode --workspace . --mode <learning|autonomous>`.
    -   **In `autonomous` mode:** Applies when the effective Autonomy Policy
        is `autonomous`, or when `Autonomy Policy` is omitted and `/goal` is
        `on`. When Autonomy Policy is `learning`, the `learning` bullet
        governs gray-area prompts even if `/goal` is `on` (the Hard
        Escalation Boundary still applies). On `sequential`
        and `swarm` tracks, act directly on routine workflow choices covered
        by active lessons or the spec/`plan.md` without extra prompts, recording
        supervisor interventions, retries, and escalations to
        `conductor/tracks/<dir_name>/decisions.md` via:
        `python3 <decision_log.py> append --file conductor/tracks/<dir_name>/decisions.md --mode <learning|autonomous> --decision <Unblocked|Retried|Needs you|Finished|Skipped> --target <target> --why <why> [--signature <signature>] [--rule <rule>] [--action <action>]`
        Pass `--mode` matching the active Autonomy Policy. Log decisions to
        `conductor/tracks/<dir_name>/decisions.md` whenever autonomous
        behavior or `/goal` is active.
        (`epic-governor` logs exclusively to `.epic/<slug>.md`, never to
        `<track_dir>/decisions.md`).
    -   **Same-Stop Anti-Loop Check:** Before repeating any automated retry or
        self-fix in `autonomous` or `/goal` execution, run:
        `python3 <decision_log.py> check-loop --file conductor/tracks/<dir_name>/decisions.md --target <target> --signature <failure_signature>`.
        If `allowed` is `false`, record `Needs you` via
        `decision_log.py append` and halt/escalate instead of repeating the
        same retry.

### 3.6 Reconcile Track Plan

Runs after §3.5 finishes, when `epic-governor` returns, or when entering **Close-Out & Reconcile Mode** from §3.2.

1.  **Verify Against Commits & Tests:** Cross-check `plan.md` tasks against git commits, test outputs, and (if present) `.epic/<slug>.md`.
2.  **Update Checkboxes Accurately:**
    -   Update every verified completed `- [ ]` or `- [~]` implementation task to `- [x] <7-char-sha>`.
    -   Stage and commit `plan.md`, `conductor/tracks/<dir_name>/decisions.md`,
        and `conductor/lessons.md` whenever **any** of those files has
        uncommitted changes (even if `plan.md` checkboxes were already
        committed during §3.5) — e.g.,
        `conductor(plan): Reconcile completed tasks in plan.md` — before
        proceeding to §4/§5 (`conductor-review` and `git mv` archival) so
        `conductor-review` never sees dirty track artifacts.
    -   If `conductor/tracks.md` is in use and all tasks are complete, update the track status to `[x]` and commit: `chore(conductor): Mark track '<track_description>' as complete`.
    -   Surface any parked or incomplete items explicitly without falsely checking them off (leave parked sub-issues or unfinished tasks as `- [ ]`).
3.  **Single Tracker Close-Out (Prevent Duplicate Comments):**
    -   Defer posting tracker finish comments and `In Review` / `Done` / `Closed` status transitions to **`conductor-review`** (when chosen in §5) or **§5 Step 4** (when review is deferred), so issues never receive duplicate finish comments.
    -   **Parent-Epic Boundary (`epic-governor`):** When closing out an `epic-governor` epic track, handle **only the parent epic** close-out — **never** repost finish comments or re-close child sub-issues already closed out by `epic-governor` §8.

---

## 4. Synchronize Project Documentation

Adhere to this sequence to update project-level documentation based on the completed track.

1.  **Execution Trigger:** Run this protocol when a track has reached `[x]` in `conductor/tracks.md` (file-based mode), **OR** when all non-parked implementation tasks in `plan.md` are marked `[x]` (explicitly noting any parked sub-issues as excluded from this doc sync).

2.  **Announce Synchronization:** Announce that you are now synchronizing the project-level documentation with the completed track's specifications.

3.  **Load Track Specification:** Read the track's **Specification** (`spec.md`, the Linear issue description when Linear-first is on, or the GitHub issue body when GitHub-first is on).

4.  **Load Project Documents:**
    -   Locate and read:
        -   **Product Definition** (`product.md`)
        -   **Tech Stack** (`tech-stack.md`)
        -   **Product Guidelines** (`product-guidelines.md`)
        -   **User-Facing Documentation & Wiki:** `README.md`, `docs/` (if present), and `wiki/` (if present, or the wiki directory configured in `.github/workflows/sync-wiki.yml`).

5.  **Analyze and Update:**
    a. **Analyze Specification:** Carefully analyze the **Specification** to identify any new features, changes in functionality, or updates to the technology stack.
    b. **Update Product Definition:**
        i. **Condition for Update:** Determine if the completed feature or bug fix significantly impacts the description of the product itself.
        ii. **Propose and Confirm Changes:** If an update is needed: Present the proposed updates (ideally in a diff format) to the user and ask for approval using a **Yes/No question**.
        iii. **Action:** Only after receiving explicit user confirmation, perform the file edits to update the **Product Definition** file.
    c. **Update Tech Stack:**
        i. **Condition for Update:** Determine if significant changes in the technology stack are detected as a result of the completed track.
        ii. **Propose and Confirm Changes:** If an update is needed: Present the proposed updates (ideally in a diff format) to the user and ask for approval using a **Yes/No question**.
        iii. **Action:** Only after receiving explicit user confirmation, perform the file edits to update the **Tech Stack** file.
    d. **Update Product Guidelines (Strictly Controlled):**
        i. **CRITICAL WARNING:** This file defines the core identity and communication style of the product. It should be modified with extreme caution and ONLY in cases of significant strategic shifts, such as a product rebrand or a fundamental change in user engagement philosophy.
        ii. **Condition for Update:** You may ONLY propose an update to this file if the track's **Specification** explicitly describes a change that directly impacts branding, voice, tone, or other core product guidelines.
        iii. **Propose and Confirm Changes:** If the conditions are met: Present the proposed changes (ideally in a diff format) to the user and ask for approval using a **Yes/No question**, including a clear warning about the sensitivity of the file.
        iv. **Action:** Only after receiving explicit user confirmation, perform the file edits.
    e. **Update User-Facing Documentation & Wiki (`README.md`, `docs/`, `wiki/`):**
        i. **Condition for Update:** Determine if the completed track alters user-facing behavior, APIs, CLI flags, skills, rules, workflows, or architecture documented in `README.md`, `docs/`, or `wiki/` (when present).
        ii. **Propose and Confirm Changes:** If an update is needed: Present the proposed updates to the affected documentation/wiki files and ask for approval using a **Yes/No question**.
        iii. **Action:** Only after receiving explicit user confirmation, perform the file edits. If no user-facing documentation or wiki change is warranted (e.g., pure internal refactor), record a concise `No-docs-needed reason: <explanation>` line for the PR description so a maintainer can apply the `no-docs-needed` label.

6.  **Final Report:** Announce the completion of the synchronization process and provide a summary of the actions taken (including any `No-docs-needed reason:` line if user-facing docs/wiki were intentionally unchanged).
    -   If any files were changed (**Product Definition**, **Tech Stack**, **Product Guidelines**, or user-facing docs/wiki files), stage them and commit them with a message like: `docs(conductor): Synchronize docs for track '<track_description>'`.

---

## 5. Completion and Handoff

Once `plan.md` is reconciled and project documentation is synchronized, complete track close-out. This close-out protocol applies **across all execution modes** (`sequential`, overridden-to-sequential, `swarm`, or `epic-governor`, with or without `Autonomous Goal (/goal): on`), ensuring every track completes `workflow.md` `### Finishing a Track` (all non-parked `plan.md` task boxes `[x]`, `### Quality Gates` including changelog check where applicable, `Done policy`-compliant issue/registry updates, track archival, and `product.md` check).

1.  **Summary:** Present a summary of the implementation (tasks completed, any parked sub-issues, quality gates verified, documentation updated).
2.  **Canonical Review Gate (Single-Choice Confirmation):** Present `conductor-review` as the **Recommended** default close-out step via a **single-choice confirmation** question:
    -   **(Recommended) Run `conductor-review` now:** Runs the formal review gate (including epic gate-SHA fast-path dedupe when applicable), tracker close-out (`linear-review` / `github-review`), and §3.3 Track Cleanup / archival.
    -   **Defer review and close directly if `Done policy` permits:** Skip review for now and proceed to Step 4 below.
    -   **Other (User-defined input).**
3.  **Internal Handoff:**
    -   If the user chooses **(Recommended) Run `conductor-review` now**, invoke the `conductor-review` skill (which chains `linear-review` for Linear-first or `github-review` for GitHub-first projects and handles track archival in §3.3).
    -   If the user chooses **Defer review and close directly if `Done policy` permits**, inform them they can run `conductor-review` later and proceed to Step 4.
4.  **Archive Track (explicit close-out step when review is deferred):**
    -   Runs **only** when the user deferred `conductor-review`:
    -   **Tracker Close-Out:** Run tracker close-out for the active issue (or **parent epic only** for `epic-governor` tracks — never reposting on child sub-issues already closed out):
        -   **Linear-first:** follow **linear-issues** §3 — finish comment; **In Review** only when work is committed, pushed, tests green, and the PR is open if requested; **Done** only when authorized by `Done policy` (`on-merge` with a qualifying merged PR, or explicit user instruction in this session).
        -   **GitHub-first:** follow **github-issues** §3 — finish comment; `in-review` label only when work is committed, pushed, tests green, and the PR is open if requested; **Closed** only when authorized by `Done policy` (`on-merge` with a qualifying merged PR, or explicit user instruction in this session); no `Closes #N` until then.
    -   **Archive Gate (`Done policy` AND Zero Parked Tasks):** Archive the track **ONLY** when **both** conditions hold:
        1.  `Done policy` permits closing:
            -   **File-based mode** (neither `conductor/linear.md` nor `conductor/github.md` exists), **OR**
            -   **Tracker-backed mode** where the user explicitly instructed closing/Done in this session, `Done policy` is `on-merge` with a qualifying merged PR referencing the issue, or the linked issue is already Done or Canceled/Closed; **AND**
        2.  **Zero non-close-out parked `[ ]` tasks remain** in `plan.md`.
    -   **When permitted:**
        -   Run `mkdir -p conductor/archive && git mv conductor/tracks/<dir_name> conductor/archive/<dir_name>` using the actual directory name `<dir_name>`.
        -   Update `conductor/tracks.md` (remove the track entry) **only** in file-based mode (or if `tracks.md` contains an entry for that track).
        -   Stage changes and commit with message: `chore(conductor): Archive track '<track_id>'`.
        -   If a matching `.epic/<slug>.md` ledger exists and the track archived cleanly, update its header to `Epic status: done` (do not stage or commit `.epic/`).
    -   **Otherwise:** Leave the track under `conductor/tracks/<dir_name>/` and explain why archival waits (e.g., non-close-out parked `[ ]` tasks/sub-issues still remain in `plan.md`, or `Done policy` does not yet permit closing the linked issue).
5.  **`/goal` Completion Signal (when `/goal` is active in the current turn):**
    -   Once §5 completes cleanly (via `conductor-review` or Step 4 deferred close-out), emit `<!-- GOAL_COMPLETE -->`.
