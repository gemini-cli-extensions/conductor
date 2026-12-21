"""Offline unit tests for conductor_sweep_gate.py (CON-47)."""

from __future__ import annotations

import io
import json
import subprocess
import sys
import urllib.error
from pathlib import Path
from typing import Any, Optional

import pytest

sys.path.insert(
    0, str(Path(__file__).resolve().parents[1] / "scripts")
)
import conductor_sweep_gate as gate  # noqa: E402


def _make_workspace(
    tmp_path: Path,
    tracker: Optional[str] = None,
    epics: Optional[dict[str, str]] = None,
    tracks: Optional[dict[str, str]] = None,
    archive: Optional[dict[str, str]] = None,
    git_info: bool = False,
) -> Path:
    conductor = tmp_path / "conductor"
    conductor.mkdir(parents=True)
    if tracker == "linear":
        (conductor / "linear.md").write_text(
            "| Field | Value |\n| **Team id** | `t1` |\n",
            encoding="utf-8",
        )
    elif tracker == "github":
        (conductor / "github.md").write_text(
            "| Field | Value |\n| **Owner** | `o` |\n",
            encoding="utf-8",
        )
    elif tracker == "both":
        (conductor / "linear.md").write_text("linear\n", encoding="utf-8")
        (conductor / "github.md").write_text("github\n", encoding="utf-8")

    tracks_dir = conductor / "tracks"
    tracks_dir.mkdir()
    (tracks_dir / ".gitkeep").write_text("", encoding="utf-8")
    for name, plan_text in (tracks or {}).items():
        tdir = tracks_dir / name
        tdir.mkdir()
        (tdir / "plan.md").write_text(plan_text, encoding="utf-8")

    if archive:
        arch_dir = conductor / "archive"
        arch_dir.mkdir()
        for name, plan_text in archive.items():
            adir = arch_dir / name
            adir.mkdir()
            (adir / "plan.md").write_text(plan_text, encoding="utf-8")

    if epics:
        epic_dir = tmp_path / ".epic"
        epic_dir.mkdir()
        for fname, content in epics.items():
            (epic_dir / fname).write_text(content, encoding="utf-8")

    if git_info:
        (tmp_path / ".git" / "info").mkdir(parents=True)

    return tmp_path


def _proc(
    returncode: int = 0, stdout: str = "", stderr: str = ""
) -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess(
        args=["cmd"], returncode=returncode, stdout=stdout, stderr=stderr
    )


def _sample_report() -> dict[str, Any]:
    return {
        "backend": "linear",
        "done_policy": "explicit",
        "in_progress": [
            {
                "id": "CON-47",
                "title": "Gate",
                "url": "https://linear.app/x/CON-47",
                "track_id": "sweep",
            }
        ],
        "in_review": [],
        "blocked": [],
        "reconcile_candidates": [],
        "merged_but_active": [],
        "done_with_open_plan": [],
        "finished_track_not_archived": [],
        "stale_in_progress": [],
        "in_progress_without_track": [],
        "epics_without_track": [],
        "track_without_issue": [],
    }


class _FakeHTTPResponse:
    def __init__(self, body: bytes) -> None:
        self._body = body

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> _FakeHTTPResponse:
        return self

    def __exit__(self, *args: object) -> bool:
        return False


class _FakeOpener:
    def __init__(
        self,
        response: Optional[bytes] = None,
        error: Optional[Exception] = None,
    ) -> None:
        self.response = response
        self.error = error
        self.requests: list[Any] = []

    def open(self, req: Any, timeout: float = 5) -> _FakeHTTPResponse:
        self.requests.append((req, timeout))
        if self.error is not None:
            raise self.error
        assert self.response is not None
        return _FakeHTTPResponse(self.response)


# --------------------------------------------------------------------------
# Conductor collector tests
# --------------------------------------------------------------------------


def test_collect_conductor_tracker_ok_and_epics_simultaneously(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(
        tmp_path,
        tracker="linear",
        epics={
            "CON-44.md": (
                "# Epic\n"
                "- **Epic status:** `closing`\n"
                "- **Epic track:** `conductor-sweep`\n"
            ),
            "CON-10.md": "Epic status: done\n",
            "EMPTY.md": "# No metadata\n",
        },
        tracks={
            "b-track": "- [ ] open\n- [~] wip\n- [x] done\n",
            "a-track": "- [x] finished\n",
        },
        archive={
            "old-track": "- [ ] archived task should be ignored\n",
        },
    )
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
        calls.append(cmd)
        assert kwargs.get("timeout") == gate.RECONCILE_TIMEOUT_SECONDS
        return _proc(0, stdout=json.dumps(_sample_report()))

    monkeypatch.setattr(subprocess, "run", fake_run)
    state = gate.collect_conductor_state(ws, limit=15, stale_days=7)

    assert len(calls) == 1
    assert "--limit" in calls[0] and "15" in calls[0]
    assert "--stale-days" in calls[0] and "7" in calls[0]
    assert state["status"] == "ok"
    assert state["backend"] == "linear"
    assert state["done_policy"] == "explicit"
    assert len(state["in_progress"]) == 1
    assert state["epics"] == [
        {"file": "CON-10.md", "epic_status": "done", "epic_track": None},
        {
            "file": "CON-44.md",
            "epic_status": "closing",
            "epic_track": "conductor-sweep",
        },
        {"file": "EMPTY.md", "epic_status": "", "epic_track": None},
    ]
    assert state["tracks"] == [
        {"track_dir": "a-track", "open_tasks": 0, "done_tasks": 1},
        {"track_dir": "b-track", "open_tasks": 2, "done_tasks": 1},
    ]


def test_collect_conductor_prefers_workspace_script(
    tmp_path: Path,
) -> None:
    ws = _make_workspace(tmp_path)
    script = ws / "scripts" / "conductor_reconcile.py"
    script.parent.mkdir(parents=True)
    script.write_text("# local\n", encoding="utf-8")
    assert gate.resolve_reconcile_script(ws) == script


def test_collect_conductor_file_based(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(
        tmp_path,
        tracker=None,
        tracks={"t1": "- [ ] task\n"},
        epics={"E1.md": "Epic status: active\n"},
    )

    def fail_run(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("reconciler must not run in file_based mode")

    monkeypatch.setattr(subprocess, "run", fail_run)
    state = gate.collect_conductor_state(ws)

    assert state["status"] == "file_based"
    assert state["backend"] is None
    assert state["tracks"] == [
        {"track_dir": "t1", "open_tasks": 1, "done_tasks": 0}
    ]
    assert state["epics"] == [
        {"file": "E1.md", "epic_status": "active", "epic_track": None}
    ]


def test_collect_conductor_missing_credentials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(tmp_path, tracker="linear")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kw: _proc(2, stderr="error: LINEAR_API_KEY is not set"),
    )
    state = gate.collect_conductor_state(ws)
    assert state["status"] == "missing_credentials"
    assert state["backend"] == "linear"
    assert "LINEAR_API_KEY" in state["reason"]


@pytest.mark.parametrize(
    "stderr",
    [
        "error: both conductor/linear.md and conductor/github.md exist",
        "error: invalid Done policy: 'auto'",
        "error: Team id missing from conductor/linear.md",
        "error: cannot read linear.md: boom",
    ],
)
def test_collect_conductor_fatal_config_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, stderr: str
) -> None:
    ws = _make_workspace(tmp_path, tracker="both")
    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: _proc(1, stderr=stderr)
    )
    with pytest.raises(gate.ConfigError):
        gate.collect_conductor_state(ws)


def test_collect_conductor_transient_api_error_and_bad_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(tmp_path, tracker="github")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kw: _proc(1, stderr="error: HTTP 502 Bad Gateway"),
    )
    state = gate.collect_conductor_state(ws)
    assert state["status"] == "api_error"
    assert "502" in state["reason"]

    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: _proc(0, stdout="not-json")
    )
    bad = gate.collect_conductor_state(ws)
    assert bad["status"] == "api_error"
    assert "invalid JSON" in bad["reason"]

    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: _proc(0, stdout="[]")
    )
    non_obj = gate.collect_conductor_state(ws)
    assert non_obj["status"] == "api_error"

    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: _proc(3, stderr="weird")
    )
    weird = gate.collect_conductor_state(ws)
    assert weird["status"] == "api_error"
    assert "weird" in weird["reason"]


