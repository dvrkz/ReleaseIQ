"""Deterministic release metrics calculated from validated data.

Every number shown in ReleaseIQ comes from this module. Nothing is estimated
or generated.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field

import pandas as pd

from .data_validator import PRIORITY_LABELS, SEVERITY_LABELS, TEST_STATUS_LABELS

PASS_RATE_FORMULA = (
    "Test Pass % = Passed tests ÷ Total unique test cases × 100. "
    "Failed, Blocked, Not Run and Unknown tests all stay in the denominator."
)
PRIORITY_RANK = {label: i for i, label in enumerate(PRIORITY_LABELS)}
SEVERITY_RANK = {label: i for i, label in enumerate(SEVERITY_LABELS)}


@dataclass
class ReleaseMetrics:
    total_tests: int
    status_counts: dict
    passed: int
    failed: int
    blocked: int
    not_run: int
    unknown_tests: int
    pass_rate: float
    total_defects: int
    open_defects: int
    closed_defects: int
    open_critical: int
    open_high: int
    open_medium: int
    open_low: int
    open_unknown_severity: int
    severity_counts_all: dict
    severity_counts_open: dict
    module_table: pd.DataFrame
    failed_tests: pd.DataFrame
    blocked_tests: pd.DataFrame
    open_critical_defects: pd.DataFrame
    open_high_defects: pd.DataFrame
    repeated_descriptions: list = field(default_factory=list)
    formula: str = PASS_RATE_FORMULA


def _norm_description(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", text.lower()).strip()


def _find_repeated_descriptions(defects: pd.DataFrame, limit: int = 10) -> list[dict]:
    groups: dict[str, list[str]] = {}
    texts: dict[str, str] = {}
    for _, row in defects.iterrows():
        key = _norm_description(row["Description"])
        if not key or key == "no description":
            continue
        groups.setdefault(key, []).append(row["Defect_ID"])
        texts.setdefault(key, row["Description"])
    repeated = [
        {"description": texts[k], "count": len(ids), "defect_ids": ids}
        for k, ids in groups.items()
        if len(ids) >= 2
    ]
    repeated.sort(key=lambda d: (-d["count"], d["description"]))
    return repeated[:limit]


def _module_table(tests: pd.DataFrame, defects: pd.DataFrame) -> pd.DataFrame:
    modules = sorted(set(tests["Module"]) | set(defects["Module"]))
    rows = []
    for module in modules:
        t = tests[tests["Module"] == module]
        d = defects[defects["Module"] == module]
        total = len(t)
        passed = int((t["Status"] == "Passed").sum())
        open_d = d[d["Status"] != "Closed"]
        rows.append(
            {
                "Module": module,
                "Total_Tests": total,
                "Passed": passed,
                "Failed": int((t["Status"] == "Failed").sum()),
                "Blocked": int((t["Status"] == "Blocked").sum()),
                "Not_Run": int((t["Status"] == "Not Run").sum()),
                "Unknown_Status": int((t["Status"] == "Unknown").sum()),
                "Pass_Rate": round(passed / total * 100, 2) if total else math.nan,
                "Total_Defects": len(d),
                "Open_Defects": len(open_d),
                "Open_Critical": int((open_d["Severity"] == "Critical").sum()),
                "Open_High": int((open_d["Severity"] == "High").sum()),
            }
        )
    return pd.DataFrame(rows)


def analyze_release(tests: pd.DataFrame, defects: pd.DataFrame) -> ReleaseMetrics:
    """Compute all release metrics from validated test and defect tables.

    Expects the cleaned DataFrames produced by ``data_validator``.
    Defect status: "Open" and "Unknown" both count as open (conservative).
    """
    status_counts = {label: int((tests["Status"] == label).sum()) for label in TEST_STATUS_LABELS}
    total_tests = len(tests)
    passed = status_counts["Passed"]
    pass_rate = round(passed / total_tests * 100, 2) if total_tests else 0.0

    is_open = defects["Status"] != "Closed"
    open_defects = defects[is_open]
    severity_all = {label: int((defects["Severity"] == label).sum()) for label in SEVERITY_LABELS}
    severity_open = {label: int((open_defects["Severity"] == label).sum()) for label in SEVERITY_LABELS}

    def by_priority(frame: pd.DataFrame) -> pd.DataFrame:
        ranked = frame.assign(_rank=frame["Priority"].map(PRIORITY_RANK))
        return ranked.sort_values(["_rank", "Test_Case_ID"]).drop(columns="_rank")

    failed = by_priority(tests[tests["Status"] == "Failed"])
    blocked = by_priority(tests[tests["Status"] == "Blocked"])
    open_crit = open_defects[open_defects["Severity"] == "Critical"].sort_values("Defect_ID")
    open_high = open_defects[open_defects["Severity"] == "High"].sort_values("Defect_ID")

    return ReleaseMetrics(
        total_tests=total_tests,
        status_counts=status_counts,
        passed=passed,
        failed=status_counts["Failed"],
        blocked=status_counts["Blocked"],
        not_run=status_counts["Not Run"],
        unknown_tests=status_counts["Unknown"],
        pass_rate=pass_rate,
        total_defects=len(defects),
        open_defects=int(is_open.sum()),
        closed_defects=int((~is_open).sum()),
        open_critical=severity_open["Critical"],
        open_high=severity_open["High"],
        open_medium=severity_open["Medium"],
        open_low=severity_open["Low"],
        open_unknown_severity=severity_open["Unknown"],
        severity_counts_all=severity_all,
        severity_counts_open=severity_open,
        module_table=_module_table(tests, defects),
        failed_tests=failed.reset_index(drop=True),
        blocked_tests=blocked.reset_index(drop=True),
        open_critical_defects=open_crit.reset_index(drop=True),
        open_high_defects=open_high.reset_index(drop=True),
        repeated_descriptions=_find_repeated_descriptions(defects),
    )
