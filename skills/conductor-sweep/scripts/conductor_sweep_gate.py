#!/usr/bin/env python3
"""Read-only workspace signal gate for Conductor Sweep.

Collects normalized state from Conductor (local ``plan.md``, ``.epic/*.md``,
and ``conductor_reconcile.py``), open GitHub PRs and failing workflow runs,
and Antigravity ``ConversationService/ListConversations``. Computes a
jitter-free SHA-256 semantic fingerprint, actionability verdict, and delta
against ``state.json``.

Usage:
  python3 skills/conductor-sweep/scripts/conductor_sweep_gate.py check \
      --workspace . [--dry-run]

Exit codes:
  0  completed (including ``missing_credentials`` or unavailable collectors)
  1  invalid CLI arguments, missing ``conductor/``, or invalid setup config

Python 3 standard library only.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import http.client
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any, Callable, NoReturn, Optional

EXIT_OK = 0
EXIT_FAILURE = 1

DEFAULT_FOCUS = "all"
DEFAULT_STALE_DAYS = 14
DEFAULT_LIMIT = 30
VALID_FOCUS = ("all", "pinned")

STATE_DIR_NAME = ".conductor-sweep"
GIT_EXCLUDE_ENTRY = ".conductor-sweep/"
CONFIG_FILE = "config.json"
STATE_FILE = "state.json"

LIST_CONVERSATIONS_PATH = (
    "/product.v1.ConversationService/ListConversations"
)
LS_TIMEOUT_SECONDS = 5
GH_TIMEOUT_SECONDS = 30
CONVERSATIONS_PAGE_SIZE = 50
SWEEP_TAG = "conductor-sweep"

RUN_STATE_IDLE = "RUN_STATE_IDLE"
RUN_STATE_RUNNING = "RUN_STATE_RUNNING"
RUN_STATE_CANCELLING = "RUN_STATE_CANCELLING"
_ACTIVE_RUN_STATES = frozenset((RUN_STATE_RUNNING, RUN_STATE_CANCELLING))

CONDUCTOR_LIST_KEYS = (
    "in_progress",
    "in_review",
    "blocked",
    "reconcile_candidates",
    "merged_but_active",
    "done_with_open_plan",
    "finished_track_not_archived",
    "stale_in_progress",
    "in_progress_without_track",
    "epics_without_track",
    "track_without_issue",
)

_FATAL_RECONCILE_ERRORS = (
    "both conductor/linear.md and conductor/github.md exist",
    "invalid Done policy",
    "Team id missing",
    "cannot read ",
)

_EPIC_FIELD_RE = re.compile(
    r"^\s*(?:-\s*)?(?:\*\*)?Epic (status|track):(?:\*\*)?\s*"
    r"`?([^`\n]+?)`?\s*$",
    re.IGNORECASE | re.MULTILINE,
)
_OPEN_TASK_RE = re.compile(r"^\s*- \[( |~)\]")
_DONE_TASK_RE = re.compile(r"^\s*- \[x\]")
_PASSING_CONCLUSIONS = frozenset(("SUCCESS", "NEUTRAL", "SKIPPED"))

_GH_PR_FIELDS = (
    "number,title,url,headRefName,headRefOid,isDraft,reviewDecision,"
    "mergeStateStatus,statusCheckRollup,updatedAt"
)
_GH_RUN_FIELDS = "databaseId,name,workflowName,conclusion,url"
_READ_ERRORS = (OSError, UnicodeDecodeError)


class ConfigError(RuntimeError):
    """Invalid workspace, CLI, or tracker setup configuration (exit 1)."""


class _Parser(argparse.ArgumentParser):
    """ArgumentParser that exits 1 on usage errors."""

    def error(self, message: str) -> NoReturn:
        """Prints usage and error message to stderr, then exits 1.

        Args:
            message: The argparse error description.
        """
        self.print_usage(sys.stderr)
        self.exit(EXIT_FAILURE, f"{self.prog}: error: {message}\n")


def _int_at_least(minimum: int) -> Callable[[str], int]:
    """Builds an argparse converter for integers >= ``minimum``.

    Args:
        minimum: Smallest accepted integer value.

    Returns:
        Converter callable suitable for ``argparse.add_argument(type=...)``.
    """

    def convert(text: str) -> int:
        """Parses and range-checks an integer CLI argument.

        Args:
            text: Raw CLI argument text.

        Returns:
            Parsed integer >= ``minimum``.

        Raises:
            argparse.ArgumentTypeError: If invalid or below ``minimum``.
        """
        try:
            value = int(text)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(
                f"not an integer: {text!r}"
            ) from exc
        if value < minimum:
            raise argparse.ArgumentTypeError(f"must be >= {minimum}")
        return value

    return convert


def _utc_now_iso() -> str:
    """Returns the current UTC timestamp in ISO 8601 format.

    Returns:
        UTC timestamp string ending with ``Z``.
    """
    return (
        dt.datetime.now(dt.timezone.utc)
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _canonical_json(value: Any) -> str:
    """Serializes ``value`` deterministically for hashing and comparisons.

    Args:
        value: JSON-serializable object.

    Returns:
        Compact JSON string with sorted keys.
    """
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


# --------------------------------------------------------------------------
# State dir, config, and .git/info/exclude hygiene
# --------------------------------------------------------------------------


def ensure_git_exclude(workspace: Path) -> bool:
    """Ensures ``.conductor-sweep/`` is listed in ``.git/info/exclude``.

    Does nothing when ``<workspace>/.git/info`` is not a directory or when
    the entry is already present. Never edits tracked ``.gitignore``.

    Args:
        workspace: Project workspace root path.

    Returns:
        True if ``.git/info/exclude`` was updated, False otherwise.
    """
    git_info = workspace / ".git" / "info"
    if not git_info.is_dir():
        return False
    exclude_path = git_info / "exclude"
    existing = ""
    if exclude_path.is_file():
        try:
            existing = exclude_path.read_text(encoding="utf-8")
        except _READ_ERRORS:
            existing = ""
    lines = [line.strip() for line in existing.splitlines()]
    if GIT_EXCLUDE_ENTRY in lines:
        return False
    prefix = existing
    if prefix and not prefix.endswith("\n"):
        prefix += "\n"
    exclude_path.write_text(
        f"{prefix}{GIT_EXCLUDE_ENTRY}\n", encoding="utf-8"
    )
    return True


def atomic_write_json(path: Path, data: Any) -> None:
    """Atomically writes UTF-8 JSON via sibling temporary file and replace.

    Args:
        path: Target file path.
        data: JSON-serializable payload.

    Raises:
        OSError: If directory creation or writing fails.
    """
    payload = json.dumps(data, indent=2, sort_keys=True) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Optional[Path] = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except OSError:
        if tmp_path is not None:
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise


def _load_json_object(path: Path, label: str) -> dict[str, Any]:
    """Reads a JSON object file if it exists, else returns an empty dict.

    Args:
        path: Path to the JSON file.
        label: Friendly name for error messages.

    Returns:
        Parsed JSON object, or ``{}`` if missing.

    Raises:
        ConfigError: If the file cannot be read or is not a JSON object.
    """
    if not path.is_file():
        return {}
    try:
        raw = path.read_text(encoding="utf-8")
        data = json.loads(raw)
    except (*_READ_ERRORS, json.JSONDecodeError) as exc:
        raise ConfigError(f"cannot read {label} ({path}): {exc}") from exc
    if not isinstance(data, dict):
        raise ConfigError(f"{label} ({path}) must contain a JSON object")
    return data


def load_config(state_dir: Path) -> dict[str, Any]:
    """Loads ``config.json`` from ``state_dir`` if present.

    Args:
        state_dir: Sweep state directory.

    Returns:
        Parsed config dict, or ``{}`` if absent.

    Raises:
        ConfigError: If ``config.json`` exists but is malformed or invalid.
    """
    data = _load_json_object(state_dir / CONFIG_FILE, CONFIG_FILE)
    if "focus" in data and data["focus"] not in VALID_FOCUS:
        raise ConfigError(
            f"invalid focus in {CONFIG_FILE}: {data['focus']!r}"
        )
    if "stale_days" in data:
        stale = data["stale_days"]
        if isinstance(stale, bool) or not isinstance(stale, int) or stale < 0:
            raise ConfigError(
                f"invalid stale_days in {CONFIG_FILE}: {stale!r}"
            )
    return data


def load_state(state_dir: Path) -> dict[str, Any]:
    """Loads ``state.json`` from ``state_dir`` if present.

    Args:
        state_dir: Sweep state directory.

    Returns:
        Parsed state dict, or ``{}`` if absent.

    Raises:
        ConfigError: If ``state.json`` exists but is unreadable or invalid.
    """
    return _load_json_object(state_dir / STATE_FILE, STATE_FILE)


# --------------------------------------------------------------------------
# Collector 1: Conductor reconciler, plan.md, and .epic/*.md
# --------------------------------------------------------------------------


def resolve_reconcile_script(workspace: Path) -> Path:
    """Resolves ``conductor_reconcile.py`` in workspace or bundled assets.

    Args:
        workspace: Project root directory.

    Returns:
        Path to ``<workspace>/scripts/conductor_reconcile.py`` if present,
        otherwise the bundled script under ``conductor-setup/assets/scripts``.
    """
    local_script = workspace / "scripts" / "conductor_reconcile.py"
    if local_script.is_file():
        return local_script
    return (
        Path(__file__).resolve().parent
        / "../../conductor-setup/assets/scripts/conductor_reconcile.py"
    ).resolve()


def _scan_epics(workspace: Path) -> list[dict[str, Any]]:
    """Scans ``<workspace>/.epic/*.md`` for epic status and track fields.

    Args:
        workspace: Project root directory.

    Returns:
        Sorted list of ``{"file", "epic_status", "epic_track"}`` dicts.
    """
    epic_dir = workspace / ".epic"
    if not epic_dir.is_dir():
        return []
    ledgers: list[dict[str, Any]] = []
    for path in sorted(epic_dir.glob("*.md"), key=lambda p: p.name):
        if not path.is_file():
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except _READ_ERRORS:
            text = ""
        epic_status = ""
        epic_track: Optional[str] = None
        seen_status = False
        seen_track = False
        for match in _EPIC_FIELD_RE.finditer(text):
            kind = match.group(1).lower()
            value = match.group(2).strip()
            if kind == "status" and not seen_status:
                epic_status = value
                seen_status = True
            elif kind == "track" and not seen_track:
                epic_track = value or None
                seen_track = True
        ledgers.append(
            {
                "file": path.name,
                "epic_status": epic_status,
                "epic_track": epic_track,
            }
        )
    return ledgers


def _scan_tracks(workspace: Path) -> list[dict[str, Any]]:
    """Scans ``conductor/tracks/*/plan.md`` for open and done task counts.

    Ignores regular files inside ``tracks/`` (such as ``.gitkeep``) and
    ignores ``conductor/archive/``.

    Args:
        workspace: Project root directory.

    Returns:
        Sorted list of ``{"track_dir", "open_tasks", "done_tasks"}`` dicts.
    """
    tracks_dir = workspace / "conductor" / "tracks"
    if not tracks_dir.is_dir():
        return []
    items: list[dict[str, Any]] = []
    for plan_path in sorted(
        tracks_dir.glob("*/plan.md"), key=lambda p: p.parent.name
    ):
        if not plan_path.is_file():
            continue
        try:
            lines = plan_path.read_text(encoding="utf-8").splitlines()
        except _READ_ERRORS:
            lines = []
        open_tasks = sum(1 for line in lines if _OPEN_TASK_RE.match(line))
        done_tasks = sum(1 for line in lines if _DONE_TASK_RE.match(line))
        items.append(
            {
                "track_dir": plan_path.parent.name,
                "open_tasks": open_tasks,
                "done_tasks": done_tasks,
            }
        )
    return items


def _empty_conductor_lists() -> dict[str, list[dict[str, Any]]]:
    """Returns empty lists for every Conductor bucket and drift key.

    Returns:
        Mapping of each key in ``CONDUCTOR_LIST_KEYS`` to ``[]``.
    """
    return {key: [] for key in CONDUCTOR_LIST_KEYS}


def collect_conductor_state(
    workspace: Path,
    limit: int = DEFAULT_LIMIT,
    stale_days: int = DEFAULT_STALE_DAYS,
) -> dict[str, Any]:
    """Collects local track/epic state and optional reconciler report.

    Always scans ``.epic/*.md`` and ``conductor/tracks/*/plan.md``. Invokes
    ``conductor_reconcile.py`` when ``conductor/linear.md`` or
    ``conductor/github.md`` exists.

    Args:
        workspace: Project root directory containing ``conductor/``.
        limit: Maximum merged PRs passed to ``conductor_reconcile.py``.
        stale_days: In-progress staleness window in days.

    Returns:
        Normalized Conductor state dictionary.

    Raises:
        ConfigError: If ``conductor_reconcile.py`` exits 1 with a hard
            workspace configuration error.
    """
    epics = _scan_epics(workspace)
    tracks = _scan_tracks(workspace)
    conductor_dir = workspace / "conductor"
    has_linear = (conductor_dir / "linear.md").is_file()
    has_github = (conductor_dir / "github.md").is_file()

    base: dict[str, Any] = {
        "backend": None,
        "done_policy": None,
        **_empty_conductor_lists(),
        "epics": epics,
        "tracks": tracks,
    }
    if not has_linear and not has_github:
        return {"status": "file_based", **base}

    if has_linear and not has_github:
        inferred_backend: Optional[str] = "linear"
    elif has_github and not has_linear:
        inferred_backend = "github"
    else:
        inferred_backend = None
    base["backend"] = inferred_backend

    script = resolve_reconcile_script(workspace)
    if not script.is_file():
        return {
            "status": "api_error",
            "reason": f"conductor_reconcile.py not found: {script}",
            **base,
        }

    cmd = [
        sys.executable,
        str(script),
        "--workspace",
        str(workspace),
        "--limit",
        str(limit),
        "--stale-days",
        str(stale_days),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            check=False,
            timeout=GH_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return {"status": "api_error", "reason": str(exc), **base}

    stderr = (proc.stderr or "").strip()
    if proc.returncode == 2:
        return {
            "status": "missing_credentials",
            "reason": stderr or "missing tracker credentials",
            **base,
        }
    if proc.returncode == 1:
        if any(marker in stderr for marker in _FATAL_RECONCILE_ERRORS):
            raise ConfigError(stderr or "invalid tracker configuration")
        return {
            "status": "api_error",
            "reason": stderr or "conductor_reconcile.py exited 1",
            **base,
        }
    if proc.returncode != 0:
        return {
            "status": "api_error",
            "reason": stderr or f"reconciler exited {proc.returncode}",
            **base,
        }

    try:
        report = json.loads(proc.stdout or "")
    except json.JSONDecodeError as exc:
        return {
            "status": "api_error",
            "reason": f"invalid JSON from reconciler: {exc}",
            **base,
        }
    if not isinstance(report, dict):
        return {
            "status": "api_error",
            "reason": "reconciler output must be a JSON object",
            **base,
        }

    result: dict[str, Any] = {
        "status": "ok",
        "backend": report.get("backend"),
        "done_policy": report.get("done_policy"),
        "epics": epics,
        "tracks": tracks,
    }
    for key in CONDUCTOR_LIST_KEYS:
        value = report.get(key)
        result[key] = value if isinstance(value, list) else []
    return result


# --------------------------------------------------------------------------
# Collector 2: Open GitHub PRs and failing workflow runs
# --------------------------------------------------------------------------


def _normalize_rollup(
    rollup: Any,
) -> tuple[dict[str, int], list[str]]:
    """Normalizes ``statusCheckRollup`` entries across CheckRun/StatusContext.

    Args:
        rollup: Raw ``statusCheckRollup`` list from ``gh pr list``.

    Returns:
        Tuple ``(checks_dict, sorted_failing_names)``.
    """
    passing = 0
    pending = 0
    failing = 0
    failing_names: list[str] = []
    if not isinstance(rollup, list):
        return {"passing": 0, "pending": 0, "failing": 0}, []

    for item in rollup:
        if not isinstance(item, dict):
            continue
        typename = str(item.get("__typename") or "")
        is_status_context = typename == "StatusContext" or (
            "state" in item
            and "status" not in item
            and "conclusion" not in item
        )
        if is_status_context:
            state = str(item.get("state") or "").upper()
            if state == "PENDING":
                pending += 1
            elif state == "SUCCESS":
                passing += 1
            else:
                failing += 1
                failing_names.append(
                    str(item.get("name") or item.get("context") or "")
                )
        else:
            status = str(item.get("status") or "").upper()
            conclusion = str(item.get("conclusion") or "").upper()
            if status != "COMPLETED":
                pending += 1
            elif conclusion in _PASSING_CONCLUSIONS:
                passing += 1
            else:
                failing += 1
                failing_names.append(
                    str(item.get("name") or item.get("context") or "")
                )
    return (
        {"passing": passing, "pending": pending, "failing": failing},
        sorted(failing_names),
    )


def _run_gh_json(workspace: Path, args: list[str]) -> tuple[Any, Optional[str]]:
    """Runs ``gh <args>`` and decodes JSON output.

    Args:
        workspace: Directory used as ``cwd``.
        args: Arguments after ``gh``.

    Returns:
        Tuple ``(parsed_json, error_reason)``; ``error_reason`` is None on
        success.
    """
    try:
        proc = subprocess.run(
            ["gh", *args],
            cwd=str(workspace),
            capture_output=True,
            text=True,
            check=False,
            timeout=GH_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return None, str(exc)
    if proc.returncode != 0:
        detail = (proc.stderr or "").strip()
        return None, detail or f"gh exited {proc.returncode}"
    try:
        return json.loads(proc.stdout or "null"), None
    except json.JSONDecodeError as exc:
        return None, f"invalid JSON from gh: {exc}"


def _fetch_failed_runs(
    workspace: Path, commit_oid: str
) -> list[dict[str, Any]]:
    """Fetches failing workflow runs for a PR head commit.

    Args:
        workspace: Repository root directory.
        commit_oid: Head commit SHA of the PR.

    Returns:
        Sorted list of ``{"run_id", "name", "url"}`` dicts.
    """
    if not commit_oid:
        return []
    data, err = _run_gh_json(
        workspace,
        [
            "run",
            "list",
            "--commit",
            commit_oid,
            "--status",
            "failure",
            "--limit",
            "10",
            "--json",
            _GH_RUN_FIELDS,
        ],
    )
    if err is not None or not isinstance(data, list):
        return []
    runs: list[dict[str, Any]] = []
    for run in data:
        if not isinstance(run, dict):
            continue
        raw_id = run.get("databaseId")
        if isinstance(raw_id, bool) or not isinstance(raw_id, int):
            continue
        name = run.get("workflowName") or run.get("name") or f"run-{raw_id}"
        runs.append(
            {
                "run_id": raw_id,
                "name": str(name),
                "url": str(run.get("url") or ""),
            }
        )
    return sorted(runs, key=lambda item: item["run_id"])


def collect_github_prs(
    workspace: Path, limit: int = DEFAULT_LIMIT, skip: bool = False
) -> dict[str, Any]:
    """Collects open GitHub PRs, normalized check rollups, and failed runs.

    Args:
        workspace: Repository root directory.
        limit: Maximum number of open PRs to request.
        skip: When True, skips calling ``gh``.

    Returns:
        Dict with ``status`` (``"ok"``, ``"unavailable"``, or ``"skipped"``),
        optional ``reason``, and ``prs`` list.
    """
    if skip:
        return {
            "status": "skipped",
            "reason": "skipped via --skip-gh",
            "prs": [],
        }

    data, err = _run_gh_json(
        workspace,
        [
            "pr",
            "list",
            "--state",
            "open",
            "--limit",
            str(limit),
            "--json",
            _GH_PR_FIELDS,
        ],
    )
    if err is not None:
        return {"status": "unavailable", "reason": err, "prs": []}
    if not isinstance(data, list):
        return {
            "status": "unavailable",
            "reason": "unexpected output from gh pr list",
            "prs": [],
        }

    prs: list[dict[str, Any]] = []
    for item in data:
        if not isinstance(item, dict):
            continue
        checks, failing_names = _normalize_rollup(
            item.get("statusCheckRollup")
        )
        head_oid = str(item.get("headRefOid") or "")
        failed_runs = (
            _fetch_failed_runs(workspace, head_oid)
            if checks["failing"] >= 1
            else []
        )
        prs.append(
            {
                "number": item.get("number"),
                "title": str(item.get("title") or ""),
                "url": str(item.get("url") or ""),
                "headRefName": str(item.get("headRefName") or ""),
                "headRefOid": head_oid,
                "isDraft": bool(item.get("isDraft", False)),
                "reviewDecision": str(item.get("reviewDecision") or ""),
                "mergeStateStatus": str(item.get("mergeStateStatus") or ""),
                "checks": checks,
                "failing_names": failing_names,
                "failed_runs": failed_runs,
                "updatedAt": str(item.get("updatedAt") or ""),
            }
        )
    prs.sort(
        key=lambda p: (
            p["number"] if isinstance(p["number"], int) else 0,
            str(p["number"]),
        )
    )
    return {"status": "ok", "prs": prs}


# --------------------------------------------------------------------------
# Collector 3: Antigravity ConversationService/ListConversations
# --------------------------------------------------------------------------


def _has_sweep_tag(container: dict[str, Any]) -> bool:
    """Checks whether ``container["tags"]`` contains ``conductor-sweep``.

    Args:
        container: Metadata or annotations dict.

    Returns:
        True if ``tags`` is a list containing ``SWEEP_TAG``.
    """
    tags = container.get("tags")
    return isinstance(tags, list) and SWEEP_TAG in tags


def _request_conversations(
    address: str, token: str, project_id: str
) -> dict[str, Any]:
    """Calls ``ConversationService/ListConversations`` without proxies.

    Args:
        address: Host and port from ``ANTIGRAVITY_LS_ADDRESS``.
        token: CSRF token from ``ANTIGRAVITY_CSRF_TOKEN``.
        project_id: Optional Antigravity project ID filter.

    Returns:
        Decoded JSON response object.

    Raises:
        RuntimeError: On HTTP, network, or JSON decoding errors.
    """
    url = f"http://{address}{LIST_CONVERSATIONS_PATH}"
    body: dict[str, Any] = {
        "pageSize": CONVERSATIONS_PAGE_SIZE,
        "includeArchived": False,
    }
    if project_id:
        body["projectId"] = project_id
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Connect-Protocol-Version": "1",
            "x-antigravity-csrf-token": token,
        },
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=LS_TIMEOUT_SECONDS) as resp:
            raw = resp.read()
        parsed = json.loads(raw.decode("utf-8"))
    except (
        urllib.error.HTTPError,
        urllib.error.URLError,
        http.client.HTTPException,
        TimeoutError,
        OSError,
        json.JSONDecodeError,
        UnicodeDecodeError,
    ) as exc:
        raise RuntimeError(str(exc)) from exc
    if not isinstance(parsed, dict):
        raise RuntimeError("ListConversations response must be a JSON object")
    return parsed


def collect_conversations(
    focus: str = DEFAULT_FOCUS,
    project_id: Optional[str] = None,
    sweep_conversation_id: Optional[str] = None,
    skip: bool = False,
) -> dict[str, Any]:
    """Collects watched Antigravity conversations from the Language Server.

    Args:
        focus: ``"all"`` or ``"pinned"``.
        project_id: Optional project ID; falls back to
            ``ANTIGRAVITY_PROJECT_ID``.
        sweep_conversation_id: Current sweep conversation ID to exclude.
        skip: When True, skips contacting the Language Server.

    Returns:
        Dict with ``status`` (``"ok"``, ``"unavailable"``, or ``"skipped"``),
        optional ``reason``, and sorted ``conversations`` list.
    """
    if skip:
        return {
            "status": "skipped",
            "reason": "skipped via --skip-conversations",
            "conversations": [],
        }
    address = os.environ.get("ANTIGRAVITY_LS_ADDRESS", "").strip()
    token = os.environ.get("ANTIGRAVITY_CSRF_TOKEN", "").strip()
    if not address or not token:
        return {
            "status": "unavailable",
            "reason": "LS env not set",
            "conversations": [],
        }

    effective_pid = (
        project_id
        if project_id is not None
        else os.environ.get("ANTIGRAVITY_PROJECT_ID", "")
    ).strip()

    try:
        payload = _request_conversations(address, token, effective_pid)
    except RuntimeError as exc:
        return {
            "status": "unavailable",
            "reason": str(exc),
            "conversations": [],
        }

    raw_items = payload.get("conversations")
    if raw_items is None:
        raw_items = []
    if not isinstance(raw_items, list):
        return {
            "status": "unavailable",
            "reason": "unexpected conversations field",
            "conversations": [],
        }

    conversations: list[dict[str, Any]] = []
    for conv in raw_items:
        if not isinstance(conv, dict):
            continue
        conv_id = str(conv.get("id") or "")
        if not conv_id:
            continue
        if sweep_conversation_id and conv_id == sweep_conversation_id:
            continue
        raw_meta = conv.get("metadata")
        meta = raw_meta if isinstance(raw_meta, dict) else {}
        raw_ann = conv.get("annotations")
        ann = raw_ann if isinstance(raw_ann, dict) else {}
        raw_state = conv.get("state")
        state = raw_state if isinstance(raw_state, dict) else {}

        if bool(ann.get("archived", False)):
            continue
        if _has_sweep_tag(meta) or _has_sweep_tag(ann):
            continue

        pinned = bool(ann.get("pinned", False))
        run_state = str(state.get("runState") or RUN_STATE_IDLE)
        conv_pid = str(meta.get("projectId") or "")

        if focus == "pinned":
            matches_running = (
                bool(effective_pid)
                and run_state == RUN_STATE_RUNNING
                and conv_pid == effective_pid
            )
            if not (pinned or matches_running):
                continue

        title = str(ann.get("title") or state.get("summary") or "Untitled")
        conversations.append(
            {
                "id": conv_id,
                "title": title,
                "run_state": run_state,
                "update_time": str(state.get("updateTime") or ""),
                "pinned": pinned,
                "project_id": conv_pid,
            }
        )

    conversations.sort(key=lambda item: item["id"])
    return {"status": "ok", "conversations": conversations}


# --------------------------------------------------------------------------
# Canonical fingerprint, actionability, and delta
# --------------------------------------------------------------------------


def _pr_semantic_view(pr: dict[str, Any]) -> dict[str, Any]:
    """Extracts jitter-free semantic fields from a normalized PR dict.

    Excludes ``updatedAt`` and full run URLs/names beyond ``run_id``.

    Args:
        pr: Normalized PR dictionary.

    Returns:
        Canonical PR mapping for fingerprinting and PR diffing.
    """
    return {
        "number": pr.get("number"),
        "title": pr.get("title", ""),
        "headRefName": pr.get("headRefName", ""),
        "headRefOid": pr.get("headRefOid", ""),
        "isDraft": bool(pr.get("isDraft", False)),
        "reviewDecision": pr.get("reviewDecision", ""),
        "mergeStateStatus": pr.get("mergeStateStatus", ""),
        "checks": pr.get("checks", {"passing": 0, "pending": 0, "failing": 0}),
        "failing_names": sorted(pr.get("failing_names", [])),
        "failed_run_ids": sorted(
            r["run_id"]
            for r in pr.get("failed_runs", [])
            if isinstance(r, dict) and "run_id" in r
        ),
    }


def build_canonical_snapshot(snapshot: dict[str, Any]) -> dict[str, Any]:
    """Builds the jitter-free canonical dict used for SHA-256 hashing.

    Args:
        snapshot: Collected workspace snapshot containing ``conductor``,
            ``github_prs``, and ``conversations``.

    Returns:
        Canonicalized dict excluding volatile timestamps and titles of
        active conversations.
    """
    conductor = snapshot.get("conductor") or {}
    conductor_canon: dict[str, Any] = {
        "status": conductor.get("status"),
        "backend": conductor.get("backend"),
        "done_policy": conductor.get("done_policy"),
        "tracks": sorted(
            [
                {
                    "track_dir": t.get("track_dir", ""),
                    "open_tasks": t.get("open_tasks", 0),
                    "done_tasks": t.get("done_tasks", 0),
                }
                for t in conductor.get("tracks", [])
            ],
            key=lambda item: item["track_dir"],
        ),
        "epics": sorted(
            [
                {
                    "file": e.get("file", ""),
                    "epic_status": e.get("epic_status", ""),
                    "epic_track": e.get("epic_track"),
                }
                for e in conductor.get("epics", [])
            ],
            key=lambda item: item["file"],
        ),
    }
    for key in CONDUCTOR_LIST_KEYS:
        entries = conductor.get(key) or []
        conductor_canon[key] = sorted(entries, key=_canonical_json)

    github_prs = snapshot.get("github_prs") or {}
    pr_views = [
        _pr_semantic_view(pr) for pr in github_prs.get("prs", [])
    ]
    pr_views.sort(
        key=lambda p: (
            p["number"] if isinstance(p["number"], int) else 0,
            str(p["headRefName"]),
        )
    )

    conv_section = snapshot.get("conversations") or {}
    conv_views: list[dict[str, Any]] = []
    for conv in sorted(
        conv_section.get("conversations", []),
        key=lambda item: item.get("id", ""),
    ):
        run_state = conv.get("run_state", RUN_STATE_IDLE)
        if run_state in _ACTIVE_RUN_STATES:
            conv_views.append(
                {
                    "id": conv.get("id", ""),
                    "run_state": run_state,
                    "pinned": bool(conv.get("pinned", False)),
                }
            )
        else:
            conv_views.append(
                {
                    "id": conv.get("id", ""),
                    "title": conv.get("title", ""),
                    "run_state": run_state,
                    "update_time": conv.get("update_time", ""),
                    "pinned": bool(conv.get("pinned", False)),
                }
            )

    return {
        "conductor": conductor_canon,
        "github_prs": {
            "status": github_prs.get("status"),
            "prs": pr_views,
        },
        "conversations": {
            "status": conv_section.get("status"),
            "conversations": conv_views,
        },
    }


def compute_fingerprint(snapshot: dict[str, Any]) -> str:
    """Computes the SHA-256 hex digest of a snapshot's canonical view.

    Args:
        snapshot: Collected workspace snapshot.

    Returns:
        Lowercase 64-character SHA-256 hex digest.
    """
    canonical = build_canonical_snapshot(snapshot)
    encoded = _canonical_json(canonical).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _conversation_map(snapshot: Optional[dict[str, Any]]) -> dict[str, dict]:
    """Indexes normalized conversations by ``id``.

    Args:
        snapshot: Snapshot dict or None.

    Returns:
        Mapping ``{conversation_id: conversation_dict}``.
    """
    if not isinstance(snapshot, dict):
        return {}
    section = snapshot.get("conversations")
    if not isinstance(section, dict):
        return {}
    items = section.get("conversations")
    if not isinstance(items, list):
        return {}
    return {
        str(item["id"]): item
        for item in items
        if isinstance(item, dict) and item.get("id")
    }


def has_actionable_work(
    snapshot: dict[str, Any], prev_snapshot: Optional[dict[str, Any]]
) -> bool:
    """Reports whether the workspace snapshot contains actionable work.

    Args:
        snapshot: Current snapshot dict.
        prev_snapshot: Previous snapshot dict from ``state.json``, or None.

    Returns:
        True if any Conductor issue/drift/open task/non-done epic/error,
        open GitHub PR, pinned idle conversation, or running->idle
        conversation transition is present.
    """
    conductor = snapshot.get("conductor") or {}
    if conductor.get("status") in ("missing_credentials", "api_error"):
        return True
    if any(conductor.get(key) for key in CONDUCTOR_LIST_KEYS):
        return True
    if any((t.get("open_tasks") or 0) > 0 for t in conductor.get("tracks", [])):
        return True
    if any(
        str(e.get("epic_status") or "").lower() != "done"
        for e in conductor.get("epics", [])
    ):
        return True

    github_prs = snapshot.get("github_prs") or {}
    if len(github_prs.get("prs", [])) > 0:
        return True

    prev_convs = _conversation_map(prev_snapshot)
    curr_convs = (snapshot.get("conversations") or {}).get("conversations", [])
    for conv in curr_convs:
        if not isinstance(conv, dict):
            continue
        run_state = conv.get("run_state")
        if bool(conv.get("pinned", False)) and run_state == RUN_STATE_IDLE:
            return True
        prev_conv = prev_convs.get(str(conv.get("id") or ""))
        if (
            prev_conv is not None
            and prev_conv.get("run_state") == RUN_STATE_RUNNING
            and run_state == RUN_STATE_IDLE
        ):
            return True
    return False


def _issue_index(conductor: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Indexes Conductor bucket and drift memberships per issue or track key.

    Args:
        conductor: Conductor snapshot section.

    Returns:
        Mapping ``key -> {"buckets": sorted_list, "items": canonical_items}``.
    """
    grouped: dict[str, dict[str, Any]] = {}
    for bucket in CONDUCTOR_LIST_KEYS:
        for item in conductor.get(bucket) or []:
            if not isinstance(item, dict):
                continue
            key = str(
                item.get("id")
                or item.get("issue_id")
                or item.get("track_id")
                or ""
            )
            if not key:
                continue
            slot = grouped.setdefault(key, {"buckets": set(), "items": []})
            slot["buckets"].add(bucket)
            slot["items"].append({**item, "_bucket": bucket})
    result: dict[str, dict[str, Any]] = {}
    for key, slot in grouped.items():
        result[key] = {
            "buckets": sorted(slot["buckets"]),
            "items": sorted(slot["items"], key=_canonical_json),
        }
    return result