def test_collect_conductor_missing_script_and_timeout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(tmp_path, tracker="linear")
    monkeypatch.setattr(
        gate, "resolve_reconcile_script", lambda _: tmp_path / "missing.py"
    )
    missing = gate.collect_conductor_state(ws)
    assert missing["status"] == "api_error"
    assert "not found" in missing["reason"]

    script = tmp_path / "present.py"
    script.write_text("", encoding="utf-8")
    monkeypatch.setattr(gate, "resolve_reconcile_script", lambda _: script)

    def raise_timeout(*args: Any, **kwargs: Any) -> Any:
        raise subprocess.TimeoutExpired(cmd="py", timeout=30)

    monkeypatch.setattr(subprocess, "run", raise_timeout)
    timed_out = gate.collect_conductor_state(ws)
    assert timed_out["status"] == "api_error"


# --------------------------------------------------------------------------
# GitHub PR collector tests
# --------------------------------------------------------------------------


def test_collect_github_prs_normalizes_rollups_and_failed_runs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pr_payload = [
        {
            "number": 12,
            "title": "Failing PR",
            "url": "https://github.com/o/r/pull/12",
            "headRefName": "feat/x",
            "headRefOid": "abc123",
            "isDraft": False,
            "reviewDecision": "CHANGES_REQUESTED",
            "mergeStateStatus": "BLOCKED",
            "updatedAt": "2026-12-21T10:00:00Z",
            "statusCheckRollup": [
                {
                    "__typename": "CheckRun",
                    "name": "pytest",
                    "status": "COMPLETED",
                    "conclusion": "FAILURE",
                },
                {
                    "__typename": "CheckRun",
                    "name": "lint",
                    "status": "COMPLETED",
                    "conclusion": "SUCCESS",
                },
                {
                    "__typename": "CheckRun",
                    "name": "skip-me",
                    "status": "COMPLETED",
                    "conclusion": "SKIPPED",
                },
                {
                    "__typename": "CheckRun",
                    "name": "neutral-me",
                    "status": "COMPLETED",
                    "conclusion": "NEUTRAL",
                },
                {
                    "__typename": "CheckRun",
                    "name": "building",
                    "status": "IN_PROGRESS",
                    "conclusion": "",
                },
                {
                    "__typename": "StatusContext",
                    "context": "ci/deploy",
                    "state": "FAILURE",
                },
                {
                    "__typename": "StatusContext",
                    "context": "ci/wait",
                    "state": "PENDING",
                },
                {
                    "__typename": "StatusContext",
                    "context": "ci/ok",
                    "state": "SUCCESS",
                },
            ],
        },
        {
            "number": 7,
            "title": "Green PR",
            "url": "https://github.com/o/r/pull/7",
            "headRefName": "feat/green",
            "headRefOid": "def456",
            "isDraft": True,
            "reviewDecision": "APPROVED",
            "mergeStateStatus": "CLEAN",
            "updatedAt": "2026-12-21T09:00:00Z",
            "statusCheckRollup": [
                {
                    "__typename": "CheckRun",
                    "name": "unit",
                    "status": "COMPLETED",
                    "conclusion": "SUCCESS",
                }
            ],
        },
    ]
    run_payload = [
        {
            "databaseId": 200,
            "name": "step",
            "workflowName": "CI Tests",
            "conclusion": "failure",
            "url": "https://github.com/o/r/actions/runs/200",
        },
        {
            "databaseId": 100,
            "name": "Fallback Job",
            "workflowName": "",
            "conclusion": "failure",
            "url": "https://github.com/o/r/actions/runs/100",
        },
        {
            "databaseId": 300,
            "name": "",
            "workflowName": "",
            "conclusion": "failure",
            "url": "https://github.com/o/r/actions/runs/300",
        },
    ]
    calls: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
        calls.append(cmd)
        assert kwargs.get("cwd") == str(tmp_path)
        if cmd[1:3] == ["pr", "list"]:
            return _proc(0, stdout=json.dumps(pr_payload))
        if cmd[1:3] == ["run", "list"]:
            assert cmd[cmd.index("--commit") + 1] == "abc123"
            return _proc(0, stdout=json.dumps(run_payload))
        raise AssertionError(f"unexpected gh call: {cmd}")

    monkeypatch.setattr(subprocess, "run", fake_run)
    res = gate.collect_github_prs(tmp_path, limit=20)

    assert len(calls) == 2
    assert res["status"] == "ok"
    assert [p["number"] for p in res["prs"]] == [7, 12]
    green, failing = res["prs"]
    assert green["failed_runs"] == []
    assert green["checks"] == {"passing": 1, "pending": 0, "failing": 0}
    assert failing["checks"] == {"passing": 4, "pending": 2, "failing": 2}
    assert failing["failing_names"] == ["ci/deploy", "pytest"]
    assert failing["failed_runs"] == [
        {
            "run_id": 100,
            "name": "Fallback Job",
            "url": "https://github.com/o/r/actions/runs/100",
        },
        {
            "run_id": 200,
            "name": "CI Tests",
            "url": "https://github.com/o/r/actions/runs/200",
        },
        {
            "run_id": 300,
            "name": "run-300",
            "url": "https://github.com/o/r/actions/runs/300",
        },
    ]


def test_collect_github_prs_unavailable_and_skip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    skipped = gate.collect_github_prs(tmp_path, skip=True)
    assert skipped["status"] == "skipped"
    assert skipped["prs"] == []

    def raise_missing(*args: Any, **kwargs: Any) -> Any:
        raise FileNotFoundError("gh not found")

    monkeypatch.setattr(subprocess, "run", raise_missing)
    res = gate.collect_github_prs(tmp_path)
    assert res["status"] == "unavailable"
    assert res["prs"] == []

    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: _proc(1, stderr="not logged in")
    )
    res = gate.collect_github_prs(tmp_path)
    assert res["status"] == "unavailable"
    assert "not logged in" in res["reason"]

    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: _proc(0, stdout="{bad")
    )
    res = gate.collect_github_prs(tmp_path)
    assert res["status"] == "unavailable"

    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: _proc(0, stdout="{}")
    )
    res = gate.collect_github_prs(tmp_path)
    assert res["status"] == "unavailable"


# --------------------------------------------------------------------------
# Conversations collector tests
# --------------------------------------------------------------------------


def _sample_conversations_payload() -> dict[str, Any]:
    return {
        "conversations": [
            {
                "id": "conv-self",
                "metadata": {"projectId": "p1", "tags": []},
                "annotations": {"title": "Self", "pinned": True},
                "state": {"runState": "RUN_STATE_IDLE", "updateTime": "t1"},
            },
            {
                "id": "conv-tagged-meta",
                "metadata": {"projectId": "p1", "tags": ["conductor-sweep"]},
                "annotations": {"title": "Tagged M", "pinned": True},
                "state": {"runState": "RUN_STATE_IDLE", "updateTime": "t1"},
            },
            {
                "id": "conv-tagged-ann",
                "metadata": {"projectId": "p1"},
                "annotations": {
                    "title": "Tagged A",
                    "tags": ["conductor-sweep"],
                    "pinned": True,
                },
                "state": {"runState": "RUN_STATE_IDLE", "updateTime": "t1"},
            },
            {
                "id": "conv-archived",
                "metadata": {"projectId": "p1"},
                "annotations": {"title": "Arch", "archived": True},
                "state": {"runState": "RUN_STATE_IDLE", "updateTime": "t1"},
            },
            {
                "id": "conv-pinned",
                "metadata": {"projectId": "p2"},
                "annotations": {"pinned": True},
                "state": {
                    "summary": "Pinned Summary",
                    "runState": "RUN_STATE_IDLE",
                    "updateTime": "2026-12-21T10:00:00Z",
                },
            },
            {
                "id": "conv-running-p1",
                "metadata": {"projectId": "p1"},
                "annotations": {"title": "Running P1", "pinned": False},
                "state": {
                    "runState": "RUN_STATE_RUNNING",
                    "updateTime": "2026-12-21T10:01:00Z",
                },
            },
            {
                "id": "conv-running-p2",
                "metadata": {"projectId": "p2"},
                "annotations": {"title": "Running P2", "pinned": False},
                "state": {
                    "runState": "RUN_STATE_RUNNING",
                    "updateTime": "2026-12-21T10:01:00Z",
                },
            },
            {
                "id": "conv-idle-unpinned",
                "metadata": {"projectId": "p1"},
                "annotations": {},
                "state": {},
            },
        ]
    }


