"""Tests for the optional AI enrichment of the Demo Data Generator. OpenRouter is always mocked."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest
import requests

import app
from src import ai_analyzer
from src import demo_generator as dg
from src.config import (
    AI_DEMO_MAX_ITEMS,
    AI_DEMO_MAX_OUTPUT_TOKENS,
    AI_DEMO_TEXT_MAX_CHARS,
    OpenRouterSettings,
)
from src.data_validator import validate_defect_report, validate_test_report
from src.release_analyzer import analyze_release
from src.risk_engine import ReleaseCriteria, evaluate_release

SETTINGS = OpenRouterSettings(api_key="sk-test-not-real", model="test/model")
NO_KEY = OpenRouterSettings(api_key="", model="test/model")


@pytest.fixture(autouse=True)
def no_real_http(monkeypatch):
    """Any test that forgets to mock the transport fails instead of reaching OpenRouter."""
    def blocked(*args, **kwargs):
        raise AssertionError("real HTTP request attempted")

    monkeypatch.setattr(ai_analyzer.requests, "post", blocked)


class FakeResponse:
    def __init__(self, status=200, content=None, body=None):
        self.status_code = status
        self._body = body if body is not None else {"choices": [{"message": {"content": content}}]}

    def json(self):
        return self._body


def install(monkeypatch, response=None, exc=None):
    calls = []

    def fake_post(url, **kwargs):
        calls.append({"url": url, **kwargs})
        if exc is not None:
            raise exc
        return response

    monkeypatch.setattr(ai_analyzer.requests, "post", fake_post)
    return calls


def dataset(scenario="Moderate Risk", tests=30, defects=12, seed=7):
    return dg.generate_demo_data(scenario, tests, defects, seed=seed)


def ai_reply(data, test_text="Verify the {m} flow completes and shows a confirmation",
             defect_text="The {m} screen shows an outdated value after saving", limit=AI_DEMO_MAX_ITEMS):
    reply = {
        "tests": [{"id": r.Test_Case_ID, "text": test_text.format(m=r.Module)}
                  for r in data.tests.head(limit).itertuples()],
        "defects": [{"id": r.Defect_ID, "text": defect_text.format(m=r.Module)}
                    for r in data.defects.head(limit).itertuples()],
    }
    return json.dumps(reply)


def _decision_fingerprint(data):
    tests, defects = validate_test_report(data.tests), validate_defect_report(data.defects)
    metrics = analyze_release(tests.data, defects.data)
    decision = evaluate_release(metrics, ReleaseCriteria())
    return (decision.status, metrics.total_tests, metrics.passed, metrics.failed, metrics.blocked,
            metrics.open_critical, metrics.open_high, round(metrics.pass_rate, 6))


# ---- valid response -----------------------------------------------------------

def test_valid_ai_reply_rewrites_only_the_two_text_columns(monkeypatch):
    data = dataset()
    calls = install(monkeypatch, FakeResponse(content=ai_reply(data)))

    out, enriched, message = dg.enrich_with_ai(data, SETTINGS)

    assert enriched and "AI-generated" in message
    assert len(calls) == 1
    # the first rows carry AI wording, later rows keep the Python text
    assert out.tests["Test_Scenario"].iloc[0].startswith("Verify the")
    assert out.defects["Description"].iloc[0].endswith("after saving")
    assert out.tests["Test_Scenario"].iloc[AI_DEMO_MAX_ITEMS:].equals(data.tests["Test_Scenario"].iloc[AI_DEMO_MAX_ITEMS:])
    # everything else is untouched
    for col in ("Test_Case_ID", "Module", "Status", "Priority"):
        pd.testing.assert_series_equal(out.tests[col], data.tests[col])
    for col in ("Defect_ID", "Module", "Severity", "Status"):
        pd.testing.assert_series_equal(out.defects[col], data.defects[col])
    assert (out.seed, out.resolved) == (data.seed, data.resolved)
    assert validate_test_report(out.tests).warnings == [] and validate_defect_report(out.defects).warnings == []


def test_fenced_json_is_accepted(monkeypatch):
    data = dataset()
    install(monkeypatch, FakeResponse(content="```json\n" + ai_reply(data) + "\n```"))
    assert dg.enrich_with_ai(data, SETTINGS)[1] is True


def test_ids_the_ai_invents_or_repeats_are_ignored(monkeypatch):
    data = dataset()
    reply = json.loads(ai_reply(data))
    reply["tests"].append({"id": "TC-999", "text": "An invented test that must be ignored"})
    reply["tests"].append({"id": "TC-001", "text": "A second text for the same id is ignored"})
    install(monkeypatch, FakeResponse(content=json.dumps(reply)))
    out, enriched, _ = dg.enrich_with_ai(data, SETTINGS)
    assert enriched and len(out.tests) == len(data.tests)
    assert "TC-999" not in set(out.tests["Test_Case_ID"])
    assert not out.tests["Test_Scenario"].str.contains("second text").any()


def test_request_is_bounded_and_synthetic_only(monkeypatch):
    data = dataset("High Risk", tests=200, defects=100)
    calls = install(monkeypatch, FakeResponse(content=ai_reply(data)))
    dg.enrich_with_ai(data, SETTINGS)

    body = calls[0]["json"]
    assert body["max_tokens"] == AI_DEMO_MAX_OUTPUT_TOKENS
    assert body["temperature"] == 0.9
    payload = json.loads(body["messages"][1]["content"].removeprefix("<data>").removesuffix("</data>"))
    assert len(payload["tests"]) == AI_DEMO_MAX_ITEMS and len(payload["defects"]) == AI_DEMO_MAX_ITEMS
    assert set(payload["tests"][0]) == {"id", "module", "priority"}
    assert set(payload["defects"][0]) == {"id", "module", "severity"}
    sent = json.dumps(body["messages"])
    assert "sk-test-not-real" not in sent
    # existing Python wording is not sent either, only IDs, modules and priority/severity
    assert data.tests["Test_Scenario"].iloc[0] not in sent
    assert calls[0]["timeout"] == ai_analyzer.AI_TIMEOUT_SECONDS


def test_default_risk_insight_request_is_unchanged(monkeypatch):
    calls = install(monkeypatch, FakeResponse(content="ok"))
    assert ai_analyzer.call_openrouter([], SETTINGS) == "ok"
    assert calls[0]["json"]["max_tokens"] == ai_analyzer.AI_MAX_OUTPUT_TOKENS
    assert calls[0]["json"]["temperature"] == 0.2


# ---- failures fall back to the Python dataset ----------------------------------

def _assert_fallback(data, out, enriched, message):
    assert enriched is False
    assert message.startswith(dg.AI_FALLBACK_PREFIX)
    assert "Python-generated dataset was used" in message
    pd.testing.assert_frame_equal(out.tests, data.tests)
    pd.testing.assert_frame_equal(out.defects, data.defects)


@pytest.mark.parametrize("content", [
    "this is not json",
    "",
    "[]",
    '{"tests": "nope", "defects": 5}',
    '{"tests": [], "defects": []}',
    '{"tests": [{"id": "TC-001", "text": 42}], "defects": [{"id": "DEF-001"}]}',
    '{"tests": [{"id": "TC-777", "text": "An id that was never requested"}]}',
])
def test_invalid_json_or_content_falls_back(monkeypatch, content):
    data = dataset()
    install(monkeypatch, FakeResponse(content=content))
    _assert_fallback(data, *dg.enrich_with_ai(data, SETTINGS))


def test_missing_api_key_makes_no_request(monkeypatch):
    data = dataset()
    calls = install(monkeypatch, FakeResponse(content=ai_reply(data)))
    out, enriched, message = dg.enrich_with_ai(data, NO_KEY)
    _assert_fallback(data, out, enriched, message)
    assert "API key" in message
    assert calls == []


def test_timeout_falls_back(monkeypatch):
    data = dataset()
    install(monkeypatch, exc=requests.Timeout())
    out, enriched, message = dg.enrich_with_ai(data, SETTINGS)
    _assert_fallback(data, out, enriched, message)
    assert "did not respond" in message


@pytest.mark.parametrize("status", [401, 403])
def test_authentication_failure_falls_back(monkeypatch, status):
    data = dataset()
    install(monkeypatch, FakeResponse(status=status, body={}))
    out, enriched, message = dg.enrich_with_ai(data, SETTINGS)
    _assert_fallback(data, out, enriched, message)
    assert "key was rejected" in message
    assert "sk-test-not-real" not in message


@pytest.mark.parametrize("status,exc", [(429, None), (500, None), (None, requests.ConnectionError())])
def test_other_service_failures_fall_back(monkeypatch, status, exc):
    data = dataset()
    install(monkeypatch, FakeResponse(status=status, body={}) if status else None, exc=exc)
    _assert_fallback(data, *dg.enrich_with_ai(data, SETTINGS))


def test_unexpected_exception_falls_back_without_leaking(monkeypatch):
    data = dataset()

    def boom(*args, **kwargs):
        raise RuntimeError("secret internal detail")

    monkeypatch.setattr(dg, "call_openrouter", boom)
    out, enriched, message = dg.enrich_with_ai(data, SETTINGS)
    _assert_fallback(data, out, enriched, message)
    assert "secret internal detail" not in message


# ---- formula injection and text validation --------------------------------------

@pytest.mark.parametrize("raw,expected", [
    ("=HYPERLINK(\"http://x\",\"click\")", None),  # link inside is rejected outright
    ("=SUM(A1:A9) of the transfer totals shown", "SUM(A1:A9) of the transfer totals shown"),
    ("+cmd|' /C calc'!A0 appears in the field", "cmd|' /C calc'!A0 appears in the field"),
    ("-2+3 is shown for the balance total", "2+3 is shown for the balance total"),
    ("@SUM(1,1) is displayed in the title", "SUM(1,1) is displayed in the title"),
    ("\t=1+1 appears in the confirmation text", "1+1 appears in the confirmation text"),
    ("  == -+@ Balance shown twice after save", "Balance shown twice after save"),
    ("Page\x00 shows\x07 stale balance", "Page shows stale balance"),
    ("Multi\nline\r\ntext is collapsed to one line", "Multi line text is collapsed to one line"),
    ("short", None),
    ("12345678 90", None),
    ("Contact support@example.com for the fix", None),
    ("See www.example.com for the steps", None),
    (None, None),
    (123, None),
])
def test_sanitize_ai_text(raw, expected):
    assert dg.sanitize_ai_text(raw) == expected


def test_long_text_is_capped():
    out = dg.sanitize_ai_text("Valid words " * 40)
    assert out is not None and len(out) <= AI_DEMO_TEXT_MAX_CHARS


def test_formula_injection_never_reaches_the_csv(monkeypatch):
    data = dataset()
    reply = json.loads(ai_reply(data))
    payloads = ["=1+1 shown in the total field", "+SUM(A1) shown in the total field",
                "-2+3 shown in the total field", "@NOW shown nowhere", "\t=cmd shown in the total field"]
    for i, text in enumerate(payloads):
        reply["tests"][i]["text"] = text
        reply["defects"][i]["text"] = text
    install(monkeypatch, FakeResponse(content=json.dumps(reply)))

    test_path, defect_path, message = dg.create_demo_files("Moderate Risk", 30, 12, use_ai=True, settings=SETTINGS)
    for path, column in ((test_path, "Test_Scenario"), (defect_path, "Description")):
        frame = pd.read_csv(path, dtype=str)
        assert not frame[column].str.match(r"^[\s=+\-@]").any()
        assert not frame.apply(lambda col: col.str.match(r"^[\s=+\-@]")).any().any()


# ---- decisions stay deterministic -------------------------------------------------

@pytest.mark.parametrize("scenario", dg.CONCRETE_PROFILES)
def test_ai_enrichment_never_changes_metrics_or_decision(monkeypatch, scenario):
    for seed in range(10):
        data = dataset(scenario, seed=seed)
        install(monkeypatch, FakeResponse(content=ai_reply(data)))
        out, enriched, _ = dg.enrich_with_ai(data, SETTINGS)
        assert enriched
        assert _decision_fingerprint(out) == _decision_fingerprint(data)


def test_ai_reply_cannot_change_statuses_even_if_it_tries(monkeypatch):
    data = dataset("Healthy")
    reply = json.loads(ai_reply(data))
    reply["tests"][0].update({"status": "Failed", "module": "Hacked", "priority": "Low"})
    reply["defects"][0].update({"severity": "Critical", "status": "Open"})
    reply["extra_rows"] = [{"id": "TC-900", "text": "A brand new extra row"}]
    install(monkeypatch, FakeResponse(content=json.dumps(reply)))
    out, enriched, _ = dg.enrich_with_ai(data, SETTINGS)
    assert enriched
    assert _decision_fingerprint(out) == _decision_fingerprint(data)
    pd.testing.assert_series_equal(out.tests["Status"], data.tests["Status"])
    pd.testing.assert_series_equal(out.defects["Severity"], data.defects["Severity"])
    assert len(out.tests) == len(data.tests)


# ---- create_demo_files and the UI handler ---------------------------------------

def test_default_generation_does_not_use_ai(monkeypatch):
    # the autouse guard fails the test if any HTTP request is attempted
    _, _, message = dg.create_demo_files("Healthy", 10, 5)
    assert "AI" not in message


def test_create_demo_files_with_ai_writes_enriched_valid_csvs(monkeypatch):
    def respond(url, **kwargs):
        content = json.loads(kwargs["json"]["messages"][1]["content"].removeprefix("<data>").removesuffix("</data>"))
        reply = {
            "tests": [{"id": t["id"], "text": f"Check the {t['module']} journey for a {t['priority']} case"}
                      for t in content["tests"]],
            "defects": [{"id": d["id"], "text": f"{d['severity']} issue in {d['module']} after saving data"}
                        for d in content["defects"]],
        }
        return FakeResponse(content=json.dumps(reply))

    monkeypatch.setattr(ai_analyzer.requests, "post", respond)
    test_path, defect_path, message = dg.create_demo_files("High Risk", 20, 8, use_ai=True, settings=SETTINGS)
    tests = pd.read_csv(test_path, dtype=str)
    defects = pd.read_csv(defect_path, dtype=str)
    assert len(tests) == 20 and len(defects) == 8
    assert tests["Test_Scenario"].str.startswith("Check the").all()
    assert defects["Description"].str.contains("after saving data").all()
    assert tests["Test_Case_ID"].is_unique and defects["Defect_ID"].is_unique
    assert validate_test_report(tests).ok and validate_defect_report(defects).ok
    assert dg.SYNTHETIC_LABEL in message and "AI-generated" in message
    assert not Path(test_path).resolve().is_relative_to(Path(app.__file__).resolve().parent)


def test_create_demo_files_falls_back_and_still_writes_valid_csvs(monkeypatch):
    install(monkeypatch, FakeResponse(content="not json"))
    test_path, defect_path, message = dg.create_demo_files("Healthy", 15, 6, use_ai=True, settings=SETTINGS)
    assert dg.AI_FALLBACK_PREFIX in message
    assert validate_test_report(pd.read_csv(test_path, dtype=str)).ok
    assert validate_defect_report(pd.read_csv(defect_path, dtype=str)).ok


def test_offline_fallback_when_the_network_is_down(monkeypatch):
    install(monkeypatch, exc=requests.ConnectionError())
    test_path, defect_path, message = dg.create_demo_files("Moderate Risk", 30, 12, use_ai=True, settings=SETTINGS)
    assert "Could not reach the AI service" in message
    assert len(pd.read_csv(test_path)) == 30 and len(pd.read_csv(defect_path)) == 12


def test_handler_without_a_key_shows_a_warning_and_keeps_files(monkeypatch):
    monkeypatch.setattr(dg, "get_openrouter_settings", lambda: NO_KEY)
    test_path, defect_path, status = app.generate_demo_data_files("High Risk", 12, 6, True)
    assert Path(test_path).is_file() and Path(defect_path).is_file()
    assert "riq-warn" in status and "AI enrichment unavailable" in status and "API key" in status


def test_handler_with_ai_success_shows_ok_status(monkeypatch):
    monkeypatch.setattr(dg, "get_openrouter_settings", lambda: SETTINGS)

    def respond(url, **kwargs):
        content = json.loads(kwargs["json"]["messages"][1]["content"].removeprefix("<data>").removesuffix("</data>"))
        return FakeResponse(content=json.dumps({
            "tests": [{"id": t["id"], "text": f"Verify {t['module']} behaves as expected"} for t in content["tests"]],
            "defects": [{"id": d["id"], "text": f"{d['module']} shows stale data after saving"} for d in content["defects"]],
        }))

    monkeypatch.setattr(ai_analyzer.requests, "post", respond)
    test_path, _, status = app.generate_demo_data_files("Moderate Risk", 12, 6, True)
    assert "riq-ok" in status and "AI-generated" in status
    assert pd.read_csv(test_path)["Test_Scenario"].str.startswith("Verify").all()


def test_handler_without_ai_checked_never_calls_the_ai():
    _, _, status = app.generate_demo_data_files("Healthy", 8, 4)  # autouse guard fails on any request
    assert "riq-ok" in status and "AI" not in status


def test_ui_has_the_generate_with_ai_checkbox_default_off():
    import gradio as gr

    demo = app.build_app()
    boxes = [b for b in demo.blocks.values() if isinstance(b, gr.Checkbox) and b.label == "Generate with AI (optional)"]
    assert len(boxes) == 1 and boxes[0].value is False
    handler = [f for f in demo.fns.values() if f.fn is app.generate_demo_data_files][0]
    assert len(handler.inputs) == 4


# ---- validation before download; hook untouched ------------------------------------

def _ok_reply(monkeypatch):
    def respond(url, **kwargs):
        content = json.loads(kwargs["json"]["messages"][1]["content"].removeprefix("<data>").removesuffix("</data>"))
        return FakeResponse(content=json.dumps({
            "tests": [{"id": t["id"], "text": f"Verify {t['module']} behaves as expected"} for t in content["tests"]],
            "defects": [{"id": d["id"], "text": f"{d['module']} shows stale data after saving"} for d in content["defects"]],
        }))

    monkeypatch.setattr(ai_analyzer.requests, "post", respond)


def test_enriched_files_are_validated_with_the_existing_loader_and_validators(monkeypatch):
    _ok_reply(monkeypatch)
    seen = []
    real_load = dg.load_table

    def spy(path, label="File"):
        seen.append(Path(path).name)
        return real_load(path, label)

    monkeypatch.setattr(dg, "load_table", spy)
    test_path, defect_path, message = dg.create_demo_files("Moderate Risk", 12, 6, use_ai=True, settings=SETTINGS)
    assert [Path(test_path).name, Path(defect_path).name] == seen  # the returned files were the ones validated
    assert "AI-generated" in message and dg.AI_FALLBACK_PREFIX not in message
    assert pd.read_csv(test_path)["Test_Scenario"].str.startswith("Verify").all()


def test_failed_file_validation_falls_back_to_python_data(monkeypatch):
    _ok_reply(monkeypatch)
    monkeypatch.setattr(dg, "csv_files_valid", lambda *paths: False)
    created = []
    real_write = dg.write_demo_csvs
    monkeypatch.setattr(dg, "write_demo_csvs", lambda d: created.append(real_write(d)) or created[-1])

    test_path, defect_path, message = dg.create_demo_files("High Risk", 12, 6, use_ai=True, settings=SETTINGS)

    assert "did not pass validation" in message and dg.AI_FALLBACK_PREFIX in message
    assert "AI-generated" not in message
    assert len(created) == 2  # the AI files, then the Python files
    assert not Path(created[0][0]).parent.exists()  # rejected AI files are removed, never offered
    assert not pd.read_csv(test_path)["Test_Scenario"].str.startswith("Verify").any()
    assert validate_test_report(pd.read_csv(test_path, dtype=str)).ok
    assert validate_defect_report(pd.read_csv(defect_path, dtype=str)).ok


@pytest.mark.parametrize("failure", ["load_error", "bad_status"])
def test_csv_files_valid_rejects_unreadable_or_invalid_files(monkeypatch, failure):
    test_path, defect_path, _ = dg.create_demo_files("Healthy", 6, 3)
    assert dg.csv_files_valid(test_path, defect_path) is True
    if failure == "load_error":
        def broken(*a, **k):
            raise dg.DataLoadError("cannot read")
        monkeypatch.setattr(dg, "load_table", broken)
    else:
        text = Path(test_path).read_text().replace("Passed", "Weird")
        Path(test_path).write_text(text)  # unknown status -> validator warning -> not clean
    assert dg.csv_files_valid(test_path, defect_path) is False


def test_generated_files_pass_the_dev_hook_validator_logic(monkeypatch):
    """The hook helper and the app share the same validators; the generated files satisfy both."""
    import importlib.util

    spec = importlib.util.spec_from_file_location("validate_csv_hook", Path(app.__file__).parent / "scripts" / "validate_csv.py")
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    _ok_reply(monkeypatch)
    for path in dg.create_demo_files("Random", 20, 8, use_ai=True, settings=SETTINGS)[:2]:
        name, errors, warnings = hook.validate_file(Path(path))
        assert errors == [] and warnings == []


def test_app_never_invokes_hooks_or_subprocesses():
    root = Path(app.__file__).parent
    for source in (root / "app.py", root / "src" / "demo_generator.py"):
        text = source.read_text()
        for forbidden in ("validate_csv", "subprocess", "os.system", ".claude"):
            assert forbidden not in text, f"{source.name} must not reference {forbidden}"