def compute_delta(
    snapshot: dict[str, Any], prev_snapshot: Optional[dict[str, Any]]
) -> dict[str, Any]:
    """Computes semantic changes between ``prev_snapshot`` and ``snapshot``.

    Args:
        snapshot: Current snapshot dict.
        prev_snapshot: Previous snapshot dict from ``state.json``, or None.

    Returns:
        Dict with keys ``issues``, ``epics``, ``prs``, and ``conversations``.
    """
    prev = prev_snapshot if isinstance(prev_snapshot, dict) else {}
    curr_cond = snapshot.get("conductor") or {}
    prev_cond = prev.get("conductor") or {}

    curr_issues = _issue_index(curr_cond)
    prev_issues = _issue_index(prev_cond)
    issue_deltas: list[dict[str, Any]] = []
    for key in sorted(curr_issues):
        curr_entry = curr_issues[key]
        prev_entry = prev_issues.get(key)
        if prev_entry is None:
            issue_deltas.append(
                {
                    "id": key,
                    "change": "new",
                    "buckets": curr_entry["buckets"],
                    "prev_buckets": [],
                }
            )
        elif _canonical_json(curr_entry) != _canonical_json(prev_entry):
            issue_deltas.append(
                {
                    "id": key,
                    "change": "changed",
                    "buckets": curr_entry["buckets"],
                    "prev_buckets": prev_entry["buckets"],
                }
            )

    prev_epics = {
        e["file"]: e
        for e in prev_cond.get("epics", [])
        if isinstance(e, dict) and e.get("file")
    }
    epic_deltas: list[dict[str, Any]] = []
    for epic in sorted(
        curr_cond.get("epics", []), key=lambda item: item.get("file", "")
    ):
        fname = epic.get("file")
        if not fname:
            continue
        old = prev_epics.get(fname)
        if (
            old is None
            or old.get("epic_status") != epic.get("epic_status")
            or old.get("epic_track") != epic.get("epic_track")
        ):
            epic_deltas.append(
                {
                    "file": fname,
                    "from_status": (
                        None if old is None else old.get("epic_status")
                    ),
                    "to_status": epic.get("epic_status", ""),
                    "from_track": (
                        None if old is None else old.get("epic_track")
                    ),
                    "to_track": epic.get("epic_track"),
                }
            )

    prev_prs = {
        p["number"]: _pr_semantic_view(p)
        for p in (prev.get("github_prs") or {}).get("prs", [])
        if isinstance(p, dict) and "number" in p
    }
    pr_deltas: list[dict[str, Any]] = []
    for pr in (snapshot.get("github_prs") or {}).get("prs", []):
        num = pr.get("number")
        curr_view = _pr_semantic_view(pr)
        prev_view = prev_prs.get(num)
        if prev_view is None or _canonical_json(curr_view) != _canonical_json(
            prev_view
        ):
            pr_deltas.append(
                {
                    "number": num,
                    "change": "new" if prev_view is None else "changed",
                    "reviewDecision": curr_view["reviewDecision"],
                    "prev_reviewDecision": (
                        None
                        if prev_view is None
                        else prev_view["reviewDecision"]
                    ),
                    "checks": curr_view["checks"],
                    "prev_checks": (
                        None if prev_view is None else prev_view["checks"]
                    ),
                    "failing_names": curr_view["failing_names"],
                    "prev_failing_names": (
                        None
                        if prev_view is None
                        else prev_view["failing_names"]
                    ),
                    "failed_run_ids": curr_view["failed_run_ids"],
                    "prev_failed_run_ids": (
                        None
                        if prev_view is None
                        else prev_view["failed_run_ids"]
                    ),
                    "headRefOid": curr_view["headRefOid"],
                    "mergeStateStatus": curr_view["mergeStateStatus"],
                    "isDraft": curr_view["isDraft"],
                }
            )

    prev_convs = _conversation_map(prev)
    conv_deltas: list[dict[str, Any]] = []
    for conv in sorted(
        (snapshot.get("conversations") or {}).get("conversations", []),
        key=lambda item: item.get("id", ""),
    ):
        cid = str(conv.get("id") or "")
        old = prev_convs.get(cid)
        if old is None:
            continue
        old_state = old.get("run_state", RUN_STATE_IDLE)
        new_state = conv.get("run_state", RUN_STATE_IDLE)
        if old_state != RUN_STATE_IDLE and new_state == RUN_STATE_IDLE:
            conv_deltas.append(
                {
                    "id": cid,
                    "title": conv.get("title", ""),
                    "change": "transitioned_to_idle",
                    "prev_run_state": old_state,
                    "run_state": new_state,
                    "update_time": conv.get("update_time", ""),
                }
            )
        elif (
            old_state == RUN_STATE_IDLE
            and new_state == RUN_STATE_IDLE
            and (
                old.get("update_time") != conv.get("update_time")
                or old.get("title") != conv.get("title")
            )
        ):
            conv_deltas.append(
                {
                    "id": cid,
                    "title": conv.get("title", ""),
                    "change": "updated_while_idle",
                    "prev_run_state": old_state,
                    "run_state": new_state,
                    "update_time": conv.get("update_time", ""),
                }
            )

    return {
        "issues": issue_deltas,
        "epics": epic_deltas,
        "prs": pr_deltas,
        "conversations": conv_deltas,
    }


