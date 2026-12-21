"""Offline guards and unit tests for the Documentation & Wiki PR Gate (CON-62)."""

from __future__ import annotations

import json
import os
from pathlib import Path
import re
import subprocess
import sys
import textwrap

import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
SKILLS_DIR = REPO_ROOT / "skills"
RULES_DIR = REPO_ROOT / "rules"
DOCS_GATE_ASSETS = SKILLS_DIR / "conductor-setup" / "assets" / "docs-gate"


def _extract_docs_check_script() -> str:
    """Extract the inline python3 heredoc from docs-check.yml using stdlib."""
    workflow_text = (DOCS_GATE_ASSETS / "docs-check.yml").read_text(
        encoding="utf-8"
    )
    match = re.search(
        r"python3 - <<'PY'\n(.*?)\n[ \t]+PY\b",
        workflow_text,
        flags=re.DOTALL,
    )
    assert match is not None, "could not find python3 - <<'PY' heredoc"
    return textwrap.dedent(match.group(1))


def _init_git_repo(tmp_path: Path) -> tuple[Path, str]:
    """Create a temp git repo with an initial commit and return (repo, base_sha)."""
    repo = tmp_path / "repo"
    repo.mkdir()

    def git(*args: str) -> str:
        res = subprocess.run(
            ["git", *args],
            cwd=repo,
            check=True,
            capture_output=True,
            text=True,
        )
        return res.stdout.strip()

    git("init", "-b", "main")
    git("config", "user.name", "Test User")
    git("config", "user.email", "test@example.com")
    (repo / "README.md").write_text("# Demo\n", encoding="utf-8")
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("print('hi')\n", encoding="utf-8")
    git("add", "-A")
    git("commit", "-m", "initial")
    base_sha = git("rev-parse", "HEAD")
    return repo, base_sha


def _commit_changes(repo: Path, files: dict[str, str], msg: str) -> str:
    """Write relative files into repo, commit them, and return HEAD sha."""
    for rel, content in files.items():
        target = repo / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True)
    subprocess.run(
        ["git", "commit", "-m", msg],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    )
    return subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()


