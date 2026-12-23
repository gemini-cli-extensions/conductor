"""Offline clause and leak-guard tests for skills/epic-governor."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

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
