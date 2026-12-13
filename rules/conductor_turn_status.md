---
trigger: always_on
alwaysApply: true
description: Start work, execution, PR/CI, and status turns with a concise 2-line Status and Next for you header and never pause silently on external async waits.
---

# Conductor: turn status and external waits

Applies to work, execution, PR/CI, and status turns. Skip on pure Q&A or explanations.

- Start every reply with a 2-line header before any details:
  - `**Status:**` `Running — <in-flight work>` | `Needs you — <blocker or parked item>` | `Done`
  - `**Next for you:**` `Nothing — <wake trigger & rough ETA>` (when `Running`), one concrete action — what, where, how — or step 1 of close-out actions (when `Needs you` or close-out steps remain), or `Nothing owed` (or a skill's closing phrase) when `Done`.
- Keep details below the header to brief bullets; omit raw command dumps or long multi-section recaps unless asked or failing.
- External async waits: synchronous triggers (`gh run rerun`, `gh pr create`, workflow or deploy dispatches) do not wake you automatically. Never end a turn with external checks or merges pending without either scheduling a wake-up (e.g., `schedule`) or setting `**Status:** Needs you` with the exact human action.
- Never end on a bare status recap or open offer (`let me know if…`, `say if you want…`).
- Skill-specific close-out blocks (such as `epic-governor`'s `**Your next steps**` or its exact nothing-owed phrase) extend this header without replacing it or moving it below details.