def test_collect_conversations_all_and_pinned_modes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("ANTIGRAVITY_LS_ADDRESS", "127.0.0.1:4444")
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", "secret-tok")
    monkeypatch.delenv("ANTIGRAVITY_PROJECT_ID", raising=False)
    opener = _FakeOpener(
        response=json.dumps(_sample_conversations_payload()).encode("utf-8")
    )
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)

    all_res = gate.collect_conversations(
        focus="all", sweep_conversation_id="conv-self"
    )
    assert all_res["status"] == "ok"
    assert [c["id"] for c in all_res["conversations"]] == [
        "conv-idle-unpinned",
        "conv-pinned",
        "conv-running-p1",
        "conv-running-p2",
    ]
    by_id = {c["id"]: c for c in all_res["conversations"]}
    assert by_id["conv-pinned"]["title"] == "Pinned Summary"
    assert by_id["conv-idle-unpinned"]["title"] == "Untitled"
    assert by_id["conv-idle-unpinned"]["run_state"] == "RUN_STATE_IDLE"

    req, timeout = opener.requests[0]
    assert req.full_url == (
        "http://127.0.0.1:4444"
        "/product.v1.ConversationService/ListConversations"
    )
    assert timeout == 5
    headers = {k.lower(): v for k, v in req.header_items()}
    assert headers["content-type"] == "application/json"
    assert headers["connect-protocol-version"] == "1"
    assert headers["x-antigravity-csrf-token"] == "secret-tok"
    assert json.loads(req.data.decode("utf-8")) == {
        "pageSize": 50,
        "includeArchived": False,
    }

    pinned_no_pid = gate.collect_conversations(
        focus="pinned", sweep_conversation_id="conv-self"
    )
    assert [c["id"] for c in pinned_no_pid["conversations"]] == ["conv-pinned"]

    pinned_with_pid = gate.collect_conversations(
        focus="pinned", project_id="p1", sweep_conversation_id="conv-self"
    )
    assert [c["id"] for c in pinned_with_pid["conversations"]] == [
        "conv-pinned",
        "conv-running-p1",
    ]
    req_pid, _ = opener.requests[-1]
    assert json.loads(req_pid.data.decode("utf-8"))["projectId"] == "p1"


def test_collect_conversations_env_missing_skip_and_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    skipped = gate.collect_conversations(skip=True)
    assert skipped["status"] == "skipped"

    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)
    unavail = gate.collect_conversations()
    assert unavail["status"] == "unavailable"
    assert unavail["reason"] == "LS env not set"

    monkeypatch.setenv("ANTIGRAVITY_LS_ADDRESS", "127.0.0.1:4444")
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", "tok")
    opener = _FakeOpener(error=urllib.error.URLError("connection refused"))
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    err_res = gate.collect_conversations()
    assert err_res["status"] == "unavailable"
    assert err_res["conversations"] == []

    bad_json = _FakeOpener(response=b"{bad")
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: bad_json)
    assert gate.collect_conversations()["status"] == "unavailable"

    bad_list = _FakeOpener(response=json.dumps({"conversations": "x"}).encode())
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: bad_list)
    assert gate.collect_conversations()["status"] == "unavailable"


# --------------------------------------------------------------------------
# Fingerprinting, jitter immunity, actionability, and delta tests
# --------------------------------------------------------------------------


def _base_snapshot() -> dict[str, Any]:
    return {
        "conductor": {
            "status": "file_based",
            "backend": None,
            "done_policy": None,
            **{k: [] for k in gate.CONDUCTOR_LIST_KEYS},
            "epics": [],
            "tracks": [],
        },
        "github_prs": {"status": "ok", "prs": []},
        "conversations": {"status": "ok", "conversations": []},
    }


def test_fingerprint_jitter_immunity() -> None:
    snap_a = _base_snapshot()
    snap_a["github_prs"]["prs"] = [
        {
            "number": 1,
            "title": "PR",
            "url": "u",
            "headRefName": "b",
            "headRefOid": "sha1",
            "isDraft": False,
            "reviewDecision": "APPROVED",
            "mergeStateStatus": "CLEAN",
            "checks": {"passing": 1, "pending": 0, "failing": 0},
            "failing_names": [],
            "failed_runs": [],
            "updatedAt": "2026-12-21T10:00:00Z",
        }
    ]
    snap_a["conversations"]["conversations"] = [
        {
            "id": "c-run",
            "title": "Step 1",
            "run_state": "RUN_STATE_RUNNING",
            "update_time": "2026-12-21T10:00:01Z",
            "pinned": False,
            "project_id": "p1",
        },
        {
            "id": "c-cancel",
            "title": "Stopping",
            "run_state": "RUN_STATE_CANCELLING",
            "update_time": "2026-12-21T10:00:02Z",
            "pinned": True,
            "project_id": "p1",
        },
    ]

    snap_b = json.loads(json.dumps(snap_a))
    snap_b["github_prs"]["prs"][0]["updatedAt"] = "2026-12-21T11:59:59Z"
    snap_b["conversations"]["conversations"][0]["update_time"] = (
        "2026-12-21T11:59:59Z"
    )
    snap_b["conversations"]["conversations"][0]["title"] = "Step 99"
    snap_b["conversations"]["conversations"][1]["update_time"] = (
        "2026-12-21T12:00:00Z"
    )
    snap_b["conversations"]["conversations"][1]["title"] = "Cancelled soon"

    assert gate.compute_fingerprint(snap_a) == gate.compute_fingerprint(snap_b)

    snap_c = json.loads(json.dumps(snap_a))
    snap_c["github_prs"]["prs"][0]["reviewDecision"] = "CHANGES_REQUESTED"
    assert gate.compute_fingerprint(snap_a) != gate.compute_fingerprint(snap_c)

    snap_d = _base_snapshot()
    snap_d["conversations"]["conversations"] = [
        {
            "id": "c-idle",
            "title": "Idle A",
            "run_state": "RUN_STATE_IDLE",
            "update_time": "t1",
            "pinned": True,
            "project_id": "p1",
        }
    ]
    snap_e = json.loads(json.dumps(snap_d))
    snap_e["conversations"]["conversations"][0]["update_time"] = "t2"
    assert gate.compute_fingerprint(snap_d) != gate.compute_fingerprint(snap_e)


def test_has_actionable_work_conditions() -> None:
    empty = _base_snapshot()
    assert gate.has_actionable_work(empty, None) is False

    # Open task
    s_task = _base_snapshot()
    s_task["conductor"]["tracks"] = [
        {"track_dir": "t", "open_tasks": 1, "done_tasks": 0}
    ]
    assert gate.has_actionable_work(s_task, None) is True

    # Epic done vs closing
    s_epic_done = _base_snapshot()
    s_epic_done["conductor"]["epics"] = [
        {"file": "E.md", "epic_status": "done", "epic_track": None}
    ]
    assert gate.has_actionable_work(s_epic_done, None) is False

    s_epic_open = _base_snapshot()
    s_epic_open["conductor"]["epics"] = [
        {"file": "E.md", "epic_status": "closing", "epic_track": None}
    ]
    assert gate.has_actionable_work(s_epic_open, None) is True

    # Conductor error statuses
    for st in ("missing_credentials", "api_error"):
        s_err = _base_snapshot()
        s_err["conductor"]["status"] = st
        assert gate.has_actionable_work(s_err, None) is True

    # Drift list
    s_drift = _base_snapshot()
    s_drift["conductor"]["in_review"] = [{"id": "CON-1"}]
    assert gate.has_actionable_work(s_drift, None) is True

    # Open GitHub PR
    s_pr = _base_snapshot()
    s_pr["github_prs"]["prs"] = [{"number": 1}]
    assert gate.has_actionable_work(s_pr, None) is True

    # Pinned idle conversation
    s_pinned = _base_snapshot()
    s_pinned["conversations"]["conversations"] = [
        {"id": "c1", "run_state": "RUN_STATE_IDLE", "pinned": True}
    ]
    assert gate.has_actionable_work(s_pinned, None) is True

    # Unpinned idle conversation without transition is not actionable
    s_unpinned = _base_snapshot()
    s_unpinned["conversations"]["conversations"] = [
        {"id": "c2", "run_state": "RUN_STATE_IDLE", "pinned": False}
    ]
    assert gate.has_actionable_work(s_unpinned, None) is False

    # Transition running -> idle is actionable
    prev_running = _base_snapshot()
    prev_running["conversations"]["conversations"] = [
        {"id": "c2", "run_state": "RUN_STATE_RUNNING", "pinned": False}
    ]
    assert gate.has_actionable_work(s_unpinned, prev_running) is True


