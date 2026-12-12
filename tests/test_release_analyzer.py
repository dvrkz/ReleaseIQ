"""T014 and T016: test execution and defect calculations (src/release_analyzer.py)."""
import math

from src.data_validator import validate_defect_report, validate_test_report
from src.release_analyzer import PASS_RATE_FORMULA, analyze_release


def _analyze(tests_df, defects_df):
    tests = validate_test_report(tests_df)
    defects = validate_defect_report(defects_df)
    assert tests.ok and defects.ok
    return analyze_release(tests.data, defects.data)


# ---- T014: test execution calculations -------------------------------------

def test_test_metrics_numbers(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"] * 4 + ["Failed", "Blocked"])
    defects = make_defect_df([("DEF-001", "Low", "Closed")])

    metrics = _analyze(tests, defects)

    assert metrics.total_tests == 6
    assert metrics.passed == 4
    assert metrics.failed == 1
    assert metrics.blocked == 1
    assert metrics.pass_rate == 66.67
    assert "Passed tests ÷ Total unique test cases" in PASS_RATE_FORMULA


def test_not_run_and_unknown_count_in_total_but_not_passed(make_test_df, make_defect_df):
    tests = make_test_df(["Passed", "Not Run", "Done", "Passed"])  # "Done" is unrecognised
    defects = make_defect_df([("DEF-001", "Low", "Closed")])

    metrics = _analyze(tests, defects)

    assert metrics.total_tests == 4
    assert metrics.passed == 2
    assert metrics.not_run == 1
    assert metrics.unknown_tests == 1
    assert metrics.pass_rate == 50.0


def test_failed_tests_ordered_by_priority(make_test_df, make_defect_df):
    # Priorities cycle Critical, High, Medium, Low: failed tests are #1 (Critical) and #4 (Low).
    tests = make_test_df(["Failed", "Passed", "Passed", "Failed"])
    defects = make_defect_df([("DEF-001", "Low", "Closed")])

    metrics = _analyze(tests, defects)

    assert list(metrics.failed_tests["Priority"]) == ["Critical", "Low"]


def test_module_table_has_one_row_per_module(make_test_df, make_defect_df):
    # Modules cycle Login, Accounts, Payments: 3 modules over 6 tests.
    tests = make_test_df(["Passed"] * 4 + ["Failed", "Blocked"])
    defects = make_defect_df([("DEF-001", "Low", "Closed")])

    table = _analyze(tests, defects).module_table

    assert sorted(table["Module"]) == ["Accounts", "Login", "Payments"]
    assert int(table["Total_Tests"].sum()) == 6
    row = table.set_index("Module").loc["Login"]
    assert row["Total_Tests"] == 2  # tests 1 and 4, both Passed
    assert row["Pass_Rate"] == 100.0


def test_module_with_no_tests_has_nan_pass_rate(make_test_df, make_defect_df):
    tests = make_test_df(["Passed", "Passed"])  # modules Login and Accounts only
    # Modules cycle Login, Accounts, Payments: DEF-003 is in Payments.
    defects = make_defect_df([("DEF-001", "Low", "Open"), ("DEF-002", "Low", "Open"), ("DEF-003", "Low", "Open")])

    table = _analyze(tests, defects).module_table.set_index("Module")

    assert math.isnan(table.loc["Payments", "Pass_Rate"])


# ---- T016: defect severity calculations ------------------------------------

def test_defect_counts(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"])
    defects = make_defect_df(
        [
            ("DEF-001", "Critical", "Open"),
            ("DEF-002", "Critical", "Open"),
            ("DEF-003", "High", "Open"),
            ("DEF-004", "Medium", "Closed"),
            ("DEF-005", "Low", "Closed"),
            ("DEF-006", "High", "Closed"),
        ]
    )

    metrics = _analyze(tests, defects)

    assert metrics.total_defects == 6
    assert metrics.open_defects == 3
    assert metrics.closed_defects == 3
    assert metrics.open_critical == 2
    assert metrics.open_high == 1
    assert list(metrics.open_critical_defects["Defect_ID"]) == ["DEF-001", "DEF-002"]


def test_unknown_defect_status_counts_as_open(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"])
    defects = make_defect_df([("DEF-101", "Low", "Closed"), ("DEF-102", "Medium", "Maybe")])

    metrics = _analyze(tests, defects)

    assert metrics.open_defects == 1
    assert metrics.closed_defects == 1


def test_unknown_severity_is_not_counted_as_critical_or_high(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"])
    defects = make_defect_df([("DEF-201", "Blocker", "Open"), ("DEF-202", "Critical", "Closed")])

    metrics = _analyze(tests, defects)

    assert metrics.open_unknown_severity == 1
    assert metrics.open_critical == 0
    assert metrics.open_high == 0


# ---- T017: repeated descriptions -------------------------------------------

def test_repeated_descriptions(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"])
    defects = make_defect_df(
        [
            ("DEF-001", "High", "Open"),
            ("DEF-002", "High", "Open"),
            ("DEF-003", "Low", "Closed"),
            ("DEF-004", "Low", "Open"),
        ]
    )
    defects.loc[0, "Description"] = "Payment timeout"
    defects.loc[1, "Description"] = "payment timeout!"
    defects.loc[2, "Description"] = "(no description)"
    defects.loc[3, "Description"] = "(no description)"

    repeated = _analyze(tests, defects).repeated_descriptions

    assert len(repeated) == 1  # "(no description)" is ignored
    assert repeated[0]["count"] == 2
    assert repeated[0]["defect_ids"] == ["DEF-001", "DEF-002"]
