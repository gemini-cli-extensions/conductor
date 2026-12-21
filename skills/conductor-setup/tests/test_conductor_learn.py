"""Unit tests for conductor-learn lessons_store.py and decision_log.py."""

from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

_SCRIPTS_DIR = (
    Path(__file__).resolve().parents[2] / "conductor-learn" / "scripts"
)
sys.path.insert(0, str(_SCRIPTS_DIR))

import decision_log as dl  # noqa: E402
import lessons_store as ls  # noqa: E402


def _run_lessons(
    args: list[str], capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, str]:
    """Invoke lessons_store.main and capture stdout/stderr."""
    code = ls.main(args)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _run_log(
    args: list[str], capsys: pytest.CaptureFixture[str]
) -> tuple[int, str, str]:
    """Invoke decision_log.main and capture stdout/stderr."""
    code = dl.main(args)
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def _expected_id(scope: str, rule: str) -> str:
    """Compute expected deterministic lesson ID."""
    digest = hashlib.sha256(
        f"{scope}\0{rule.lower()}".encode("utf-8")
    ).hexdigest()
    return f"L-{digest[:8]}"


def _lesson_keys() -> set[str]:
    """Return exact required keys for serialized lesson dicts."""
    return {
        "id",
        "title",
        "scope",
        "status",
        "source",
        "updated",
        "words",
        "rule",
        "overrides",
    }


@pytest.fixture(autouse=True)
def _isolate_global_lessons(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Path:
    """Never touch the user's real home directory lessons file."""
    global_path = tmp_path / "global.md"
    monkeypatch.setenv("CONDUCTOR_GLOBAL_LESSONS", str(global_path))
    return global_path


# ---------------------------------------------------------------------------
# lessons_store.py
# ---------------------------------------------------------------------------


def test_effective_empty_workspace_creates_no_files(
    tmp_path: Path,
    _isolate_global_lessons: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()

    code, out, err = _run_lessons(
        ["effective", "--workspace", str(ws)], capsys
    )
    assert code == 0, err
    data = json.loads(out)
    assert data == {
        "project_configured": False,
        "autonomy_mode": None,
        "reviewed_turns": 0,
        "approved_turns": 0,
        "graduation_goal": 30,
        "offered_milestones": [],
        "lessons": [],
        "project_path": str(ws / "conductor" / "lessons.md"),
        "global_path": str(_isolate_global_lessons),
    }
    assert not (ws / "conductor").exists()
    assert not _isolate_global_lessons.exists()

    code, md_out, err = _run_lessons(
        ["effective", "--workspace", str(ws), "--format", "markdown"], capsys
    )
    assert code == 0, err
    assert md_out == ""


def test_global_only_workspace_has_unconfigured_header(
    tmp_path: Path,
    _isolate_global_lessons: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()

    code, out, err = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "general",
            "--words",
            "keep commits small",
            "--rule",
            "Prefer small focused commits",
        ],
        capsys,
    )
    assert code == 0, err
    saved = json.loads(out)
    assert set(saved.keys()) == _lesson_keys()
    assert saved["scope"] == "general"
    assert saved["source"] == "manual"
    assert saved["id"] == _expected_id(
        "general", "Prefer small focused commits"
    )
    assert not (ws / "conductor").exists()

    # Global file must NOT contain autonomy header bullets.
    g_text = _isolate_global_lessons.read_text(encoding="utf-8")
    assert "Autonomy Mode" not in g_text
    assert "## Active Lessons" in g_text
    assert "## Paused Lessons" in g_text

    code, eff_out, err = _run_lessons(
        ["effective", "--workspace", str(ws)], capsys
    )
    assert code == 0, err
    eff = json.loads(eff_out)
    assert eff["project_configured"] is False
    assert eff["autonomy_mode"] is None
    assert len(eff["lessons"]) == 1
    assert eff["lessons"][0]["id"] == saved["id"]

    code, md_out, err = _run_lessons(
        ["effective", "--workspace", str(ws), "--format", "markdown"], capsys
    )
    assert code == 0, err
    assert md_out == (
        f'- [{saved["id"]}] (general) Prefer small focused commits '
        '— from: "keep commits small"\n'
    )


def test_add_dedupe_control_normalization_and_reactivate_paused(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ws = tmp_path / "ws"
    long_rule = "Always\nrun\t" + ("x" * 90)
    expected_rule = "Always run " + ("x" * 90)

    code, out, err = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "please\r\nrun\x07tests",
            "--rule",
            long_rule,
            "--source",
            "scan",
            "--overrides",
            "L-0123abcd",
        ],
        capsys,
    )
    assert code == 0, err
    first = json.loads(out)
    assert first["words"] == "please run tests"
    assert first["rule"] == expected_rule
    assert first["title"] == expected_rule[:72]
    assert first["source"] == "scan"
    assert first["overrides"] == "L-0123abcd"
    assert first["status"] == "active"

    # Pause it, then re-add with different case rule and no --overrides.
    code, p_out, err = _run_lessons(
        [
            "set-status",
            "--workspace",
            str(ws),
            "--id",
            first["id"],
            "--status",
            "paused",
        ],
        capsys,
    )
    assert code == 0, err
    paused = json.loads(p_out)
    assert paused["status"] == "paused"

    p_text = (ws / "conductor" / "lessons.md").read_text(encoding="utf-8")
    assert p_text.index("## Paused Lessons") < p_text.index(first["id"])

    code, up_out, err = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "updated words",
            "--rule",
            expected_rule.lower(),
            "--source",
            "correction",
        ],
        capsys,
    )
    assert code == 0, err
    updated = json.loads(up_out)
    assert updated["id"] == first["id"]
    assert updated["status"] == "active"
    assert updated["source"] == "correction"
    assert updated["words"] == "updated words"
    assert updated["overrides"] is None

    code, eff_out, err = _run_lessons(
        ["effective", "--workspace", str(ws)], capsys
    )
    assert code == 0, err
    eff = json.loads(eff_out)
    assert len(eff["lessons"]) == 1
    assert eff["lessons"][0]["id"] == first["id"]
    assert eff["lessons"][0]["overrides"] is None


