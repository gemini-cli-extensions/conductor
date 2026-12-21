#!/usr/bin/env python3
"""Stdlib Markdown decision log and anti-loop CLI for Conductor autonomy.

Manages the ``## Decision Log`` Markdown table inside standalone decision logs
or existing ``.epic/<slug>.md`` files without altering other sections.

Usage:
  python3 skills/conductor-learn/scripts/decision_log.py <command> [options]

Exit codes:
  0  success
  1  invalid arguments or malformed decision log table
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import NoReturn, Optional

EXIT_OK = 0
EXIT_FAILURE = 1

MODES = ("learning", "autonomous")
DECISIONS = ("Unblocked", "Retried", "Needs you", "Finished", "Skipped")
LOOP_ATTEMPT_DECISIONS = frozenset(("Unblocked", "Retried"))
RESOLVING_DECISIONS = frozenset(("Unblocked", "Retried", "Finished"))

_SECTION_HEADING = "## Decision Log"
_COLUMNS = (
    "Timestamp",
    "Mode",
    "Decision",
    "Target",
    "Signature",
    "Rule",
    "Action",
    "Why",
)
_ROW_KEYS = (
    "timestamp",
    "mode",
    "decision",
    "target",
    "signature",
    "rule",
    "action",
    "why",
)
_HEADER_LINE = "| " + " | ".join(_COLUMNS) + " |"
_SEPARATOR_LINE = "| " + " | ".join("---" for _ in _COLUMNS) + " |"
_CONTROL_WS_RE = re.compile(r"[ \t]*[\x00-\x1f\x7f]+[ \t]*")
_SEPARATOR_CELL_RE = re.compile(r"^:?-{3,}:?$")


class DecisionLogError(RuntimeError):
    """Raised on invalid input or malformed decision log content."""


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


def _now_utc() -> str:
    """Return current UTC timestamp formatted as ``YYYY-MM-DDTHH:MM:SSZ``.

    Returns:
        Formatted UTC ISO timestamp string.
    """
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _normalize_cell(text: str, field_name: str, required: bool = False) -> str:
    """Collapse control characters/newlines to single spaces and strip.

    Args:
        text: Raw cell text.
        field_name: Label used in error messages.
        required: Whether empty result should raise an error.

    Returns:
        Normalized single-line string.

    Raises:
        DecisionLogError: If ``required`` is True and normalized text is empty.
    """
    cleaned = _CONTROL_WS_RE.sub(" ", text).strip()
    if required and not cleaned:
        raise DecisionLogError(f"{field_name} must not be empty")
    return cleaned


def _escape_cell(text: str) -> str:
    """Escape backslashes and pipes for a Markdown table cell.

    Args:
        text: Unescaped single-line cell value.

    Returns:
        Escaped cell value safe for Markdown tables.
    """
    return text.replace("\\", "\\\\").replace("|", "\\|")


def _split_and_unescape_row(line: str, line_no: int) -> list[str]:
    """Split and unescape an 8-column Markdown table row in a single pass.

    Args:
        line: Raw stripped table row line.
        line_no: 1-based line number for error reporting.

    Returns:
        List of 8 unescaped, stripped cell strings.

    Raises:
        DecisionLogError: If the line is not a valid 8-column table row.
    """
    stripped = line.strip()
    if not stripped.startswith("|"):
        raise DecisionLogError(
            f"line {line_no}: expected table row starting with '|'"
        )

    cells: list[str] = []
    buf: list[str] = []
    idx = 1
    length = len(stripped)
    closed = False
    while idx < length:
        ch = stripped[idx]
        if ch == "\\" and idx + 1 < length:
            nxt = stripped[idx + 1]
            if nxt in ("\\", "|"):
                buf.append(nxt)
            else:
                buf.append("\\")
                buf.append(nxt)
            idx += 2
            continue
        if ch == "|":
            cells.append("".join(buf).strip())
            buf = []
            idx += 1
            if idx == length:
                closed = True
                break
            continue
        buf.append(ch)
        idx += 1

    if not closed or "".join(buf).strip():
        raise DecisionLogError(
            f"line {line_no}: expected table row ending with unescaped '|'"
        )
    if len(cells) != len(_COLUMNS):
        raise DecisionLogError(
            f"line {line_no}: expected {len(_COLUMNS)} columns, "
            f"got {len(cells)}"
        )
    return cells


def _is_separator_row(cells: list[str]) -> bool:
    """Return whether parsed cells represent a Markdown table separator row.

    Args:
        cells: Parsed table row cells.

    Returns:
        True when every cell matches a Markdown delimiter cell.
    """
    return all(_SEPARATOR_CELL_RE.fullmatch(cell) for cell in cells)


def _format_row(row: dict[str, str]) -> str:
    """Format a row dictionary as a Markdown table row line.

    Args:
        row: Dictionary containing all ``_ROW_KEYS``.

    Returns:
        Formatted Markdown table row string.
    """
    escaped = [_escape_cell(row[key]) for key in _ROW_KEYS]
    return "| " + " | ".join(escaped) + " |"


def _atomic_write(path: Path, content: str) -> None:
    """Atomically write UTF-8 text via sibling temporary file and replace.

    Args:
        path: Target file path.
        content: Full file content to write.

    Raises:
        DecisionLogError: If creating directories or writing fails.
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
        raise DecisionLogError(f"failed to write {path}: {exc}") from exc