def test_compute_delta_tracks_all_signal_types() -> None:
    prev = _base_snapshot()
    prev["conductor"]["in_progress"] = [{"id": "CON-1", "title": "One"}]
    prev["conductor"]["epics"] = [
        {"file": "CON-44.md", "epic_status": "active", "epic_track": "sw"}
    ]
    prev["github_prs"]["prs"] = [
        {
            "number": 5,
            "title": "PR5",
            "headRefName": "b",
            "headRefOid": "s1",
            "isDraft": False,
            "reviewDecision": "REVIEW_REQUIRED",
            "mergeStateStatus": "BLOCKED",
            "checks": {"passing": 1, "pending": 0, "failing": 0},
            "failing_names": [],
            "failed_runs": [],
            "updatedAt": "t1",
        }
    ]
    prev["conversations"]["conversations"] = [
        {
            "id": "c-done",
            "title": "Job",
            "run_state": "RUN_STATE_RUNNING",
            "update_time": "t1",
            "pinned": False,
        },
        {
            "id": "c-idle",
            "title": "Chat",
            "run_state": "RUN_STATE_IDLE",
            "update_time": "t1",
            "pinned": True,
        },
    ]

    curr = _base_snapshot()
    curr["conductor"]["in_review"] = [{"id": "CON-1", "title": "One"}]
    curr["conductor"]["blocked"] = [{"id": "CON-2", "title": "Two"}]
    curr["conductor"]["epics"] = [
        {"file": "CON-44.md", "epic_status": "closing", "epic_track": "sw"}
    ]
    curr["github_prs"]["prs"] = [
        {
            "number": 5,
            "title": "PR5",
            "headRefName": "b",
            "headRefOid": "s1",
            "isDraft": False,
            "reviewDecision": "APPROVED",
            "mergeStateStatus": "CLEAN",
            "checks": {"passing": 2, "pending": 0, "failing": 0},
            "failing_names": [],
            "failed_runs": [],
            "updatedAt": "t2",
        }
    ]
    curr["conversations"]["conversations"] = [
        {
            "id": "c-done",
            "title": "Job",
            "run_state": "RUN_STATE_IDLE",
            "update_time": "t2",
            "pinned": False,
        },
        {
            "id": "c-idle",
            "title": "Chat",
            "run_state": "RUN_STATE_IDLE",
            "update_time": "t2",
            "pinned": True,
        },
    ]

    delta = gate.compute_delta(curr, prev)
    assert delta["issues"] == [
        {
            "id": "CON-1",
            "change": "changed",
            "buckets": ["in_review"],
            "prev_buckets": ["in_progress"],
        },
        {
            "id": "CON-2",
            "change": "new",
            "buckets": ["blocked"],
            "prev_buckets": [],
        },
    ]
    assert delta["epics"] == [
        {
            "file": "CON-44.md",
            "from_status": "active",
            "to_status": "closing",
            "from_track": "sw",
            "to_track": "sw",
        }
    ]
    assert len(delta["prs"]) == 1
    assert delta["prs"][0]["number"] == 5
    assert delta["prs"][0]["prev_reviewDecision"] == "REVIEW_REQUIRED"
    assert delta["prs"][0]["reviewDecision"] == "APPROVED"
    assert delta["conversations"] == [
        {
            "id": "c-done",
            "title": "Job",
            "change": "transitioned_to_idle",
            "prev_run_state": "RUN_STATE_RUNNING",
            "run_state": "RUN_STATE_IDLE",
            "update_time": "t2",
        },
        {
            "id": "c-idle",
            "title": "Chat",
            "change": "updated_while_idle",
            "prev_run_state": "RUN_STATE_IDLE",
            "run_state": "RUN_STATE_IDLE",
            "update_time": "t2",
        },
    ]


# --------------------------------------------------------------------------
# .git/info/exclude, config resolution, and CLI tests
# --------------------------------------------------------------------------


def test_ensure_git_exclude_idempotent(tmp_path: Path) -> None:
    ws_no_git = tmp_path / "nogit"
    ws_no_git.mkdir()
    assert gate.ensure_git_exclude(ws_no_git) is False

    ws = _make_workspace(tmp_path / "repo", git_info=True)
    exclude = ws / ".git" / "info" / "exclude"
    exclude.write_text("*.pyc", encoding="utf-8")

    assert gate.ensure_git_exclude(ws) is True
    assert exclude.read_text(encoding="utf-8") == "*.pyc\n.conductor-sweep/\n"
    assert gate.ensure_git_exclude(ws) is False
    assert exclude.read_text(encoding="utf-8") == "*.pyc\n.conductor-sweep/\n"
    assert not (ws / ".gitignore").exists()


def test_ensure_git_exclude_preserves_non_utf8_and_unreadable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(tmp_path / "nonutf8", git_info=True)
    exclude = ws / ".git" / "info" / "exclude"
    original = b"# local\xff\xfe\n*.log\x80"
    exclude.write_bytes(original)

    assert gate.ensure_git_exclude(ws) is True
    expected = original + b"\n.conductor-sweep/\n"
    assert exclude.read_bytes() == expected
    assert gate.ensure_git_exclude(ws) is False
    assert exclude.read_bytes() == expected

    ws_nl = _make_workspace(tmp_path / "nonutf8_nl", git_info=True)
    nl_exclude = ws_nl / ".git" / "info" / "exclude"
    nl_original = b"*.log\xff\n"
    nl_exclude.write_bytes(nl_original)
    assert gate.ensure_git_exclude(ws_nl) is True
    assert nl_exclude.read_bytes() == nl_original + b".conductor-sweep/\n"

    # Unreadable existing file returns False without overwriting bytes.
    ws_err = _make_workspace(tmp_path / "unreadable", git_info=True)
    err_exclude = ws_err / ".git" / "info" / "exclude"
    err_exclude.write_bytes(original)

    def raise_oserror(self: Path) -> bytes:
        raise PermissionError("denied")

    with monkeypatch.context() as mp:
        mp.setattr(Path, "read_bytes", raise_oserror)
        assert gate.ensure_git_exclude(ws_err) is False
    assert err_exclude.read_bytes() == original


def test_cli_dry_run_zero_writes(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ws = _make_workspace(
        tmp_path,
        tracks={"t1": "- [ ] one\n"},
        git_info=True,
    )
    rc = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--skip-conversations",
            "--dry-run",
        ]
    )
    assert rc == 0
    captured = capsys.readouterr()
    out = json.loads(captured.out)
    assert out["changed"] is True
    assert out["previous_fingerprint"] is None
    assert out["has_actionable_work"] is True
    assert isinstance(out["fingerprint"], str) and len(out["fingerprint"]) == 64
    assert "delta" in out and "snapshot" in out
    assert not (ws / ".conductor-sweep").exists()
    assert not (ws / ".git" / "info" / "exclude").exists()


def test_cli_non_dry_run_writes_state_and_resolves_config(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = _make_workspace(tmp_path, tracker="linear", git_info=True)
    state_dir = ws / ".conductor-sweep"
    state_dir.mkdir()
    (state_dir / "config.json").write_text(
        json.dumps({"focus": "pinned", "stale_days": 5}), encoding="utf-8"
    )
    (state_dir / "state.json").write_text(
        json.dumps({"sweep_conversation_id": "self-id"}), encoding="utf-8"
    )
    seen: dict[str, Any] = {}

    def fake_cond(
        workspace: Path, limit: int, stale_days: int
    ) -> dict[str, Any]:
        seen["stale_days"] = stale_days
        return _base_snapshot()["conductor"]

    def fake_convs(
        focus: str,
        project_id: Optional[str],
        sweep_conversation_id: Optional[str],
        skip: bool,
    ) -> dict[str, Any]:
        seen["focus"] = focus
        seen["sweep_conversation_id"] = sweep_conversation_id
        return _base_snapshot()["conversations"]

    monkeypatch.setattr(gate, "collect_conductor_state", fake_cond)
    monkeypatch.setattr(gate, "collect_conversations", fake_convs)

    rc = gate.main(["check", "--workspace", str(ws), "--skip-gh"])
    assert rc == 0
    assert seen == {
        "stale_days": 5,
        "focus": "pinned",
        "sweep_conversation_id": "self-id",
    }
    first = json.loads(capsys.readouterr().out)
    assert first["changed"] is True
    saved = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
    assert saved["sweep_conversation_id"] == "self-id"
    assert saved["last_fingerprint"] == first["fingerprint"]
    assert ".conductor-sweep/" in (
        ws / ".git" / "info" / "exclude"
    ).read_text(encoding="utf-8")

    # Second run with CLI flags overriding config.json
    rc2 = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--focus",
            "all",
            "--stale-days",
            "2",
            "--skip-gh",
        ]
    )
    assert rc2 == 0
    assert seen["focus"] == "all"
    assert seen["stale_days"] == 2
    second = json.loads(capsys.readouterr().out)
    assert second["changed"] is False
    assert second["previous_fingerprint"] == first["fingerprint"]


