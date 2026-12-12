"""Isolated tests for scripts/validate_csv.py (the Claude Code PostToolUse hook helper).

Runs the script as a subprocess with hook-style JSON on stdin. Uses only temp-style files inside the
project (cleaned up) and no network, API key or .env access.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPT = ROOT / "scripts" / "validate_csv.py"
SETTINGS = ROOT / ".claude" / "settings.json"

VALID_TEST = "Test_Case_ID,Test_Scenario,Module,Status,Priority\nTC-1,Login works,Login,Passed,High\n"
MISSING_STATUS = "Test_Case_ID,Test_Scenario,Module,Priority\nTC-1,Login works,Login,High\n"
ODD_STATUS_DEFECT = "Defect_ID,Description,Module,Severity,Status\nD-1,Crash,Login,High,Weird\n"
UNRELATED = "name,age\nAda,36\n"


@pytest.fixture
def project_file():
    created: list[Path] = []

    def make(name: str, content: str) -> Path:
        path = ROOT / name
        path.write_text(content, encoding="utf-8")
        created.append(path)
        return path

    yield make
    for path in created:
        path.unlink(missing_ok=True)


def run_hook(payload, raw: str | None = None) -> tuple[int, str]:
    stdin = raw if raw is not None else json.dumps(payload)
    proc = subprocess.run([sys.executable, str(SCRIPT)], input=stdin, capture_output=True, text=True, timeout=60)
    return proc.returncode, proc.stdout


def write_payload(path, tool="Write") -> dict:
    return {"hook_event_name": "PostToolUse", "tool_name": tool, "cwd": str(ROOT),
            "tool_input": {"file_path": str(path)}}


def context(out: str) -> str:
    data = json.loads(out)
    assert data["hookSpecificOutput"]["hookEventName"] == "PostToolUse"
    return data["hookSpecificOutput"]["additionalContext"]


def test_valid_csv_reports_pass(project_file):
    code, out = run_hook(write_payload(project_file("_hook_valid.csv", VALID_TEST)))
    assert code == 0 and "passed for _hook_valid.csv" in context(out)
    assert "ERROR" not in context(out) and "WARNING" not in context(out)


def test_invalid_csv_reports_missing_column(project_file):
    code, out = run_hook(write_payload(project_file("_hook_bad.csv", MISSING_STATUS), tool="Edit"))
    assert code == 0  # feedback only, never blocks
    assert "FAILED" in context(out) and "Missing required column(s): Status" in context(out)


def test_warnings_stay_warnings(project_file):
    code, out = run_hook(write_payload(project_file("_hook_warn.csv", ODD_STATUS_DEFECT)))
    text = context(out)
    assert code == 0 and "passed with warnings" in text and "WARNING" in text and "ERROR" not in text


def test_unrelated_csv_is_skipped(project_file):
    assert run_hook(write_payload(project_file("_hook_other.csv", UNRELATED))) == (0, "")


def test_non_csv_file_is_skipped(project_file):
    assert run_hook(write_payload(project_file("_hook_note.txt", VALID_TEST))) == (0, "")


def test_csv_outside_project_is_skipped(tmp_path):
    outside = tmp_path / "t.csv"
    outside.write_text(VALID_TEST, encoding="utf-8")
    assert run_hook(write_payload(outside)) == (0, "")


def test_other_tools_are_ignored(project_file):
    payload = write_payload(project_file("_hook_read.csv", MISSING_STATUS), tool="Read")
    assert run_hook(payload) == (0, "")


def test_relative_path_uses_cwd(project_file):
    project_file("_hook_rel.csv", MISSING_STATUS)
    payload = {"tool_name": "Write", "cwd": str(ROOT), "tool_input": {"file_path": "_hook_rel.csv"}}
    assert "FAILED" in context(run_hook(payload)[1])


def test_input_file_is_not_modified(project_file):
    path = project_file("_hook_same.csv", MISSING_STATUS)
    before = path.read_bytes()
    run_hook(write_payload(path))
    assert path.read_bytes() == before


@pytest.mark.parametrize("raw", ["", "not json", "[]", "null", '{"tool_name": "Write"}',
                                 '{"tool_name": "Write", "tool_input": {"file_path": 5}}',
                                 '{"tool_name": "Write", "tool_input": {"file_path": "/no/such/file.csv"}}'])
def test_malformed_or_invalid_input_is_safe(raw):
    assert run_hook(None, raw=raw) == (0, "")


def test_settings_keep_session_start_and_add_post_tool_use():
    hooks = json.loads(SETTINGS.read_text(encoding="utf-8"))["hooks"]
    assert "Welcome to ReleaseIQ Development!" in json.dumps(hooks["SessionStart"])
    entry = hooks["PostToolUse"][0]
    assert entry["matcher"] == "Write|Edit"
    assert "scripts/validate_csv.py" in entry["hooks"][0]["command"]