# --------------------------------------------------------------------------
# CLI
# --------------------------------------------------------------------------


def _build_parser() -> _Parser:
    """Constructs the CLI argument parser.

    Returns:
        Configured ``_Parser`` instance.
    """
    parser = _Parser(
        description="Read-only workspace signal gate for Conductor Sweep."
    )
    sub = parser.add_subparsers(dest="command", required=True)
    check = sub.add_parser("check", help="collect signals and fingerprint")
    check.add_argument(
        "--workspace",
        required=True,
        help="project root containing conductor/",
    )
    check.add_argument(
        "--state-dir",
        default=None,
        help="state directory (default: <workspace>/.conductor-sweep)",
    )
    check.add_argument(
        "--focus",
        choices=VALID_FOCUS,
        default=None,
        help="conversation watch scope (default: config or 'all')",
    )
    check.add_argument(
        "--stale-days",
        type=_int_at_least(0),
        default=None,
        help="in-progress staleness days (default: config or 14)",
    )
    check.add_argument(
        "--limit",
        type=_int_at_least(1),
        default=DEFAULT_LIMIT,
        help="maximum PRs to fetch (30)",
    )
    check.add_argument(
        "--project-id",
        default=None,
        help="Antigravity project ID filter",
    )
    check.add_argument(
        "--skip-gh",
        action="store_true",
        help="skip GitHub PR and workflow run collection",
    )
    check.add_argument(
        "--skip-conversations",
        action="store_true",
        help="skip Antigravity ListConversations collection",
    )
    check.add_argument(
        "--dry-run",
        action="store_true",
        help="print result JSON without writing state or git exclude",
    )
    check.add_argument(
        "--force",
        action="store_true",
        help="reserved for sweep dispatch override (CON-50)",
    )
    return parser


