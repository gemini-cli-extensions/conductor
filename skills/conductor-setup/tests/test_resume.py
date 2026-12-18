"""Unit tests for setup resume — tracker files stay optional."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import resume  # noqa: E402

_TRACKER_FILES = ("linear.md", "github.md")
_REQUIRED_CHAIN = (
    "product.md",
    "product-guidelines.md",
    "tech-stack.md",
    "code_styleguides",
    "workflow.md",
)


def test_determine_resumption_does_not_require_tracker_files(
    tmp_path, monkeypatch
):
    """Setup stays complete without optional tracker files."""
    conductor = tmp_path / "conductor"
    conductor.mkdir()
    (conductor / "product.md").write_text("x")
    (conductor / "product-guidelines.md").write_text("x")
    (conductor / "tech-stack.md").write_text("x")
    (conductor / "code_styleguides").mkdir()
    (conductor / "workflow.md").write_text("x")
    (conductor / "index.md").write_text("x")
    monkeypatch.chdir(tmp_path)

    result = resume.determine_resumption()

    assert result["setup_complete"] is True
    assert result["next_step"] is None
    for name in _TRACKER_FILES:
        assert name not in result["checklist"]
        assert not (conductor / name).exists()


def test_determine_resumption_accepts_with_and_without_tech_stack_log(
    tmp_path, monkeypatch
):
    """CON-32: tech-stack-log.md is optional for setup completion."""
    conductor = tmp_path / "conductor"
    conductor.mkdir()
    (conductor / "product.md").write_text("x")
    (conductor / "product-guidelines.md").write_text("x")
    (conductor / "tech-stack.md").write_text("x")
    (conductor / "code_styleguides").mkdir()
    (conductor / "workflow.md").write_text("x")
    (conductor / "index.md").write_text("x")
    monkeypatch.chdir(tmp_path)

    without_log = resume.determine_resumption()
    assert without_log["setup_complete"] is True
    assert without_log["next_step"] is None
    assert "tech-stack-log.md" not in without_log["checklist"]

    (conductor / "tech-stack-log.md").write_text("# Tech Stack Log\n")
    with_log = resume.determine_resumption()
    assert with_log["setup_complete"] is True
    assert with_log["next_step"] is None


def test_required_chain_excludes_tracker_files_and_tech_stack_log():
    """resume.py requires core chain only, never trackers or tech-stack-log."""
    source = Path(resume.__file__).read_text()
    for name in (*_TRACKER_FILES, "tech-stack-log.md"):
        assert f'"{name}"' not in source
        assert f"'{name}'" not in source
    for name in _REQUIRED_CHAIN:
        assert name in source


def test_required_chain_excludes_graphify():
    """resume.py requires core chain only, never Graphify."""
    source = Path(resume.__file__).read_text(encoding="utf-8").lower()
    assert "graphify" not in source
    assert "graphify-out" not in source