def _find_section_bounds(lines: list[str]) -> Optional[tuple[int, int]]:
    """Locate the line index range of the ``## Decision Log`` section.

    Args:
        lines: Document lines without trailing newline characters.

    Returns:
        ``(heading_idx, end_idx)`` exclusive of the next ``## `` heading, or
        ``None`` if the section heading is absent.
    """
    start: Optional[int] = None
    for idx, line in enumerate(lines):
        if line.strip() == _SECTION_HEADING:
            start = idx
            break
    if start is None:
        return None
    end = len(lines)
    for idx in range(start + 1, len(lines)):
        if lines[idx].startswith("## "):
            end = idx
            break
    return start, end


def _read_rows(path: Path) -> tuple[bool, list[dict[str, str]]]:
    """Read and parse all decision log rows from ``path``.

    Args:
        path: Path to the Markdown file.

    Returns:
        Tuple of ``(exists, rows)``.

    Raises:
        DecisionLogError: If the file cannot be read or contains a bad row.
    """
    if not path.exists():
        return False, []
    try:
        content = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise DecisionLogError(f"failed to read {path}: {exc}") from exc

    lines = content.splitlines()
    bounds = _find_section_bounds(lines)
    if bounds is None:
        return True, []

    start, end = bounds
    rows: list[dict[str, str]] = []
    saw_header = False
    saw_sep = False
    for idx in range(start + 1, end):
        stripped = lines[idx].strip()
        if not stripped.startswith("|"):
            continue
        cells = _split_and_unescape_row(stripped, idx + 1)
        if not saw_header and tuple(cells) == _COLUMNS:
            saw_header = True
            continue
        if saw_header and not saw_sep and _is_separator_row(cells):
            saw_sep = True
            continue
        row = dict(zip(_ROW_KEYS, cells))
        rows.append(row)
    return True, rows


def _insert_row_into_content(content: str, row_line: str) -> str:
    """Insert a rendered row line into an existing Markdown document.

    Preserves all unrelated sections intact.

    Args:
        content: Existing file text.
        row_line: Formatted Markdown table row.

    Returns:
        Updated Markdown file text ending with a newline.
    """
    lines = content.splitlines()
    bounds = _find_section_bounds(lines)
    if bounds is None:
        out = list(lines)
        while out and not out[-1].strip():
            out.pop()
        if out:
            out.append("")
        out.extend([_SECTION_HEADING, "", _HEADER_LINE, _SEPARATOR_LINE])
        out.append(row_line)
        return "\n".join(out) + "\n"

    start, end = bounds
    last_table_idx: Optional[int] = None
    for idx in range(start + 1, end):
        if lines[idx].strip().startswith("|"):
            last_table_idx = idx

    if last_table_idx is not None:
        updated = (
            lines[: last_table_idx + 1]
            + [row_line]
            + lines[last_table_idx + 1 :]
        )
        return "\n".join(updated) + "\n"

    insert_at = end
    while insert_at > start + 1 and not lines[insert_at - 1].strip():
        insert_at -= 1

    block = ["", _HEADER_LINE, _SEPARATOR_LINE, row_line]

    trailing = lines[insert_at:]
    if trailing and trailing[0].strip():
        block.append("")
    updated = lines[:insert_at] + block + trailing
    return "\n".join(updated) + "\n"


