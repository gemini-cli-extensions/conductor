---
name: github-issues
description: >
  Human-convention workflow for linking agent work to GitHub issues (#N):
  resolve the issue at session start, keep branch/commit/PR traceability during
  work, and post a milestone comment plus status update before finishing. Use
  when the user mentions GitHub Issues, #N, an issue URL, starting or finishing
  issue work, opening a PR for a ticket, or prefixes a prompt with
  "GitHub: #N". Activates only when conductor/github.md exists.
  For Conductor tracks, see §6 — the GitHub issue is the spec.
---

# GitHub issues (#N)

This skill uses **human convention**, not hooks: the human (or prompt) names the
issue; the agent reads it, keeps git/PR traceability, and updates GitHub at
milestones via MCP when authenticated, else `gh`.

**Activate only when** `conductor/github.md` exists in the project. If it is
absent, do not follow this skill — Conductor is in file-based SDD
(`spec.md` / `tracks.md`) or Linear-first.

If `conductor/linear.md` **also** exists, **HALT** and ask which tracker file
to keep. Do not pick silently.

**Workspace:** read `conductor/github.md` in the **project** (not this plugin)
for owner, repo, and label taxonomy. Never hard-code a repo.

## Epics and sub-issues (GitHub model)

On GitHub, an **epic is a parent issue with sub-issues** — not a Project or
Milestone.

| Concept | What it is | `gh` / fields |
|---------|------------|---------------|
| **Epic** | A parent **issue** that groups child work | Has sub-issues; `gh issue view N --json parent,subIssues` |
| **Sub-issue** | A regular issue whose **parent** is another issue | `gh issue create --parent N`; `gh issue edit --parent` |
| **Project / Milestone** | Release grouping — orthogonal to parent-child | Orthogonal to epics |

**Agent rules:**

- Say **parent epic** or **epic issue** when you mean the parent `#N` that owns
  sub-issues. Do not treat "epic" as a synonym for **Project**.
- When fetching context, if the issue has a `parent`, note it. If it has
  `subIssues`, list them.
- **Every epic has a Conductor track when starting implementation (track check).**
  Before starting implementation via `conductor-implement`, an epic **must**
  have a corresponding **epic track** — a `conductor/tracks/*/metadata.json`
  whose `github` is the epic id (`owner/repo#N`); before starting sub-issue
  implementation, read the sub-issue's parent, search the tracks for that id,
  and open an epic track first if it is missing. Do **not** create an epic track
  or any repository files merely when creating or refining an epic or sub-issue.
- A sub-issue's parent epic is the issue's GitHub `parent` — read it from
  `gh issue view`, not from a duplicated `metadata.json` field.

## Creating issues (default state)

When creating a new GitHub issue (`gh issue create`, or GitHub MCP):

| Kind | Default | Rule |
|------|---------|------|
| **Top-level** (no `--parent`) | **Open** | No extra status label unless `github.md` defines one and the user named it. |
| **Sub-issue** (`--parent N`) | **Open** | Always stay open. Do not close to match the parent. |

**Hard rules:**

- Do not close a newly created issue.
- Sub-issues are queue work under a parent — leave them **open**.
- Same defaults apply to every create path: GitHub MCP, Conductor new-track,
  and handoff child issues.
- Do **not** write repository files (`conductor/tracks/`, `spec.md`, `plan.md`,
  `tracks.md`, `.agents/skills/`, or in-repo draft files) or run `git commit`
  when creating or refining issues; local tracks are created on demand by
  `conductor-implement`.

### Spec review (`goldfish-review`) gate

- Before presenting the final draft for Approve/Revise and before calling
  GitHub MCP or `gh issue create`, run the **goldfish-review** skill on the
  drafted issue body (or a combined batch when creating an epic with sub-issues
  in one turn).
- Applies to **all** GitHub epics (parent issues) and issues (top-level and
  sub-issues; features, bugs, chores, refactors, specs/spikes).
- **Excludes** handoff child issues (`github-handoff`), which have their own
  optional handoff pass.
- **Opt-out:** skip only if the user explicitly says `"skip goldfish"` in the
  current turn (note once that it was skipped; never persisted across turns).

## 1. Session start (always)

Copy this checklist and complete before coding:

```
GitHub start:
- [ ] Issue ID resolved (#N from conductor/github.md owner/repo)
- [ ] Issue fetched or user pasted acceptance criteria
- [ ] Status: Open; apply in-progress label if github.md defines it (`transition --state in-progress`)
- [ ] Branch name includes the issue number (mention mismatch once if not — do not create/rename unless user asks)
```

### Resolve the issue ID

Check, in order:

1. **User prompt** — `GitHub: #12 — …` or a GitHub issue URL
2. **Active Conductor track** — `conductor/tracks/<id>/metadata.json` → `github`
3. **Branch name** — `{n}-*` (e.g. `12-short-slug`)
4. **Recent commits** — `(#12)` in subject

If still unknown, **ask once**: "Which GitHub issue (#N) does this work belong to?"

Do not implement feature work without a linked issue unless the user explicitly
says it is a chore with no ticket.

### Fetch context

When **GitHub MCP** is connected, fetch the issue; otherwise use `gh issue view N
--json title,body,state,labels,parent,subIssues,url`. Restate:

- Title and current state (open/closed) plus workflow labels
- Acceptance criteria / body
- Blockers, **parent epic** (if this is a sub-issue), labels
- Sub-issues under the current issue (if it is an epic)
- Parent epic (if this is a sub-issue): run the **track check**

If `gh` is unavailable, ask the user to paste the issue title + acceptance
criteria.

### Set in progress

Keep the issue **Open**. If `github.md` defines an `in-progress` status label,
apply it at start with the one-shot command (see §3 *Transition command*):

```text
python3 scripts/github_cli.py transition 12 --state in-progress --execute
```

(`gh issue edit N --add-label in-progress` is the manual equivalent.) One
status change per session is enough.

### Prompt prefix (human convention)

```text
GitHub: #12 — Short title
Track: conductor/tracks/<track_id>/   # optional
```

## 2. During work (traceability)

Read owner/repo from `conductor/github.md`.

| Artifact | Convention | Example |
|----------|------------|---------|
| Branch | `{n}-{short-slug}` | `12-get-protocol` |
| Commit subject | `(#N)` suffix or prefix | `feat(server): add get_protocol (#12)` |
| PR title | `#N: <imperative summary>` | `#12: Serve get_protocol from the server` |
| PR body | Link the issue URL. Do **not** put `Closes #N` until the user authorizes close (or `Done policy` permits it). |

**Do not** comment on the issue for every file save. Comment only at
**milestones** (phase done, PR opened, blocked, ready for review).

## 3. Session finish (before "done" or PR)

```
GitHub finish:
- [ ] Milestone comment posted (summary, PR URL, how to verify)
- [ ] Status updated (in-review label only once agent code work is done — committed, pushed, tests green; Closed only on explicit user instruction, or per `Done policy`)
- [ ] PR title/body include #N; no Closes #N unless the user authorized close (or per `Done policy`)
```

### Comment template

Use [reference.md](reference.md) → *GitHub comment templates*. Minimum:

- What changed (1–3 bullets)
- PR link (if any)
- How to verify / test plan pointer (use the project's test command from `conductor/workflow.md`)

### Status transitions

| Situation | GitHub |
|-----------|--------|
| Work started | Open (+ `in-progress` if defined) |
| Agent code work done (committed + pushed, checks green, PR open if requested) | Open (+ `in-review` if defined) |
| User explicitly says to close / mark Done (or per `Done policy`) | Closed |
| Blocked | Open + `blocked` (if defined) + comment explaining blocker |

### Transition command

At each of the points above, move the issue and post the comment in **one
step** with `transition`. It supersedes separate `gh issue edit`, `gh issue
close` and `gh issue comment` calls, which stay available.

```text
python3 scripts/github_cli.py transition 12 --state in-review \
  --comment-file finish.md --execute
```

- `<ISSUE>` is `12`, `#12` or `owner/repo#12`.
- Canonical states: `triage`, `backlog`, `in-progress`, `in-review`,
  `blocked`, `done`, `obsolete`. A status label must exist in the repo for the
  target to be available.
- Without `--execute` it is a dry run that prints the JSON plan; check
  `allowed` and `reason` first.
- The comment comes from `--comment-file PATH` (preferred for multiline text) or
  `--comment TEXT`; an empty comment is an argument error.
- `--state done` requires `--pr URL_OR_SHA`; the comment gains a
  `Merged: <pr>` line (with no comment, the body is exactly `Merged: <pr>`).
  Moving between `done` and `obsolete` reopens the issue and closes it with
  the new reason.
- `triage` is treated as `backlog`.
- Status labels are optional in a repo. Without the target's label,
  `transition` is refused and the comment is **not** posted. If the repo has
  no status labels, post the milestone comment with
  `gh issue comment N --body-file F`, and use `transition` only for `done`
  and `obsolete`.
- Backward moves need `--allow-backward`; leaving `done` or `obsolete` counts
  as backward.
- Exit codes: `0` ok; `1` argument error, issue not found, refused, or a failed
  write; `2` missing credentials.
- Lifecycle gates: move to `in-progress` at session start, to `in-review` once
  the code work is complete (rules below), to `blocked` when blocked, and to
  `done` only as the Done policy allows.

**Hard rules (status changes):**

- **In-review** only when the agent's code work is actually **complete**: changes
  committed and pushed, tests for the touched surfaces green, finish comment
  posted, and the PR open when one was requested. Never apply `in-review` with
  unpushed work, failing checks, or tasks still in flight.

When `Done policy` in `conductor/github.md` is `explicit` (default; a missing
row counts as `explicit`):

- **Closed** requires an **explicit user instruction in the current session**. A
  merged PR, a `Closes #N` line, or a "Mark Done" plan task is **not**
  authorization — post the finish comment, leave the issue **open**, and ask.
- Do **not** put `Closes #N` in the PR body until that explicit instruction.
  GitHub auto-closes the issue on merge when that keyword is present.

When `Done policy` is `on-merge`: a merged PR authorises Closed when (a) it
references the issue (`#N` in the PR title or body, not preceded by a word
character or `/` and not followed by a letter or digit; or a `/`-separated
segment of the head branch equals `N` or starts with `N-`), and (b) `gh pr view <n> --json state,mergedAt,baseRefName` shows
`state` = `MERGED` and `baseRefName` equal to the default branch from
`gh repo view --json defaultBranchRef`. Then `Closes #N` is also allowed in the
PR body. If GitHub has already closed the issue on merge, post only the
close-out comment; otherwise close with
`transition --state done --pr <PR_URL> --execute`. Without such a PR, Closed
still needs an explicit user instruction.

### Standing authorisation

For the **active issue only**, moving it to `in-progress`, `in-review` or
`blocked`, and from `blocked` back to `in-progress`, needs no extra
confirmation. Use the `transition` command, or the equivalent MCP calls.

- `done` follows `Done policy` (above).
- **Always ask first:** creating issues, deleting issues, `obsolete`, backward
  transitions, and any change to an issue other than the active one, including
  applying `reconcile_candidates` from `scripts/conductor_reconcile.py`.

If the user has not asked for a PR yet, post the finish comment and leave the
issue **open**.

## 4. Transport

- **Cursor:** GitHub MCP when authenticated.
- **`gh`:** `gh issue view|create|edit|comment`, `gh issue create --parent N`.
  For status changes prefer `scripts/github_cli.py transition` (a `gh` wrapper).
  Prefer `--json parent,subIssues,subIssuesSummary,state,labels,url,title,body`.
- If MCP is unavailable, fall back **deterministically**: **GitHub MCP → `gh` →
  human convention**.
- Do not add a custom GraphQL Python client unless `gh` cannot express a
  required operation. See `conductor/github.md`.
- GHES: sub-issues need 3.17+. GitHub.com is the supported baseline.

## 5. Issue labels

Every issue should carry **2–4 labels** from orthogonal groups defined in
`conductor/github.md` (not in this skill).

### Required

| Group | Pick | Source |
|-------|------|--------|
| **Class** | 1 | `github.md` Class table (defaults: Bug, Feature, Improvement, Chore, Spec) |
| **Surface** | 1 | `github.md` Surface → path map |

### Recommended

| Group | Pick | When |
|-------|------|------|
| **Domain** | 0–1 | Product-facing work, if the project defined Domain labels |
| **Platform** | 0–1 | Infra/cross-cutting, if defined |
| **Quality** | 0–1 | Primary quality goal, if defined |

### Agent behavior

- At **session start**, if the issue has no labels, **propose** Class + Surface
  (+ Domain) before coding, using the maps in `github.md`.
- Map Conductor track type → Class: `feature` → Feature, `bug` → Bug,
  `chore` → Chore.
- Do not duplicate project/release names in labels.
- Do not invent another project's domains. If `github.md` has empty
  Domain/Platform/Quality tables, skip those groups.

## 6. Conductor tracks (GitHub-first)

A Conductor track is a **thin local execution artifact**, not a second copy of
the issue.

- **The GitHub issue is the spec.** Do **not** write a `spec.md` copy.
  Conductor tracks reuse that already-defined (goldfish-reviewed) issue as the
  defined spec; linking an existing issue does not require re-running
  `goldfish-review` unless the body is too thin to implement and the user
  agrees to expand it (in which case run `goldfish-review` on the full updated
  issue draft).
- **The track directory holds only** a pointer `metadata.json` (`track_id`,
  `github`, `github_url`), the executable `plan.md`, and an `index.md` pointer.
  New tracks are **not** registered in `conductor/tracks.md`.
- **Commands:** `conductor-new-track` still knows the file-based four-file
  shape — **when `github.md` exists, override it** using this section.
  Standalone `conductor-new-track` creates/links the GitHub issue(s) only with
  **no repository writes**; `conductor-implement` creates pointer
  `metadata.json` + `plan.md` + `index.md` on demand (via `conductor-new-track`'s
  Caller-Provided Issue/Epic Fast Path) and posts the track-opened comment.
- **Element sub-issues (optional):** one GitHub sub-issue per phase as a child of
  the primary; annotate `plan.md` headings with `(#N)`. The track still
  closes on the **primary** issue.

**Epics (track check):** before starting implementation via
`conductor-implement` (not at issue creation time), an epic **must** have an
epic track (`github` = epic id), one phase per sub-issue. Before starting
sub-issue implementation, confirm the parent epic has an epic track.

**If a command asks for `spec.md` or a `tracks.md` entry while GitHub-first is
on, refuse that part** and follow this contract instead.

## 7. Pair with other skills

| When | Also use |
|------|----------|
| Creating a GitHub epic or issue | **goldfish-review** |
| Reviewing a #N change | **github-review** |
| Park in-flight work (GitHub-linked) | **github-handoff** |
| Park in-flight work (file-based / no GitHub issue) | **conductor-handoff** |
| Conductor implement / new track | this §6 |
| Commit message only | user rule |

Templates and examples: [reference.md](reference.md).
