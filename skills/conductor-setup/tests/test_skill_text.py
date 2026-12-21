"""Offline guards for literal skill text required by the CON-9 spec."""

from __future__ import annotations

from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[2]
EXPLICIT = "When `Done policy` in `conductor/"
ON_MERGE = "When `Done policy` is `on-merge`"
STANDING = "### Standing authorisation"
CLOSE_OUT = "## Close-out line (no tracker access)"
RECONCILE = "python3 scripts/conductor_reconcile.py --workspace ."


def _read(*parts: str) -> str:
    """Return the text of a file under skills/."""
    return SKILLS.joinpath(*parts).read_text(encoding="utf-8")


def test_issue_skills_have_done_policy_paragraphs():
    """Both issue skills carry the explicit and on-merge paragraphs."""
    for skill in ("linear-issues", "github-issues"):
        text = _read(skill, "SKILL.md")
        assert EXPLICIT in text, skill
        assert "is `explicit`" in text, skill
        assert ON_MERGE in text, skill


def test_issue_skills_have_standing_authorisation():
    """Both issue skills carry the Standing authorisation section."""
    for skill in ("linear-issues", "github-issues"):
        assert STANDING in _read(skill, "SKILL.md"), skill


def test_issue_references_have_close_out_line():
    """Both reference.md files carry the Close-out line subsection."""
    for skill in ("linear-issues", "github-issues"):
        assert CLOSE_OUT in _read(skill, "reference.md"), skill


def test_status_skill_runs_reconcile():
    """conductor-status names the reconcile command line."""
    assert RECONCILE in _read("conductor-status", "SKILL.md")


def test_status_skill_checks_finished_tracks_and_new_drift_keys():
    """conductor-status flags unarchived finished tracks and CON-31 drift."""
    text = _read("conductor-status", "SKILL.md")
    assert "### 2.3a Finished Tracks Not Archived" in text
    assert "file-only mode" in text
    assert "at least one `[x]` task box" in text
    assert "zero `[ ]` or `[~]` task boxes" in text
    assert "archive this track" in text
    assert (
        "git mv conductor/tracks/<dir_name> conductor/archive/<dir_name>"
        in text
    )
    assert "finished_track_not_archived" in text
    assert "epics_without_track" in text


def test_review_skill_aligns_done_policy_and_archives():
    """conductor-review aligns Done policy and gates track archival."""
    text = _read("conductor-review", "SKILL.md")
    assert "Never set Linear **Done** unless" not in text
    assert "Never **close** the GitHub issue unless" not in text
    assert "authorized by `Done policy`" in text
    assert "### 3.3 Track Cleanup" in text
    assert "Done Policy Gate" in text
    assert (
        "git mv conductor/tracks/<dir_name> conductor/archive/<dir_name>"
        in text
    )
    assert "chore(conductor): Archive track '<track_id>'" in text


def test_implement_skill_archives_when_closing_directly():
    """conductor-implement includes Done-policy-gated archival at close-out."""
    text = _read("conductor-implement", "SKILL.md")
    assert "Archive Track" in text
    assert "Done policy" in text
    assert (
        "git mv conductor/tracks/<dir_name> conductor/archive/<dir_name>"
        in text
    )
    assert "chore(conductor): Archive track '<track_id>'" in text


def test_readme_documents_archiving_and_reconciler_drift():
    """README documents engine archival and CON-31 reconciler drift keys."""
    readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
    assert "conductor/archive/<track_id>/" in readme
    assert "finished tracks left" in readme
    assert "epics lacking an epic track" in readme
    assert "subIssues" in readme
    assert "subIssuesSummary" in readme


def test_setup_skill_creates_and_links_tech_stack_log():
    """CON-32: conductor-setup writes tech-stack-log.md and links it."""
    text = _read("conductor-setup", "SKILL.md")
    assert "conductor/tech-stack-log.md" in text
    assert "-   [Tech Stack Log](./tech-stack-log.md)" in text
    tech_stack_pos = text.index("-   [Tech Stack](./tech-stack.md)")
    tech_log_pos = text.index("-   [Tech Stack Log](./tech-stack-log.md)")
    assert tech_log_pos > tech_stack_pos