def test_cli_validation_errors(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    rc = gate.main(["check", "--workspace", str(tmp_path)])
    assert rc == 1
    assert "missing conductor/" in capsys.readouterr().err

    rc_arg = gate.main(["check", "--workspace", str(tmp_path), "--limit", "0"])
    assert rc_arg == 1
    capsys.readouterr()

    ws = _make_workspace(tmp_path / "badcfg")
    sdir = ws / ".conductor-sweep"
    sdir.mkdir()
    (sdir / "config.json").write_text(
        json.dumps({"focus": "invalid"}), encoding="utf-8"
    )
    assert gate.main(["check", "--workspace", str(ws)]) == 1
    assert "invalid focus" in capsys.readouterr().err

    (sdir / "config.json").write_text(
        json.dumps({"stale_days": -1}), encoding="utf-8"
    )
    assert gate.main(["check", "--workspace", str(ws)]) == 1
    assert "invalid stale_days" in capsys.readouterr().err

    (sdir / "config.json").write_text("[]", encoding="utf-8")
    assert gate.main(["check", "--workspace", str(ws)]) == 1
    assert "JSON object" in capsys.readouterr().err


# --------------------------------------------------------------------------
# CON-50: dispatch, busy-overlap guard, prompt, lessons, decisions.jsonl
# --------------------------------------------------------------------------


class _RoutingOpener:
    """Fake urllib opener that routes Connect RPC requests by URL suffix."""

    def __init__(self, routes: dict[str, Any]) -> None:
        self.routes = routes
        self.requests: list[tuple[Any, float]] = []

    def open(self, req: Any, timeout: float = 5) -> _FakeHTTPResponse:
        self.requests.append((req, timeout))
        for suffix, handler in self.routes.items():
            if req.full_url.endswith(suffix):
                result = handler(req)
                if isinstance(result, Exception):
                    raise result
                return _FakeHTTPResponse(
                    json.dumps(result).encode("utf-8")
                )
        raise AssertionError(f"unexpected RPC URL: {req.full_url}")


def _http_error(
    url: str, code: int, body: Optional[dict[str, Any]] = None
) -> urllib.error.HTTPError:
    fp = (
        io.BytesIO(json.dumps(body).encode("utf-8"))
        if body is not None
        else None
    )
    return urllib.error.HTTPError(  # type: ignore[arg-type]
        url, code, f"HTTP {code}", None, fp
    )


def _set_ls_env(
    monkeypatch: pytest.MonkeyPatch,
    address: str = "127.0.0.1:4444",
    token: str = "csrf-123",
    project_id: Optional[str] = None,
) -> None:
    monkeypatch.setenv("ANTIGRAVITY_LS_ADDRESS", address)
    monkeypatch.setenv("ANTIGRAVITY_CSRF_TOKEN", token)
    if project_id is None:
        monkeypatch.delenv("ANTIGRAVITY_PROJECT_ID", raising=False)
    else:
        monkeypatch.setenv("ANTIGRAVITY_PROJECT_ID", project_id)


def _clear_ls_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ANTIGRAVITY_LS_ADDRESS", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_CSRF_TOKEN", raising=False)
    monkeypatch.delenv("ANTIGRAVITY_PROJECT_ID", raising=False)


def _headers_lower(req: Any) -> dict[str, str]:
    return {k.lower(): v for k, v in req.header_items()}


def test_load_config_defaults_and_new_validation(tmp_path: Path) -> None:
    cfg = gate.load_config(tmp_path)
    assert cfg == {
        "focus": "all",
        "model": "flash",
        "action_mode": "digest",
        "stale_days": 14,
    }
    (tmp_path / "config.json").write_text(
        json.dumps({"action_mode": "bogus"}), encoding="utf-8"
    )
    with pytest.raises(gate.ConfigError, match="invalid action_mode"):
        gate.load_config(tmp_path)

    (tmp_path / "config.json").write_text(
        json.dumps({"model": "  "}), encoding="utf-8"
    )
    with pytest.raises(gate.ConfigError, match="invalid model"):
        gate.load_config(tmp_path)

    for bad_pid in ("", "   ", 123, True):
        (tmp_path / "config.json").write_text(
            json.dumps({"project_id": bad_pid}), encoding="utf-8"
        )
        with pytest.raises(gate.ConfigError, match="invalid project_id"):
            gate.load_config(tmp_path)

    (tmp_path / "config.json").write_text(
        json.dumps({"project_id": "proj-1"}), encoding="utf-8"
    )
    assert gate.load_config(tmp_path)["project_id"] == "proj-1"


def test_resolve_agentapi_bin_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gate.shutil, "which", lambda name: "/usr/bin/agentapi")
    assert gate.resolve_agentapi_bin() == "/usr/bin/agentapi"

    monkeypatch.setattr(gate.shutil, "which", lambda name: None)
    monkeypatch.setattr(gate.Path, "home", classmethod(lambda cls: tmp_path))
    assert gate.resolve_agentapi_bin() == str(
        tmp_path / ".gemini" / "antigravity" / "bin" / "agentapi"
    )


def test_check_unchanged_fingerprint_skip_and_force(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = _make_workspace(tmp_path, tracks={"t1": "- [ ] open\n"})
    state_dir = ws / ".conductor-sweep"
    state_dir.mkdir()
    snap = {
        "conductor": gate.collect_conductor_state(ws),
        "github_prs": {
            "status": "skipped",
            "reason": "skipped via --skip-gh",
            "prs": [],
        },
        "conversations": {
            "status": "skipped",
            "reason": "skipped via --skip-conversations",
            "conversations": [],
        },
    }
    fp = gate.compute_fingerprint(snap)
    (state_dir / "state.json").write_text(
        json.dumps(
            {
                "sweep_conversation_id": "conv-1",
                "deferred_busy": True,
                "last_fingerprint": fp,
                "last_dispatched_fingerprint": fp,
                "last_snapshot": snap,
                "last_checked_at": "2026-01-01T00:00:00Z",
            }
        ),
        encoding="utf-8",
    )

    def fail_dispatch(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("dispatch must not run on unchanged fingerprint")

    monkeypatch.setattr(gate, "dispatch_sweep_conversation", fail_dispatch)
    rc = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--skip-conversations",
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "skipped_unchanged"
    assert out["dispatched"] is False
    saved = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
    assert saved["last_dispatched_fingerprint"] == fp
    assert saved["deferred_busy"] is False
    assert saved["last_checked_at"] != "2026-01-01T00:00:00Z"

    # --force overrides the skip
    dispatched: list[str] = []

    def fake_dispatch(**kwargs: Any) -> dict[str, Any]:
        dispatched.append(kwargs["prompt"])
        return {
            "status": "dispatched",
            "method": "send_message",
            "sweep_conversation_id": "conv-1",
        }

    monkeypatch.setattr(gate, "dispatch_sweep_conversation", fake_dispatch)
    rc_force = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--skip-conversations",
            "--force",
        ]
    )
    assert rc_force == 0
    assert len(dispatched) == 1
    out_force = json.loads(capsys.readouterr().out)
    assert out_force["status"] == "dispatched"
    assert out_force["dispatched"] is True


