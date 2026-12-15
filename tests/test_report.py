"""PDF release report: src/report.py and the Release Report tab (app.py).

All data is synthetic and OpenRouter is never contacted.
"""
from __future__ import annotations

import base64
import copy
import re
import zlib
from datetime import datetime, timezone
from pathlib import Path

import pytest
import requests

import app
from src import ai_analyzer, release_analyzer, report, risk_engine
from src.ai_analyzer import AIResult
from src.data_validator import validate_defect_report, validate_test_report
from src.release_analyzer import analyze_release
from src.risk_engine import ReleaseCriteria, evaluate_release

GENERATED_AT = datetime(2027, 1, 10, 9, 30, 0, tzinfo=timezone.utc)
ANALYSED_AT = datetime(2027, 1, 10, 9, 15, 0, tzinfo=timezone.utc)
INFO = {"project_name": "Sample Banking", "release_version": "2.0.0", "planned_date": "2027-01-15"}

AI_SECTIONS = {
    "overall_risk_explanation": {"text": "Overall explanation: payments look risky."},
    "top_release_blockers": [{"text": "Blocker: DEF-301 is open.", "type": "confirmed", "evidence": ["DEF-301"]}],
    "high_risk_modules": [{"text": "Module guess.", "type": "hypothesis", "evidence": ["Login"]}],
    "possible_defect_patterns": [],
    "suggested_corrective_actions": [{"text": "Fix DEF-301 first.", "type": "confirmed", "evidence": ["DEF-301"]}],
    "recommended_retesting_priorities": [],
    "executive_summary": "Executive summary: release is not ready.",
}


# ---- helpers ---------------------------------------------------------------

def pdf_text(pdf: bytes) -> str:
    """All text drawn on the pages. Streams are ASCII85 + Flate encoded, so decode them first."""
    chunks = []
    for match in re.finditer(rb"stream\r?\n(.*?)endstream", pdf, re.DOTALL):
        data = match.group(1).strip()
        try:
            data = zlib.decompress(base64.a85decode(data.removesuffix(b"~>")))
        except Exception:  # noqa: BLE001 - not a page stream
            continue
        for raw in re.findall(rb"\(((?:\\.|[^\\()])*)\) Tj", data):
            raw = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m.group(1), 8)]), raw)
            raw = re.sub(rb"\\(.)", rb"\1", raw)
            chunks.append(raw.decode("cp1252", "replace"))
    return " ".join(chunks)


def make_state(tests_df, defects_df, criteria=None):
    tests = validate_test_report(tests_df)
    defects = validate_defect_report(defects_df)
    assert tests.ok and defects.ok
    criteria = criteria or ReleaseCriteria()
    metrics = analyze_release(tests.data, defects.data)
    return {"metrics": metrics, "decision": evaluate_release(metrics, criteria), "criteria": criteria,
            "project_info": dict(INFO), "analysed_at": ANALYSED_AT}


@pytest.fixture
def nogo_state(nogo_test_df, nogo_defect_df):
    return make_state(nogo_test_df, nogo_defect_df)


@pytest.fixture
def go_state(go_test_df, go_defect_df):
    return make_state(go_test_df, go_defect_df)


def ok_result(dropped=0):
    return AIResult(status="ok", sections=AI_SECTIONS, dropped_items=dropped)


def failed_result():
    return AIResult(status="error", error_code="rate_limited",
                    message="The AI service rate limit was reached. Wait a minute and try again.")


# ---- PDF generation and content --------------------------------------------

def test_builds_a_pdf(nogo_state):
    pdf = report.build_release_report(nogo_state, None, GENERATED_AT)

    assert isinstance(pdf, bytes)
    assert pdf.startswith(b"%PDF-")
    assert pdf.rstrip().endswith(b"%%EOF")


def test_helper_reads_page_text(nogo_state):
    assert "ReleaseIQ" in pdf_text(report.build_release_report(nogo_state, None, GENERATED_AT))