def test_context_loading_skills_exclude_tech_stack_log():
    """CON-32: context-loading skills keep tech-stack-log.md out of loads."""
    for skill in (
        "conductor-implement",
        "conductor-new-track",
        "conductor-review",
        "conductor-status",
        "goldfish-review",
    ):
        text = _read(skill, "SKILL.md")
        assert "tech-stack.md" in text, skill
        assert "tech-stack-log.md" not in text, skill


def test_readme_documents_tech_stack_log_and_migration():
    """CON-32: README documents tech-stack-log.md and splitting notes."""
    readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
    assert "conductor/tech-stack-log.md" in readme
    assert "now is" in readme
    assert "[Tech Stack Log](./tech-stack-log.md)" in readme
    assert "Migrating an existing `tech-stack.md`" in readme


def test_execution_modes_reference_exists_and_is_on_demand_only():
    """CON-35: execution-modes.md stays on-demand and aligns tracked modes."""
    ref = (
        SKILLS
        / "conductor-new-track"
        / "references"
        / "execution-modes.md"
    )
    assert ref.is_file(), f"missing reference: {ref}"

    ref_text = ref.read_text(encoding="utf-8")
    assert "Strictly On-Demand Reference" in ref_text
    for term in (
        "sequential",
        "swarm",
        "epic-governor",
        "Autonomous Goal (/goal)",
        "Orchestrator",
        "/swarm",
        "/goal",
        "greenfield",
        "Return Step",
        "When execution completes, run /conductor-implement <track_id> to "
        "reconcile plan.md and close out via conductor-review.",
        "Not native — use host background/scheduled check-ins or standard "
        "mode execution",
        "epic-governor ↔ Conductor Bridge Contract",
        "Claude Code",
        "Cursor",
        "Gemini CLI",
        "Pre-Flight Triage",
        "- [ ]",
        "### Finishing a Track",
        "Epic track:",
        "Review gate verified SHA:",
        "Final test suite:",
        "git diff --name-only <gate_sha> HEAD -- . ':!conductor'",
        "Epic status: done",
        "3.4 epic-governor with Autonomous Goal (/goal): on",
        "Autonomy Policy",
        "lessons_store.py",
        "decision_log.py",
        "check-loop",
        "## Decision Log",
    ):
        assert term in ref_text, term

    triage_and_examples = ref_text.split("## 2. Pre-Flight Triage", 1)[1]
    assert "teamwork" not in triage_and_examples

    for skill in (
        "conductor-implement",
        "conductor-review",
        "conductor-status",
        "goldfish-review",
    ):
        text = _read(skill, "SKILL.md")
        assert "execution-modes.md" not in text, skill

    new_track = _read("conductor-new-track", "SKILL.md")
    default_load_part = new_track.split("### 2.1a", 1)[0]
    assert "execution-modes.md" not in default_load_part
    assert "on-demand only" in new_track


def test_new_track_skill_covers_execution_modes_and_checkboxes():
    """CON-36: conductor-new-track covers sub-flows, modes, /goal, checks."""
    text = _read("conductor-new-track", "SKILL.md")
    assert "## Execution Mode Selection" in text
    assert "## Execution Mode" in text
    assert "Caller-Provided Issue/Epic Fast Path" in text
    assert "Legacy Triage-Only Sub-Flow" in text
    assert "conductor(plan): Add Execution Mode to plan.md" in text
    assert "return control directly to `conductor-implement`" in text
    for mode in ("sequential", "swarm", "epic-governor"):
        assert mode in text, mode
    assert "Autonomous Goal (/goal)" in text
    assert "`off` | `on`" in text
    assert "/goal /conductor-implement <track_id>" in text
    assert "/goal /swarm" in text
    assert (
        "When execution completes, run /conductor-implement <track_id> to "
        "reconcile plan.md and close out via conductor-review."
        in text
    )
    assert "greenfield" in text.lower() and "/teamwork" in text
    assert "teamwork [skip-interview]" not in text
    assert "retain standard `- [ ]` task checkboxes" in text
    assert "single-choice" in text
    assert "conductor/tracks/*/metadata.json" in text
    assert "Never silently invoke `/swarm` or `/goal`." in text
    assert "Finishing a Track" in text


