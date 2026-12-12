"""Validation and cleaning of uploaded release data.

Rules applied to every uploaded table (also documented in the README):

* Column names are matched case-insensitively; spaces and hyphens count as underscores.
* Required columns must exist, otherwise the file is rejected with a clear message.
* Rows with a blank ID are skipped and reported.
* Duplicate IDs: the FIRST occurrence is kept and later rows are ignored and reported,
  so every test case or defect is counted exactly once.
* Unrecognised Status / Severity / Priority values become "Unknown".
  - Unknown test statuses count toward total tests but never as passed.
  - Unknown defect statuses are treated as OPEN (conservative: they block a release
    until someone confirms their state).
* Free text is cleaned: control characters removed, whitespace collapsed, length capped.
  Uploaded text is only ever displayed or sent as data, never executed.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from .config import MAX_TEXT_LEN

TEST_COLUMNS = ["Test_Case_ID", "Test_Scenario", "Module", "Status", "Priority"]
DEFECT_COLUMNS = ["Defect_ID", "Description", "Module", "Severity", "Status"]
HISTORICAL_COLUMNS = DEFECT_COLUMNS + ["Release_Version", "Resolution"]

TEST_STATUS_LABELS = ["Passed", "Failed", "Blocked", "Not Run", "Unknown"]
SEVERITY_LABELS = ["Critical", "High", "Medium", "Low", "Unknown"]
PRIORITY_LABELS = ["Critical", "High", "Medium", "Low", "Unknown"]

TEST_STATUS_MAP = {
    "pass": "Passed",
    "passed": "Passed",
    "fail": "Failed",
    "failed": "Failed",
    "blocked": "Blocked",
    "not run": "Not Run",
    "not executed": "Not Run",
    "skip": "Not Run",
    "skipped": "Not Run",
}
SEVERITY_MAP = {"critical": "Critical", "high": "High", "medium": "Medium", "med": "Medium", "low": "Low"}
PRIORITY_MAP = SEVERITY_MAP
OPEN_STATUSES = {"open", "new", "in progress", "reopened", "active", "assigned", "in review", "to do", "todo"}
CLOSED_STATUSES = {
    "closed", "fixed", "resolved", "verified", "done", "rejected", "duplicate",
    "cancelled", "canceled", "wont fix", "won't fix",
}

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_WHITESPACE = re.compile(r"\s+")


def clean_text(value, max_len: int = MAX_TEXT_LEN) -> str:
    """Return a safe, single-line, length-capped version of a cell value."""
    if value is None:
        return ""
    if isinstance(value, float) and pd.isna(value):
        return ""
    text = _CONTROL_CHARS.sub(" ", str(value))
    text = _WHITESPACE.sub(" ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def _key(value) -> str:
    """Normalised lookup key for status / severity matching ("In_Progress" -> "in progress")."""
    text = clean_text(value, 100).lower()
    return re.sub(r"[\s_\-]+", " ", text).strip()


def _normalize_column(name) -> str:
    return re.sub(r"[\s\-]+", "_", str(name).strip()).lower()


@dataclass
class ValidationReport:
    name: str
    data: pd.DataFrame | None = None
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    stats: dict = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.errors and self.data is not None


def _map_columns(df: pd.DataFrame, required: list[str]) -> tuple[dict, list[str]]:
    lookup = {_normalize_column(c): c for c in df.columns}
    mapping, missing = {}, []
    for col in required:
        source = lookup.get(col.lower())
        if source is None:
            missing.append(col)
        else:
            mapping[col] = source
    return mapping, missing


def _canonical_modules(series: pd.Series) -> pd.Series:
    """Make 'payments' and 'Payments' one module, using the most common spelling."""
    best: dict[str, tuple[str, int]] = {}
    for value, count in Counter(series.tolist()).items():
        key = value.lower()
        if key not in best or count > best[key][1]:
            best[key] = (value, count)
    return series.map(lambda v: best[v.lower()][0])


def _unknown_message(column: str, raw_values: pd.Series, effect: str) -> str:
    examples = sorted({v if v else "(blank)" for v in raw_values})[:5]
    shown = ", ".join(f'"{e}"' for e in examples)
    return (
        f"{len(raw_values)} row(s) have unrecognised {column} value(s) (e.g. {shown}). "
        f"They are {effect}."
    )


def _prepare(df: pd.DataFrame, required: list[str], report: ValidationReport) -> pd.DataFrame | None:
    """Shared steps: columns, cleaning, blank IDs, duplicates, module names."""
    mapping, missing = _map_columns(df, required)
    if missing:
        found = ", ".join(str(c) for c in df.columns) or "none"
        report.errors.append(
            f"Missing required column(s): {', '.join(missing)}. Columns found in the file: {found}."
        )
        return None

    out = pd.DataFrame(
        {col: df[mapping[col]].map(clean_text) for col in required}, index=df.index
    )
    report.stats["rows_read"] = int(len(df))
    id_col = required[0]

    blank = out[id_col] == ""
    if blank.any():
        rows = [str(i + 2) for i in df.index[blank][:10]]  # +2: header row + 1-based numbering
        report.warnings.append(
            f"{int(blank.sum())} row(s) have a blank {id_col} and were skipped "
            f"(spreadsheet row numbers: {', '.join(rows)})."
        )
        report.stats["blank_id_rows"] = int(blank.sum())
        out = out.loc[~blank]

    dup = out[id_col].duplicated(keep="first")
    if dup.any():
        dup_ids = out.loc[dup, id_col].unique()[:10]
        report.warnings.append(
            f"{int(dup.sum())} duplicate {id_col} row(s) found (e.g. {', '.join(dup_ids)}). "
            "Only the first occurrence of each ID is used, so each item is counted once."
        )
        report.stats["duplicate_rows_ignored"] = int(dup.sum())
        out = out.loc[~dup]

    out = out.reset_index(drop=True)
    if out.empty:
        report.errors.append("No usable rows remain after validation (all IDs were blank).")
        return None

    if (out["Module"] == "").any():
        count = int((out["Module"] == "").sum())
        report.warnings.append(f"{count} row(s) have a blank Module and are grouped as 'Unspecified'.")
        out["Module"] = out["Module"].replace("", "Unspecified")
    out["Module"] = _canonical_modules(out["Module"])
    return out


def validate_test_report(df: pd.DataFrame | None) -> ValidationReport:
    report = ValidationReport(name="Test Execution Report")
    if df is None or df.empty:
        report.errors.append("The test execution report contains no data rows.")
        return report

    out = _prepare(df, TEST_COLUMNS, report)
    if out is None:
        return report

    raw_status = out["Status"]
    out["Status"] = raw_status.map(lambda v: TEST_STATUS_MAP.get(_key(v), "Unknown"))
    unknown = raw_status[out["Status"] == "Unknown"]
    if len(unknown):
        report.warnings.append(
            _unknown_message("Status", unknown, "counted as Unknown: included in total tests, never as passed")
        )

    raw_priority = out["Priority"]
    out["Priority"] = raw_priority.map(lambda v: PRIORITY_MAP.get(_key(v), "Unknown"))
    unknown_p = raw_priority[out["Priority"] == "Unknown"]
    if len(unknown_p):
        report.warnings.append(_unknown_message("Priority", unknown_p, "shown as Unknown priority"))

    report.data = out
    report.stats["rows_used"] = int(len(out))
    return report


def _defect_status(value) -> str:
    key = _key(value)
    if key in OPEN_STATUSES:
        return "Open"
    if key in CLOSED_STATUSES:
        return "Closed"
    return "Unknown"


def validate_defect_report(df: pd.DataFrame | None, historical: bool = False) -> ValidationReport:
    name = "Historical Defect Report" if historical else "Current Defect Report"
    report = ValidationReport(name=name)
    if df is None or df.empty:
        report.errors.append(f"The {name.lower()} contains no data rows.")
        return report

    columns = HISTORICAL_COLUMNS if historical else DEFECT_COLUMNS
    out = _prepare(df, columns, report)
    if out is None:
        return report

    raw_severity = out["Severity"]
    out["Severity"] = raw_severity.map(lambda v: SEVERITY_MAP.get(_key(v), "Unknown"))
    unknown_sev = raw_severity[out["Severity"] == "Unknown"]
    if len(unknown_sev):
        report.warnings.append(_unknown_message("Severity", unknown_sev, "shown as Unknown severity and not counted as Critical or High"))

    raw_status = out["Status"]
    out["Status"] = raw_status.map(_defect_status)
    unknown_status = raw_status[out["Status"] == "Unknown"]
    if len(unknown_status):
        report.warnings.append(_unknown_message("Status", unknown_status, "labelled Unknown and counted as open (unresolved) for risk assessment"))

    if (out["Description"] == "").any():
        count = int((out["Description"] == "").sum())
        report.warnings.append(f"{count} row(s) have no description.")
        out["Description"] = out["Description"].replace("", "(no description)")

    if historical:
        if (out["Release_Version"] == "").any():
            count = int((out["Release_Version"] == "").sum())
            report.warnings.append(f"{count} historical defect(s) have no Release_Version (shown as 'Unknown').")
            out["Release_Version"] = out["Release_Version"].replace("", "Unknown")
        if (out["Resolution"] == "").any():
            out["Resolution"] = out["Resolution"].replace("", "Not recorded")

    report.data = out
    report.stats["rows_used"] = int(len(out))
    return report


def validate_release_info(project_name, release_version, planned_date) -> tuple[dict, list[str]]:
    """Check the release form fields. Returns (cleaned values, errors)."""
    errors: list[str] = []
    name = clean_text(project_name, 100)
    version = clean_text(release_version, 50)
    date_text = clean_text(planned_date, 20)

    if not name:
        errors.append("Project name is required.")
    if not version:
        errors.append("Release version is required (for example 2.4.0).")
    try:
        parsed = date.fromisoformat(date_text)
        date_text = parsed.isoformat()
    except ValueError:
        errors.append("Planned release date must use YYYY-MM-DD format (for example 2027-01-15).")

    return {"project_name": name, "release_version": version, "planned_date": date_text}, errors