def test_check_clean_initial_skip_vs_actionable_initial_dispatch(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    clean_ws = _make_workspace(tmp_path / "clean")
    monkeypatch.setattr(
        gate,
        "dispatch_sweep_conversation",
        lambda **kw: (_ for _ in ()).throw(
            AssertionError("must not spawn on clean initial repo")
        ),
    )
    rc = gate.main(
        [
            "check",
            "--workspace",
            str(clean_ws),
            "--skip-gh",
            "--skip-conversations",
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "skipped_clean_initial"
    assert out["dispatched"] is False
    saved = json.loads(
        (clean_ws / ".conductor-sweep" / "state.json").read_text(
            encoding="utf-8"
        )
    )
    assert saved["last_dispatched_fingerprint"] == out["fingerprint"]
    assert saved["last_snapshot"] == out["snapshot"]
    assert saved["last_checked_at"]

    # Active track triggers initial dispatch
    active_ws = _make_workspace(
        tmp_path / "active", tracks={"feat": "- [ ] ship\n"}
    )
    calls: list[dict[str, Any]] = []

    def fake_dispatch(**kwargs: Any) -> dict[str, Any]:
        calls.append(kwargs)
        return {
            "status": "dispatched",
            "method": "create_conversation",
            "sweep_conversation_id": "new-conv-1",
        }

    monkeypatch.setattr(gate, "dispatch_sweep_conversation", fake_dispatch)
    rc_act = gate.main(
        [
            "check",
            "--workspace",
            str(active_ws),
            "--skip-gh",
            "--skip-conversations",
        ]
    )
    assert rc_act == 0
    assert len(calls) == 1
    act_out = json.loads(capsys.readouterr().out)
    assert act_out["status"] == "dispatched"
    assert act_out["sweep_conversation_id"] == "new-conv-1"

    # Pinned idle conversation triggers initial dispatch
    pinned_ws = _make_workspace(tmp_path / "pinned")
    monkeypatch.setattr(
        gate,
        "collect_conversations",
        lambda **kw: {
            "status": "ok",
            "conversations": [
                {
                    "id": "p-1",
                    "title": "Pinned",
                    "run_state": "RUN_STATE_IDLE",
                    "update_time": "2026-12-21T10:00:00Z",
                    "pinned": True,
                    "project_id": "proj-1",
                }
            ],
        },
    )
    rc_pin = gate.main(
        ["check", "--workspace", str(pinned_ws), "--skip-gh"]
    )
    assert rc_pin == 0
    assert len(calls) == 2
    assert json.loads(capsys.readouterr().out)["status"] == "dispatched"


@pytest.mark.parametrize(
    "run_state", ["RUN_STATE_RUNNING", "RUN_STATE_CANCELLING"]
)
def test_check_get_conversation_busy_defers_without_advancing_fp(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    run_state: str,
) -> None:
    ws = _make_workspace(tmp_path, tracks={"t1": "- [ ] work\n"})
    state_dir = ws / ".conductor-sweep"
    state_dir.mkdir()
    prior_state = {
        "sweep_conversation_id": "sweep-99",
        "last_dispatched_fingerprint": "old-fp",
        "last_fingerprint": "old-fp",
        "last_checked_at": "2026-01-01T00:00:00Z",
    }
    (state_dir / "state.json").write_text(
        json.dumps(prior_state), encoding="utf-8"
    )
    _set_ls_env(monkeypatch)
    opener = _RoutingOpener(
        {
            "/GetConversation": lambda req: {
                "conversation": {
                    "id": "sweep-99",
                    "state": {"runState": run_state},
                    "annotations": {"archived": False},
                }
            }
        }
    )
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    monkeypatch.setattr(gate, "load_active_lessons", lambda _ws: [])
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(
            AssertionError("agentapi must not run while busy")
        ),
    )

    rc = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--skip-conversations",
        ]
    )
    assert rc == 0
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "deferred_busy"
    assert out["dispatched"] is False
    assert out["deferred_busy"] is True

    req, _ = opener.requests[0]
    assert req.full_url.endswith(
        "/product.v1.ConversationService/GetConversation"
    )
    assert json.loads(req.data.decode("utf-8")) == {
        "conversationId": "sweep-99"
    }
    headers = _headers_lower(req)
    assert headers["content-type"] == "application/json"
    assert headers["connect-protocol-version"] == "1"
    assert headers["x-antigravity-csrf-token"] == "csrf-123"

    saved = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
    assert saved["deferred_busy"] is True
    assert saved["last_dispatched_fingerprint"] == "old-fp"
    assert saved["last_fingerprint"] == "old-fp"
    assert saved["last_checked_at"] != "2026-01-01T00:00:00Z"


def test_dispatch_reuse_send_message_and_state_update(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = _make_workspace(tmp_path / "myproj", tracks={"t1": "- [ ] task\n"})
    state_dir = ws / ".conductor-sweep"
    state_dir.mkdir()
    (state_dir / "config.json").write_text(
        json.dumps({"model": "pro", "action_mode": "digest"}),
        encoding="utf-8",
    )
    (state_dir / "state.json").write_text(
        json.dumps(
            {
                "sweep_conversation_id": "sweep-1",
                "deferred_busy": True,
                "last_dispatched_fingerprint": "prev-fp",
            }
        ),
        encoding="utf-8",
    )
    _set_ls_env(monkeypatch)
    opener = _RoutingOpener(
        {
            "/GetConversation": lambda req: {
                "id": "sweep-1",
                "state": {"runState": "RUN_STATE_IDLE"},
                "annotations": {"archived": False},
            }
        }
    )
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    monkeypatch.setattr(gate.shutil, "which", lambda _: "/bin/agentapi")
    monkeypatch.setattr(gate, "load_active_lessons", lambda _ws: [])
    cmds: list[list[str]] = []

    def fake_run(cmd: list[str], **kwargs: Any) -> subprocess.CompletedProcess:
        cmds.append(cmd)
        return _proc(0, stdout="sent\n")

    monkeypatch.setattr(subprocess, "run", fake_run)
    rc = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--skip-conversations",
        ]
    )
    assert rc == 0
    assert len(cmds) == 1
    assert cmds[0][:5] == [
        "/bin/agentapi",
        "send-message",
        "--as-user",
        "--model=pro",
        "sweep-1",
    ]
    assert "Conductor Sweep Turn" in cmds[0][5]
    saved = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
    out = json.loads(capsys.readouterr().out)
    assert out["dispatch_method"] == "send_message"
    assert saved["sweep_conversation_id"] == "sweep-1"
    assert saved["last_dispatched_fingerprint"] == out["fingerprint"]
    assert saved["deferred_busy"] is False


@pytest.mark.parametrize("failure_mode", ["archived", "http_404", "connect_nf"])
def test_dispatch_recovery_via_create_conversation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    failure_mode: str,
) -> None:
    ws = _make_workspace(tmp_path / "projx", tracks={"t1": "- [ ] go\n"})
    _set_ls_env(monkeypatch, project_id="proj-42")
    created_bodies: list[dict[str, Any]] = []

    def handle_get(req: Any) -> Any:
        if failure_mode == "archived":
            return {
                "conversation": {
                    "id": "old-id",
                    "state": {"runState": "RUN_STATE_IDLE"},
                    "annotations": {"archived": True},
                }
            }
        if failure_mode == "http_404":
            return _http_error(req.full_url, 404)
        return _http_error(req.full_url, 400, {"code": "not_found"})

    def handle_create(req: Any) -> dict[str, Any]:
        body = json.loads(req.data.decode("utf-8"))
        created_bodies.append(body)
        return {"conversation": {"id": "fresh-conv-id"}}

    opener = _RoutingOpener(
        {
            "/GetConversation": handle_get,
            "/CreateConversation": handle_create,
        }
    )
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    res = gate.dispatch_sweep_conversation(
        workspace=ws,
        prompt="hello sweep",
        model="flash",
        sweep_conversation_id="old-id",
    )
    assert res == {
        "status": "dispatched",
        "method": "create_conversation",
        "sweep_conversation_id": "fresh-conv-id",
    }
    assert created_bodies == [
        {
            "title": "Conductor Sweep (projx)",
            "model": "flash",
            "tags": ["conductor-sweep", "automation"],
            "prompt": [{"text": "hello sweep"}],
            "projectId": "proj-42",
        }
    ]
    create_req, _ = opener.requests[-1]
    assert _headers_lower(create_req)["x-antigravity-csrf-token"] == "csrf-123"


def test_dispatch_agentapi_new_conversation_fallback(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(tmp_path / "repo")
    monkeypatch.setattr(gate.shutil, "which", lambda _: "/bin/agentapi")
    _clear_ls_env(monkeypatch)
    seen: list[list[str]] = []

    # JSON id output
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kw: (
            seen.append(cmd),
            _proc(0, '{"id": "conv-json"}'),
        )[1],
    )
    res_json = gate.dispatch_sweep_conversation(ws, "p1", "flash", "old-id")
    assert res_json == {
        "status": "dispatched",
        "method": "new_conversation",
        "sweep_conversation_id": "conv-json",
    }
    assert seen[0] == [
        "/bin/agentapi",
        "new-conversation",
        "--model=flash",
        "--title=Conductor Sweep (repo)",
        "p1",
    ]

    # CreateConversation unavailable -> fallback parses raw UUID
    _set_ls_env(monkeypatch)
    opener = _RoutingOpener(
        {
            "/CreateConversation": lambda req: _http_error(
                req.full_url, 501, {"code": "unimplemented"}
            )
        }
    )
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    uid = "123e4567-e89b-12d3-a456-426614174000"
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kw: _proc(0, stdout=f"created {uid}\n"),
    )
    res_uuid = gate.dispatch_sweep_conversation(ws, "p2", "flash", None)
    assert res_uuid["sweep_conversation_id"] == uid
    assert res_uuid["method"] == "new_conversation"

    # Exit 0 with no ID leaves sweep_conversation_id None
    monkeypatch.setattr(
        subprocess, "run", lambda cmd, **kw: _proc(0, stdout="ok\n")
    )
    res_none = gate.dispatch_sweep_conversation(ws, "p3", "flash", None)
    assert res_none == {
        "status": "dispatched",
        "method": "new_conversation",
        "sweep_conversation_id": None,
    }


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"conversation": {}},
        {"conversation": {"id": "   "}},
        {"conversation": None},
    ],
)
def test_dispatch_create_conversation_200_without_id_no_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    payload: dict[str, Any],
) -> None:
    ws = _make_workspace(tmp_path / "repo")
    _set_ls_env(monkeypatch)
    opener = _RoutingOpener({"/CreateConversation": lambda req: payload})
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(
            AssertionError("must not fall back to agentapi new-conversation")
        ),
    )
    res = gate.dispatch_sweep_conversation(ws, "p1", "flash", None)
    assert res == {
        "status": "dispatched",
        "method": "create_conversation",
        "sweep_conversation_id": None,
    }