def test_implement_skill_checks_execution_mode_and_confirms_override():
    """CON-38: conductor-implement unifies intake, dispatch, and close-out."""
    text = _read("conductor-implement", "SKILL.md")
    for expected in (
        "PREFIX-XXX",
        "#N",
        "Epic status: closing",
        RECONCILE,
        "Govern the whole parent epic",
        "Implement only this sub-issue",
        "Caller-Provided Issue/Epic Fast Path",
        "Legacy Triage-Only Sub-Flow",
        "git log --diff-filter=A -n 1 --format=%H -- "
        "conductor/tracks/<dir_name>/plan.md",
        ".epic/*.md",
        "Enter Close-Out & Reconcile Mode",
        "## Execution Mode",
        "Selected Mode",
        "`Orchestrator`",
        "`/swarm`",
        "`epic-governor`",
        "`/teamwork`",
        "never hands off to `/teamwork`",
        "Re-routed legacy teamwork mode",
        "Unrecognized `Selected Mode`",
        "Autonomous Goal (/goal)",
        "/goal /conductor-implement <track_id>",
        "/goal /swarm",
        "<!-- GOAL_COMPLETE -->",
        "<!-- GOAL_CANCELLED -->",
        "create the epic/<slug> integration branch and worker branches",
        "Override: Overrode epic-governor to sequential in "
        "conductor-implement",
        "When execution completes, run /conductor-implement <track_id> to "
        "reconcile plan.md and close out via conductor-review.",
        "single-choice confirmation",
        "Pause before editing any code",
        "Override:",
        "Never silently invoke `/swarm` or `/goal`",
        "conductor-review",
        "### Finishing a Track",
        "non-close-out parked `[ ]` tasks",
        "Epic status: done",
        "tech-stack.md",
    ):
        assert expected in text, expected

    assert "preserving `[skip-interview]`" not in text
    assert "execution-modes.md" not in text
    assert "tech-stack-log.md" not in text

    close_out_pos = text.index("Enter Close-Out & Reconcile Mode")
    mode_pos = text.index("Check `## Execution Mode`")
    in_progress_pos = text.index("Update Status to 'In Progress'")
    assert close_out_pos < mode_pos < in_progress_pos


def test_readme_documents_execution_mode_selection():
    """CON-39: README documents unified controller, modes, and /goal."""
    readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
    for expected in (
        "Execution Mode Selection",
        "## Execution Mode",
        "/conductor-implement",
        "Orchestrator",
        "`sequential`",
        "`/swarm`",
        "`epic-governor`",
        "`/goal`",
        "Autonomous Goal (/goal)",
        "greenfield",
        "Review gate verified SHA",
        "skills/conductor-new-track/references/execution-modes.md",
        "Finishing a Track",
    ):
        assert expected in readme, expected
    assert "teamwork [skip-interview]" not in readme


def test_no_tracked_teamwork_handoff_across_skills() -> None:
    """CON-39: tracked skills never hand off to teamwork [skip-interview]."""
    for skill in ("conductor-new-track", "conductor-review"):
        text = _read(skill, "SKILL.md")
        assert "teamwork [skip-interview]" not in text, skill

    implement_text = _read("conductor-implement", "SKILL.md")
    assert "Re-routed legacy teamwork mode" in implement_text
    assert "preserving `[skip-interview]`" not in implement_text


