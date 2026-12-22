"""Offline clause and leak-guard tests for skills/epic-governor (CON-42)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILL_MD = Path(__file__).resolve().parents[1] / "SKILL.md"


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
