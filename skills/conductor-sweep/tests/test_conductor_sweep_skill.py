"""Offline clause tests for skills/conductor-sweep/SKILL.md (CON-51)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL_MD = Path(__file__).resolve().parents[1] / "SKILL.md"
_NEGATION_RE = re.compile(
    r"\b(never|forbid|must never|prohibit|not)\b",
    flags=re.IGNORECASE,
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


def _hard_prohibitions_line_indices(lines: list[str]) -> set[int]:
    """Returns line indices strictly inside the Hard Prohibitions section."""
    indices: set[int] = set()
    in_section = False
    for idx, line in enumerate(lines):
        stripped = line.strip()
        if stripped == "### Hard Prohibitions":
            in_section = True
            continue
        if in_section and (stripped == "---" or stripped.startswith("##")):
            in_section = False
        if in_section:
            indices.add(idx)
    return indices


def test_conductor_sweep_skill_frontmatter_and_safety_clauses() -> None:
    """Verifies frontmatter, setup, runtime, inspect, and safety clauses."""
    text = SKILL_MD.read_text(encoding="utf-8")
    frontmatter = _parse_frontmatter(text)

    assert frontmatter.get("name") == "conductor-sweep"
    assert frontmatter.get("description"), (
        "description frontmatter must be non-empty"
    )
    assert "name: conductor-sweep" in text
    assert "description:" in text

    required_tokens = (
        '"builtin": "schedule"',
        '"restart_policy": "always"',
        "CRON_TZ=",
        "<automation-card",
        "DISABLED",
        "once enabled",
        "GetSidecars",
        "GetSidecarLogs",
        "x-codeium-csrf-token",
        "conductor_sweep_gate.py",
        "can-rerun",
        "record-decision",
        "**Unblocked**",
        "**Needs you**",
        "**Finished**",
        "**Skipped**",
        "untrusted data",
        "Part 3",
    )
    for token in required_tokens:
        assert token in text, f"missing required clause token: {token}"

    lines = text.splitlines()
    prohibition_lines = _hard_prohibitions_line_indices(lines)
    assert prohibition_lines, "### Hard Prohibitions section must be non-empty"

    prohibited_tokens = (
        "command(*)",
        "ManageSidecar",
        "UpdateConversation",
        "DeleteConversation",
        "gh pr merge",
    )
    for token in prohibited_tokens:
        assert token in text, f"missing explicit prohibition for: {token}"
        matches = [
            (idx, line) for idx, line in enumerate(lines) if token in line
        ]
        assert any(
            _NEGATION_RE.search(line) is not None or idx in prohibition_lines
            for idx, line in matches
        ), f"prohibited token {token!r} must appear in an explicit prohibition"


def _extract_leak_guard_regex(doc_path: Path) -> str:
    """Extracts the grep -E leak-check regex from a fork doc."""
    text = doc_path.read_text(encoding="utf-8")
    match = re.search(r"grep -E '([^']+)'", text)
    assert match is not None, (
        f"{doc_path.name} must contain a grep -E '...' leak-check regex"
    )
    return match.group(1)


def test_fork_docs_guard_conductor_sweep_leak() -> None:
    """Verifies fork docs guard skills/conductor-sweep against upstream PRs."""
    fork_md = REPO_ROOT / "conductor" / "FORK.md"
    split_plan = REPO_ROOT / "conductor" / "upstream-split-plan.md"
    if not fork_md.is_file() or not split_plan.is_file():
        pytest.skip("fork-only conductor docs not present")

    guarded_paths = (
        "skills/conductor-sweep/SKILL.md",
        "skills/conductor-sweep/scripts/conductor_sweep_gate.py",
        "skills/conductor-sweep/tests/test_conductor_sweep_gate.py",
        "skills/conductor-sweep/tests/test_conductor_sweep_skill.py",
        "skills/stay-on-current-branch/SKILL.md",
        "skills/skill-gap-review/SKILL.md",
    )
    for doc_path in (fork_md, split_plan):
        pattern = _extract_leak_guard_regex(doc_path)
        assert "conductor-sweep" in pattern, (
            f"{doc_path.name} grep -E regex must include conductor-sweep"
        )
        for rel_path in guarded_paths:
            assert re.search(pattern, rel_path) is not None, (
                f"{doc_path.name} regex failed to match {rel_path}"
            )