def _split_frontmatter(text: str) -> tuple[str, str]:
    """Return ``(frontmatter, stripped_body)`` for a Markdown rule file."""
    lines = text.split("\n")
    assert lines[0] == "---"
    end = lines.index("---", 1)
    return "\n".join(lines[1:end]), "\n".join(lines[end + 1 :]).strip("\n")


def test_goldfish_rule_frontmatter_length_and_clauses() -> None:
    """CON-33: always-on goldfish rule has valid frontmatter and clauses."""
    rule_path = (
        SKILLS.parent / "rules" / "conductor_goldfish_spec_review.md"
    )
    assert rule_path.is_file(), f"missing rule: {rule_path}"
    front, body = _split_frontmatter(rule_path.read_text(encoding="utf-8"))
    front_lines = front.splitlines()
    assert "trigger: always_on" in front_lines
    assert "alwaysApply: true" in front_lines
    desc_lines = [
        line for line in front_lines if line.startswith("description:")
    ]
    assert desc_lines and desc_lines[0].split(":", 1)[1].strip()
    assert 0 < len(body.split("\n")) <= 20

    for expected in (
        "goldfish-review",
        "Linear",
        "GitHub",
        "parent issue",
        "linear-handoff",
        "github-handoff",
        "skip goldfish",
        "current turn",
        "defined spec",
    ):
        assert expected in body


def test_issue_skills_enforce_goldfish_review_gate() -> None:
    """CON-33: linear-issues and github-issues enforce goldfish on create."""
    cases = (
        (
            "linear-issues",
            "## Creating issues (default status)",
            "linear-handoff",
        ),
        (
            "github-issues",
            "## Creating issues (default state)",
            "github-handoff",
        ),
    )
    for skill, heading, handoff in cases:
        text = _read(skill, "SKILL.md")
        assert heading in text, skill
        assert "### Spec review (`goldfish-review`) gate" in text, skill
        assert handoff in text, skill
        assert "skip goldfish" in text, skill
        assert "current turn" in text, skill
        assert "defined spec" in text, skill
        pair_section = text.split("## 7. Pair with other skills", 1)[1]
        assert "**goldfish-review**" in pair_section, skill


def test_new_track_skill_enforces_goldfish_review() -> None:
    """CON-33: conductor-new-track wires goldfish into §2.2, §2.2-L, §2.2-G."""
    text = _read("conductor-new-track", "SKILL.md")
    sec_22 = text.split("### 2.2 Interactive Specification", 1)[1].split(
        "### 2.2-L", 1
    )[0]
    step5 = "5.  **Spec Review (goldfish pass):**"
    step6 = "6.  **User Confirmation:**"
    assert step5 in sec_22
    assert step6 in sec_22
    assert sec_22.index(step5) < sec_22.index(step6)
    assert "goldfish-review" in sec_22

    sec_22l = text.split("### 2.2-L", 1)[1].split("### 2.2-G", 1)[0]
    sec_22g = text.split("### 2.2-G", 1)[1].split("### 2.3", 1)[0]
    for label, section in (("§2.2-L", sec_22l), ("§2.2-G", sec_22g)):
        for expected in (
            "goldfish-review",
            "skip goldfish",
            "current turn",
            "defined spec",
            "full updated issue draft",
        ):
            assert expected in section, f"{label} missing {expected}"


def test_goldfish_review_skill_covers_standalone_issue_creation() -> None:
    """CON-33: goldfish-review covers standalone Linear/GitHub creation."""
    text = _read("goldfish-review", "SKILL.md")
    for expected in (
        "gh issue create",
        "linear_create_issue.py",
        "linear-handoff",
        "github-handoff",
        "combined packet",
        "current turn",
        "defined spec",
        "full updated issue draft",
        "(none)",
        "rules/conductor_goldfish_spec_review.md",
    ):
        assert expected in text, expected
    assert "step 4 → 5" not in text