def test_project_and_release_metadata(nogo_state):
    text = pdf_text(report.build_release_report(nogo_state, None, GENERATED_AT))

    for expected in ("Sample Banking", "2.0.0", "2027-01-15", "Release Readiness Report",
                     "2027-01-10 09:15:00 UTC", "2027-01-10 09:30:00 UTC"):
        assert expected in text


def test_test_execution_metrics_come_from_state(nogo_state):
    m = nogo_state["metrics"]
    text = pdf_text(report.build_release_report(nogo_state, None, GENERATED_AT))

    assert "Test execution summary" in text
    assert f"{m.pass_rate:.1f}%" in text  # 95.0%
    assert m.formula[:30] in text
    assert "Module-wise execution summary" in text
    for module in ("Login", "Accounts", "Payments"):
        assert module in text


def test_defect_summary_and_open_critical_high_defects(nogo_state):
    text = pdf_text(report.build_release_report(nogo_state, None, GENERATED_AT))

    assert "Defect summary" in text
    assert "Open Critical and High defects" in text
    assert "DEF-301" in text  # open Critical
    assert "DEF-302" in text  # open High
    assert "DEF-303" not in text  # closed Medium is not an open Critical/High defect


def test_risk_rules_and_recommendation(nogo_state):
    text = pdf_text(report.build_release_report(nogo_state, None, GENERATED_AT))

    assert "NO-GO" in text
    assert "Final recommendation" in text
    assert "2 of 4 rules triggered: R2, R3" in text
    assert "TRIGGERED" in text
    assert "1 open Critical defect(s); maximum allowed is 0." in text
    assert "Recommended actions" in text
    assert "Do not release until every mandatory criterion is met" in text
    assert "human release team" in text


def test_go_report_has_no_triggered_rules(go_state):
    text = pdf_text(report.build_release_report(go_state, None, GENERATED_AT))

    assert "No rules were triggered." in text
    assert "TRIGGERED" not in text
    assert "All configured release criteria are met." in text
    assert "Overall risk:" in text


def test_conditional_go_is_reported(conditional_test_df, conditional_defect_df):
    state = make_state(conditional_test_df, conditional_defect_df)

    text = pdf_text(report.build_release_report(state, None, GENERATED_AT))

    assert "CONDITIONAL GO" in text
    assert "1 of 4 rules triggered: R4" in text


# ---- AI insights: present, absent, failed ------------------------------------

def test_ai_insights_present_are_labelled_advisory(nogo_state):
    text = pdf_text(report.build_release_report(nogo_state, ok_result(dropped=2), GENERATED_AT))

    assert "AI-GENERATED" in text and "ADVISORY" in text
    assert "NOT GENERATED" not in text and "FAILED" not in text
    for expected in ("Executive summary: release is not ready.",
                     "Overall explanation: payments look risky.",
                     "[Confirmed]", "[Hypothesis]", "Blocker: DEF-301 is open.",
                     "Evidence: DEF-301", "never change", "2 AI item(s) were removed"):
        assert expected in text


def test_ai_insights_absent_say_so_without_inventing_content(nogo_state):
    text = pdf_text(report.build_release_report(nogo_state, None, GENERATED_AT))

    assert "AI INSIGHTS NOT GENERATED" in text
    assert "AI-GENERATED" not in text
    assert "[Confirmed]" not in text and "Executive summary" not in text


def test_ai_generation_failure_shows_failure_only(nogo_state):
    text = pdf_text(report.build_release_report(nogo_state, failed_result(), GENERATED_AT))

    assert "AI INSIGHT GENERATION FAILED" in text
    assert "rate limit was reached" in text
    assert "No AI content is included" in text
    assert "AI-GENERATED" not in text and "[Confirmed]" not in text
    assert "NOT GENERATED" not in text


def test_ok_result_without_sections_is_treated_as_failed(nogo_state):
    empty = AIResult(status="ok", sections=None)

    assert report.ai_report_status(empty) == report.AI_FAILED
    assert "AI INSIGHT GENERATION FAILED" in pdf_text(
        report.build_release_report(nogo_state, empty, GENERATED_AT))


