"""Tests for the SYNTHETIC DEMO DATA generator (Phase 1). No network and no API key are used."""
from __future__ import annotations

import socket
from pathlib import Path

import gradio as gr
import pandas as pd
import pytest

import app
from src import demo_generator as dg
from src.config import BASE_DIR, DEMO_MAX_DEFECT_ROWS, DEMO_MAX_TEST_ROWS
from src.data_loader import load_table
from src.data_validator import (
    DEFECT_COLUMNS,
    TEST_COLUMNS,
    validate_defect_report,
    validate_test_report,
)
from src.release_analyzer import analyze_release
from src.risk_engine import ReleaseCriteria, evaluate_release

SEEDS = range(25)


def _clean_validation(dataset):
    tests = validate_test_report(dataset.tests)
    defects = validate_defect_report(dataset.defects)
    for report in (tests, defects):
        assert report.errors == []
        assert report.warnings == []  # no unknown or unrecognised values, no duplicates
    return tests, defects


def _analyze(tests_df, defects_df):
    tests = validate_test_report(tests_df)
    defects = validate_defect_report(defects_df)
    metrics = analyze_release(tests.data, defects.data)
    return metrics, evaluate_release(metrics, ReleaseCriteria())


# ---- schema and validity ---------------------------------------------------

@pytest.mark.parametrize("scenario", dg.SCENARIOS)
def test_all_scenarios_produce_valid_schemas(scenario):
    for seed in SEEDS:
        data = dg.generate_demo_data(scenario, 30, 12, seed=seed)
        assert list(data.tests.columns) == TEST_COLUMNS
        assert list(data.defects.columns) == DEFECT_COLUMNS
        _clean_validation(data)


def test_random_scenario_resolves_to_a_concrete_profile_and_uses_all_of_them():
    resolved = {dg.generate_demo_data("Random", 10, 5, seed=s).resolved for s in range(60)}
    assert resolved == set(dg.CONCRETE_PROFILES)
    for scenario in dg.CONCRETE_PROFILES:
        assert dg.generate_demo_data(scenario, 10, 5, seed=1).resolved == scenario


# ---- determinism and variety -----------------------------------------------

def test_same_seed_is_identical():
    a = dg.generate_demo_data("High Risk", 40, 15, seed=123)
    b = dg.generate_demo_data("High Risk", 40, 15, seed=123)
    pd.testing.assert_frame_equal(a.tests, b.tests)
    pd.testing.assert_frame_equal(a.defects, b.defects)


def test_different_seeds_differ():
    a = dg.generate_demo_data("Moderate Risk", 40, 15, seed=1)
    b = dg.generate_demo_data("Moderate Risk", 40, 15, seed=2)
    assert not a.tests.equals(b.tests)
    assert not a.defects.equals(b.defects)


def test_unseeded_generations_differ_and_use_fresh_seeds():
    runs = [dg.generate_demo_data("Moderate Risk", 40, 15) for _ in range(5)]
    assert len({r.seed for r in runs}) == 5
    assert len({r.tests.to_csv() for r in runs}) == 5


# ---- IDs, counts and module consistency ------------------------------------

@pytest.mark.parametrize("tests,defects", [(1, 1), (7, 3), (30, 12), (200, 80), (DEMO_MAX_TEST_ROWS, DEMO_MAX_DEFECT_ROWS)])
def test_row_counts_and_unique_ids(tests, defects):
    for scenario in dg.SCENARIOS:
        data = dg.generate_demo_data(scenario, tests, defects, seed=5)
        assert len(data.tests) == tests
        assert len(data.defects) == defects
        assert data.tests["Test_Case_ID"].is_unique
        assert data.defects["Defect_ID"].is_unique


def test_defect_modules_always_appear_in_the_test_report():
    for seed in SEEDS:
        for tests, defects in [(2, 30), (5, 12), (30, 12)]:
            data = dg.generate_demo_data("Random", tests, defects, seed=seed)
            assert set(data.tests["Module"]) <= set(dg.MODULE_NAMES)
            assert set(data.defects["Module"]) <= set(data.tests["Module"])


# ---- scenario profiles ------------------------------------------------------

def _stats(scenario, tests=60, defects=30):
    rates, crit_high = [], []
    for seed in range(40):
        data = dg.generate_demo_data(scenario, tests, defects, seed=seed)
        metrics, _ = _analyze(data.tests, data.defects)
        rates.append(metrics.pass_rate)
        crit_high.append(metrics.open_critical + metrics.open_high)
    return sum(rates) / len(rates), sum(crit_high) / len(crit_high)


def test_profiles_order_risk_from_healthy_to_high():
    healthy, moderate, high = (_stats(s) for s in dg.CONCRETE_PROFILES)
    assert healthy[0] > moderate[0] > high[0]  # pass rate falls
    assert healthy[1] < moderate[1] < high[1]  # open Critical + High defects rise
    assert healthy[0] >= 95 and high[0] < 80


def test_healthy_has_no_open_critical_and_few_high():
    for seed in SEEDS:
        data = dg.generate_demo_data("Healthy", 30, 12, seed=seed)
        metrics, decision = _analyze(data.tests, data.defects)
        assert metrics.open_critical == 0
        assert metrics.blocked == 0
        assert decision.status == "GO"


def test_high_risk_is_no_go_with_open_serious_defects():
    for seed in SEEDS:
        data = dg.generate_demo_data("High Risk", 30, 12, seed=seed)
        metrics, decision = _analyze(data.tests, data.defects)
        assert decision.status == "NO-GO"
        assert metrics.failed > 0
        assert metrics.open_critical + metrics.open_high > 0