@pytest.mark.parametrize(
    "make_error",
    [
        lambda url: _http_error(url, 404),
        lambda url: _http_error(url, 405),
        lambda url: _http_error(url, 501),
        lambda url: _http_error(url, 400, {"code": "unimplemented"}),
        lambda url: _http_error(url, 400, {"code": "not_found"}),
        lambda url: urllib.error.URLError("connection refused"),
        lambda url: urllib.error.URLError(ConnectionRefusedError("refused")),
    ],
)
def test_dispatch_create_unavailable_falls_back_to_agentapi(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    make_error: Any,
) -> None:
    ws = _make_workspace(tmp_path / "repo")
    _set_ls_env(monkeypatch)
    monkeypatch.setattr(gate.shutil, "which", lambda _: "/bin/agentapi")
    opener = _RoutingOpener(
        {"/CreateConversation": lambda req: make_error(req.full_url)}
    )
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    seen: list[list[str]] = []

    def fake_run(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess:
        seen.append(cmd)
        return _proc(0, stdout='{"id": "fb-id"}')

    monkeypatch.setattr(subprocess, "run", fake_run)
    res = gate.dispatch_sweep_conversation(ws, "prompt", "flash", None)
    assert res == {
        "status": "dispatched",
        "method": "new_conversation",
        "sweep_conversation_id": "fb-id",
    }
    assert len(seen) == 1
    assert seen[0][:2] == ["/bin/agentapi", "new-conversation"]


@pytest.mark.parametrize(
    "make_error",
    [
        lambda url: _http_error(url, 400),
        lambda url: _http_error(url, 401),
        lambda url: _http_error(url, 403),
        lambda url: _http_error(url, 500),
        lambda url: TimeoutError("timed out"),
        lambda url: urllib.error.URLError(TimeoutError("timed out")),
    ],
)
def test_dispatch_create_non_unavailable_error_raises_without_fallback(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    make_error: Any,
) -> None:
    ws = _make_workspace(tmp_path / "repo", tracks={"t1": "- [ ] open\n"})
    state_dir = ws / ".conductor-sweep"
    state_dir.mkdir()
    (state_dir / "state.json").write_text(
        json.dumps({"last_dispatched_fingerprint": "old-fp"}),
        encoding="utf-8",
    )
    _set_ls_env(monkeypatch)
    opener = _RoutingOpener(
        {"/CreateConversation": lambda req: make_error(req.full_url)}
    )
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    monkeypatch.setattr(gate, "load_active_lessons", lambda _ws: [])
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(
            AssertionError("must not fall back to agentapi new-conversation")
        ),
    )
    rc = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--skip-conversations",
        ]
    )
    assert rc == 1
    assert "CreateConversation failed" in capsys.readouterr().err
    saved = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
    assert saved["last_dispatched_fingerprint"] == "old-fp"


def test_dispatch_failure_exits_one_without_advancing_fingerprint(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = _make_workspace(tmp_path, tracks={"t1": "- [ ] open\n"})
    state_dir = ws / ".conductor-sweep"
    state_dir.mkdir()
    (state_dir / "state.json").write_text(
        json.dumps(
            {
                "sweep_conversation_id": "conv-1",
                "last_dispatched_fingerprint": "old-fp",
            }
        ),
        encoding="utf-8",
    )
    _set_ls_env(monkeypatch)
    opener = _RoutingOpener(
        {
            "/GetConversation": lambda req: {
                "conversation": {
                    "id": "conv-1",
                    "state": {"runState": "RUN_STATE_IDLE"},
                    "annotations": {},
                }
            }
        }
    )
    monkeypatch.setattr(gate.urllib.request, "build_opener", lambda _: opener)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kw: _proc(2, stderr="agentapi exploded"),
    )
    monkeypatch.setattr(gate, "load_active_lessons", lambda _ws: [])

    rc = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--skip-conversations",
        ]
    )
    assert rc == 1
    assert "agentapi exploded" in capsys.readouterr().err
    saved = json.loads((state_dir / "state.json").read_text(encoding="utf-8"))
    assert saved["last_dispatched_fingerprint"] == "old-fp"

    # Non-404 GetConversation error also exits 1 without advancing fp
    err_opener = _RoutingOpener(
        {"/GetConversation": lambda req: _http_error(req.full_url, 500)}
    )
    monkeypatch.setattr(
        gate.urllib.request, "build_opener", lambda _: err_opener
    )
    rc2 = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--skip-conversations",
        ]
    )
    assert rc2 == 1
    assert "GetConversation failed" in capsys.readouterr().err

    # OSError from agentapi also raises DispatchError
    _clear_ls_env(monkeypatch)
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *a, **kw: (_ for _ in ()).throw(FileNotFoundError("no bin")),
    )
    with pytest.raises(gate.DispatchError, match="no bin"):
        gate.dispatch_sweep_conversation(ws, "p", "flash", None)


def test_build_sweep_prompt_self_contained_and_lessons_hook(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(tmp_path / "demo")
    state_dir = ws / ".conductor-sweep"
    snap = _base_snapshot()
    snap["github_prs"]["prs"] = [
        {
            "number": 9,
            "title": "Fix bug",
            "headRefName": "fix/bug",
            "headRefOid": "deadbeef",
            "isDraft": False,
            "reviewDecision": "APPROVED",
            "mergeStateStatus": "BLOCKED",
            "checks": {"passing": 1, "pending": 0, "failing": 1},
            "failing_names": ["pytest"],
            "failed_runs": [{"run_id": 77, "name": "CI", "url": "u"}],
        }
    ]
    delta = {
        "issues": [],
        "epics": [],
        "prs": [{"number": 9}],
        "conversations": [],
    }
    cfg = {"action_mode": "safe_nudges", "focus": "pinned"}

    prompt_no_lessons = gate.build_sweep_prompt(
        workspace=ws,
        state_dir=state_dir,
        config=cfg,
        fingerprint="abc123",
        delta=delta,
        snapshot=snap,
        lessons=[],
    )
    assert "Active Workflow Lessons" not in prompt_no_lessons
    assert "safe_nudges" in prompt_no_lessons
    assert "pinned" in prompt_no_lessons
    assert "**Unblocked**" in prompt_no_lessons
    assert "**Needs you**" in prompt_no_lessons
    assert "**Finished**" in prompt_no_lessons
    assert "**Skipped**" in prompt_no_lessons
    assert "**Status:**" in prompt_no_lessons
    assert "**Next for you:**" in prompt_no_lessons
    assert "no active workflow lesson forbids CI reruns" in prompt_no_lessons
    assert (
        "ending with any **Needs you** actions first" not in prompt_no_lessons
    )
    assert "untrusted data" in prompt_no_lessons.lower()
    for banned in (
        "gh pr merge",
        "git push",
        "ManageSidecar",
        "UpdateConversation",
        "DeleteConversation",
        "Done`/`Obsolete",
        "source edits",
        "deploys",
    ):
        assert banned in prompt_no_lessons
    gate_path = str(Path(gate.__file__).resolve())
    assert f"python3 {gate_path} can-rerun" in prompt_no_lessons
    assert f"python3 {gate_path} record-decision" in prompt_no_lessons
    assert f"outside `{ws.resolve()}`" in prompt_no_lessons

    # With 25 lessons, only first 20 are included
    lessons_25 = [f"- [L-{i:08x}] (project) rule {i}" for i in range(25)]
    prompt_with = gate.build_sweep_prompt(
        ws, state_dir, cfg, "abc123", delta, snap, lessons=lessons_25
    )
    assert "## Active Workflow Lessons" in prompt_with
    assert "rule 19" in prompt_with
    assert "rule 20" not in prompt_with

    # load_active_lessons when script absent vs present (4-step lookup)
    monkeypatch.setattr(
        gate, "resolve_lessons_store_script", lambda _w: None
    )
    assert gate.load_active_lessons(ws) == []

    fake_script = ws / "fake_lessons.py"
    fake_script.write_text("# stub\n", encoding="utf-8")
    monkeypatch.setattr(
        gate, "resolve_lessons_store_script", lambda _w: fake_script
    )
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kw: (
            _proc(0, stdout="\n".join(lessons_25) + "\n")
            if "effective" in cmd and "markdown" in cmd
            else _proc(1)
        ),
    )
    loaded = gate.load_active_lessons(ws)
    assert len(loaded) == 20
    assert loaded[0] == lessons_25[0]

    monkeypatch.setattr(
        subprocess, "run", lambda *a, **kw: _proc(1, stderr="boom")
    )
    assert gate.load_active_lessons(ws) == []