def test_ai_report_status_values():
    assert report.ai_report_status(None) == report.AI_NOT_GENERATED
    assert report.ai_report_status(ok_result()) == report.AI_GENERATED
    assert report.ai_report_status(failed_result()) == report.AI_FAILED


# ---- long content and special characters ---------------------------------------

def test_long_content_and_special_characters(make_test_df, make_defect_df):
    tests = make_test_df(["Passed"] * 18 + ["Failed", "Blocked"])
    tests.loc[0, "Module"] = "Pay & <b>Settle</b> ÄÖ €"
    rows = [(f"DEF-{i:03d}", "Critical" if i % 2 else "High", "Open") for i in range(1, 121)]
    defects = make_defect_df(rows)
    defects.loc[0, "Description"] = "X" * 3000
    defects.loc[1, "Description"] = "<script>alert(1)</script> & \"quotes\" 漢字 ✅ \x07 " + "Y" * 400
    defects.loc[2, "Defect_ID"] = "DEF-" + "Z" * 200
    state = make_state(tests, defects)
    state["project_info"]["project_name"] = "Bank <&> Ünïcode " + "N" * 90
    long_ai = AIResult(status="ok", dropped_items=0, sections=dict(
        AI_SECTIONS,
        executive_summary="Summary & <i>markup</i> " + "S" * 800,
        top_release_blockers=[{"text": "T" * 300, "type": "hypothesis", "evidence": []}] * 4))

    pdf = report.build_release_report(state, long_ai, GENERATED_AT)
    text = pdf_text(pdf)

    assert pdf.startswith(b"%PDF-")
    squeezed = text.replace(" ", "")  # ReportLab draws entities as separate fragments
    assert "<script>alert(1)</script>" in squeezed  # shown as text, not interpreted
    assert "Pay&<b>Settle</b>" in squeezed
    assert "&lt;" not in text and "&amp;" not in text
    assert "Showing 50 of 60 defects" in text  # open Critical and open High are each capped at 50 rows
    assert 100 < text.count("X") <= 300  # a 3000-character description is shortened, not dropped
    assert "..." in text
    assert "?" in text  # characters outside the PDF font become '?'


def test_page_count_grows_with_content(nogo_state, make_test_df, make_defect_df):
    small = report.build_release_report(nogo_state, None, GENERATED_AT)
    rows = [(f"DEF-{i:03d}", "Critical", "Open") for i in range(1, 101)]
    big_state = make_state(make_test_df(["Passed"] * 18 + ["Failed", "Blocked"]), make_defect_df(rows))

    big = report.build_release_report(big_state, ok_result(), GENERATED_AT)

    def pages(pdf):
        return len(re.findall(rb"/Type /Page\b(?!s)", pdf))

    assert pages(big) > pages(small) >= 1


def test_same_input_gives_identical_pdf(nogo_state):
    first = report.build_release_report(nogo_state, ok_result(), GENERATED_AT)
    second = report.build_release_report(nogo_state, ok_result(), GENERATED_AT)

    assert first == second


def test_missing_analysis_is_rejected():
    for state in (None, {}, {"metrics": object()}):
        with pytest.raises(ValueError, match="analyze a release first"):
            report.build_release_report(state, None, GENERATED_AT)


# ---- no AI call, no recalculation -------------------------------------------------

def test_report_makes_no_network_or_ai_call(monkeypatch, nogo_state):
    def refuse(*args, **kwargs):
        raise AssertionError("the report must not call OpenRouter or the network")

    monkeypatch.setattr(requests, "post", refuse)
    monkeypatch.setattr(requests, "get", refuse)
    monkeypatch.setattr(ai_analyzer, "call_openrouter", refuse)
    monkeypatch.setattr(ai_analyzer, "analyze_release_risk", refuse)
    monkeypatch.setattr(app, "analyze_release_risk", refuse)

    assert report.build_release_report(nogo_state, ok_result(), GENERATED_AT).startswith(b"%PDF")
    path, status = app.generate_pdf_report(nogo_state, ok_result())
    assert path and "Report ready" in status