def _run_docs_check(
    repo: Path,
    base_sha: str,
    head_sha: str,
    *,
    labels: list[str] | None = None,
    body: str = "",
    docs_regex: str = r"^(README\.md|docs/|wiki/)",
) -> subprocess.CompletedProcess[str]:
    """Execute the extracted docs-check.yml Python script against a local repo."""
    script = _extract_docs_check_script()
    env = os.environ.copy()
    env.update(
        {
            "BASE_SHA": base_sha,
            "HEAD_SHA": head_sha,
            "DOCS_REGEX": docs_regex,
            "IGNORE_REGEX": (
                r"^(\.github/PULL_REQUEST_TEMPLATE\.md|LICENSE|"
                r"CHANGELOG\.md|conductor/.*|.*\.lock)$"
            ),
            "PR_LABELS_JSON": json.dumps(labels or []),
            "PR_BODY": body,
        }
    )
    return subprocess.run(
        [sys.executable, "-c", script],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_always_on_rule_exists_and_is_concise() -> None:
    """rules/conductor_docs_wiki_gate.md has always-on frontmatter and <=20 body lines."""
    rule_path = RULES_DIR / "conductor_docs_wiki_gate.md"
    assert rule_path.is_file(), f"missing rule: {rule_path}"
    text = rule_path.read_text(encoding="utf-8")
    parts = text.split("---", 2)
    assert len(parts) == 3, "expected YAML frontmatter delimited by ---"
    frontmatter, body = parts[1], parts[2].strip()
    assert "trigger: always_on" in frontmatter
    assert "alwaysApply: true" in frontmatter
    assert "description:" in frontmatter
    assert len(body.splitlines()) <= 20
    for term in ("no-docs-needed", "No-docs-needed reason:", "docs-check"):
        assert term in body


def test_docs_gate_templates_exist_with_expected_anchors() -> None:
    """All three docs-gate templates ship with expected triggers, permissions, and placeholders."""
    docs_check = (DOCS_GATE_ASSETS / "docs-check.yml").read_text(encoding="utf-8")
    sync_wiki = (DOCS_GATE_ASSETS / "sync-wiki.yml").read_text(encoding="utf-8")
    pr_template = (DOCS_GATE_ASSETS / "PULL_REQUEST_TEMPLATE.md").read_text(
        encoding="utf-8"
    )

    assert "opened, synchronize, reopened, labeled, unlabeled, edited" in docs_check
    assert "name: docs-check" in docs_check
    assert "contents: read" in docs_check
    assert "pull-requests: read" in docs_check
    assert "actions/checkout@v4" in docs_check
    assert "fetch-depth: 0" in docs_check
    assert "{{DOCS_REGEX}}" in docs_check
    assert "conductor/.*" in docs_check
    assert "{base_sha}...{head_sha}" in docs_check

    assert "{{DEFAULT_BRANCH}}" in sync_wiki
    assert "{{WIKI_DIR}}/**" in sync_wiki
    assert "workflow_dispatch" in sync_wiki
    assert "contents: write" in sync_wiki
    assert "actions/checkout@v4" in sync_wiki
    assert ".wiki.git" in sync_wiki
    assert "rsync -a --delete --exclude='.git'" in sync_wiki
    assert "github-actions[bot]" in sync_wiki

    for heading in (
        "## Summary",
        "## Related Issue",
        "## Verification",
        "## Documentation & Wiki",
    ):
        assert heading in pr_template
    assert (
        "No-docs-needed reason: <!-- Required when requesting the no-docs-needed label -->"
        in pr_template
    )


def test_docs_check_passes_for_docs_only_pr(tmp_path: Path) -> None:
    """Scenario 1: docs-only changes pass without labels."""
    repo, base_sha = _init_git_repo(tmp_path)
    head_sha = _commit_changes(
        repo, {"wiki/Home.md": "# Welcome\n"}, "docs: add wiki home"
    )
    res = _run_docs_check(repo, base_sha, head_sha)
    assert res.returncode == 0, res.stdout + res.stderr


def test_docs_check_passes_for_ignored_and_conductor_only_pr(tmp_path: Path) -> None:
    """Scenario 2: ignored files including conductor/ housekeeping pass."""
    repo, base_sha = _init_git_repo(tmp_path)
    head_sha = _commit_changes(
        repo,
        {"conductor/tracks/demo/plan.md": "- [x] Done\n", "CHANGELOG.md": "## Unreleased\n"},
        "chore(conductor): update plan",
    )
    res = _run_docs_check(repo, base_sha, head_sha)
    assert res.returncode == 0, res.stdout + res.stderr


def test_docs_check_passes_for_code_plus_docs_pr(tmp_path: Path) -> None:
    """Scenario 3: code + docs changes pass."""
    repo, base_sha = _init_git_repo(tmp_path)
    head_sha = _commit_changes(
        repo,
        {"src/app.py": "print('updated')\n", "docs/usage.md": "# Usage\n"},
        "feat: update app and docs",
    )
    res = _run_docs_check(repo, base_sha, head_sha)
    assert res.returncode == 0, res.stdout + res.stderr


def test_docs_check_fails_for_code_only_pr_without_label(tmp_path: Path) -> None:
    """Scenario 4: code-only changes fail when no docs changed and no label present."""
    repo, base_sha = _init_git_repo(tmp_path)
    head_sha = _commit_changes(
        repo,
        {"src/app.py": "print('updated')\n", "conductor/plan.md": "- [x] Done\n"},
        "feat: update app without docs",
    )
    res = _run_docs_check(repo, base_sha, head_sha)
    assert res.returncode == 1
    assert "src/app.py" in res.stdout


@pytest.mark.parametrize(
    "body",
    [
        "",
        "No-docs-needed reason:   ",
        "No-docs-needed reason: <!-- Required when requesting the no-docs-needed label -->",
        (
            "## Documentation & Wiki\n"
            "No-docs-needed reason: <!-- multiline\n"
            "placeholder comment -->\n"
            "## Verification\n"
            "pytest passed\n"
        ),
        "No-docs-needed reason:\n## Next Section\nNot a reason\n",
    ],
)
def test_docs_check_fails_when_label_has_missing_or_empty_reason(
    tmp_path: Path, body: str
) -> None:
    """Scenario 5: no-docs-needed label still fails if reason is missing/empty/comment-only."""
    repo, base_sha = _init_git_repo(tmp_path)
    head_sha = _commit_changes(
        repo, {"src/app.py": "print('refactor')\n"}, "refactor: internal"
    )
    res = _run_docs_check(
        repo, base_sha, head_sha, labels=["no-docs-needed"], body=body
    )
    assert res.returncode == 1, f"expected fail for body={body!r}, got: {res.stdout}"
    assert "No-docs-needed reason:" in res.stdout


def test_docs_check_passes_when_label_and_reason_present(tmp_path: Path) -> None:
    """Scenario 6: no-docs-needed label + non-empty reason passes."""
    repo, base_sha = _init_git_repo(tmp_path)
    head_sha = _commit_changes(
        repo, {"src/app.py": "print('refactor')\n"}, "refactor: internal"
    )
    body = (
        "## Summary\nInternal cleanup.\n\n"
        "No-docs-needed reason: Internal helper rename with zero user-facing changes.\n"
    )
    res = _run_docs_check(
        repo, base_sha, head_sha, labels=["no-docs-needed"], body=body
    )
    assert res.returncode == 0, res.stdout + res.stderr


def test_setup_workflow_implement_review_and_readme_anchors() -> None:
    """Skills, workflow template, and README carry the required docs/wiki gate text."""
    setup_skill = (SKILLS_DIR / "conductor-setup" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "Continue to **§2.8 (Optional knowledge graph)**" in setup_skill
    assert "### 2.9 Optional Documentation & Wiki PR Gate" in setup_skill
    assert "assets/docs-gate/docs-check.yml" in setup_skill
    assert "assets/docs-gate/sync-wiki.yml" in setup_skill
    assert "assets/docs-gate/PULL_REQUEST_TEMPLATE.md" in setup_skill
    assert "Required status check" in setup_skill
    assert "plus any `.github/` files created or updated in `### 2.9`" in setup_skill

    workflow = (SKILLS_DIR / "conductor-setup" / "assets" / "workflow.md").read_text(
        encoding="utf-8"
    )
    assert "## Documentation & Wiki PR Gate" in workflow
    assert "no-docs-needed" in workflow
    assert "No-docs-needed reason:" in workflow
    assert "sync-wiki.yml" in workflow

    implement_skill = (SKILLS_DIR / "conductor-implement" / "SKILL.md").read_text(
        encoding="utf-8"
    )
    assert "Update User-Facing Documentation & Wiki" in implement_skill
    assert "No-docs-needed reason:" in implement_skill

    for skill in ("conductor-review", "linear-review", "github-review"):
        text = (SKILLS_DIR / skill / "SKILL.md").read_text(encoding="utf-8")
        assert "Documentation & Wiki Gate" in text, skill
        assert "No-docs-needed reason:" in text, skill
        assert "no-docs-needed" in text, skill
        assert "**High** severity" in text, skill

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "## 📚 Documentation & Wiki PR Gate" in readme
    assert "rules/conductor_docs_wiki_gate.md" in readme
    assert "docs-check.yml" in readme
    assert "sync-wiki.yml" in readme
    assert "no-docs-needed" in readme
