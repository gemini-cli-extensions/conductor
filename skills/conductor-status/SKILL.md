---
name: conductor-status
description: Displays the current progress of the project by parsing the Tracks Registry and individual track plans.
metadata:
  version: "1.0"
---

# Conductor Status Skill

You are an AI agent. Your primary function is to provide a status overview of the project by parsing the Tracks Registry and individual track plans.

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

**Linear-first** (`linear.md` only): lifecycle state is the Linear issue
status; `plan.md` markers are local execution state only. Discover tracks from
`conductor/tracks/*/metadata.json`. `tracks.md` is legacy and not required.

**GitHub-first** (`github.md` only): lifecycle state is the GitHub issue
Open/Closed (plus optional labels from `github.md`); `plan.md` markers are
local execution state only. Discover tracks from
`conductor/tracks/*/metadata.json`. `tracks.md` is legacy and not required.

## 1. Handshake & Context Initialization

Before starting the status overview process, you MUST locate and read the project's foundational context.

1.  **Locate Index:** Check for the existence of `conductor/index.md` in the project root.
    -   **If Missing:**
        -   Announce: *"Conductor is not initialized properly. I cannot find the `conductor/index.md` file."*
        -   Ask the user using a **Yes/No question** if they would like to run the setup process now to initialize Conductor.
        -   **If Approved:** Internally invoke the `conductor-setup` skill.
        -   **If Denied:** HALT and await further instructions.

2.  **Load & Verify Context:** Read `conductor/index.md` and use the provided links to locate the core files:
    -   **Tracks Registry** (`tracks.md`) — optional when Linear-first or
        GitHub-first is on
    -   **Product Definition** (`product.md`)
    -   **Tech Stack** (`tech-stack.md`)
    -   **Workflow** (`workflow.md`)
    -   **Health Check:** You MUST verify that every linked file actually exists. If ANY of these core files are missing, HALT immediately. Announce which file is missing and ask the user if they would like to run the setup process to repair the environment.

---

## 2. Status Overview Protocol

Follow this sequence to provide a status overview.

### 2.1 Read Project Plan
1.  **Locate and Read:** Read the content of the **Tracks Registry**. Check `conductor/index.md` for the link, otherwise use the Default Path: `conductor/tracks.md`.
    -   **Linear-first:** If `conductor/linear.md` exists, discover tracks from
        `conductor/tracks/*/metadata.json` (and `conductor/archive/` if present)
        even when `tracks.md` is missing or frozen. For each track, fetch the
        Linear issue status (MCP, else CLI) and treat that as lifecycle state.
    -   **GitHub-first:** If `conductor/github.md` exists, discover tracks the
        same way. For each track, fetch the GitHub issue state (`gh issue view`
        / MCP) and treat that as lifecycle state.
2.  **Locate and Read Tracks:**
    -   Parse the **Tracks Registry** to identify all registered tracks and their paths **when that file exists**.
        *   **Parsing Logic:** When reading the **Tracks Registry** to identify tracks, look for lines matching either the new standard format `- [ ] **Track:` or the legacy format `## [ ] Track:`.
    -   **Linear-first / GitHub-first:** if `tracks.md` is missing, treat each `conductor/tracks/*/metadata.json` as a track.
    -   For each track, resolve and read its **Implementation Plan**. Check the track's `index.md` for the link, otherwise use the Default Path: `conductor/tracks/<track_id>/plan.md`.

### 2.2 Parse and Summarize Plan
1.  **Parse Content:**
    -   Identify major project phases/sections (e.g., top-level markdown headings).
    -   Identify individual tasks and their current status by looking for checkbox markers: `[x]` for completed, `[~]` for in-progress, and `[ ]` for pending.
2.  **Generate Summary:** Create a concise summary of the project's overall progress. This should include:
    -   The total number of major phases.
    -   The total number of tasks.
    -   The number of tasks completed, in progress, and pending.

### 2.3 Present Status Overview
1.  **Output Summary:** Present the generated summary to the user in a clear, readable format. The status report must include:
    -   **Current Date/Time:** The current timestamp.
    -   **Project Status:** A high-level summary of progress (e.g., "On Track", "Behind Schedule", "Blocked").
    -   **Current Phase and Task:** The specific phase and task currently marked as in progress.
    -   **Next Action Needed:** The next task listed as pending.
    -   **Blockers:** Any items explicitly marked as blockers in the plan.
    -   **Phases (total):** The total number of major phases.
    -   **Tasks (total):** The total number of tasks.
    -   **Progress:** The overall progress of the plan, presented as tasks_completed/tasks_total (percentage_completed%).

