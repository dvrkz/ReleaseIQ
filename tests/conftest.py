"""Shared pytest fixtures. All data is synthetic; no real release data is used.

The datasets match the rules in src/data_validator.py:
* test rows: Test_Case_ID, Test_Scenario, Module, Status, Priority
* defect rows: Defect_ID, Description, Module, Severity, Status
* every value is text (the app reads uploads with dtype=str)
"""
from __future__ import annotations

import pandas as pd
import pytest
from openpyxl import Workbook

TEST_COLUMNS = ["Test_Case_ID", "Test_Scenario", "Module", "Status", "Priority"]
DEFECT_COLUMNS = ["Defect_ID", "Description", "Module", "Severity", "Status"]
MODULES = ["Login", "Accounts", "Payments"]
PRIORITIES = ["Critical", "High", "Medium", "Low"]


def _build_tests(statuses: list[str]) -> pd.DataFrame:
    """One test row per status; IDs, modules and priorities cycle deterministically."""
    rows = [
        {
            "Test_Case_ID": f"TC-{i:03d}",
            "Test_Scenario": f"Scenario {i}",
            "Module": MODULES[(i - 1) % len(MODULES)],
            "Status": status,
            "Priority": PRIORITIES[(i - 1) % len(PRIORITIES)],
        }
        for i, status in enumerate(statuses, start=1)
    ]
    return pd.DataFrame(rows, columns=TEST_COLUMNS, dtype=str)


def _build_defects(rows: list[tuple[str, str, str]]) -> pd.DataFrame:
    """rows: (Defect_ID, Severity, Status) tuples."""
    records = [
        {
            "Defect_ID": defect_id,
            "Description": f"Synthetic defect {defect_id}",
            "Module": MODULES[i % len(MODULES)],
            "Severity": severity,
            "Status": status,
        }
        for i, (defect_id, severity, status) in enumerate(rows)
    ]
    return pd.DataFrame(records, columns=DEFECT_COLUMNS, dtype=str)


# Four-test, three-defect baseline: valid input, not a GO case.
VALID_TEST_STATUSES = ["Passed", "Passed", "Failed", "Blocked"]
VALID_DEFECTS = [
    ("DEF-001", "Critical", "Open"),
    ("DEF-002", "High", "Closed"),
    ("DEF-003", "Medium", "Open"),
]

# 20 tests, 19 passed (95.0%). With default criteria: GO.
GO_TEST_STATUSES = ["Passed"] * 19 + ["Failed"]
GO_DEFECTS = [
    ("DEF-101", "Critical", "Closed"),
    ("DEF-102", "High", "Closed"),
    ("DEF-103", "Medium", "Closed"),
    ("DEF-104", "Low", "Open"),
]

# Same tests as GO. Three open High defects (limit is 2): CONDITIONAL GO (R4).
CONDITIONAL_DEFECTS = [
    ("DEF-201", "High", "Open"),
    ("DEF-202", "High", "Open"),
    ("DEF-203", "High", "Open"),
    ("DEF-204", "Low", "Closed"),
]

# 20 tests, 19 passed, 1 blocked: R3 fails. One open Critical: R2 fails. NO-GO.
NOGO_TEST_STATUSES = ["Passed"] * 19 + ["Blocked"]
NOGO_DEFECTS = [
    ("DEF-301", "Critical", "Open"),
    ("DEF-302", "High", "Open"),
    ("DEF-303", "Medium", "Closed"),
    ("DEF-304", "Low", "Open"),
]


@pytest.fixture
def valid_test_df() -> pd.DataFrame:
    return _build_tests(VALID_TEST_STATUSES)


@pytest.fixture
def valid_defect_df() -> pd.DataFrame:
    return _build_defects(VALID_DEFECTS)


@pytest.fixture
def go_test_df() -> pd.DataFrame:
    return _build_tests(GO_TEST_STATUSES)


@pytest.fixture
def go_defect_df() -> pd.DataFrame:
    return _build_defects(GO_DEFECTS)


@pytest.fixture
def conditional_test_df() -> pd.DataFrame:
    return _build_tests(GO_TEST_STATUSES)


@pytest.fixture
def conditional_defect_df() -> pd.DataFrame:
    return _build_defects(CONDITIONAL_DEFECTS)


@pytest.fixture
def nogo_test_df() -> pd.DataFrame:
    return _build_tests(NOGO_TEST_STATUSES)


@pytest.fixture
def nogo_defect_df() -> pd.DataFrame:
    return _build_defects(NOGO_DEFECTS)


@pytest.fixture
def write_csv(tmp_path):
    """Return a helper that writes UTF-8 text to tmp_path/name and returns the path."""

    def _write(name: str, text: str):
        path = tmp_path / name
        path.write_text(text, encoding="utf-8")
        return path

    return _write


@pytest.fixture
def write_xlsx(tmp_path):
    """Return a helper that writes rows (first row = header) to tmp_path/name as .xlsx."""

    def _write(name: str, rows: list[list]):
        path = tmp_path / name
        workbook = Workbook()
        sheet = workbook.active
        for row in rows:
            sheet.append(list(row))
        workbook.save(path)
        return path

    return _write


@pytest.fixture
def make_test_df():
    """Factory: make_test_df(statuses) -> clean test DataFrame (one row per status)."""
    return _build_tests


@pytest.fixture
def make_defect_df():
    """Factory: make_defect_df([(Defect_ID, Severity, Status), ...]) -> defect DataFrame."""
    return _build_defects