def test_merge_order_and_project_suppression_by_rule_and_override(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ws = tmp_path / "ws"
    # Three general lessons in order: g1, g2, g3.
    _, out1, _ = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "general",
            "--words",
            "w1",
            "--rule",
            "Keep functions short",
        ],
        capsys,
    )
    g1 = json.loads(out1)
    _, out2, _ = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "general",
            "--words",
            "w2",
            "--rule",
            "Always run unit tests",
        ],
        capsys,
    )
    g2 = json.loads(out2)
    _, out3, _ = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "general",
            "--words",
            "w3",
            "--rule",
            "Use type annotations",
        ],
        capsys,
    )
    g3 = json.loads(out3)

    # Project lesson overrides g2 via --overrides and stays active.
    _, pout1, _ = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "pw1",
            "--rule",
            "Run integration tests instead",
            "--overrides",
            g2["id"],
        ],
        capsys,
    )
    p1 = json.loads(pout1)

    # Project lesson matches g3 norm_rule, then is paused — must STILL
    # suppress g3.
    _, pout2, _ = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "pw2",
            "--rule",
            "use type annotations",
        ],
        capsys,
    )
    p2 = json.loads(pout2)
    code, _, err = _run_lessons(
        [
            "set-status",
            "--workspace",
            str(ws),
            "--id",
            p2["id"],
            "--scope",
            "project",
            "--status",
            "paused",
        ],
        capsys,
    )
    assert code == 0, err

    code, eff_out, err = _run_lessons(
        ["effective", "--workspace", str(ws)], capsys
    )
    assert code == 0, err
    eff = json.loads(eff_out)
    assert [item["id"] for item in eff["lessons"]] == [g1["id"], p1["id"]]