def _cmd_check(args: argparse.Namespace) -> int:
    """Executes the ``check`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Returns:
        Exit code (0 on success, 1 on configuration error).

    Raises:
        ConfigError: If workspace or tracker configuration is invalid.
    """
    workspace = Path(args.workspace).resolve()
    if not (workspace / "conductor").is_dir():
        raise ConfigError(
            f"missing conductor/ directory in workspace: {workspace}"
        )

    state_dir = (
        Path(args.state_dir).resolve()
        if args.state_dir is not None
        else workspace / STATE_DIR_NAME
    )
    config = load_config(state_dir)
    state = load_state(state_dir)

    focus = args.focus or config.get("focus") or DEFAULT_FOCUS
    stale_days = (
        args.stale_days
        if args.stale_days is not None
        else config.get("stale_days", DEFAULT_STALE_DAYS)
    )
    sweep_conv_id = state.get("sweep_conversation_id")
    if not isinstance(sweep_conv_id, str):
        sweep_conv_id = None

    conductor = collect_conductor_state(
        workspace, limit=args.limit, stale_days=stale_days
    )
    github_prs = collect_github_prs(
        workspace, limit=args.limit, skip=args.skip_gh
    )
    conversations = collect_conversations(
        focus=focus,
        project_id=args.project_id,
        sweep_conversation_id=sweep_conv_id,
        skip=args.skip_conversations,
    )

    snapshot = {
        "conductor": conductor,
        "github_prs": github_prs,
        "conversations": conversations,
    }
    prev_fingerprint = state.get("last_fingerprint")
    if not isinstance(prev_fingerprint, str):
        prev_fingerprint = None
    prev_snapshot = state.get("last_snapshot")
    if not isinstance(prev_snapshot, dict):
        prev_snapshot = None

    fingerprint = compute_fingerprint(snapshot)
    changed = fingerprint != prev_fingerprint
    actionable = has_actionable_work(snapshot, prev_snapshot)
    delta = compute_delta(snapshot, prev_snapshot)

    if not args.dry_run:
        ensure_git_exclude(workspace)
        updated_state = dict(state)
        updated_state["last_fingerprint"] = fingerprint
        updated_state["last_snapshot"] = snapshot
        updated_state["last_checked_at"] = _utc_now_iso()
        atomic_write_json(state_dir / STATE_FILE, updated_state)

    output = {
        "changed": changed,
        "fingerprint": fingerprint,
        "previous_fingerprint": prev_fingerprint,
        "has_actionable_work": actionable,
        "delta": delta,
        "snapshot": snapshot,
    }
    print(json.dumps(output, indent=2))
    return EXIT_OK


def main(argv: Optional[list[str]] = None) -> int:
    """CLI entry point.

    Args:
        argv: Argument list; defaults to ``sys.argv[1:]``.

    Returns:
        Process exit code.
    """
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else EXIT_FAILURE
    try:
        if args.command == "check":
            return _cmd_check(args)
        raise ConfigError(f"unknown command: {args.command!r}")
    except ConfigError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return EXIT_FAILURE


if __name__ == "__main__":
    sys.exit(main())
