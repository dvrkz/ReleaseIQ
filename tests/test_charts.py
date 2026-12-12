"""T035: Plotly dashboard figures (src/charts.py). Uses synthetic data only."""
import pandas as pd
import plotly.graph_objects as go
import pytest

from src.charts import (
    AMBER,
    GREEN,
    RED,
    defects_by_module_fig,
    defects_by_severity_fig,
    module_pass_rate_fig,
    status_distribution_fig,
)
from src.config import DEFAULT_MIN_PASS_RATE
from src.data_validator import DEFECT_COLUMNS, TEST_COLUMNS, validate_defect_report, validate_test_report
from src.release_analyzer import analyze_release
from src.risk_engine import validate_criteria

CRITERIA = validate_criteria(DEFAULT_MIN_PASS_RATE, 0, 2, 0)[0]


def _analyze(tests_df, defects_df):
    tests = validate_test_report(tests_df)
    defects = validate_defect_report(defects_df)
    assert tests.ok and defects.ok
    return analyze_release(tests.data, defects.data)


def _all_figures(metrics):
    return [
        status_distribution_fig(metrics),
        defects_by_severity_fig(metrics),
        defects_by_module_fig(metrics),
        module_pass_rate_fig(metrics, CRITERIA),
    ]


@pytest.fixture
def go_metrics(go_test_df, go_defect_df):
    return _analyze(go_test_df, go_defect_df)


def test_each_function_returns_a_figure(go_metrics):
    for fig in _all_figures(go_metrics):
        assert isinstance(fig, go.Figure)


def test_status_figure_has_five_categories_and_green_passed_bar(go_metrics):
    fig = status_distribution_fig(go_metrics)

    bar = fig.data[0]
    assert list(bar.x) == ["Passed", "Failed", "Blocked", "Not Run", "Unknown"]
    assert list(bar.y) == [19, 1, 0, 0, 0]
    assert bar.marker.color[0] == GREEN


def test_severity_figure_stacks_open_and_closed(go_metrics):
    fig = defects_by_severity_fig(go_metrics)

    open_trace, closed_trace = fig.data
    assert open_trace.name == "Open" and closed_trace.name == "Closed"
    assert fig.layout.barmode == "stack"
    # GO fixture: Low is the only open defect; Critical, High and Medium are closed.
    assert list(open_trace.y) == [0, 0, 0, 1, 0]
    assert list(closed_trace.y) == [1, 1, 1, 0, 0]


def test_module_defect_figure_counts_match_metrics(go_metrics):
    fig = defects_by_module_fig(go_metrics)

    open_trace, closed_trace = fig.data
    assert sum(open_trace.y) == go_metrics.open_defects
    assert sum(open_trace.y) + sum(closed_trace.y) == go_metrics.total_defects


def test_module_pass_rate_colours_follow_rules(make_test_df, make_defect_df):
    # Modules cycle Login, Accounts, Payments (10 tests each).
    # Login 100 % (green), Accounts 90 % (amber: within 5 points below 95), Payments 50 % (red).
    statuses = []
    for i in range(30):
        if i % 3 == 0:
            statuses.append("Passed")
        elif i % 3 == 1:
            statuses.append("Failed" if i == 28 else "Passed")
        else:
            statuses.append("Passed" if i % 2 == 0 else "Failed")
    metrics = _analyze(make_test_df(statuses), make_defect_df([("DEF-001", "Low", "Closed")]))

    fig = module_pass_rate_fig(metrics, CRITERIA)

    colours = dict(zip(fig.data[0].x, fig.data[0].marker.color))
    assert colours == {"Login": GREEN, "Accounts": AMBER, "Payments": RED}


def test_module_without_tests_is_excluded_without_error(make_test_df, make_defect_df):
    tests = make_test_df(["Passed", "Passed"])  # Login and Accounts only
    defects = make_defect_df(
        [("DEF-001", "Low", "Open"), ("DEF-002", "Low", "Open"), ("DEF-003", "Low", "Open")]
    )  # DEF-003 is in Payments, which has no tests

    fig = module_pass_rate_fig(_analyze(tests, defects), CRITERIA)

    assert "Payments" not in list(fig.data[0].x)
    assert set(fig.data[0].x) == {"Login", "Accounts"}


def test_zero_defects_does_not_raise(make_test_df):
    tests = validate_test_report(make_test_df(["Passed", "Failed"])).data
    metrics = analyze_release(tests, pd.DataFrame(columns=DEFECT_COLUMNS))

    for fig in _all_figures(metrics):
        assert isinstance(fig, go.Figure)


def test_no_data_at_all_returns_placeholders():
    metrics = analyze_release(pd.DataFrame(columns=TEST_COLUMNS), pd.DataFrame(columns=DEFECT_COLUMNS))

    for fig in _all_figures(metrics):
        assert isinstance(fig, go.Figure)
        assert len(fig.data) == 0  # nothing to plot, placeholder text only
        assert fig.layout.annotations[0].text