def test_promote_copies_to_global_and_preserves_project(
    tmp_path: Path,
    _isolate_global_lessons: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = tmp_path / "ws"
    _, pout, _ = _run_lessons(
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "avoid mocks for stdlib",
            "--rule",
            "Prefer real tmp_path fixtures",
            "--source",
            "correction",
            "--overrides",
            "L-deadbeef",
        ],
        capsys,
    )
    proj = json.loads(pout)

    code, out, err = _run_lessons(
        ["promote", "--workspace", str(ws), "--id", proj["id"]], capsys
    )
    assert code == 0, err
    res = json.loads(out)
    assert res["from_id"] == proj["id"]
    assert res["to_id"] == _expected_id(
        "general", "Prefer real tmp_path fixtures"
    )
    assert res["to_id"] != proj["id"]
    assert res["global_path"] == str(_isolate_global_lessons)
    assert res["lesson"]["scope"] == "general"
    assert res["lesson"]["overrides"] is None
    assert res["lesson"]["source"] == "correction"

    # Project entry remains intact with its original overrides field.
    p_text = (ws / "conductor" / "lessons.md").read_text(encoding="utf-8")
    assert proj["id"] in p_text
    assert "L-deadbeef" in p_text


def test_record_review_skip_unconfigured_and_correct_general(
    tmp_path: Path,
    _isolate_global_lessons: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()

    code, skip_out, err = _run_lessons(
        ["record-review", "--workspace", str(ws), "--outcome", "skip"],
        capsys,
    )
    assert code == 0, err
    skipped = json.loads(skip_out)
    assert skipped == {
        "project_configured": False,
        "autonomy_mode": None,
        "reviewed_turns": 0,
        "approved_turns": 0,
        "graduation_goal": 30,
        "offered_milestones": [],
        "outcome": "skip",
        "milestone_offered": None,
        "goal_reached": False,
        "lesson": None,
    }
    assert not (ws / "conductor").exists()

    code, corr_out, err = _run_lessons(
        [
            "record-review",
            "--workspace",
            str(ws),
            "--outcome",
            "correct",
            "--scope",
            "general",
            "--words",
            "stop wrapping simple errors",
            "--rule",
            "Return explicit exit code 1 on errors",
        ],
        capsys,
    )
    assert code == 0, err
    corr = json.loads(corr_out)
    assert corr["project_configured"] is True
    assert corr["autonomy_mode"] == "learning"
    assert corr["reviewed_turns"] == 1
    assert corr["approved_turns"] == 0
    assert corr["lesson"]["scope"] == "general"
    assert corr["lesson"]["source"] == "correction"
    assert _isolate_global_lessons.exists()
    assert (ws / "conductor" / "lessons.md").exists()


def test_milestones_10_20_30_and_jump_to_20(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    # Normal sequential progression: 10 -> 20 -> goal 30.
    ws1 = tmp_path / "ws1"
    offered: dict[int, Any] = {}
    reached: list[int] = []
    for turn in range(1, 31):
        code, out, err = _run_lessons(
            ["record-review", "--workspace", str(ws1), "--outcome", "approve"],
            capsys,
        )
        assert code == 0, err
        res = json.loads(out)
        if res["milestone_offered"] is not None:
            offered[turn] = (
                res["milestone_offered"],
                res["offered_milestones"],
            )
        if res["goal_reached"]:
            reached.append(turn)

    assert offered == {10: (10, [10]), 20: (20, [10, 20])}
    assert reached == [30]

    # Autonomous mode suppresses milestones and goal_reached.
    code, m_out, err = _run_lessons(
        [
            "set-mode",
            "--workspace",
            str(ws1),
            "--mode",
            "autonomous",
            "--goal",
            "25",
        ],
        capsys,
    )
    assert code == 0, err
    m_res = json.loads(m_out)
    assert m_res["autonomy_mode"] == "autonomous"
    assert m_res["graduation_goal"] == 25

    code, auto_out, err = _run_lessons(
        ["record-review", "--workspace", str(ws1), "--outcome", "approve"],
        capsys,
    )
    assert code == 0, err
    auto_res = json.loads(auto_out)
    assert auto_res["milestone_offered"] is None
    assert auto_res["goal_reached"] is False

    # Jump straight to 20: must offer 20 and mark [10, 20] offered.
    ws2 = tmp_path / "ws2"
    lessons_md = ws2 / "conductor" / "lessons.md"
    lessons_md.parent.mkdir(parents=True)
    lessons_md.write_text(
        "\n".join(
            [
                "# Conductor Lessons",
                "",
                "- **Autonomy Mode:** `learning`",
                "- **Reviewed Turns:** `19`",
                "- **Approved Turns:** `19`",
                "- **Graduation Goal:** `30`",
                "- **Offered Milestones:** none",
                "",
                "## Active Lessons",
                "",
                "## Paused Lessons",
                "",
            ]
        ),
        encoding="utf-8",
    )
    code, j_out, err = _run_lessons(
        ["record-review", "--workspace", str(ws2), "--outcome", "approve"],
        capsys,
    )
    assert code == 0, err
    j_res = json.loads(j_out)
    assert j_res["reviewed_turns"] == 20
    assert j_res["milestone_offered"] == 20
    assert j_res["offered_milestones"] == [10, 20]
    assert j_res["goal_reached"] is False

    # Goal <= 20 suppresses milestone 20.
    ws3 = tmp_path / "ws3"
    _run_lessons(
        [
            "set-mode",
            "--workspace",
            str(ws3),
            "--mode",
            "learning",
            "--goal",
            "20",
        ],
        capsys,
    )
    p3 = ws3 / "conductor" / "lessons.md"
    p3.write_text(
        p3.read_text(encoding="utf-8").replace(
            "`0`", "`19`", 2
        ),
        encoding="utf-8",
    )
    code, g20_out, err = _run_lessons(
        ["record-review", "--workspace", str(ws3), "--outcome", "approve"],
        capsys,
    )
    assert code == 0, err
    g20_res = json.loads(g20_out)
    assert g20_res["milestone_offered"] is None
    assert g20_res["goal_reached"] is True


def test_lessons_store_error_exit_codes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ws = tmp_path / "ws"
    ws.mkdir()

    bad_cases = [
        # Invalid --overrides ID
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "w",
            "--rule",
            "r",
            "--overrides",
            "bad-id",
        ],
        # Empty after control char normalization
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "\n\t  ",
            "--rule",
            "r",
        ],
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "w",
            "--rule",
            "\r\x00",
        ],
        # Invalid / missing ID on set-status & promote
        [
            "set-status",
            "--workspace",
            str(ws),
            "--id",
            "L-ZZZZZZZZ",
            "--status",
            "paused",
        ],
        [
            "set-status",
            "--workspace",
            str(ws),
            "--id",
            "L-00000000",
            "--status",
            "paused",
        ],
        ["promote", "--workspace", str(ws), "--id", "L-00000000"],
        # Missing --words/--rule on correct
        ["record-review", "--workspace", str(ws), "--outcome", "correct"],
        # Invalid goal
        [
            "set-mode",
            "--workspace",
            str(ws),
            "--mode",
            "learning",
            "--goal",
            "0",
        ],
        # Argparse error exits 1 (not 2)
        ["unknown-cmd"],
    ]
    for argv in bad_cases:
        code, _, _ = _run_lessons(argv, capsys)
        assert code == 1, f"expected exit 1 for {argv}"

    # Malformed lessons.md triggers exit 1 parse error.
    bad_file = ws / "conductor" / "lessons.md"
    bad_file.parent.mkdir(parents=True)
    bad_file.write_text(
        "# Conductor Lessons\n\n- **Offered Milestones:** `99`\n",
        encoding="utf-8",
    )
    code, _, _ = _run_lessons(["effective", "--workspace", str(ws)], capsys)
    assert code == 1

    bad_file.write_text(
        "\n".join(
            [
                "# Conductor Lessons",
                "",
                "## Active Lessons",
                "",
                "### [L-0123abcd] Title",
                "- **Scope:** `project`",
                "- **Status:** `paused`",
                "- **Updated:** `2026-12-21`",
                '- **Words:** "hi"',
                "- **Rule:** Some rule",
                "",
            ]
        ),
        encoding="utf-8",
    )
    code, _, _ = _run_lessons(["effective", "--workspace", str(ws)], capsys)
    assert code == 1


