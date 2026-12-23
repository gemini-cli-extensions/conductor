"""Offline clause and leak-guard tests for skills/epic-governor."""

from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL_MD = Path(__file__).resolve().parents[1] / "SKILL.md"
DECISION_LOG_SCRIPT = (
    REPO_ROOT
    / "skills"
    / "conductor-learn"
    / "scripts"
    / "decision_log.py"
)
SWEEP_GATE_SCRIPT = (
    REPO_ROOT
    / "skills"
    / "conductor-sweep"
    / "scripts"
    / "conductor_sweep_gate.py"
)
SUB_ISSUES_COLUMNS = [
    "Issue",
    "Wave",
    "Requested Model (Effort)",
    "Executed Model",
    "Worker (session link or task/agent ID)",
    "Branch",
    "Pre SHA",
    "Post SHA",
    "Fix Rounds",
    "Escalations",
    "Status",
    "Notes",
]


def _parse_frontmatter(text: str) -> dict[str, str]:
    """Extracts top-level YAML frontmatter key/value pairs from SKILL.md."""
    match = re.match(r"^---\n(.*?)\n---\n", text, flags=re.DOTALL)
    assert match is not None, "SKILL.md must begin with YAML frontmatter"
    fields: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, value = line.split(":", 1)
            fields[key.strip()] = value.strip()
    return fields


def test_epic_governor_skill_frontmatter_and_clauses() -> None:
    """Verifies frontmatter, Antigravity mapping, bridge, and header clauses."""
    text = SKILL_MD.read_text(encoding="utf-8")
    frontmatter = _parse_frontmatter(text)

    assert frontmatter.get("name") == "epic-governor"
    assert frontmatter.get("description"), (
        "description frontmatter must be non-empty"
    )
    assert "the epic-governor plugin" not in text

    required_tokens = (
        "**Antigravity mapping:**",
        "schedule",
        "update_steps",
        "Epic track:",
        "Review gate verified SHA:",
        "Final test suite:",
        "conductor-implement",
        "conductor-review",
        "/conductor:linear-review",
        "/conductor:github-review",
        "**Status:**",
        "**Next for you:**",
        "**Action needed —**",
        "**Governor status",
        "**Completed:**",
        "**Yet to do:**",
        "each separated by a blank line",
        "consecutive lines with only a single newline",
    )
    for token in required_tokens:
        assert token in text, f"missing required clause token: {token}"


def _extract_leak_guard_regex(doc_path: Path) -> str:
    """Extracts the grep -E leak-check regex from a fork doc."""
    text = doc_path.read_text(encoding="utf-8")
    match = re.search(r"grep -E '([^']+)'", text)
    assert match is not None, (
        f"{doc_path.name} must contain a grep -E '...' leak-check regex"
    )
    return match.group(1)


def test_fork_docs_guard_epic_governor_leak() -> None:
    """Verifies fork docs guard skills/epic-governor against upstream PRs."""
    fork_md = REPO_ROOT / "conductor" / "FORK.md"
    split_plan = REPO_ROOT / "conductor" / "upstream-split-plan.md"
    if not fork_md.is_file() or not split_plan.is_file():
        pytest.skip("fork-only conductor docs not present")

    guarded_paths = (
        "skills/epic-governor/SKILL.md",
        "skills/epic-governor/tests/test_epic_governor_skill.py",
        "skills/conductor-sweep/SKILL.md",
        "skills/stay-on-current-branch/SKILL.md",
        "skills/skill-gap-review/SKILL.md",
    )
    for doc_path in (fork_md, split_plan):
        pattern = _extract_leak_guard_regex(doc_path)
        assert "epic-governor" in pattern, (
            f"{doc_path.name} grep -E regex must include epic-governor"
        )
        assert "conductor-sweep" in pattern, (
            f"{doc_path.name} grep -E regex must include conductor-sweep"
        )
        for rel_path in guarded_paths:
            assert re.search(pattern, rel_path) is not None, (
                f"{doc_path.name} regex failed to match {rel_path}"
            )


def test_epic_governor_lessons_and_decision_log_clauses() -> None:
    """Verifies CON-60 lessons loading and decision-log anti-loop clauses."""
    text = SKILL_MD.read_text(encoding="utf-8")

    required_tokens = (
        "lessons_store.py",
        "effective --workspace . --format json",
        "Workflow lessons",
        "decision_log.py",
        "check-loop",
        "## Decision Log",
        "project_configured",
        ":send-back",
        ":nudge",
        ":respawn",
        ":fix",
        "## Sub-issues",
        "## Deployments",
        "## Contracts & Questions",
        "## Findings",
        "<this_skill_dir>/../conductor-learn/scripts/<script>.py",
        (
            "<workspace>/.agents/plugins/conductor/skills/"
            "conductor-learn/scripts/<script>.py"
        ),
        (
            "~/.gemini/config/plugins/conductor/skills/"
            "conductor-learn/scripts/<script>.py"
        ),
        "<workspace>/skills/conductor-learn/scripts/<script>.py",
    )
    for token in required_tokens:
        assert token in text, f"missing required CON-60 token: {token}"

    assert re.search(
        r"never[^\n]*decisions\.md",
        text,
        flags=re.IGNORECASE,
    ), "SKILL.md must explicitly prohibit writing <track_dir>/decisions.md"


