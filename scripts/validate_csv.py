"""Claude Code PostToolUse hook: validate ReleaseIQ CSVs written by Write/Edit.

Reads the hook JSON from stdin, and for a project .csv file that looks like a ReleaseIQ
test-execution or defect report, runs the app's own loader and validators (src/data_loader.py,
src/data_validator.py). Nothing is re-implemented here, and nothing is written, so warnings stay
warnings and the rules cannot drift from the app.

Always exits 0 (feedback only, never blocks). Output is hook JSON: `additionalContext` is what
Claude sees; `systemMessage` is shown to the user. Unrelated files and bad input produce no output.
Never reads .env, never calls external services, never modifies the checked file.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.data_loader import DataLoadError, load_table  # noqa: E402
from src.data_validator import (  # noqa: E402
    DEFECT_COLUMNS,
    TEST_COLUMNS,
    _normalize_column,
    validate_defect_report,
    validate_test_report,
)

MAX_LINES = 15


def _target_path(payload) -> Path | None:
    """The edited .csv path if it is inside the project, else None."""
    if not isinstance(payload, dict) or payload.get("tool_name") not in ("Write", "Edit"):
        return None
    tool_input = payload.get("tool_input")
    raw = tool_input.get("file_path") if isinstance(tool_input, dict) else None
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        path = Path(raw)
        if not path.is_absolute():
            cwd = payload.get("cwd")
            path = Path(cwd if isinstance(cwd, str) and cwd else PROJECT_ROOT) / path
        path = path.resolve()
        path.relative_to(PROJECT_ROOT)
    except (OSError, ValueError, RuntimeError):
        return None
    return path if path.suffix.lower() == ".csv" and path.is_file() else None


def validate_file(path: Path) -> tuple[str, list[str], list[str]] | None:
    """Return (report name, errors, warnings), or None when the CSV is not a ReleaseIQ report."""
    try:
        df = load_table(path, path.name)
    except DataLoadError as exc:
        # Cannot read headers, so the schema is unknown; surface the loader's own message.
        return "CSV file", [str(exc)], []

    columns = {_normalize_column(c) for c in df.columns}
    if TEST_COLUMNS[0].lower() in columns:
        report = validate_test_report(df)
    elif DEFECT_COLUMNS[0].lower() in columns:
        historical = {"release_version", "resolution"} & columns
        report = validate_defect_report(df, historical=bool(historical))
    else:
        return None  # unrelated CSV
    return report.name, report.errors, report.warnings


def build_output(path: Path, name: str, errors: list[str], warnings: list[str]) -> dict:
    rel = path.relative_to(PROJECT_ROOT)
    if errors:
        head = f"ReleaseIQ CSV validation FAILED for {rel} ({name}): the app would reject this file."
    elif warnings:
        head = f"ReleaseIQ CSV validation passed with warnings for {rel} ({name}); the app still analyses it."
    else:
        head = f"ReleaseIQ CSV validation passed for {rel} ({name})."
    lines = [f"ERROR: {m}" for m in errors] + [f"WARNING: {m}" for m in warnings]
    if len(lines) > MAX_LINES:
        lines = lines[:MAX_LINES] + [f"... and {len(lines) - MAX_LINES} more"]
    message = "\n".join([head, *lines])
    return {
        "systemMessage": message,
        "hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": message},
    }


def main() -> int:
    try:
        payload = json.loads(sys.stdin.read())
    except (ValueError, OSError):
        return 0  # malformed hook input: stay silent, never block
    try:
        path = _target_path(payload)
        result = validate_file(path) if path else None
    except Exception:  # noqa: BLE001 - a hook must never break the editing session
        return 0
    if path and result:
        print(json.dumps(build_output(path, *result)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