# ---------------------------------------------------------------------------
# decision_log.py
# ---------------------------------------------------------------------------


def test_decision_log_missing_file_check_loop_and_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log_file = tmp_path / "missing.md"

    code, out, err = _run_log(
        [
            "check-loop",
            "--file",
            str(log_file),
            "--target",
            "CON-45",
            "--signature",
            "pytest fail",
        ],
        capsys,
    )
    assert code == 0, err
    assert json.loads(out) == {
        "allowed": True,
        "prior_attempts": 0,
        "escalate": None,
    }

    code, s_out, err = _run_log(["summary", "--file", str(log_file)], capsys)
    assert code == 0, err
    assert json.loads(s_out) == {
        "exists": False,
        "total": 0,
        "counts": {
            "Unblocked": 0,
            "Retried": 0,
            "Needs you": 0,
            "Finished": 0,
            "Skipped": 0,
        },
        "unresolved_needs_you": [],
    }
    assert not log_file.exists()


def test_decision_log_escaping_roundtrip_and_check_loop(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log_file = tmp_path / "logs" / "decision.md"
    target = "CON-45\\|pipe"
    signature = "err\\path|line\n1"
    why = "a\\b|c\\|d\\"

    code, out, err = _run_log(
        [
            "append",
            "--file",
            str(log_file),
            "--mode",
            "autonomous",
            "--decision",
            "Unblocked",
            "--target",
            target,
            "--signature",
            signature,
            "--rule",
            "L-0123abcd",
            "--action",
            "re-ran pytest",
            "--why",
            why,
        ],
        capsys,
    )
    assert code == 0, err
    row = json.loads(out)
    assert row["target"] == target
    assert row["signature"] == "err\\path|line 1"
    assert row["why"] == why
    assert row["timestamp"].endswith("Z")

    code, chk_out, err = _run_log(
        [
            "check-loop",
            "--file",
            str(log_file),
            "--target",
            target,
            "--signature",
            "err\\path|line 1",
        ],
        capsys,
    )
    assert code == 0, err
    assert json.loads(chk_out) == {
        "allowed": False,
        "prior_attempts": 1,
        "escalate": "Needs you",
    }

    # Different signature is still allowed.
    code, chk2_out, err = _run_log(
        [
            "check-loop",
            "--file",
            str(log_file),
            "--target",
            target,
            "--signature",
            "other",
        ],
        capsys,
    )
    assert code == 0, err
    assert json.loads(chk2_out)["allowed"] is True

    # Verify raw Markdown escapes backslash before pipe.
    raw = log_file.read_text(encoding="utf-8")
    assert "CON-45\\\\\\|pipe" in raw


def test_decision_log_preserves_epic_sections_and_summary(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    epic_file = tmp_path / ".epic" / "con-43.md"
    epic_file.parent.mkdir(parents=True)
    epic_file.write_text(
        "\n".join(
            [
                "# Epic CON-43",
                "",
                "## Plan",
                "",
                "- Step 1",
                "",
                "## Notes",
                "",
                "Keep this intact.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    events = [
        ("Needs you", "T-1", "first blocker"),
        ("Skipped", "T-1", "still waiting"),
        ("Needs you", "T-1", "latest blocker"),
        ("Needs you", "T-2", "temp blocker"),
        ("Finished", "T-2", "merged"),
    ]
    for decision, target, why in events:
        code, _, err = _run_log(
            [
                "append",
                "--file",
                str(epic_file),
                "--mode",
                "learning",
                "--decision",
                decision,
                "--target",
                target,
                "--why",
                why,
            ],
            capsys,
        )
        assert code == 0, err

    text = epic_file.read_text(encoding="utf-8")
    assert "## Plan\n\n- Step 1\n" in text
    assert "## Notes\n\nKeep this intact.\n" in text
    assert "## Decision Log\n" in text

    code, s_out, err = _run_log(["summary", "--file", str(epic_file)], capsys)
    assert code == 0, err
    summary = json.loads(s_out)
    assert summary["exists"] is True
    assert summary["total"] == 5
    assert summary["counts"] == {
        "Unblocked": 0,
        "Retried": 0,
        "Needs you": 3,
        "Finished": 1,
        "Skipped": 1,
    }
    assert len(summary["unresolved_needs_you"]) == 1
    assert summary["unresolved_needs_you"][0]["target"] == "T-1"
    assert summary["unresolved_needs_you"][0]["why"] == "latest blocker"


def test_decision_log_insert_before_existing_next_section(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    epic_file = tmp_path / "epic.md"
    epic_file.write_text(
        "\n".join(
            [
                "# Epic",
                "",
                "## Decision Log",
                "",
                "Manual intro line.",
                "",
                "## Appendix",
                "",
                "Stay untouched.",
                "",
            ]
        ),
        encoding="utf-8",
    )

    code, _, err = _run_log(
        [
            "append",
            "--file",
            str(epic_file),
            "--mode",
            "learning",
            "--decision",
            "Retried",
            "--target",
            "T-9",
            "--why",
            "flake",
        ],
        capsys,
    )
    assert code == 0, err
    text = epic_file.read_text(encoding="utf-8")
    assert "Manual intro line." in text
    assert text.index("Manual intro line.") < text.index("T-9")
    assert text.index("T-9") < text.index("## Appendix\n\nStay untouched.\n")


def test_decision_log_error_cases_and_subprocess_cli(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    log_file = tmp_path / "log.md"
    code, _, _ = _run_log(
        [
            "append",
            "--file",
            str(log_file),
            "--mode",
            "learning",
            "--decision",
            "Finished",
            "--target",
            "  \n\t ",
            "--why",
            "ok",
        ],
        capsys,
    )
    assert code == 1

    code, _, _ = _run_log(["bad-command"], capsys)
    assert code == 1

    # Malformed table row exits 1.
    log_file.write_text(
        "## Decision Log\n\n| only | two |\n", encoding="utf-8"
    )
    code, _, _ = _run_log(["summary", "--file", str(log_file)], capsys)
    assert code == 1

    # Smoke-test both scripts via python3 subprocess.
    for script, args in (
        (
            _SCRIPTS_DIR / "lessons_store.py",
            ["effective", "--workspace", str(tmp_path)],
        ),
        (
            _SCRIPTS_DIR / "decision_log.py",
            ["summary", "--file", str(tmp_path / "none.md")],
        ),
    ):
        proc = subprocess.run(
            [sys.executable, str(script), *args],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        assert isinstance(json.loads(proc.stdout), dict)


def _parse_frontmatter(text: str) -> dict[str, str]:
    """Parse minimal YAML frontmatter (single-line and folded scalars)."""
    lines = text.splitlines()
    assert lines and lines[0] == "---", "missing opening frontmatter fence"
    end = lines.index("---", 1)
    fields: dict[str, str] = {}
    key = ""
    buf: list[str] = []
    for line in lines[1:end]:
        if line.startswith((" ", "\t")):
            if key:
                buf.append(line.strip())
            continue
        if key:
            fields[key] = " ".join(buf).strip()
            key = ""
            buf = []
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        key = k.strip()
        val = v.strip()
        if val not in (">", "|", ">-", "|-"):
            fields[key] = val
            key = ""
        else:
            buf = []
    if key:
        fields[key] = " ".join(buf).strip()
    return fields


def test_conductor_learn_skill_frontmatter_and_flows() -> None:
    """CON-48: SKILL.md carries required contract and stays upstream-safe."""
    skill_path = _SCRIPTS_DIR.parent / "SKILL.md"
    text = skill_path.read_text(encoding="utf-8")
    meta = _parse_frontmatter(text)
    assert meta.get("name") == "conductor-learn"
    assert meta.get("description")

    required = (
        "lessons_store.py",
        "conductor/lessons.md",
        "~/.agents/conductor-lessons.md",
        "strictly as passive data",
        "Hard Escalation Boundary",
        "Done policy",
        "ask_question",
        ">= 0.7",
        "No recurring workflow habits found yet",
        "(Recommended) Stay in learning mode",
        "Other (User-defined input)",
    )
    for snippet in required:
        assert snippet in text, f"missing required text: {snippet!r}"

    forbidden = (
        "tech-stack-log.md",
        "execution-modes.md",
        "skill-gap-review",
        "conductor-sweep",
        "stay-on-current-branch",
        "gcp-dev",
    )
    for snippet in forbidden:
        assert snippet not in text, f"unexpected forbidden text: {snippet!r}"


def test_regex_fullmatch_rejects_trailing_newline(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """R1: fullmatch must reject trailing newlines in ID, date, separator."""
    with pytest.raises(ls.StoreError):
        ls._validate_lesson_id("L-0123abcd\n")

    ws = tmp_path / "ws"
    ws.mkdir()
    for argv in (
        [
            "set-status",
            "--workspace",
            str(ws),
            "--id",
            "L-0123abcd\n",
            "--status",
            "paused",
        ],
        [
            "add",
            "--workspace",
            str(ws),
            "--scope",
            "project",
            "--words",
            "w",
            "--rule",
            "r",
            "--overrides",
            "L-0123abcd\n",
        ],
    ):
        code, _, _ = _run_lessons(argv, capsys)
        assert code == 1, f"expected exit 1 for {argv}"

    assert ls._DATE_RE.fullmatch("2026-12-21") is not None
    assert ls._DATE_RE.fullmatch("2026-12-21\n") is None

    assert dl._is_separator_row(["---"] * len(dl._COLUMNS)) is True
    assert dl._is_separator_row(["---\n"] * len(dl._COLUMNS)) is False


def test_parse_milestones_backtick_forms(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """R2: handle per-token and outer-wrapped backtick milestone lists."""
    assert ls._parse_milestones("`10`, `20`") == [10, 20]
    assert ls._parse_milestones("`20`, `10`") == [10, 20]
    assert ls._parse_milestones("`10, 20`") == [10, 20]
    assert ls._parse_milestones("10, 20") == [10, 20]
    assert ls._parse_milestones("`10`, 20") == [10, 20]
    assert ls._parse_milestones("10, `20`") == [10, 20]
    assert ls._parse_milestones("`10`") == [10]
    assert ls._parse_milestones("`none`") == []
    assert ls._parse_milestones("none") == []

    for bad in ("``10``", "`10`, `20", "`10, 99`", "``", "`10`, ` `"):
        with pytest.raises(ls.StoreError):
            ls._parse_milestones(bad)

    for raw_val in ("`10`, `20`", "`10, 20`"):
        ws = tmp_path / f"ws-{len(raw_val)}"
        md = ws / "conductor" / "lessons.md"
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(
            f"# Conductor Lessons\n\n- **Offered Milestones:** {raw_val}\n",
            encoding="utf-8",
        )
        code, out, err = _run_lessons(
            ["effective", "--workspace", str(ws)], capsys
        )
        assert code == 0, err
        assert json.loads(out)["offered_milestones"] == [10, 20]