def test_readme_documents_goldfish_spec_review() -> None:
    """CON-33: README documents the goldfish rule and host loading."""
    readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
    tracker_heading = "## 🧭 Tracker source of truth"
    goldfish_heading = "## 🐟 Goldfish spec review"
    assert tracker_heading in readme
    assert goldfish_heading in readme
    assert readme.index(goldfish_heading) > readme.index(tracker_heading)
    section = readme.split(goldfish_heading, 1)[1].split("## ", 1)[0]
    for expected in (
        "rules/conductor_goldfish_spec_review.md",
        "trigger: always_on",
        "alwaysApply: true",
        "skip goldfish",
        "defined spec",
        "tracker_rule.py",
        "conductor/workflow.md",
        "best-effort",
    ):
        assert expected in section, expected


def test_antigravity_rule_covers_unified_controller_and_no_teamwork_handoff():
    """CON-35: Antigravity rule covers unified modals, /goal, no /teamwork."""
    rule_path = SKILLS.parent / "rules" / "conductor_antigravity.md"
    assert rule_path.is_file(), f"missing rule: {rule_path}"
    text = rule_path.read_text(encoding="utf-8")
    for expected in (
        "ask_question",
        "/swarm",
        "/goal",
        "never hands off to `/teamwork`",
        "Return Step",
        "epic-governor",
        "sequential",
    ):
        assert expected in text, expected


def test_review_skill_supports_epic_governor_gate_sha_dedupe() -> None:
    """CON-37: conductor-review fast-paths verified epic gates safely."""
    text = _read("conductor-review", "SKILL.md")
    for expected in (
        ".epic/*.md",
        "Epic track:",
        "Review gate verified SHA",
        "Final test suite:",
        ":!conductor",
        "Fast-path: verified epic-governor gate",
        "<gate_sha>..HEAD",
        ":!.epic",
        "Epic status: done",
        "git merge-base --is-ancestor <gate_sha> HEAD",
        "parked `[ ]` tasks",
    ):
        assert expected in text, expected
    assert "execution-modes.md" not in text
    assert "tech-stack-log.md" not in text
    assert "teamwork [skip-interview]" not in text


def test_stay_on_current_branch_allows_confirmed_epic_governor() -> None:
    """CON-38: stay-on-current-branch allows confirmed epic-governor modal."""
    path = SKILLS / "stay-on-current-branch" / "SKILL.md"
    if not path.is_file():
        pytest.skip("fork-only stay-on-current-branch skill not present")
    text = path.read_text(encoding="utf-8")
    for expected in (
        "conductor-implement",
        "epic-governor",
        "Option 1",
        "create the epic/<slug> integration branch and worker branches",
        "same-turn user request",
    ):
        assert expected in text, expected


def test_turn_status_rule_frontmatter_length_and_clauses() -> None:
    """CON-40: always-on turn-status rule has valid frontmatter and clauses."""
    rule_path = SKILLS.parent / "rules" / "conductor_turn_status.md"
    assert rule_path.is_file(), f"missing rule: {rule_path}"
    front, body = _split_frontmatter(rule_path.read_text(encoding="utf-8"))
    front_lines = front.splitlines()
    assert "trigger: always_on" in front_lines
    assert "alwaysApply: true" in front_lines
    desc_lines = [
        line for line in front_lines if line.startswith("description:")
    ]
    assert desc_lines and desc_lines[0].split(":", 1)[1].strip()
    assert 0 < len(body.split("\n")) <= 20

    for expected in (
        "**Status:**",
        "**Next for you:**",
        "Running",
        "Needs you",
        "Done",
        "Nothing owed",
        "pure Q&A",
        "gh run rerun",
        "gh pr create",
        "schedule",
        "let me know if",
        "brief bullets",
    ):
        assert expected in body, expected