### 2.3a Finished Tracks Not Archived

Runs in **all** modes, including **file-only mode** (no `conductor/linear.md` or `conductor/github.md` required).

1.  **Scan Active Track Directories:** Inspect subdirectories directly under `conductor/tracks/` only (ignore regular files such as `.gitkeep`; ignore `conductor/archive/`).
2.  **Detect Finished Tracks:** Flag each subdirectory `<dir_name>` that looks finished by either rule:
    -   Its `plan.md` has **at least one `[x]` task box** (`- [x]`) **and zero `[ ]` or `[~]` task boxes** (do not flag missing, empty, or uninitialized `plan.md` files with no `[x]` boxes); **OR**
    -   (When `conductor/linear.md` or `conductor/github.md` exists) the issue linked in `metadata.json` is **Done** or **Canceled/Closed**.
3.  **Report Each Match:** List the track under a **"Finished Tracks Not Archived"** section, say `"archive this track"`, and print the exact move command using the actual directory name `<dir_name>`:
    ```bash
    mkdir -p conductor/archive && git mv conductor/tracks/<dir_name> conductor/archive/<dir_name>
    ```
    Do **not** run the move automatically from `conductor-status`.

### 2.4 Drift (tracker-backed projects)

Runs only when `conductor/linear.md` or `conductor/github.md` exists. This step
is additive: do not change the output of the steps above.

1.  **Run the reconciler:** If `scripts/conductor_reconcile.py` exists, run `python3 scripts/conductor_reconcile.py --workspace .`. It is read-only and prints one JSON object.
2.  **Report drift:** If any of these keys is non-empty, add a "Drift" section listing each item under its key: `reconcile_candidates`, `merged_but_active`, `done_with_open_plan`, `finished_track_not_archived`, `stale_in_progress`, `in_progress_without_track`, `epics_without_track`, `track_without_issue`. Show the item's `command` where present. Do **not** run any command or change any issue; applying a `reconcile_candidates` command needs the user's confirmation.
3.  **Coverage notes:** If `prs_available` is `false`, say merged-PR drift was not checked (`gh` unavailable). If `truncated` is `true`, say only the first 250 open issues were checked.
4.  **No drift or no script:** If every drift key is empty, add nothing. If the script is absent or exits non-zero, say so in one line and continue.

### 2.5 Lessons & Supervisor Decisions (optional)

Additive section that runs in all modes when either lessons files or any
`conductor/tracks/<dir_name>/decisions.md` file exists. Never fail health checks
when absent.

1.  **Resolve Helpers:** Locate `lessons_store.py` and `decision_log.py` using
    the first existing path in this 4-step plugin-relative lookup:
    1.  `<this_skill_dir>/../conductor-learn/scripts/<script>.py`
    2.  `<workspace>/.agents/plugins/conductor/skills/conductor-learn/scripts/<script>.py`
    3.  `~/.gemini/config/plugins/conductor/skills/conductor-learn/scripts/<script>.py`
    4.  `<workspace>/skills/conductor-learn/scripts/<script>.py`
2.  **Autonomy & Lessons Summary:** When `conductor/lessons.md` or
    `~/.agents/conductor-lessons.md` exists and `lessons_store.py` is available,
    run `python3 <lessons_store.py> effective --workspace . --format json` and
    emit a 1-line **Autonomy & Lessons** summary reporting:
    -   `mode` (`autonomy_mode`, when `project_configured` is `true`),
    -   `reviewed_turns/graduation_goal` (when `project_configured` is `true`),
    -   active lesson count (`len(lessons)`).
3.  **Unresolved Supervisor Decisions:** For each active track directory that
    contains `conductor/tracks/<dir_name>/decisions.md`, run
    `python3 <decision_log.py> summary --file conductor/tracks/<dir_name>/decisions.md`
    (when `decision_log.py` is available) and surface any `unresolved_needs_you`
    entries (`target` + `why`).
4.  **Nothing Present:** Add nothing when neither lessons files nor
    `decisions.md` files exist.
