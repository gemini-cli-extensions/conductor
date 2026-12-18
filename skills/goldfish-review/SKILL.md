---
name: goldfish-review
description: >
  Elephant/goldfish spec check: before a spec or Linear/GitHub epic or issue is
  created or approved, hand the draft to a fresh zero-context subagent (the
  goldfish) and make it explain how it would build the work from the text alone;
  every guess, ambiguity or untestable criterion it reports is context still
  stuck in the author's head (the elephant) and gets written into the spec.
  Required before creating any Linear or GitHub epic (parent issue) or work
  issue (standalone or via conductor-new-track §2.2-L / §2.2-G, excluding
  handoff sub-issues); required for MVP/Feature file-based spec.md tracks and
  offered for others; optional on plan.md and handoff notes. Also use when the
  user says "goldfish this", "cold-read the spec", or "could a fresh session
  build from this?".
---

# Goldfish review (elephant/goldfish spec check)

Specs are written by the agent that remembers everything and read later by
agents that remember nothing (`conductor-implement`, a handoff, a new session).
The author can't see its own gaps because it fills them from memory. This skill
makes that failure visible before approval and issue creation.

| Role | Who | Sees | Job |
|---|---|---|---|
| **Elephant** | The agent drafting a spec or Linear/GitHub epic or issue (standalone or in `conductor-new-track`) | Whole conversation, repo, project docs (if any), every decision and its reason | Writes the draft; triages goldfish findings; fixes the draft |
| **Goldfish** | A fresh subagent started for this check | Only the draft plus repo files (and `conductor/` project docs when present) | Explains how it would build the work; reports every guess |

**The rule:** if the goldfish cannot build from the spec, the spec is not done.
A goldfish guess is a spec gap, not a goldfish failure.

## When to run

| Point | Required? |
|---|---|
| Standalone Linear or GitHub epic (parent issue) or issue creation (MCP, `gh issue create`, `scripts/linear_create_issue.py`) | **Required** for all epics and issues (top-level and sub-issues; features, bugs, chores, refactors, specs/spikes). Excludes handoff sub-issues (`linear-handoff` / `github-handoff`). Batch creation (epic + sub-issues in one turn) may use one combined packet. |
| `conductor-new-track` §2.2-L / §2.2-G **Create** (after drafting, before Approve/Revise and issue creation) | **Required** for all epics and issues (same rule as standalone above). |
| `conductor-new-track` §2.2-L / §2.2-G **Link** (existing Linear/GitHub issue) | **Not required** when the existing issue is already a complete defined spec. Run on the **full updated issue draft** (existing text + proposed additions) only if the issue is too thin to implement and the user agrees to expand acceptance criteria. |
| `conductor-new-track` §2.2 (file-based `spec.md`, after Draft, before User Confirmation) | Required for MVP / Feature tracks; offered for Bug / Chore / Refactor tracks. |
| §2.3 `plan.md`, before plan approval | Optional (plan pass below). |
| Handoff notes (`conductor-handoff`, `linear-handoff`, `github-handoff`) | Optional (handoff pass below). |

The user can always opt out by explicitly saying `"skip goldfish"` in the
**current turn** (applies to the creation or Link-expansion request(s) in that
turn only; never persisted across turns). Say once that it was skipped and
continue.

## Procedure

### 1. Elephant prep

- Make sure the draft records the **why** behind each non-obvious decision
  (a short "Decisions" list is enough). Rationale is exactly what the goldfish
  will lack.
- When creating an epic together with child sub-issues in one turn, you may put
  the epic and all drafted sub-issues into one combined draft file (combined
  packet) so the goldfish checks cross-issue boundaries as well.
- Write the draft **outside the repository** (e.g., the session scratchpad /
  artifact directory, or `/tmp/goldfish-spec-draft.md`; delete it afterwards).
  Never write temporary draft files inside `conductor/tracks/` or the repo
  working tree. The goldfish reads files, not your conversation.

### 2. Build the goldfish packet

Give the goldfish **paths, not summaries**:

- The draft file.
- When `conductor/` exists in the repo, project docs a future session would
  also load: `conductor/product.md`, `conductor/product-guidelines.md`,
  `conductor/tech-stack.md`, `conductor/workflow.md`,
  `conductor/code_styleguides/`.
- When the repo has no `conductor/` docs, pass the draft file and repository
  read access alone.
- Read access to the repo.

Never include: the chat transcript, your own summary of intent, the user's
answers, or hints about what "should" be built. Anything you add that isn't in
the spec or the repo defeats the check.

### 3. Spawn the goldfish

Use a **fresh** subagent (Claude Code: `Agent` tool, general-purpose, not
`fork`; read-only work). Prompt template (omit `Project docs:` or set it to
`(none)` when `conductor/` is absent):

```
You are about to implement a piece of work with NO other context than the
files below. Nobody can answer questions. Do not edit any file.

Spec draft: <path>
Project docs: <paths, or (none) when conductor/ is absent>
Repository: current working directory (read freely)

Return, in this order:
1. BUILD SKETCH — the steps and files you would change, in order.
2. AMBIGUITIES — terms or requirements with more than one reasonable reading
   (quote the spec line, give the readings).
3. GUESSES — every assumption you had to make to fill the sketch, and what you
   picked.
4. UNTESTABLE CRITERIA — acceptance criteria you could not turn into a concrete
   check, and why.
5. CONTRADICTIONS — spec vs spec, or spec vs project docs / code.
6. SCOPE EDGES — things you are unsure are in or out of scope.
7. VERDICT — READY (you could build it as written) or GAPS.
Be terse. Cite spec lines. Do not suggest features.
```