def test_antigravity_rule_covers_turn_status_and_external_waits() -> None:
    """CON-40: Antigravity rule maps schedule and update_steps waits."""
    rule_path = SKILLS.parent / "rules" / "conductor_antigravity.md"
    assert rule_path.is_file(), f"missing rule: {rule_path}"
    front, body = _split_frontmatter(rule_path.read_text(encoding="utf-8"))
    assert "trigger: model_decision" in front.splitlines()
    for expected in (
        "## 3. Turn Status & External Waits",
        "rules/conductor_turn_status.md",
        "schedule",
        "update_steps",
        "N/N",
    ):
        assert expected in body, expected


def test_readme_documents_turn_status_rule() -> None:
    """CON-40: README documents always-on turn-status rule in order."""
    readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
    goldfish_heading = "## 🐟 Goldfish spec review"
    turn_heading = "## 🚦 Turn status and external waits"
    fixes_heading = "## 💡 Best Practices for Task Corrections"
    assert goldfish_heading in readme
    assert turn_heading in readme
    assert fixes_heading in readme
    assert (
        readme.index(goldfish_heading)
        < readme.index(turn_heading)
        < readme.index(fixes_heading)
    )
    section = readme.split(turn_heading, 1)[1].split("## ", 1)[0]
    for expected in (
        "rules/conductor_turn_status.md",
        "trigger: always_on",
        "alwaysApply: true",
        "**Status:**",
        "**Next for you:**",
        "Running",
        "Needs you",
        "Done",
        "schedule",
        "tracker_rule.py",
    ):
        assert expected in section, expected


def test_goldfish_rule_enforces_tracker_only_spec_creation() -> None:
    """Always-on rule enforces tracker-only spec/issue creation."""
    rule_path = (
        SKILLS.parent / "rules" / "conductor_goldfish_spec_review.md"
    )
    front, body = _split_frontmatter(rule_path.read_text(encoding="utf-8"))
    front_lines = front.splitlines()
    assert "trigger: always_on" in front_lines
    assert "alwaysApply: true" in front_lines
    assert 0 < len(body.split("\n")) <= 20
    for expected in (
        "Tracker-only on spec/issue creation",
        "conductor/linear.md",
        "conductor/github.md",
        "conductor/tracks/",
        "git commit",
        "/tmp/",
        "conductor-implement",
    ):
        assert expected in body, expected


def test_new_track_standalone_tracker_first_writes_no_repo_files() -> None:
    """Standalone tracker-first conductor-new-track writes no repo files."""
    text = _read("conductor-new-track", "SKILL.md")
    sec_2_intro = text.split("## 2. New Track Initialization", 1)[1].split(
        "### 2.1", 1
    )[0]
    assert "Standalone Invocation (Tracker-First" in sec_2_intro
    assert "write **no** files to the repository" in sec_2_intro

    sec_22l = text.split("### 2.2-L", 1)[1].split("### 2.2-G", 1)[0]
    sec_22g = text.split("### 2.2-G", 1)[1].split("### 2.3", 1)[0]
    for label, section in (("§2.2-L", sec_22l), ("§2.2-G", sec_22g)):
        collapsed = " ".join(section.lower().split())
        assert "create that epic track first" not in collapsed, label
        assert "create that parent epic track first" not in collapsed, label
        assert "no repository files were written or committed" in collapsed, (
            label
        )
        assert "conductor-implement" in section, label

    sec_25l = text.split("### 2.5-L", 1)[1].split("### 2.5-G", 1)[0]
    sec_25g = text.split("### 2.5-G", 1)[1]
    for label, section in (("§2.5-L", sec_25l), ("§2.5-G", sec_25g)):
        collapsed = " ".join(section.split())
        assert "Caller-Provided Issue/Epic Fast Path" in collapsed, label
        assert "never on standalone spec/issue creation" in collapsed, label