# ---- request validation -----------------------------------------------------

@pytest.mark.parametrize("scenario,tests,defects", [
    ("Healthy", 0, 5),
    ("Healthy", 5, 0),
    ("Healthy", DEMO_MAX_TEST_ROWS + 1, 5),
    ("Healthy", 5, DEMO_MAX_DEFECT_ROWS + 1),
    ("Healthy", 2.5, 5),
    ("Healthy", None, 5),
    ("Healthy", 5, "abc"),
    ("Healthy", float("nan"), 5),
    ("Not a scenario", 5, 5),
    (None, 5, 5),
])
def test_invalid_requests_are_rejected(scenario, tests, defects):
    assert dg.validate_request(scenario, tests, defects)
    with pytest.raises(ValueError):
        dg.generate_demo_data(scenario, tests, defects, seed=1)


def test_float_counts_from_gradio_are_accepted():
    data = dg.generate_demo_data("Healthy", 12.0, 4.0, seed=1)
    assert (len(data.tests), len(data.defects)) == (12, 4)


# ---- CSV export, storage and analysis ---------------------------------------

def test_csv_files_are_loadable_and_analyzable():
    for scenario in dg.SCENARIOS:
        test_path, defect_path, _ = dg.create_demo_files(scenario, 30, 12)
        tests_df = load_table(test_path, "Test execution report")
        defects_df = load_table(defect_path, "Current defect report")
        assert list(tests_df.columns) == TEST_COLUMNS
        assert list(defects_df.columns) == DEFECT_COLUMNS
        metrics, decision = _analyze(tests_df, defects_df)
        assert metrics.total_tests == 30
        assert decision.status in {"GO", "CONDITIONAL GO", "NO-GO"}


def test_files_are_outside_project_unique_and_labelled():
    seen = set()
    for _ in range(4):
        test_path, defect_path, _ = dg.create_demo_files("Random", 5, 3)
        for path in (test_path, defect_path):
            resolved = Path(path).resolve()
            assert BASE_DIR not in resolved.parents  # never inside the project (or sample_data/)
            assert resolved.name.startswith(dg.FILE_PREFIX)
            assert resolved.suffix == ".csv"
            assert resolved not in seen
            seen.add(resolved)
        assert Path(test_path).parent == Path(defect_path).parent


def test_sample_data_is_not_modified(tmp_path):
    folder = BASE_DIR / "sample_data"
    before = {p.name: p.stat().st_mtime_ns for p in folder.iterdir()}
    dg.create_demo_files("High Risk", 20, 8)
    after = {p.name: p.stat().st_mtime_ns for p in folder.iterdir()}
    assert before == after


def test_status_message_is_labelled_and_never_shows_the_seed(monkeypatch):
    monkeypatch.setattr(dg.secrets, "randbits", lambda bits: 4242424242424242)
    _, _, message = dg.create_demo_files("Healthy", 10, 4)
    assert dg.SYNTHETIC_LABEL in message
    assert "4242424242424242" not in message
    assert "customer" in message


def test_generation_makes_no_network_calls(monkeypatch):
    def blocked(*args, **kwargs):
        raise AssertionError("network access is not allowed in Phase 1")

    monkeypatch.setattr(socket, "socket", blocked)
    monkeypatch.setattr("requests.post", blocked)
    dg.create_demo_files("Random", 20, 8)


def test_generated_text_has_no_csv_formula_prefixes():
    data = dg.generate_demo_data("Random", 100, 50, seed=3)
    assert not data.tests["Test_Scenario"].str.match(r"^[=+\-@]").any()
    assert not data.defects["Description"].str.match(r"^[=+\-@]").any()


# ---- app wiring -------------------------------------------------------------

def test_handler_returns_files_and_status():
    test_path, defect_path, status = app.generate_demo_data_files("High Risk", 25, 10)
    assert Path(test_path).is_file() and Path(defect_path).is_file()
    assert dg.SYNTHETIC_LABEL in status
    assert len(pd.read_csv(test_path)) == 25
    assert len(pd.read_csv(defect_path)) == 10


def test_handler_shows_readable_error_and_no_files():
    test_path, defect_path, status = app.generate_demo_data_files("Healthy", 0, 5)
    assert test_path is None and defect_path is None
    assert "riq-error" in status and "Number of test cases" in status


def test_handler_survives_unexpected_failure(monkeypatch):
    def boom(*args):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(app, "create_demo_files", boom)
    test_path, defect_path, status = app.generate_demo_data_files("Healthy", 5, 5)
    assert test_path is None and defect_path is None
    assert "secret internal detail" not in status


def test_demo_tab_has_controls_and_no_seed_field():
    demo = app.build_app()
    blocks = list(demo.blocks.values())
    assert any(isinstance(b, gr.Button) and b.value == "Generate Demo Data" for b in blocks)
    dropdown = [b for b in blocks if isinstance(b, gr.Dropdown) and b.label == "Scenario"][0]
    assert [c[0] for c in dropdown.choices] == ["Healthy", "Moderate Risk", "High Risk", "Random"]
    labels = [getattr(b, "label", None) for b in blocks]
    for expected in ("Number of test cases", "Number of defects",
                     "Download Test Execution CSV", "Download Defect Report CSV"):
        assert expected in labels
    assert not any(label and "seed" in str(label).lower() for label in labels)
    handlers = [f for f in demo.fns.values() if f.fn is app.generate_demo_data_files]
    assert len(handlers) == 1
    assert len(handlers[0].outputs) == 3