def _cmd_append(args: argparse.Namespace) -> None:
    """Handle the ``append`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Raises:
        DecisionLogError: If inputs fail validation or file cannot be updated.
    """
    target = _normalize_cell(args.target, "--target", required=True)
    why = _normalize_cell(args.why, "--why", required=True)
    signature = _normalize_cell(args.signature, "--signature")
    rule = _normalize_cell(args.rule, "--rule")
    action = _normalize_cell(args.action, "--action")

    row = {
        "timestamp": _now_utc(),
        "mode": args.mode,
        "decision": args.decision,
        "target": target,
        "signature": signature,
        "rule": rule,
        "action": action,
        "why": why,
    }
    row_line = _format_row(row)
    path = Path(args.file)

    if not path.exists():
        content = "\n".join(
            [
                "# Supervisor Decision Log",
                "",
                _SECTION_HEADING,
                "",
                _HEADER_LINE,
                _SEPARATOR_LINE,
                row_line,
            ]
        ) + "\n"
    else:
        try:
            existing = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise DecisionLogError(f"failed to read {path}: {exc}") from exc
        content = _insert_row_into_content(existing, row_line)

    _atomic_write(path, content)
    sys.stdout.write(json.dumps(row) + "\n")


def _cmd_check_loop(args: argparse.Namespace) -> None:
    """Handle the ``check-loop`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Raises:
        DecisionLogError: If ``--target`` is empty or log table is malformed.
    """
    target = _normalize_cell(args.target, "--target", required=True)
    signature = _normalize_cell(args.signature, "--signature")
    _, rows = _read_rows(Path(args.file))

    attempts = sum(
        1
        for row in rows
        if (
            row["target"] == target
            and row["signature"] == signature
            and row["decision"] in LOOP_ATTEMPT_DECISIONS
        )
    )
    if attempts == 0:
        payload = {"allowed": True, "prior_attempts": 0, "escalate": None}
    else:
        payload = {
            "allowed": False,
            "prior_attempts": attempts,
            "escalate": "Needs you",
        }
    sys.stdout.write(json.dumps(payload) + "\n")


def _cmd_summary(args: argparse.Namespace) -> None:
    """Handle the ``summary`` subcommand.

    Args:
        args: Parsed CLI arguments.

    Raises:
        DecisionLogError: If the log table is malformed.
    """
    exists, rows = _read_rows(Path(args.file))
    counts = {decision: 0 for decision in DECISIONS}
    unresolved: dict[str, dict[str, str]] = {}

    for row in rows:
        decision = row["decision"]
        if decision in counts:
            counts[decision] += 1
        if decision == "Needs you":
            unresolved[row["target"]] = row
        elif decision in RESOLVING_DECISIONS:
            unresolved.pop(row["target"], None)

    payload = {
        "exists": exists,
        "total": len(rows),
        "counts": counts,
        "unresolved_needs_you": list(unresolved.values()),
    }
    sys.stdout.write(json.dumps(payload) + "\n")


def _build_parser() -> _ExitOneParser:
    """Build the CLI argument parser.

    Returns:
        Configured argument parser instance.
    """
    parser = _ExitOneParser(description="Conductor decision log CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_app = sub.add_parser("append", help="Append a decision log row")
    p_app.add_argument("--file", required=True)
    p_app.add_argument("--mode", required=True, choices=MODES)
    p_app.add_argument("--decision", required=True, choices=DECISIONS)
    p_app.add_argument("--target", required=True)
    p_app.add_argument("--why", required=True)
    p_app.add_argument("--signature", default="")
    p_app.add_argument("--rule", default="")
    p_app.add_argument("--action", default="")
    p_app.set_defaults(func=_cmd_append)

    p_chk = sub.add_parser("check-loop", help="Check repeated attempt loops")
    p_chk.add_argument("--file", required=True)
    p_chk.add_argument("--target", required=True)
    p_chk.add_argument("--signature", required=True)
    p_chk.set_defaults(func=_cmd_check_loop)

    p_sum = sub.add_parser("summary", help="Summarize decision log entries")
    p_sum.add_argument("--file", required=True)
    p_sum.set_defaults(func=_cmd_summary)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    """Entry point for the decision log CLI.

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
    except DecisionLogError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return EXIT_FAILURE
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