def test_issue_skills_defer_track_creation_to_implement() -> None:
    """linear-issues and github-issues defer track creation to implement."""
    cases = (
        ("linear-issues", "## Creating issues (default status)"),
        ("github-issues", "## Creating issues (default state)"),
    )
    for skill, create_heading in cases:
        text = _read(skill, "SKILL.md")
        epics_sec = text.split("## Epics and sub-issues", 1)[1].split(
            create_heading, 1
        )[0]
        assert "when starting implementation" in epics_sec, skill
        assert "conductor-implement" in epics_sec, skill

        create_sec = text.split(create_heading, 1)[1].split(
            "## 1. Session start", 1
        )[0]
        assert "conductor/tracks/" in create_sec, skill
        assert "git commit" in create_sec, skill
        assert "conductor-implement" in create_sec, skill

        sec_6 = text.split("## 6. Conductor tracks", 1)[1].split(
            "## 7. Pair with other skills", 1
        )[0]
        assert "no repository writes" in sec_6, skill
        assert "conductor-implement" in sec_6, skill


def test_goldfish_review_keeps_drafts_outside_repo() -> None:
    """goldfish-review keeps temporary drafts outside the repository."""
    text = _read("goldfish-review", "SKILL.md")
    assert "conductor/tracks/<track_id>/spec.draft.md" not in text
    assert "outside the repository" in text
    assert "/tmp/goldfish-spec-draft.md" in text
    assert "Tracker-only on spec/issue creation" in text


def test_setup_skill_evaluates_optional_graphify() -> None:
    """conductor-setup evaluates Graphify fit and installs only on consent."""
    text = _read("conductor-setup", "SKILL.md")
    overview = text.split("### 1.1 Pre-Initialization Overview", 1)[1].split(
        "### 1.2", 1
    )[0]
    assert "Optional knowledge graph" in overview

    sec_27 = "### 2.7 Optional issue tracker"
    sec_28 = "### 2.8 Optional knowledge graph (Graphify)"
    sec_3 = "## 3. The Handshake (Index Generation)"
    assert sec_27 in text
    assert sec_28 in text
    assert sec_3 in text
    assert text.index(sec_27) < text.index(sec_28) < text.index(sec_3)

    section = text.split(sec_28, 1)[1].split(sec_3, 1)[0]
    for expected in (
        "opt-in",
        "resume.py",
        "third-party",
        "graphifyy",
        "graphify-out/graph.json",
        "command -v graphify",
        "graphify hook status",
        "Recommend",
        "Optional",
        "Skip",
        "uv tool install graphifyy",
        "python3 -m pip install graphifyy",
        "graphify <host> install",
        "graphify antigravity install",
        "graphify claude install",
        "graphify cursor install",
        "graphify gemini install",
        "graphify codex install",
        "graphify hook install",
        "graphify update .",
        "Always verify against live files before editing",
    ):
        assert expected in section, expected

    for other_skill in ("conductor-new-track", "conductor-implement"):
        assert "graphify" not in _read(other_skill, "SKILL.md").lower(), (
            other_skill
        )


def test_readme_documents_optional_graphify() -> None:
    """README documents the optional Graphify evaluation in conductor-setup."""
    readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
    setup_section = readme.split("### 1. Set Up the Project (Run Once)", 1)[
        1
    ].split("**Generated Artifacts:**", 1)[0]
    assert "Optional knowledge graph (Graphify)" in setup_section

    github_heading = "## 🔗 Optional GitHub-first"
    graphify_heading = "## 🕸️ Optional knowledge graph (Graphify)"
    tracker_heading = "## 🧭 Tracker source of truth"
    assert github_heading in readme
    assert graphify_heading in readme
    assert tracker_heading in readme
    assert (
        readme.index(github_heading)
        < readme.index(graphify_heading)
        < readme.index(tracker_heading)
    )

    section = readme.split(graphify_heading, 1)[1].split("## ", 1)[0]
    for expected in (
        "opt-in",
        "third-party",
        "graphifyy",
        "resume.py",
        "graphify <host> install",
        "graphify hook install",
        "graphify update .",
        "Always verify against live files",
    ):
        assert expected in section, expected


