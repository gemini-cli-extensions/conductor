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
