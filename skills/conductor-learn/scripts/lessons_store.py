#!/usr/bin/env python3
"""Stdlib storage and precedence CLI for scoped Conductor workflow lessons.

Manages project lessons (``<workspace>/conductor/lessons.md``) and global
lessons (``$CONDUCTOR_GLOBAL_LESSONS`` or ``~/.agents/conductor-lessons.md``).

Usage:
  python3 skills/conductor-learn/scripts/lessons_store.py <command> [options]

Exit codes:
  0  success
  1  invalid arguments, missing lesson ID, or malformed lessons file
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any, NoReturn, Optional

EXIT_OK = 0
EXIT_FAILURE = 1

SCOPES = ("project", "general")
STATUSES = ("active", "paused")
SOURCES = ("manual", "correction", "scan")
AUTONOMY_MODES = ("learning", "autonomous")
OUTCOMES = ("approve", "correct", "skip")
MILESTONES_DESC = (20, 10)
VALID_MILESTONES = frozenset(MILESTONES_DESC)

DEFAULT_AUTONOMY_MODE = "learning"
DEFAULT_GRADUATION_GOAL = 30
TITLE_MAX_LEN = 72

_ID_RE = re.compile(r"^L-[0-9a-f]{8}$")
_CONTROL_WS_RE = re.compile(r"[ \t]*[\x00-\x1f\x7f]+[ \t]*")
_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_HEADER_BULLET_RE = re.compile(r"^- \*\*([^:*]+):\*\*\s*(.*)$")
_ENTRY_HEADING_RE = re.compile(r"^### \[([^\]]+)\]\s*(.*)$")
_ACTIVE_HEADING = "## Active Lessons"
_PAUSED_HEADING = "## Paused Lessons"
_HEADER_KEYS = frozenset(
    (
        "Autonomy Mode",
        "Reviewed Turns",
        "Approved Turns",
        "Graduation Goal",
        "Offered Milestones",
    )
)
_LESSON_KEYS = frozenset(
    (
        "Scope",
        "Status",
        "Source",
        "Updated",
        "Words",
        "Rule",
        "Overrides",
    )
)


class StoreError(RuntimeError):
    """Raised on invalid input, missing records, or parse failures."""


class _ExitOneParser(argparse.ArgumentParser):
    """ArgumentParser that reports CLI argument errors with exit code 1."""

    def error(self, message: str) -> NoReturn:
        """Print error message and exit with status 1.

        Args:
            message: The argparse error description.

        Raises:
            SystemExit: Always exits with status code 1.
        """
        self.print_usage(sys.stderr)
        sys.stderr.write(f"error: {message}\n")
        raise SystemExit(EXIT_FAILURE)


def _today_utc() -> str:
    """Return the current UTC date as ``YYYY-MM-DD``.

    Returns:
        Formatted UTC date string.
    """
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")


def _normalize_text(text: str, field_name: str) -> str:
    """Collapse control characters and newlines to single spaces and strip.

    Args:
        text: Raw user or file text.
        field_name: Label used in validation error messages.

    Returns:
        Normalized single-line non-empty text.

    Raises:
        StoreError: If the normalized text is empty.
    """
    cleaned = _CONTROL_WS_RE.sub(" ", text).strip()
    if not cleaned:
        raise StoreError(f"{field_name} must not be empty")
    return cleaned


def _validate_lesson_id(value: str, flag_name: str = "--id") -> str:
    """Validate a lesson identifier against ``^L-[0-9a-f]{8}$``.

    Args:
        value: Candidate lesson ID string.
        flag_name: Flag or field label for error reporting.

    Returns:
        The validated lesson ID.

    Raises:
        StoreError: If the ID does not match the required format.
    """
    if not _ID_RE.fullmatch(value):
        raise StoreError(
            f"{flag_name} must match L-<8 lowercase hex chars>, got {value!r}"
        )
    return value


def _compute_lesson_id(scope: str, single_line_rule: str) -> str:
    """Compute the deterministic lesson ID from scope and normalized rule.

    Args:
        scope: Lesson scope (``project`` or ``general``).
        single_line_rule: Normalized single-line rule text.

    Returns:
        Identifier in the form ``L-<8 lowercase hex chars>``.
    """
    norm_rule = single_line_rule.lower()
    payload = f"{scope}\0{norm_rule}".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    return f"L-{digest[:8]}"


def _strip_single_backticks(raw: str) -> str:
    """Strip one matching pair of surrounding backticks if present.

    Args:
        raw: Raw field value text.

    Returns:
        Inner value without surrounding backticks.
    """
    text = raw.strip()
    if len(text) >= 2 and text.startswith("`") and text.endswith("`"):
        return text[1:-1].strip()
    return text


def project_lessons_path(workspace: Path) -> Path:
    """Return the project lessons file path for a workspace.

    Args:
        workspace: Project workspace root path.

    Returns:
        Path to ``<workspace>/conductor/lessons.md``.
    """
    return workspace / "conductor" / "lessons.md"


def global_lessons_path() -> Path:
    """Resolve the global lessons file path from env or home default.

    Returns:
        ``$CONDUCTOR_GLOBAL_LESSONS`` when non-empty, else
        ``~/.agents/conductor-lessons.md``.
    """
    override = os.environ.get("CONDUCTOR_GLOBAL_LESSONS")
    if override and override.strip():
        return Path(override).expanduser()
    return Path.home() / ".agents" / "conductor-lessons.md"


def _default_header() -> dict[str, Any]:
    """Return default project autonomy header state.

    Returns:
        Dictionary of default header fields.
    """
    return {
        "autonomy_mode": DEFAULT_AUTONOMY_MODE,
        "reviewed_turns": 0,
        "approved_turns": 0,
        "graduation_goal": DEFAULT_GRADUATION_GOAL,
        "offered_milestones": [],
    }


def _parse_non_negative_int(raw: str, key: str, minimum: int = 0) -> int:
    """Parse an integer header field with a minimum bound.

    Args:
        raw: Raw field text (backticks allowed).
        key: Field name for error messages.
        minimum: Minimum allowed integer value.

    Returns:
        Parsed integer.

    Raises:
        StoreError: If the value is not a valid integer >= minimum.
    """
    token = _strip_single_backticks(raw)
    if not re.fullmatch(r"-?\d+", token):
        raise StoreError(f"invalid integer for {key}: {raw!r}")
    value = int(token)
    if value < minimum:
        raise StoreError(f"{key} must be >= {minimum}, got {value}")
    return value


def _parse_milestones(raw: str) -> list[int]:
    """Parse the ``Offered Milestones`` header value permissively.

    Args:
        raw: Raw field text (e.g. ``none``, ``10``, ``10, 20``).

    Returns:
        Sorted ascending unique list of milestones in ``{10, 20}``.

    Raises:
        StoreError: If the value contains invalid milestone tokens.
    """
    text = raw.strip()
    if (
        len(text) >= 2
        and text.startswith("`")
        and text.endswith("`")
        and "`" not in text[1:-1]
    ):
        text = text[1:-1].strip()
    if not text:
        raise StoreError("Offered Milestones must not be empty")
    if text.lower() == "none":
        return []
    found: set[int] = set()
    for part in text.split(","):
        token = _strip_single_backticks(part)
        if not token.isdigit():
            raise StoreError(f"invalid milestone token: {part!r}")
        num = int(token)
        if num not in VALID_MILESTONES:
            raise StoreError(
                f"Offered Milestones allows only 10 or 20, got {num}"
            )
        found.add(num)
    return sorted(found)


def _format_milestones(milestones: list[int]) -> str:
    """Format milestones for the Markdown header bullet.

    Args:
        milestones: List of milestone ints.

    Returns:
        ``none`` or comma-separated ascending milestones string.
    """
    ordered = sorted(set(milestones))
    if not ordered:
        return "none"
    return ", ".join(str(m) for m in ordered)


def _parse_entry(
    entry_id: str,
    heading_title: str,
    fields: dict[str, str],
    section_status: str,
    path: Path,
) -> dict[str, Any]:
    """Validate and construct a lesson dict from parsed Markdown fields.

    Args:
        entry_id: Identifier from the entry heading.
        heading_title: Title text from the entry heading.
        fields: Mapping of field label to raw bullet value.
        section_status: Expected status implied by the enclosing section.
        path: Source file path for error context.

    Returns:
        Serialized lesson dictionary.

    Raises:
        StoreError: If any field is missing or invalid.
    """
    _validate_lesson_id(entry_id, f"{path} heading ID")
    required = ("Scope", "Status", "Updated", "Words", "Rule")
    for key in required:
        if key not in fields:
            raise StoreError(f"{path}: lesson {entry_id} missing {key}")

    scope = _strip_single_backticks(fields["Scope"])
    if scope not in SCOPES:
        raise StoreError(
            f"{path}: lesson {entry_id} has invalid Scope {scope!r}"
        )

    status = _strip_single_backticks(fields["Status"])
    if status not in STATUSES:
        raise StoreError(
            f"{path}: lesson {entry_id} has invalid Status {status!r}"
        )
    if status != section_status:
        raise StoreError(
            f"{path}: lesson {entry_id} has Status {status!r} inside "
            f"{section_status} section"
        )

    source = "manual"
    if "Source" in fields:
        source = _strip_single_backticks(fields["Source"])
        if source not in SOURCES:
            raise StoreError(
                f"{path}: lesson {entry_id} has invalid Source {source!r}"
            )

    updated = _strip_single_backticks(fields["Updated"])
    if not _DATE_RE.fullmatch(updated):
        raise StoreError(
            f"{path}: lesson {entry_id} has invalid Updated date {updated!r}"
        )
    try:
        dt.date.fromisoformat(updated)
    except ValueError as exc:
        raise StoreError(
            f"{path}: lesson {entry_id} has invalid Updated date {updated!r}"
        ) from exc

    try:
        words_val = json.loads(fields["Words"])
    except json.JSONDecodeError as exc:
        raise StoreError(
            f"{path}: lesson {entry_id} has invalid JSON Words"
        ) from exc
    if not isinstance(words_val, str):
        raise StoreError(
            f"{path}: lesson {entry_id} Words must be a JSON string"
        )
    words = _normalize_text(words_val, f"{path}: lesson {entry_id} Words")
    rule = _normalize_text(fields["Rule"], f"{path}: lesson {entry_id} Rule")

    overrides: Optional[str] = None
    if "Overrides" in fields:
        raw_ov = _strip_single_backticks(fields["Overrides"])
        overrides = _validate_lesson_id(raw_ov, f"{path}: {entry_id} Overrides")

    title = heading_title.strip() or rule[:TITLE_MAX_LEN]
    return {
        "id": entry_id,
        "title": title,
        "scope": scope,
        "status": status,
        "source": source,
        "updated": updated,
        "words": words,
        "rule": rule,
        "overrides": overrides,
    }


def _read_lessons_file(
    path: Path, parse_header: bool
) -> tuple[dict[str, Any], list[dict[str, Any]], list[dict[str, Any]]]:
    """Parse a project or global lessons Markdown file.

    Args:
        path: Path to the Markdown file.
        parse_header: Whether to parse and validate project autonomy bullets.

    Returns:
        Tuple of ``(header_dict, active_lessons, paused_lessons)``.

    Raises:
        StoreError: If the file cannot be read or fails schema validation.
    """
    header = _default_header()
    if not path.exists():
        return header, [], []

    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise StoreError(f"failed to read {path}: {exc}") from exc

    active: list[dict[str, Any]] = []
    paused: list[dict[str, Any]] = []
    section: Optional[str] = None
    current_id: Optional[str] = None
    current_title = ""
    current_fields: dict[str, str] = {}

    def _flush() -> None:
        nonlocal current_id, current_title, current_fields
        if current_id is None or section is None:
            return
        entry = _parse_entry(
            current_id, current_title, current_fields, section, path
        )
        if section == "active":
            active.append(entry)
        else:
            paused.append(entry)
        current_id = None
        current_title = ""
        current_fields = {}

    for line_no, raw_line in enumerate(content.splitlines(), start=1):
        line = raw_line.strip()
        if not line:
            continue
        if line == _ACTIVE_HEADING:
            _flush()
            section = "active"
            continue
        if line == _PAUSED_HEADING:
            _flush()
            section = "paused"
            continue
        if line.startswith("## "):
            _flush()
            section = None
            continue
        if section is None:
            if not parse_header:
                continue
            match = _HEADER_BULLET_RE.match(line)
            if not match:
                continue
            key, raw_val = match.group(1).strip(), match.group(2).strip()
            if key not in _HEADER_KEYS:
                continue
            if key == "Autonomy Mode":
                mode = _strip_single_backticks(raw_val)
                if mode not in AUTONOMY_MODES:
                    raise StoreError(
                        f"{path}:{line_no}: invalid Autonomy Mode {raw_val!r}"
                    )
                header["autonomy_mode"] = mode
            elif key == "Reviewed Turns":
                header["reviewed_turns"] = _parse_non_negative_int(
                    raw_val, f"{path}:{line_no}: Reviewed Turns", minimum=0
                )
            elif key == "Approved Turns":
                header["approved_turns"] = _parse_non_negative_int(
                    raw_val, f"{path}:{line_no}: Approved Turns", minimum=0
                )
            elif key == "Graduation Goal":
                header["graduation_goal"] = _parse_non_negative_int(
                    raw_val, f"{path}:{line_no}: Graduation Goal", minimum=1
                )
            elif key == "Offered Milestones":
                try:
                    header["offered_milestones"] = _parse_milestones(raw_val)
                except StoreError as exc:
                    raise StoreError(f"{path}:{line_no}: {exc}") from exc
            continue

        if line.startswith("### "):
            _flush()
            hmatch = _ENTRY_HEADING_RE.match(line)
            if not hmatch:
                raise StoreError(
                    f"{path}:{line_no}: malformed lesson heading {line!r}"
                )
            current_id = hmatch.group(1)
            current_title = hmatch.group(2).strip()
            current_fields = {}
            continue

        if current_id is not None:
            bmatch = _HEADER_BULLET_RE.match(line)
            if not bmatch:
                raise StoreError(
                    f"{path}:{line_no}: unexpected line in lesson "
                    f"{current_id}: {line!r}"
                )
            fkey, fval = bmatch.group(1).strip(), bmatch.group(2).strip()
            if fkey not in _LESSON_KEYS:
                raise StoreError(
                    f"{path}:{line_no}: unknown lesson field {fkey!r}"
                )
            current_fields[fkey] = fval
            continue

        raise StoreError(
            f"{path}:{line_no}: unexpected line in {section} section: {line!r}"
        )

    _flush()
    return header, active, paused


def _render_lesson(lesson: dict[str, Any]) -> list[str]:
    """Render one lesson dict as Markdown lines.

    Args:
        lesson: Serialized lesson dictionary.

    Returns:
        List of Markdown lines for the entry.
    """
    lines = [
        f"### [{lesson['id']}] {lesson['title']}",
        f"- **Scope:** `{lesson['scope']}`",
        f"- **Status:** `{lesson['status']}`",
        f"- **Source:** `{lesson['source']}`",
        f"- **Updated:** `{lesson['updated']}`",
        f"- **Words:** {json.dumps(lesson['words'])}",
        f"- **Rule:** {lesson['rule']}",
    ]
    if lesson["overrides"] is not None:
        lines.append(f"- **Overrides:** `{lesson['overrides']}`")
    return lines


def _render_lessons_file(
    header: Optional[dict[str, Any]],
    active: list[dict[str, Any]],
    paused: list[dict[str, Any]],
) -> str:
    """Render a full project or global lessons Markdown document.

    Args:
        header: Project header dict, or ``None`` for the global file.
        active: Active lesson entries.
        paused: Paused lesson entries.

    Returns:
        Complete Markdown document ending with a trailing newline.
    """
    lines = ["# Conductor Lessons"]
    if header is not None:
        lines.extend(
            [
                "",
                f"- **Autonomy Mode:** `{header['autonomy_mode']}`",
                f"- **Reviewed Turns:** `{header['reviewed_turns']}`",
                f"- **Approved Turns:** `{header['approved_turns']}`",
                f"- **Graduation Goal:** `{header['graduation_goal']}`",
                "- **Offered Milestones:** "
                f"`{_format_milestones(header['offered_milestones'])}`",
            ]
        )

    lines.extend(["", _ACTIVE_HEADING])
    for entry in active:
        lines.append("")
        lines.extend(_render_lesson(entry))

    lines.extend(["", _PAUSED_HEADING])
    for entry in paused:
        lines.append("")
        lines.extend(_render_lesson(entry))

    return "\n".join(lines) + "\n"


def _atomic_write(path: Path, content: str) -> None:
    """Atomically write UTF-8 text via sibling temporary file and replace.

    Args:
        path: Target file path.
        content: Full file content to write.

    Raises:
        StoreError: If creating directories or writing fails.
    """
    tmp_path: Optional[Path] = None
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(path.parent),
            prefix=f".{path.name}.",
            suffix=".tmp",
            delete=False,
        ) as handle:
            tmp_path = Path(handle.name)
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except OSError as exc:
        if tmp_path is not None:
            try:
                tmp_path.unlink()
            except OSError:
                pass
        raise StoreError(f"failed to write {path}: {exc}") from exc


def _upsert_entry(
    active: list[dict[str, Any]],
    paused: list[dict[str, Any]],
    scope: str,
    words: str,
    rule: str,
    source: str,
    overrides: Optional[str],
) -> dict[str, Any]:
    """Insert or update a lesson, always resetting status to ``active``.

    Matches existing entries in either ``active`` or ``paused`` by ID or
    normalized rule text, avoiding duplicates.

    Args:
        active: Active lessons list (mutated in place).
        paused: Paused lessons list (mutated in place).
        scope: Target scope (``project`` or ``general``).
        words: Normalized single-line words text.
        rule: Normalized single-line rule text.
        source: Source value (``manual``, ``correction``, ``scan``).
        overrides: Optional overridden lesson ID or ``None``.

    Returns:
        The saved active lesson dictionary.
    """
    lesson_id = _compute_lesson_id(scope, rule)
    norm_rule = rule.lower()
    entry = {
        "id": lesson_id,
        "title": rule[:TITLE_MAX_LEN],
        "scope": scope,
        "status": "active",
        "source": source,
        "updated": _today_utc(),
        "words": words,
        "rule": rule,
        "overrides": overrides,
    }

    def _matches(item: dict[str, Any]) -> bool:
        return (
            item["id"] == lesson_id or item["rule"].lower() == norm_rule
        )

    matched_idx: Optional[int] = None
    kept_active: list[dict[str, Any]] = []
    for item in active:
        if _matches(item):
            if matched_idx is None:
                matched_idx = len(kept_active)
                kept_active.append(entry)
        else:
            kept_active.append(item)

    kept_paused = [item for item in paused if not _matches(item)]
    if matched_idx is None:
        kept_active.append(entry)

    active[:] = kept_active
    paused[:] = kept_paused
    return entry


def _header_payload(
    header: dict[str, Any], project_configured: bool
) -> dict[str, Any]:
    """Build the common autonomy header JSON fragment.

    Args:
        header: Header values dict.
        project_configured: Whether ``conductor/lessons.md`` exists.

    Returns:
        Header fields ready for JSON serialization.
    """
    return {
        "project_configured": project_configured,
        "autonomy_mode": (
            header["autonomy_mode"] if project_configured else None
        ),
        "reviewed_turns": header["reviewed_turns"] if project_configured else 0,
        "approved_turns": header["approved_turns"] if project_configured else 0,
        "graduation_goal": (
            header["graduation_goal"]
            if project_configured
            else DEFAULT_GRADUATION_GOAL
        ),
        "offered_milestones": (
            list(header["offered_milestones"]) if project_configured else []
        ),
    }


def _apply_milestones(header: dict[str, Any]) -> tuple[Optional[int], bool]:
    """Evaluate and record graduation milestones after a reviewed turn.

    Args:
        header: Mutable project header dictionary.

    Returns:
        Tuple of ``(milestone_offered, goal_reached)``.
    """
    if header["autonomy_mode"] != "learning":
        return None, False

    reviewed = header["reviewed_turns"]
    goal = header["graduation_goal"]
    if reviewed >= goal:
        return None, True

    offered = set(header["offered_milestones"])
    for candidate in MILESTONES_DESC:
        if (
            candidate < goal
            and reviewed >= candidate
            and candidate not in offered
        ):
            for lower in MILESTONES_DESC:
                if lower <= candidate:
                    offered.add(lower)
            header["offered_milestones"] = sorted(offered)
            return candidate, False
    return None, False


def _cmd_effective(args: argparse.Namespace) -> None:
    """Handle the ``effective`` subcommand.

    Args:
        args: Parsed CLI arguments.
    """
    workspace = Path(args.workspace)
    p_path = project_lessons_path(workspace)
    g_path = global_lessons_path()
    project_exists = p_path.exists()

    header, p_active, p_paused = _read_lessons_file(p_path, parse_header=True)
    _, g_active, _ = _read_lessons_file(g_path, parse_header=False)

    all_project = p_active + p_paused
    suppressed_rules = {item["rule"].lower() for item in all_project}
    suppressed_ids = {item["id"] for item in all_project}
    for item in all_project:
        if item["overrides"] is not None:
            suppressed_ids.add(item["overrides"])

    merged = [
        item
        for item in g_active
        if (
            item["rule"].lower() not in suppressed_rules
            and item["id"] not in suppressed_ids
        )
    ]
    merged.extend(p_active)

    if args.format == "markdown":
        if merged:
            lines = [
                f"- [{item['id']}] ({item['scope']}) {item['rule']} "
                f"— from: \"{item['words']}\""
                for item in merged
            ]
            sys.stdout.write("\n".join(lines) + "\n")
        return

    payload = _header_payload(header, project_exists)
    payload["lessons"] = merged
    payload["project_path"] = str(p_path)
    payload["global_path"] = str(g_path)
    sys.stdout.write(json.dumps(payload) + "\n")


def _cmd_add(args: argparse.Namespace) -> None:
    """Handle the ``add`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Raises:
        StoreError: If inputs fail validation.
    """
    words = _normalize_text(args.words, "--words")
    rule = _normalize_text(args.rule, "--rule")
    overrides: Optional[str] = None
    if args.overrides is not None:
        overrides = _validate_lesson_id(args.overrides, "--overrides")

    workspace = Path(args.workspace)
    if args.scope == "project":
        target = project_lessons_path(workspace)
        header, active, paused = _read_lessons_file(target, parse_header=True)
        saved = _upsert_entry(
            active, paused, "project", words, rule, args.source, overrides
        )
        _atomic_write(target, _render_lessons_file(header, active, paused))
    else:
        target = global_lessons_path()
        _, active, paused = _read_lessons_file(target, parse_header=False)
        saved = _upsert_entry(
            active, paused, "general", words, rule, args.source, overrides
        )
        _atomic_write(target, _render_lessons_file(None, active, paused))

    sys.stdout.write(json.dumps(saved) + "\n")


def _toggle_in_file(
    path: Path, lesson_id: str, new_status: str, parse_header: bool
) -> Optional[dict[str, Any]]:
    """Update a lesson's status inside one file if present.

    Args:
        path: Lessons file path.
        lesson_id: Validated lesson ID to locate.
        new_status: Desired status (``active`` or ``paused``).
        parse_header: Whether the file carries project autonomy bullets.

    Returns:
        Updated lesson dictionary if found, else ``None``.
    """
    if not path.exists():
        return None
    header, active, paused = _read_lessons_file(path, parse_header=parse_header)
    target_entry: Optional[dict[str, Any]] = None
    for bucket in (active, paused):
        for item in bucket:
            if item["id"] == lesson_id:
                target_entry = item
                break
        if target_entry is not None:
            break
    if target_entry is None:
        return None

    old_status = target_entry["status"]
    target_entry["status"] = new_status
    target_entry["updated"] = _today_utc()
    if old_status != new_status:
        active[:] = [item for item in active if item["id"] != lesson_id]
        paused[:] = [item for item in paused if item["id"] != lesson_id]
        if new_status == "active":
            active.append(target_entry)
        else:
            paused.append(target_entry)

    out_header = header if parse_header else None
    _atomic_write(path, _render_lessons_file(out_header, active, paused))
    return target_entry


def _cmd_set_status(args: argparse.Namespace) -> None:
    """Handle the ``set-status`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Raises:
        StoreError: If the ID is invalid or not found.
    """
    lesson_id = _validate_lesson_id(args.id, "--id")
    workspace = Path(args.workspace)
    candidates: list[tuple[Path, bool]] = []
    if args.scope in (None, "project"):
        candidates.append((project_lessons_path(workspace), True))
    if args.scope in (None, "general"):
        candidates.append((global_lessons_path(), False))

    for path, parse_header in candidates:
        updated = _toggle_in_file(path, lesson_id, args.status, parse_header)
        if updated is not None:
            sys.stdout.write(json.dumps(updated) + "\n")
            return

    raise StoreError(f"lesson ID not found: {lesson_id}")


def _cmd_promote(args: argparse.Namespace) -> None:
    """Handle the ``promote`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Raises:
        StoreError: If the ID is invalid or missing in the project file.
    """
    from_id = _validate_lesson_id(args.id, "--id")
    p_path = project_lessons_path(Path(args.workspace))
    _, p_active, p_paused = _read_lessons_file(p_path, parse_header=True)
    source_entry: Optional[dict[str, Any]] = None
    for item in p_active + p_paused:
        if item["id"] == from_id:
            source_entry = item
            break
    if source_entry is None:
        raise StoreError(f"project lesson ID not found: {from_id}")

    g_path = global_lessons_path()
    _, g_active, g_paused = _read_lessons_file(g_path, parse_header=False)
    promoted = _upsert_entry(
        g_active,
        g_paused,
        scope="general",
        words=source_entry["words"],
        rule=source_entry["rule"],
        source=source_entry["source"],
        overrides=None,
    )
    _atomic_write(g_path, _render_lessons_file(None, g_active, g_paused))

    payload = {
        "from_id": from_id,
        "to_id": promoted["id"],
        "global_path": str(g_path),
        "lesson": promoted,
    }
    sys.stdout.write(json.dumps(payload) + "\n")


def _cmd_record_review(args: argparse.Namespace) -> None:
    """Handle the ``record-review`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Raises:
        StoreError: If required correction arguments are missing or invalid.
    """
    workspace = Path(args.workspace)
    p_path = project_lessons_path(workspace)
    outcome = args.outcome

    if outcome == "skip":
        exists = p_path.exists()
        header, _, _ = _read_lessons_file(p_path, parse_header=True)
        payload = _header_payload(header, exists)
        payload.update(
            {
                "outcome": outcome,
                "milestone_offered": None,
                "goal_reached": False,
                "lesson": None,
            }
        )
        sys.stdout.write(json.dumps(payload) + "\n")
        return

    saved_lesson: Optional[dict[str, Any]] = None
    words = ""
    rule = ""
    if outcome == "correct":
        if args.words is None or args.rule is None:
            raise StoreError(
                "--words and --rule are required when --outcome is correct"
            )
        words = _normalize_text(args.words, "--words")
        rule = _normalize_text(args.rule, "--rule")

    header, p_active, p_paused = _read_lessons_file(p_path, parse_header=True)
    header["reviewed_turns"] += 1
    if outcome == "approve":
        header["approved_turns"] += 1

    milestone_offered, goal_reached = _apply_milestones(header)

    if outcome == "correct":
        if args.scope == "general":
            g_path = global_lessons_path()
            _, g_active, g_paused = _read_lessons_file(
                g_path, parse_header=False
            )
            saved_lesson = _upsert_entry(
                g_active,
                g_paused,
                scope="general",
                words=words,
                rule=rule,
                source="correction",
                overrides=None,
            )
            _atomic_write(
                g_path, _render_lessons_file(None, g_active, g_paused)
            )
        else:
            saved_lesson = _upsert_entry(
                p_active,
                p_paused,
                scope="project",
                words=words,
                rule=rule,
                source="correction",
                overrides=None,
            )

    _atomic_write(p_path, _render_lessons_file(header, p_active, p_paused))
    payload = _header_payload(header, project_configured=True)
    payload.update(
        {
            "outcome": outcome,
            "milestone_offered": milestone_offered,
            "goal_reached": goal_reached,
            "lesson": saved_lesson,
        }
    )
    sys.stdout.write(json.dumps(payload) + "\n")


def _cmd_set_mode(args: argparse.Namespace) -> None:
    """Handle the ``set-mode`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Raises:
        StoreError: If ``--goal`` is less than 1.
    """
    if args.goal is not None and args.goal < 1:
        raise StoreError(f"--goal must be >= 1, got {args.goal}")

    p_path = project_lessons_path(Path(args.workspace))
    header, active, paused = _read_lessons_file(p_path, parse_header=True)
    header["autonomy_mode"] = args.mode
    if args.goal is not None:
        header["graduation_goal"] = args.goal
    _atomic_write(p_path, _render_lessons_file(header, active, paused))

    payload = _header_payload(header, project_configured=True)
    sys.stdout.write(json.dumps(payload) + "\n")


def _build_parser() -> _ExitOneParser:
    """Build the CLI argument parser.

    Returns:
        Configured argument parser instance.
    """
    parser = _ExitOneParser(description="Conductor lessons store CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_eff = sub.add_parser("effective", help="List effective active lessons")
    p_eff.add_argument("--workspace", required=True)
    p_eff.add_argument(
        "--format", choices=("json", "markdown"), default="json"
    )
    p_eff.set_defaults(func=_cmd_effective)

    p_add = sub.add_parser("add", help="Add or update a lesson")
    p_add.add_argument("--workspace", required=True)
    p_add.add_argument("--scope", required=True, choices=SCOPES)
    p_add.add_argument("--words", required=True)
    p_add.add_argument("--rule", required=True)
    p_add.add_argument("--source", choices=SOURCES, default="manual")
    p_add.add_argument("--overrides", default=None)
    p_add.set_defaults(func=_cmd_add)

    p_stat = sub.add_parser("set-status", help="Set lesson status")
    p_stat.add_argument("--workspace", required=True)
    p_stat.add_argument("--id", required=True)
    p_stat.add_argument("--scope", choices=SCOPES, default=None)
    p_stat.add_argument("--status", required=True, choices=STATUSES)
    p_stat.set_defaults(func=_cmd_set_status)

    p_prom = sub.add_parser("promote", help="Promote project lesson to global")
    p_prom.add_argument("--workspace", required=True)
    p_prom.add_argument("--id", required=True)
    p_prom.set_defaults(func=_cmd_promote)

    p_rev = sub.add_parser("record-review", help="Record a review outcome")
    p_rev.add_argument("--workspace", required=True)
    p_rev.add_argument("--outcome", required=True, choices=OUTCOMES)
    p_rev.add_argument("--scope", choices=SCOPES, default="project")
    p_rev.add_argument("--words", default=None)
    p_rev.add_argument("--rule", default=None)
    p_rev.set_defaults(func=_cmd_record_review)

    p_mode = sub.add_parser("set-mode", help="Set project autonomy mode")
    p_mode.add_argument("--workspace", required=True)
    p_mode.add_argument("--mode", required=True, choices=AUTONOMY_MODES)
    p_mode.add_argument("--goal", type=int, default=None)
    p_mode.set_defaults(func=_cmd_set_mode)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """Entry point for the lessons store CLI.

    Args:
        argv: Optional list of CLI arguments (defaults to ``sys.argv[1:]``).

    Returns:
        Exit code (0 on success, 1 on failure).
    """
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
        args.func(args)
    except SystemExit as exc:
        code = exc.code if isinstance(exc.code, int) else EXIT_FAILURE
        return code
    except StoreError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return EXIT_FAILURE
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
