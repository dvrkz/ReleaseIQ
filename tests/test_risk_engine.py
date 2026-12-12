"""T019: GO / CONDITIONAL GO / NO-GO decision rules (src/risk_engine.py)."""
from src.data_validator import validate_defect_report, validate_test_report
from src.release_analyzer import analyze_release
from src.risk_engine import evaluate_release, module_risk_table, validate_criteria

DEFAULT_CRITERIA = validate_criteria(95, 0, 2, 0)[0]  # min 95 %, 0 Critical, 2 High, 0 blocked


def _analyze(tests_df, defects_df):
    tests = validate_test_report(tests_df)
    defects = validate_defect_report(defects_df)
    assert tests.ok and defects.ok
    return analyze_release(tests.data, defects.data)


def _decide(tests_df, defects_df):
    tests = validate_test_report(tests_df)
    defects = validate_defect_report(defects_df)
    assert tests.ok and defects.ok
    return evaluate_release(analyze_release(tests.data, defects.data), DEFAULT_CRITERIA)


def _rule_ids(decision):
    return [r.rule_id for r in decision.triggered]


def test_all_rules_pass_gives_go(go_test_df, go_defect_df):
    decision = _decide(go_test_df, go_defect_df)

    assert decision.status == "GO"
    assert decision.triggered == []
    assert decision.color == "GREEN"


def test_open_high_above_limit_gives_conditional_go(conditional_test_df, conditional_defect_df):
    decision = _decide(conditional_test_df, conditional_defect_df)

    assert decision.status == "CONDITIONAL GO"
    assert _rule_ids(decision) == ["R4"]
    assert decision.color == "AMBER"


def test_open_critical_and_blocked_give_no_go(nogo_test_df, nogo_defect_df):
    decision = _decide(nogo_test_df, nogo_defect_df)

    assert decision.status == "NO-GO"
    assert _rule_ids(decision) == ["R2", "R3"]
    assert decision.color == "RED"


def test_pass_rate_just_below_minimum_gives_no_go(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"] * 949 + ["Failed"] * 51)  # 94.9 %
    defects = make_defect_df([("DEF-001", "Low", "Closed")])

    decision = _decide(tests, defects)

    assert decision.status == "NO-GO"
    assert _rule_ids(decision) == ["R1"]
    assert decision.triggered[0].actual == 94.9
    assert decision.triggered[0].limit == 95


def test_single_open_critical_gives_no_go(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"] * 20)
    defects = make_defect_df([("DEF-001", "Critical", "Open")])

    decision = _decide(tests, defects)

    assert decision.status == "NO-GO"
    assert _rule_ids(decision) == ["R2"]


def test_single_blocked_test_gives_no_go(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"] * 19 + ["Blocked"])
    defects = make_defect_df([("DEF-001", "Low", "Closed")])

    decision = _decide(tests, defects)

    assert decision.status == "NO-GO"
    assert _rule_ids(decision) == ["R3"]


def test_critical_and_high_failures_together_give_no_go(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"] * 20)
    defects = make_defect_df(
        [
            ("DEF-001", "Critical", "Open"),
            ("DEF-002", "High", "Open"),
            ("DEF-003", "High", "Open"),
            ("DEF-004", "High", "Open"),
        ]
    )

    decision = _decide(tests, defects)

    assert decision.status == "NO-GO"  # a mandatory rule outranks the advisory R4
    assert _rule_ids(decision) == ["R2", "R4"]


def test_triggered_rules_report_actual_and_limit(nogo_test_df, nogo_defect_df):
    decision = _decide(nogo_test_df, nogo_defect_df)

    for rule in decision.triggered:
        assert rule.actual is not None
        assert rule.limit is not None
        assert rule.explanation


def test_advisory_note_defers_to_human_team(go_test_df, go_defect_df):
    decision = _decide(go_test_df, go_defect_df)

    assert "human release team" in decision.advisory_note


# ---- T020: criteria validation ---------------------------------------------

def test_validate_criteria():
    criteria, errors = validate_criteria(101, 0, 2, 0)
    assert criteria is None
    assert any("between 0 and 100" in e for e in errors)

    criteria, errors = validate_criteria(95, -1, 2, 0)
    assert criteria is None
    assert any("Maximum open critical defects" in e and "whole number" in e for e in errors)

    criteria, errors = validate_criteria(95, "abc", 2, 0)
    assert criteria is None
    assert any("whole number" in e for e in errors)

    criteria, errors = validate_criteria(95, 0, 2.5, 0)
    assert criteria is None
    assert any("Maximum open high-severity defects" in e and "whole number" in e for e in errors)

    criteria, errors = validate_criteria(95, 0, 2, 0)
    assert errors == []
    assert criteria.min_pass_rate == 95.0
    assert criteria.max_open_critical == 0
    assert criteria.max_open_high == 2
    assert criteria.max_blocked == 0


# ---- T021: module risk table -----------------------------------------------

def test_module_risk_table(make_test_df, make_defect_df):
    # Modules cycle Login, Accounts, Payments. All tests pass, so pass rate is 100 % everywhere.
    tests = make_test_df(["Passed"] * 6)
    defects = make_defect_df(
        [
            ("DEF-001", "Critical", "Open"),  # Login
            ("DEF-002", "High", "Open"),      # Accounts
            ("DEF-003", "Low", "Closed"),     # Payments
        ]
    )

    table = module_risk_table(_analyze(tests, defects).module_table, DEFAULT_CRITERIA).set_index("Module")

    assert table.loc["Login", "Risk_Level"] == "High"
    assert table.loc["Accounts", "Risk_Level"] == "Moderate"
    assert table.loc["Payments", "Risk_Level"] == "Low"
    assert (table["Risk_Reason"].str.len() > 0).all()