If no subagent mechanism exists, a true goldfish isn't possible in-session:
tell the user, offer to write the prompt above for them to run in a new
session, or skip with a note.

### 4. Elephant triage

First compare the **build sketch** with what you and the user actually intend.
Where it drifts, the spec is missing something even if the goldfish didn't flag
it.

Then give each finding one verdict:

- **FIX** — you know the answer (it's in your head or the conversation): write
  it into the spec.
- **ASK** — you don't know either: ask the user one question at a time (using
  native choice UI when available, or `conductor-new-track`'s interaction rules
  when inside a track).
- **DISMISS** — only when the answer is already in a file the goldfish could
  read and it missed it. State the file. "I know what was meant" is never a
  reason to dismiss.

### 5. Re-run (bounded)

If FIX/ASK changed requirements or acceptance criteria materially, run one
more goldfish round on the revised draft. **Maximum two rounds.** Remaining
findings go to the user as known open points.

### 6. Report, then hand back to approval

Before the normal Approve/Revise question, show the user:

```
Goldfish review (round N of max 2): VERDICT
- Fixed: <finding → what changed in the spec>
- Asked you: <finding → your answer>
- Dismissed: <finding → file that already answers it>
- Open: <anything left>
```

Then hand back to **Approve / Revise** before creating or updating the
Linear/GitHub issue (or continuing `conductor-new-track` exactly as written).

## Plan pass (optional, §2.3)

Same procedure with a different question. Give the goldfish the approved spec
plus the draft `plan.md`, and ask it to pick the **three riskiest tasks** and,
for each, state: files to touch, the test it would write first, and how it
knows the task is done. A task it can't answer for gets split or expanded.

## Handoff pass (optional)

Give the goldfish only the handoff note plus the track's `plan.md` and ask:
"What is the next action, what state is the branch in, and what must you not
redo?" Any wrong answer is a missing line in the handoff note.

## Wiring it into a project

Antigravity (`trigger: always_on`) and Cursor (`alwaysApply: true`) auto-load
`rules/conductor_goldfish_spec_review.md` whenever creating Linear or GitHub
epics or issues. For Claude Code, Gemini CLI, and project-level visibility,
`conductor-setup` includes the following section in `conductor/workflow.md`
(matching `skills/conductor-setup/assets/workflow.md`):

```markdown
## Spec Review (goldfish pass)

Before creating any Linear or GitHub epic (parent issue) or issue (top-level or
sub-issue; features, bugs, chores, refactors, specs/spikes — standalone or via
`conductor-new-track`), run the **goldfish-review** skill on the draft (or a
combined batch when creating an epic with sub-issues), triage findings, and get
user Approve/Revise before creating the issue.

- **Excludes** handoff sub-issues (`linear-handoff` / `github-handoff`).
- **Conductor tracks use the defined spec:** linking an existing Linear or
  GitHub issue in `conductor-new-track` reuses that defined spec without
  re-running `goldfish-review` unless the issue is too thin to implement and
  the user agrees to expand acceptance criteria (in which case run
  `goldfish-review` on the full updated issue draft).
- **File-based mode (`spec.md`):** required for MVP / Feature tracks and
  offered for Bug / Chore / Refactor tracks.
- **Opt-out:** the user may say `"skip goldfish"` in the current turn (note
  once that it was skipped; never persisted across turns).
- **Tracker-only on spec/issue creation (no repo writes):** when
  `conductor/linear.md` or `conductor/github.md` exists, creating or refining
  a spec, epic, or issue writes only to the tracker — do not create or edit
  repository files (`conductor/tracks/`, `spec.md`, `plan.md`, `tracks.md`,
  `.agents/skills/`, or in-repo draft files) or run `git commit`. Keep
  temporary goldfish drafts outside the repo (session scratchpad or `/tmp/`).
  Local tracks are created on demand when starting implementation via
  `conductor-implement`.
```

## Don'ts

- Don't leak context into the goldfish prompt (no intent summaries, no user
  answers, no "the user wants…").
- Don't let the goldfish talk to the user or edit files; it reports, the
  elephant acts.
- Don't dismiss a guess because you know the answer. That is the gap.
- Don't loop: two rounds maximum.
- Don't use the goldfish to add features or redesign; it tests clarity, not
  product choices.
- Don't skip the user's Approve/Revise step; this check informs approval, it
  doesn't replace it.

## Related skills

- **`conductor-new-track`**: the spec and plan flow this check plugs into.
- **`linear-issues`** / **`github-issues`**: the issue is the defined spec in
  tracker-first mode; `goldfish-review` gates issue creation before tracks use
  it.
- **`conductor-handoff`** / **`linear-handoff`** / **`github-handoff`**: handoff
  notes are excluded from the issue-creation gate and have their own optional
  handoff pass.
- **`conductor-implement`**: the real goldfish this check simulates.