def test_report_does_not_recalculate_metrics_or_decisions(monkeypatch, nogo_state):
    def refuse(*args, **kwargs):
        raise AssertionError("metrics and decisions must not be recalculated")

    for module, name in ((release_analyzer, "analyze_release"), (risk_engine, "evaluate_release"),
                         (risk_engine, "module_risk_table"), (app, "analyze_release"),
                         (app, "evaluate_release")):
        monkeypatch.setattr(module, name, refuse)
    before = copy.deepcopy(nogo_state["metrics"].__dict__["pass_rate"]), nogo_state["decision"].status

    report.build_release_report(nogo_state, None, GENERATED_AT)
    app.generate_pdf_report(nogo_state, None)

    assert (nogo_state["metrics"].pass_rate, nogo_state["decision"].status) == before


def test_report_prints_stored_values_not_recomputed_ones(nogo_state):
    nogo_state["metrics"].pass_rate = 61.5  # inconsistent with the counts on purpose
    nogo_state["decision"].status = "CONDITIONAL GO"

    text = pdf_text(report.build_release_report(nogo_state, None, GENERATED_AT))

    assert "61.5%" in text
    assert "CONDITIONAL GO" in text


# ---- Release Report tab ----------------------------------------------------------------

def _analysis(tmp_path, tests_df, defects_df):
    tests = tmp_path / "tests.csv"
    defects = tmp_path / "defects.csv"
    tests_df.to_csv(tests, index=False)
    defects_df.to_csv(defects, index=False)
    return app.run_release_analysis("Sample Banking", "2.0.0", "2027-01-15", tests, defects, 95, 0, 2, 0)


STATE, AI_PANEL, AI_DETAIL, AI_STATE, REPORT_FILE, REPORT_STATUS = 9, 10, 11, 12, 13, 14


def test_release_report_tab_is_no_longer_a_placeholder():
    import gradio as gr

    demo = app.build_app()
    labels = [b.value for b in demo.blocks.values() if isinstance(b, gr.Button)]
    files = [b for b in demo.blocks.values() if isinstance(b, gr.File) and b.interactive is False]

    assert "Generate PDF Report" in labels
    assert any(f.label == "Release Readiness Report (PDF)" for f in files)
    assert "Downloadable PDF release report will appear here." not in str(
        [getattr(b, "value", "") for b in demo.blocks.values()])


def test_generate_without_analysis_asks_to_analyze_first():
    path, status = app.generate_pdf_report(None, None)

    assert path is None
    assert "Please analyze a release first." in status


def test_generate_writes_pdf_outside_the_project_folder(tmp_path, nogo_test_df, nogo_defect_df):
    result = _analysis(tmp_path, nogo_test_df, nogo_defect_df)

    path, status = app.generate_pdf_report(result[STATE], None)

    pdf_path = Path(path)
    project_root = Path(app.__file__).resolve().parent
    assert pdf_path.is_file() and pdf_path.suffix == ".pdf"
    assert project_root not in pdf_path.resolve().parents
    assert pdf_path.read_bytes().startswith(b"%PDF")
    assert pdf_path.name == "ReleaseIQ_Report_Sample_Banking_2.0.0.pdf"
    assert (pdf_path.parent.stat().st_mode & 0o077) == 0  # private folder
    assert "Report ready" in status
    assert "not generated" in status


def test_status_message_reflects_ai_state(tmp_path, nogo_test_df, nogo_defect_df):
    state = _analysis(tmp_path, nogo_test_df, nogo_defect_df)[STATE]

    _, with_ai = app.generate_pdf_report(state, ok_result())
    _, failed = app.generate_pdf_report(state, failed_result())

    assert "AI insights are included" in with_ai
    assert "had failed" in failed