def test_lifecycle_skills_wire_lessons_autonomy_and_decision_log() -> None:
    """CON-49: lifecycle skills wire lessons, autonomy, and decision log."""
    new_track = _read("conductor-new-track", "SKILL.md")
    for expected in (
        "lessons_store.py",
        "decision_log.py",
        "Autonomy Policy",
        "project_configured",
    ):
        assert expected in new_track, f"new-track missing {expected}"
    assert "tech-stack-log.md" not in new_track
    default_load_part = new_track.split("### 2.1a", 1)[0]
    assert "execution-modes.md" not in default_load_part

    implement = _read("conductor-implement", "SKILL.md")
    for expected in (
        "lessons_store.py",
        "decision_log.py",
        "Autonomy Policy",
        "project_configured",
        "Hard Escalation Boundary",
        "check-loop",
        "decisions.md",
        "conductor/lessons.md",
    ):
        assert expected in implement, f"implement missing {expected}"
    assert "--mode <learning|autonomous>" in implement
    assert "--mode autonomous" not in implement
    assert "the `learning` bullet" in " ".join(implement.split())
    assert "execution-modes.md" not in implement
    assert "tech-stack-log.md" not in implement
    sec_36 = implement.split("### 3.6 Reconcile Track Plan", 1)[1].split(
        "---", 1
    )[0]
    assert "decisions.md" in sec_36
    assert "conductor/lessons.md" in sec_36
    close_out_pos = implement.index("Enter Close-Out & Reconcile Mode")
    mode_pos = implement.index("Check `## Execution Mode`")
    in_progress_pos = implement.index("Update Status to 'In Progress'")
    assert close_out_pos < mode_pos < in_progress_pos

    status = _read("conductor-status", "SKILL.md")
    for expected in (
        "### 2.5 Lessons & Supervisor Decisions (optional)",
        "lessons_store.py",
        "decision_log.py",
        "project_configured",
        "decisions.md",
    ):
        assert expected in status, f"status missing {expected}"
    assert "execution-modes.md" not in status
    assert "tech-stack-log.md" not in status

    rule_path = SKILLS.parent / "rules" / "conductor_antigravity.md"
    rule_text = rule_path.read_text(encoding="utf-8")
    for expected in (
        "learning",
        "Approve",
        "Correct & save lesson",
        "Skip",
        "10",
        "20",
        "30",
    ):
        assert expected in rule_text, f"antigravity rule missing {expected}"


def test_readme_documents_workflow_lessons_and_graduated_autonomy() -> None:
    """CON-52: README documents lessons/autonomy without fork-only leaks."""
    readme = (SKILLS.parent / "README.md").read_text(encoding="utf-8")
    turn_heading = "## 🚦 Turn status and external waits"
    lessons_heading = "## 🧠 Workflow lessons & graduated autonomy"
    fixes_heading = "## 💡 Best Practices for Task Corrections"
    assert turn_heading in readme
    assert lessons_heading in readme
    assert fixes_heading in readme
    assert (
        readme.index(turn_heading)
        < readme.index(lessons_heading)
        < readme.index(fixes_heading)
    )

    section = readme.split(lessons_heading, 1)[1].split("\n## ", 1)[0]
    for expected in (
        "conductor-learn",
        "conductor/lessons.md",
        "~/.agents/conductor-lessons.md",
        "Autonomy Policy",
        "Hard Escalation Boundary",
        "Same-Stop Anti-Loop Rule",
        "decisions.md",
    ):
        assert expected in section, f"lessons section missing {expected}"

    cmd_section = readme.split("## 📋 Commands Reference", 1)[1].split(
        "## ", 1
    )[0]
    learn_rows = [
        line
        for line in cmd_section.splitlines()
        if "/conductor:conductor-learn" in line
    ]
    assert len(learn_rows) == 1
    learn_row = learn_rows[0]

    fork_only = (
        "skill-gap-review",
        "conductor-sweep",
        "stay-on-current-branch",
        "gcp-dev",
    )
    for term in fork_only:
        assert term not in section, f"fork-only leak in section: {term}"
        assert term not in learn_row, f"fork-only leak in row: {term}"