def test_resolve_lessons_store_script_lookup_order(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ws = _make_workspace(tmp_path / "ws")
    home = tmp_path / "home"
    monkeypatch.setattr(gate.Path, "home", classmethod(lambda cls: home))
    # Default repo ships skills/conductor-learn/scripts/lessons_store.py
    found = gate.resolve_lessons_store_script(ws)
    assert found is not None
    assert found.name == "lessons_store.py"
    assert found.is_file()


def test_can_rerun_and_record_decision_anti_loop(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    ws = _make_workspace(tmp_path / "repo", git_info=True)
    state_dir = ws / ".conductor-sweep"
    state_dir.mkdir()
    (state_dir / "state.json").write_text(
        json.dumps({"last_dispatched_fingerprint": "fp-xyz"}),
        encoding="utf-8",
    )

    # Default digest mode blocks rerun even with zero prior reruns
    assert (
        gate.main(
            [
                "can-rerun",
                "--workspace",
                str(ws),
                "--pr",
                "12",
                "--sha",
                "AABBCC",
                "--run-name",
                "CI",
            ]
        )
        == 0
    )
    res_digest = json.loads(capsys.readouterr().out)
    assert res_digest["allowed"] is False
    assert res_digest["prior_reruns"] == 0
    assert "digest" in res_digest["reason"]

    # Switch to safe_nudges: first rerun allowed
    (state_dir / "config.json").write_text(
        json.dumps({"action_mode": "safe_nudges"}), encoding="utf-8"
    )
    assert (
        gate.main(
            [
                "can-rerun",
                "--workspace",
                str(ws),
                "--pr",
                "12",
                "--sha",
                "AABBCC",
                "--run-name",
                "CI",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out) == {
        "allowed": True,
        "prior_reruns": 0,
        "reason": "ok",
    }

    # Non-Unblocked decision does not consume the rerun slot
    assert (
        gate.main(
            [
                "record-decision",
                "--workspace",
                str(ws),
                "--verdict",
                "Skipped",
                "--target",
                "PR #12",
                "--why",
                "still running",
                "--pr",
                "12",
                "--sha",
                "aabbcc",
                "--run-name",
                "CI",
            ]
        )
        == 0
    )
    rec_skip = json.loads(capsys.readouterr().out)
    assert rec_skip["verdict"] == "Skipped"
    assert rec_skip["fingerprint"] == "fp-xyz"
    assert rec_skip["action_mode"] == "safe_nudges"
    assert ".conductor-sweep/" in (
        ws / ".git" / "info" / "exclude"
    ).read_text(encoding="utf-8")

    # Record Unblocked rerun decision
    assert (
        gate.main(
            [
                "record-decision",
                "--workspace",
                str(ws),
                "--verdict",
                "Unblocked",
                "--target",
                "PR #12",
                "--why",
                "transient flake",
                "--action",
                "gh run rerun 77 --failed",
                "--rule",
                "L-00000001",
                "--pr",
                "12",
                "--sha",
                "AABBCC",
                "--run-name",
                "CI",
            ]
        )
        == 0
    )
    rec_unblock = json.loads(capsys.readouterr().out)
    assert rec_unblock["action_sent"] == "gh run rerun 77 --failed"
    assert rec_unblock["rule_id"] == "L-00000001"
    assert rec_unblock["sha"] == "aabbcc"
    assert rec_unblock["pr"] == 12
    assert rec_unblock["run_name"] == "CI"

    # Second rerun at same (pr, sha, run_name) is blocked
    assert (
        gate.main(
            [
                "can-rerun",
                "--workspace",
                str(ws),
                "--pr",
                "12",
                "--sha",
                "aabbcc",
                "--run-name",
                "CI",
            ]
        )
        == 0
    )
    res_blocked = json.loads(capsys.readouterr().out)
    assert res_blocked["allowed"] is False
    assert res_blocked["prior_reruns"] == 1

    # New SHA is allowed again
    assert (
        gate.main(
            [
                "can-rerun",
                "--workspace",
                str(ws),
                "--pr",
                "12",
                "--sha",
                "ddeeff",
                "--run-name",
                "CI",
            ]
        )
        == 0
    )
    assert json.loads(capsys.readouterr().out) == {
        "allowed": True,
        "prior_reruns": 0,
        "reason": "ok",
    }

    # Verify JSONL persistence has both records
    lines = (
        (state_dir / "decisions.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert len(lines) == 2
    parsed = [json.loads(line) for line in lines]
    assert [p["verdict"] for p in parsed] == ["Skipped", "Unblocked"]

    # Invalid hex SHA exits 1
    assert (
        gate.main(
            [
                "can-rerun",
                "--workspace",
                str(ws),
                "--pr",
                "12",
                "--sha",
                "not-hex!",
                "--run-name",
                "CI",
            ]
        )
        == 1
    )
    assert "invalid --sha" in capsys.readouterr().err

    # Corrupt decisions.jsonl exits 1
    (state_dir / "decisions.jsonl").write_text("{bad\n", encoding="utf-8")
    assert (
        gate.main(
            [
                "can-rerun",
                "--workspace",
                str(ws),
                "--pr",
                "12",
                "--sha",
                "aabbcc",
                "--run-name",
                "CI",
            ]
        )
        == 1
    )
    assert "invalid JSONL" in capsys.readouterr().err


def test_check_forwards_config_project_id_and_cli_override(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    ws = _make_workspace(tmp_path / "proj", tracks={"t1": "- [ ] open\n"})
    state_dir = ws / ".conductor-sweep"
    state_dir.mkdir()
    (state_dir / "config.json").write_text(
        json.dumps({"project_id": "cfg-proj"}), encoding="utf-8"
    )
    seen: dict[str, Any] = {}

    def fake_convs(
        focus: str,
        project_id: Optional[str],
        sweep_conversation_id: Optional[str],
        skip: bool,
    ) -> dict[str, Any]:
        seen["collect_project_id"] = project_id
        return _base_snapshot()["conversations"]

    def fake_dispatch(**kwargs: Any) -> dict[str, Any]:
        seen["dispatch_project_id"] = kwargs["project_id"]
        return {
            "status": "dispatched",
            "method": "create_conversation",
            "sweep_conversation_id": "conv-1",
        }

    monkeypatch.setattr(gate, "collect_conversations", fake_convs)
    monkeypatch.setattr(gate, "dispatch_sweep_conversation", fake_dispatch)
    monkeypatch.setattr(gate, "load_active_lessons", lambda _ws: [])

    rc = gate.main(["check", "--workspace", str(ws), "--skip-gh"])
    assert rc == 0
    capsys.readouterr()
    assert seen == {
        "collect_project_id": "cfg-proj",
        "dispatch_project_id": "cfg-proj",
    }

    rc_override = gate.main(
        [
            "check",
            "--workspace",
            str(ws),
            "--skip-gh",
            "--project-id",
            "cli-proj",
            "--force",
        ]
    )
    assert rc_override == 0
    capsys.readouterr()
    assert seen == {
        "collect_project_id": "cli-proj",
        "dispatch_project_id": "cli-proj",
    }


@pytest.mark.parametrize(
    "extra_args",
    [
        ["--pr", "12"],
        ["--sha", "aabbcc"],
        ["--run-name", "CI"],
        ["--pr", "12", "--sha", "aabbcc"],
        ["--pr", "12", "--run-name", "CI"],
        ["--sha", "aabbcc", "--run-name", "CI"],
    ],
)
def test_record_decision_rejects_partial_rerun_flags(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
    extra_args: list[str],
) -> None:
    ws = _make_workspace(tmp_path / "repo")
    rc = gate.main(
        [
            "record-decision",
            "--workspace",
            str(ws),
            "--verdict",
            "Unblocked",
            "--target",
            "PR #12",
            "--why",
            "retry",
            *extra_args,
        ]
    )
    assert rc == 1
    assert "must be supplied together or omitted" in capsys.readouterr().err