def test_ai_button_stores_the_validated_result_for_the_report(monkeypatch, tmp_path, nogo_test_df, nogo_defect_df):
    stored = ok_result()
    monkeypatch.setattr(app, "analyze_release_risk", lambda summary: stored)
    state = _analysis(tmp_path, nogo_test_df, nogo_defect_df)[STATE]

    panel, _, ai_result, report_file, report_status = app.run_ai_insights(state)

    assert "Executive summary: release is not ready." in panel
    assert ai_result is stored
    assert report_file is None and report_status == app.REPORT_IDLE_HTML

    calls = []
    monkeypatch.setattr(app, "analyze_release_risk", lambda summary: calls.append(summary))
    path, _ = app.generate_pdf_report(state, ai_result)  # the report reuses it: no second AI call
    assert calls == []
    assert "AI-GENERATED" in pdf_text(Path(path).read_bytes())


def test_ai_failure_is_stored_and_shown_in_the_report(monkeypatch, tmp_path, nogo_test_df, nogo_defect_df):
    monkeypatch.setattr(app, "analyze_release_risk", lambda summary: failed_result())
    state = _analysis(tmp_path, nogo_test_df, nogo_defect_df)[STATE]

    _, _, ai_result, _, _ = app.run_ai_insights(state)
    path, _ = app.generate_pdf_report(state, ai_result)

    assert ai_result.status == "error"
    assert "AI INSIGHT GENERATION FAILED" in pdf_text(Path(path).read_bytes())


def test_summary_failure_is_stored_as_a_failure_not_as_missing(monkeypatch, tmp_path, nogo_test_df, nogo_defect_df):
    def broken(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr(app, "build_ai_summary", broken)
    state = _analysis(tmp_path, nogo_test_df, nogo_defect_df)[STATE]

    panel, _, ai_result, _, _ = app.run_ai_insights(state)

    assert "could not be prepared" in panel
    assert report.ai_report_status(ai_result) == report.AI_FAILED


def test_ai_button_without_analysis_stores_nothing():
    panel, _, ai_result, report_file, _ = app.run_ai_insights(None)

    assert panel == app.AI_IDLE_HTML
    assert ai_result is None and report_file is None


def test_new_analysis_clears_stale_ai_result_and_report(tmp_path, nogo_test_df, nogo_defect_df, go_test_df, go_defect_df):
    first = _analysis(tmp_path, nogo_test_df, nogo_defect_df)
    path, _ = app.generate_pdf_report(first[STATE], ok_result())
    assert path

    second = _analysis(tmp_path, go_test_df, go_defect_df)
    failed = app.run_release_analysis("", "", "", None, None, 95, 0, 2, 0)

    for result in (second, failed):
        assert result[AI_STATE] is None
        assert result[REPORT_FILE] is None
        assert result[REPORT_STATUS] == app.REPORT_IDLE_HTML
        assert result[AI_PANEL] == app.AI_IDLE_HTML
    assert failed[STATE] is None
    assert second[STATE]["analysed_at"] >= first[STATE]["analysed_at"]


def test_event_wiring_for_report_and_ai_state():
    demo = app.build_app()

    analyze = [f for f in demo.fns.values() if f.fn is app.run_release_analysis][0]
    generate = [f for f in demo.fns.values() if f.fn is app.generate_pdf_report][0]

    assert len(generate.inputs) == 2  # analysis state + stored AI result
    assert len(generate.outputs) == 2  # PDF file + status
    # a new analysis resets the stored AI result, the PDF file and the report status
    reset_ids = {id(c) for c in analyze.outputs}
    assert {id(c) for c in generate.outputs} <= reset_ids
    assert generate.inputs[1] in analyze.outputs  # the stored AI result is one of the reset outputs


def test_pdf_can_be_downloaded_through_gradio(tmp_path, nogo_test_df, nogo_defect_df):
    """The returned temp file is accepted by Gradio's file serving rules."""
    import gradio as gr
    from gradio.processing_utils import async_move_files_to_cache  # noqa: F401 - API availability check

    result = _analysis(tmp_path, nogo_test_df, nogo_defect_df)
    path, _ = app.generate_pdf_report(result[STATE], None)

    component = gr.File()
    payload = component.postprocess(path)

    assert payload is not None and payload.orig_name.endswith(".pdf")