def test_decision_log_multi_table_epic_ledger_subprocess(
    tmp_path: Path,
) -> None:
    """Verifies decision_log.py works against a multi-table .epic ledger."""
    ledger = tmp_path / ".epic" / "sample.md"
    ledger.parent.mkdir(parents=True, exist_ok=True)
    initial_content = (
        "# Epic: CON-43\n\n"
        "Epic status: building\n"
        "Epic track: conductor/tracks/con43/plan.md\n\n"
        "## Sub-issues\n\n"
        "| Issue | Wave | Model | Worker | Branch | Pre SHA | Post SHA "
        "| Status | Notes |\n"
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |\n"
        "| CON-60 | 4 | Default | w-1 | epic/con-60 | aaa | bbb "
        "| running | active |\n\n"
        "## Deployments\n\n"
        "| When | Environment | Branch @ SHA | Command / workflow | Result "
        "| Smoke check | Rolled back |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n\n"
        "## Contracts & Questions\n\n"
        "- Contract: 8-column Decision Log at EOF.\n\n"
        "## Findings\n\n"
        "| Finding | Issue | Severity | Bucket | Round | Status "
        "| Resolution / rationale / user's words |\n"
        "| --- | --- | --- | --- | --- | --- | --- |\n"
        "| R1 | CON-60 | Medium | Fix | 1 | open | add test |\n\n"
        "## Decision Log\n"
    )
    ledger.write_text(initial_content, encoding="utf-8")

    def _run_cli(*args: str) -> dict[str, object]:
        proc = subprocess.run(
            [sys.executable, str(DECISION_LOG_SCRIPT), *args],
            check=False,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, (
            f"decision_log.py failed ({proc.returncode}): {proc.stderr}"
        )
        return json.loads(proc.stdout)

    first_check = _run_cli(
        "check-loop",
        "--file",
        str(ledger),
        "--target",
        "CON-60@default-medium:send-back",
        "--signature",
        "test-fail",
    )
    assert first_check == {
        "allowed": True,
        "prior_attempts": 0,
        "escalate": None,
    }

    appended = _run_cli(
        "append",
        "--file",
        str(ledger),
        "--mode",
        "autonomous",
        "--decision",
        "Retried",
        "--target",
        "CON-60@default-medium:send-back",
        "--signature",
        "test-fail",
        "--rule",
        "section-4",
        "--action",
        "sent back to worker",
        "--why",
        "Unit test failed on first pass",
    )
    assert appended["decision"] == "Retried"
    assert appended["target"] == "CON-60@default-medium:send-back"
    assert appended["signature"] == "test-fail"

    second_check = _run_cli(
        "check-loop",
        "--file",
        str(ledger),
        "--target",
        "CON-60@default-medium:send-back",
        "--signature",
        "test-fail",
    )
    assert second_check == {
        "allowed": False,
        "prior_attempts": 1,
        "escalate": "Needs you",
    }

    escalated_check = _run_cli(
        "check-loop",
        "--file",
        str(ledger),
        "--target",
        "CON-60@strong-medium:send-back",
        "--signature",
        "test-fail",
    )
    assert escalated_check == {
        "allowed": True,
        "prior_attempts": 0,
        "escalate": None,
    }

    updated = ledger.read_text(encoding="utf-8")
    assert "## Sub-issues" in updated
    assert "| CON-60 | 4 | Default | w-1 |" in updated
    assert "## Findings" in updated
    assert "| R1 | CON-60 | Medium | Fix | 1 | open | add test |" in updated
    assert "## Decision Log" in updated
    assert "CON-60@default-medium:send-back" in updated


def _section(heading_prefix: str) -> str:
    """Returns the SKILL.md section whose heading starts with the prefix."""
    text = SKILL_MD.read_text(encoding="utf-8")
    level = heading_prefix.split(" ", 1)[0]
    match = re.search(
        rf"^{re.escape(heading_prefix)}.*?(?=^#{{2,{len(level)}}} |\Z)",
        text,
        flags=re.DOTALL | re.MULTILINE,
    )
    assert match is not None, f"missing section: {heading_prefix}"
    return match.group(0)


def _role_rows() -> dict[str, list[str]]:
    """Parses the section 2 role table into role -> remaining cells."""
    rows: dict[str, list[str]] = {}
    in_table = False
    for line in _section("## 2.").splitlines():
        if line.startswith("| Role |"):
            in_table = True
            continue
        if in_table and not line.startswith("|"):
            break
        if in_table and not line.startswith("|--"):
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            role = re.match(r"\*\*(.+?)\*\*", cells[0])
            assert role is not None, f"role cell must be bold: {line}"
            rows[role.group(1)] = cells[1:]
    assert rows, "section 2 must contain the role table"
    return rows


def _load_sweep_gate() -> ModuleType:
    """Imports conductor_sweep_gate.py from its script path."""
    name = "conductor_sweep_gate_for_epic_governor"
    spec = importlib.util.spec_from_file_location(name, SWEEP_GATE_SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def test_harness_mapping_clauses() -> None:
    """Verifies the CON-63 Antigravity and T3 Code mappings."""
    mapping = _section("### Map this skill onto your harness")
    antigravity, separator, t3_code = mapping.partition(
        "**T3 Code mapping:**"
    )
    assert separator, "T3 Code mapping must be present"
    assert "**Antigravity mapping:**" in antigravity

    for token in (
        "invoke_subagent",
        'Workspace: "share"',
        'Workspace: "branch"',
        'Workspace: "inherit"',
        "send_message",
        "schedule",
        "manage_task",
        "WaitMsBeforeAsync",
        "update_steps",
    ):
        assert token in antigravity, f"missing Antigravity token: {token}"

    for token in (
        "orchestrator_capabilities",
        'search: "antigravity"',
        "tool_search",
        "delegate_task",
        'isolation: "worktree"',
        'mode: "async"',
        "target.options",
        "thought_level",
        "t3_thread_send",
        "t3_pending_request",
        "pendingApproval",
        "task_cancel",
        "schedule_task",
        "watch_pull_request",
        "pull_request_watch",
        "executedModel",
    ):
        assert token in t3_code, f"missing T3 Code token: {token}"


def test_role_table_routes_models_and_effort() -> None:
    """Verifies each role's tier, effort and provider models."""
    rows = _role_rows()
    expected = {
        "Light worker": (
            "**Light**",
            "gemini-4-hydrogen",
            "Gemini Hydrogen (Medium)",
            "claude-haiku-5-5",
        ),
        "Default worker": (
            "**Default** · `medium`",
            "gemini-4-neon",
            "Gemini Neon (Medium)",
            "claude-sonnet-5-6",
        ),
        "Strong worker": (
            "**Strong** · `medium`",
            "gemini-4-carbon",
            "Gemini Carbon (Medium)",
            "claude-opus-5-6",
        ),
        "Governor": (
            "**Strong** · `medium`",
            "gemini-4-carbon",
            "Gemini Carbon (Medium)",
            "claude-opus-5-6",
        ),
        "Review of Light / Default work": (
            "**Default** · `high`",
            "gemini-4-neon",
            "Gemini Neon (High)",
            "claude-sonnet-5-6",
        ),
        "Review of Strong / security work": (
            "**Strong** · `medium`",
            "gemini-4-carbon",
            "Gemini Carbon (Medium)",
            "claude-opus-5-6",
        ),
        "Whole-epic seam review": (
            "**Strong** · `high`",
            "gemini-4-carbon",
            "Gemini Carbon (High)",
            "claude-opus-5-6",
        ),
        "Strongest": (
            "**Strongest**",
            "gemini-4-neon",
            "Gemini Neon (XHigh)",
            "claude-fable-5-2",
        ),
    }
    assert set(rows) == set(expected)
    for role, tokens in expected.items():
        cells = rows[role]
        assert len(cells) == len(tokens), f"wrong column count: {role}"
        for cell, token in zip(cells, tokens):
            assert token in cell, f"{role}: {token!r} not in {cell!r}"

    assert set(rows["Strongest"]).isdisjoint(rows["Whole-epic seam review"])


def test_governor_target_and_escalation_ladders() -> None:
    """Verifies the Strong governor and the Strongest human gate."""
    governor = _section("## 0.")
    assert "**Strong** at `medium`" in governor
    assert "strongest model available" not in governor
    assert "last resort" in governor

    plan = _section("## 2.")
    assert (
        "| Issue | Summary | Model (Effort) | Why this model | Touches "
        "| Waits for |"
    ) in plan
    assert "**Start low**" in plan

    verify = _section("## 4.")
    for rungs in (
        ("Hydrogen", "Neon (Medium)", "Carbon (Medium)", "Carbon (High)"),
        ("Haiku", "Sonnet", "Opus 5.6 (medium)", "Opus 5.6 (high)"),
    ):
        ladder = next(
            (
                line
                for line in verify.splitlines()
                if "→" in line and all(rung in line for rung in rungs)
            ),
            None,
        )
        assert ladder is not None, f"missing escalation ladder: {rungs}"
        positions = [ladder.index(rung) for rung in rungs]
        assert positions == sorted(positions)
        assert "stop and ask" in ladder
    for rung in ("light-medium", "default-medium", "strong-high"):
        assert rung in verify, f"missing rung name: {rung}"

    for heading in ("## 5.", "### 7.4"):
        assert re.search(
            r"Strong[^\n]*`high`[^\n]*Strongest", _section(heading)
        ), f"{heading} must gate Strongest after Strong at high"


def test_reviews_are_tiered_deduplicated_and_delta_only() -> None:
    """Verifies reviewer tiers, single review pass and delta re-reviews."""
    verify = _section("## 4.")
    assert "spawn a reviewer agent with the diff" not in verify
    assert "one independent review" in verify

    reviewers = _section("### 7.3")
    for token in (
        "Default at `high`",
        "Strong at `medium`",
        "Strong at `high`",
    ):
        assert token in reviewers, f"missing reviewer tier: {token}"
    assert "Strongest for the seam pass" not in reviewers

    fix_loop = _section("### 7.5")
    assert "<Fix Pre SHA>..<Fix Post SHA>" in fix_loop
    assert (
        "<Initial Post SHA> (r<round>: <Fix Pre SHA>..<Fix Post SHA>)"
        in fix_loop
    )
    assert "delta" in fix_loop


def test_waking_children_and_sweep_coordination() -> None:
    """Verifies the check-in split and Conductor Sweep PR-watch default."""
    dispatch = _section("## 3.")
    assert "Local-worktree waking children" in dispatch
    assert "Remote / unlinked-checkout sessions" in dispatch

    read_epic = _section("## 1.")
    for token in (
        ".conductor-sweep/config.json",
        "GetSidecars",
        "ANTIGRAVITY_CSRF_TOKEN",
        "Conductor Sweep",
    ):
        assert token in read_epic, f"missing Sweep detection token: {token}"

    plan = _section("## 2.")
    assert "off (Conductor Sweep active)" in plan
    assert (
        "off (Conductor Sweep configured — confirm if disabled)" in plan
    )
    assert "`enabled: false`" in plan
    close_out = _section("## 8.")
    assert "unless the user chose them in the plan" in close_out
    assert "safe_nudges" in close_out
    assert "requested vs. executed model" in close_out


def test_ledger_format_works_with_sweep_and_decision_log(
    tmp_path: Path,
) -> None:
    """Verifies the documented ledger parses in both companion scripts."""
    ledger_section = _section("## 6.")
    header = next(
        line
        for line in ledger_section.splitlines()
        if line.startswith("| Issue | Wave |")
    )
    columns = [cell.strip() for cell in header.strip("|").split("|")]
    assert columns == SUB_ISSUES_COLUMNS

    # The documented template itself must be readable, not only our fixture.
    gate = _load_sweep_gate()
    documented = {
        match.group(1).lower(): match.group(2)
        for match in gate._EPIC_FIELD_RE.finditer(ledger_section)
    }
    assert documented == {
        "status": "<building | review gate | closing | done>",
        "track": "<conductor/tracks/<dir_name>/plan.md | none>",
    }

    ledger = tmp_path / ".epic" / "example.md"
    ledger.parent.mkdir()
    row = [
        "CON-63",
        "1",
        "claude-sonnet-5-6 (medium)",
        "claude-sonnet-5-6",
        "task-1",
        "example/con-63",
        "aaa",
        "bbb (r1: ccc..ddd)",
        "1",
        "none",
        "review-clean",
        "",
    ]
    assert len(row) == len(columns)
    ledger.write_text(
        "# Epic: example\n\n"
        "Epic status: closing\n"
        "Epic track: conductor/tracks/example/plan.md\n\n"
        "## Sub-issues\n\n"
        f"{header}\n"
        f"|{' --- |' * len(columns)}\n"
        f"| {' | '.join(row)} |\n\n"
        "## Decision Log\n",
        encoding="utf-8",
    )

    def _run_cli(*args: str) -> str:
        proc = subprocess.run(
            [sys.executable, str(DECISION_LOG_SCRIPT), *args],
            check=False,
            capture_output=True,
            text=True,
        )
        assert proc.returncode == 0, proc.stderr
        return proc.stdout

    _run_cli(
        "append",
        "--file",
        str(ledger),
        "--mode",
        "autonomous",
        "--decision",
        "Retried",
        "--target",
        "CON-63@round-1:default-medium:fix",
        "--signature",
        "R1",
        "--why",
        "Fix round 1",
    )
    summary = _run_cli("summary", "--file", str(ledger))
    assert "Retried" in summary

    epics = gate._scan_epics(tmp_path)
    assert len(epics) == 1
    assert epics[0]["epic_status"] == "closing"
    assert epics[0]["epic_track"] == "conductor/tracks/example/plan.md"
