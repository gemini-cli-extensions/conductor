"""Offline clause tests for skills/conductor-sweep/SKILL.md (CON-51)."""

from __future__ import annotations

import re
from pathlib import Path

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


def test_conductor_sweep_skill_frontmatter_and_safety_clauses() -> None:
    """Verifies required frontmatter, setup, runtime, inspect, and safety clauses."""
    text = SKILL_MD.read_text(encoding="utf-8")
    frontmatter = _parse_frontmatter(text)

    assert frontmatter.get("name") == "conductor-sweep"
    assert frontmatter.get("description"), "description frontmatter must be non-empty"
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

    prohibited_tokens = (
        "command(*)",
        "ManageSidecar",
        "UpdateConversation",
        "DeleteConversation",
        "gh pr merge",
    )
    for token in prohibited_tokens:
        assert token in text, f"missing explicit prohibition for: {token}"
        # Ensure each prohibited token appears in a line with explicit negation.
        matching_lines = [line for line in text.splitlines() if token in line]
        assert any(
            re.search(
                r"\b(never|forbid|must never|prohibit|not)\b",
                line,
                flags=re.IGNORECASE,
            )
            or "Hard Prohibitions" in text[: text.index(line)]
            for line in matching_lines
        ), f"prohibited token {token!r} must appear in an explicit prohibition"
