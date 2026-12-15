"""T012, T033, T037: uploads, dashboard outputs, tab layout and AI panel (app.py)."""
import gradio as gr
import plotly.graph_objects as go
import pytest
import requests

import app
from src import ai_analyzer
from src.ai_analyzer import ERROR_MESSAGES, AIResult
from src.config import OpenRouterSettings

PROJECT = ("Sample Banking", "2.0.0", "2027-01-15")
CRITERIA = (95, 0, 2, 0)  # min pass %, max open Critical, max open High, max blocked

# Output positions in run_release_analysis: status, summary, decision,
# dashboard summary, dashboard decision, four figures, state, AI panel.
STATUS, SUMMARY, DECISION = 0, 1, 2
FIGURES = slice(5, 9)
STATE = 9
AI_PANEL = 10
AI_DETAIL = 11


def _run(test_file, defect_file):
    return app.run_release_analysis(*PROJECT, test_file, defect_file, *CRITERIA)


def _defect_csv(tmp_path, defects_df):
    path = tmp_path / "defects.csv"
    defects_df.to_csv(path, index=False)
    return path


def _tests_csv(tmp_path, tests_df):
    path = tmp_path / "tests.csv"
    tests_df.to_csv(path, index=False)
    return path


def test_missing_test_file_is_reported(tmp_path, go_defect_df):
    result = _run(None, _defect_csv(tmp_path, go_defect_df))

    assert "Please fix" in result[STATUS]
    assert "no file was provided" in result[STATUS]


def test_empty_test_file_is_reported(tmp_path, write_csv, go_defect_df):
    empty = write_csv("tests.csv", "")

    result = _run(empty, _defect_csv(tmp_path, go_defect_df))

    assert "Please fix" in result[STATUS]
    assert "is empty" in result[STATUS]


def test_txt_test_file_is_rejected(tmp_path, write_csv, go_defect_df):
    text_file = write_csv("tests.txt", "TC-001,Login,Login,Passed,High")

    result = _run(text_file, _defect_csv(tmp_path, go_defect_df))

    assert "Please fix" in result[STATUS]
    assert "unsupported file format" in result[STATUS]


def test_failed_analysis_resets_charts_and_state(tmp_path, go_defect_df):
    result = _run(None, _defect_csv(tmp_path, go_defect_df))

    assert result[SUMMARY] == "" and result[DECISION] == ""
    assert all(isinstance(f, go.Figure) for f in result[FIGURES])
    assert result[STATE] is None


def test_valid_files_produce_decision_figures_and_state(tmp_path, go_test_df, go_defect_df):
    result = _run(_tests_csv(tmp_path, go_test_df), _defect_csv(tmp_path, go_defect_df))

    assert "Please fix" not in result[STATUS]
    assert "GO" in result[DECISION]
    assert "NO-GO" not in result[DECISION]
    assert result[SUMMARY] and result[SUMMARY] == result[3]  # dashboard shows the same cards
    assert result[DECISION] == result[4]  # and the same decision banner
    assert all(isinstance(f, go.Figure) for f in result[FIGURES])
    assert len(result[FIGURES]) == 4
    assert set(result[STATE]) == {"metrics", "decision", "criteria", "project_info", "analysed_at"}
    assert result[STATE]["decision"].status == "GO"


def test_unknown_defect_status_shows_warning(tmp_path, go_test_df, go_defect_df):
    defects = go_defect_df.copy()
    defects.loc[0, "Status"] = "Maybe"  # unrecognised status

    result = _run(_tests_csv(tmp_path, go_test_df), _defect_csv(tmp_path, defects))

    assert "Data warnings" in result[STATUS]
    assert "Maybe" in result[STATUS]
    assert "counted as open" in result[STATUS]


def test_build_app_tab_labels():
    demo = app.build_app()

    assert isinstance(demo, gr.Blocks)
    labels = [b.label for b in demo.blocks.values() if isinstance(b, gr.Tab)]
    assert labels == [
        "Release Analysis",
        "Release Dashboard",
        "AI Risk Insights",
        "Historical Defect Intelligence",
        "Release Report",
        "Demo Data Generator",
    ]


def test_analyze_button_outputs_match_return_shape():
    demo = app.build_app()

    handlers = [f for f in demo.fns.values() if f.fn is app.run_release_analysis]

    assert len(handlers) == 1
    assert len(handlers[0].outputs) == 15  # + AI detail panel, stored AI result, PDF file, report status


# ---- T033: AI Risk Insights panel ------------------------------------------

AI_SECTIONS = {
    "overall_risk_explanation": {"text": "Overall risk explanation text."},
    "top_release_blockers": [{"text": "Blocker text.", "type": "confirmed", "evidence": ["DEF-001"]}],
    "high_risk_modules": [{"text": "Module text.", "type": "hypothesis", "evidence": ["Login"]}],
    "possible_defect_patterns": [],
    "suggested_corrective_actions": [{"text": "Action text.", "type": "confirmed", "evidence": ["DEF-001"]}],
    "recommended_retesting_priorities": [],
    "executive_summary": "Executive summary text.",
}


def _ok_result(dropped=0):
    return AIResult(status="ok", sections=AI_SECTIONS, dropped_items=dropped)


def _error_result(code):
    return AIResult(status="error", error_code=code, message=ERROR_MESSAGES[code])


def _analysed_state(tmp_path, go_test_df, go_defect_df):
    return _run(_tests_csv(tmp_path, go_test_df), _defect_csv(tmp_path, go_defect_df))[STATE]


def test_ai_main_view_has_four_plain_sections():
    main = app.render_ai_result(_ok_result(dropped=2))

    for expected in ("AI-generated", "advisory", "1. Release summary", "2. Key risks",
                     "3. AI findings", "4. Recommended actions", "Executive summary text.",
                     "Blocker text.", "Hypothesis", "View Detailed Evidence"):
        assert expected in main
    assert main.count("AI-generated") == 1  # one advisory notice only


def test_ai_detail_keeps_full_evidence():
    detail = app.render_ai_detail(_ok_result(dropped=2))

    for expected in ("Overall risk explanation", "Overall risk explanation text.", "High-risk modules",
                     "Release blockers", "Defect patterns", "Recommended actions", "Retesting priorities",
                     "Supporting evidence", "DEF-001", "2 AI item(s) were removed"):
        assert expected in detail


def test_main_view_hides_ids_and_shows_three_risks():
    blockers = [{"text": f"Blocker {n} DEF-00{n} needs work.", "type": "confirmed", "evidence": [f"DEF-00{n}"]}
                for n in range(1, 5)]
    result = AIResult(status="ok", sections=dict(AI_SECTIONS, top_release_blockers=blockers,
                                                 high_risk_modules=[]))

    main = app.render_ai_result(result)

    assert "Blocker 3 needs work." in main and "Blocker 4" not in main
    assert "DEF-00" not in main
    assert "DEF-001" in app.render_ai_detail(result)


def test_release_summary_shows_decision_and_metrics(tmp_path, go_test_df, go_defect_df):
    state = _analysed_state(tmp_path, go_test_df, go_defect_df)

    main = app.render_ai_result(_ok_result(), state)

    for expected in ("GO", "Pass rate", "Failed tests", "Blocked tests", "Open critical defects"):
        assert expected in main


def test_detailed_evidence_is_a_closed_accordion():
    demo = app.build_app()

    accordions = [b for b in demo.blocks.values() if isinstance(b, gr.Accordion)]

    assert any(a.label == "View Detailed Evidence" and a.open is False for a in accordions)


def test_ai_rendering_escapes_html():
    sections = dict(AI_SECTIONS, executive_summary="<script>alert(1)</script>")

    html = app.render_ai_result(AIResult(status="ok", sections=sections))

    assert "<script>" not in html and "&lt;script&gt;" in html


@pytest.mark.parametrize("code", sorted(ERROR_MESSAGES))
def test_ai_error_shows_message_and_no_sections(code):
    html = app.render_ai_result(_error_result(code))

    assert "AI insights are not available" in html
    assert "Executive summary" not in html and "Blocker text." not in html
    assert ERROR_MESSAGES[code].replace("`", "") in html.replace("`", "")


def test_no_analysis_asks_to_run_analyze_first():
    assert "Analyze Release" in app.generate_ai_insights(None)
    assert "first" in app.generate_ai_insights(None)


def test_generate_uses_latest_analysis_summary(monkeypatch, tmp_path, go_test_df, go_defect_df):
    state = _analysed_state(tmp_path, go_test_df, go_defect_df)
    seen = {}

    def fake_analyze(summary):
        seen["summary"] = summary
        return _ok_result()

    monkeypatch.setattr(app, "analyze_release_risk", fake_analyze)

    html = app.generate_ai_insights(state)

    assert "Executive summary text." in html
    assert seen["summary"]["project"] == "Sample Banking"
    assert seen["summary"]["decision"]["status"] == "GO"
    assert seen["summary"]["metrics"]["total_tests"] == 20


@pytest.mark.parametrize("code", ["missing_key", "service_error", "rate_limited", "unusable_response"])
def test_generate_shows_each_failure_and_keeps_results(monkeypatch, tmp_path, go_test_df, go_defect_df, code):
    result = _run(_tests_csv(tmp_path, go_test_df), _defect_csv(tmp_path, go_defect_df))
    state = result[STATE]
    monkeypatch.setattr(app, "analyze_release_risk", lambda summary: _error_result(code))

    html = app.generate_ai_insights(state)

    assert ERROR_MESSAGES[code].replace("`", "") in html.replace("`", "")
    # The handler returns only the AI panel; analysis outputs and state are untouched.
    assert isinstance(html, str)
    assert state["decision"].status == "GO"
    assert result[DECISION] and all(isinstance(f, go.Figure) for f in result[FIGURES])


def test_ai_handler_writes_only_the_ai_panel():
    demo = app.build_app()

    handler = [f for f in demo.fns.values() if f.fn is app.run_ai_insights]

    assert len(handler) == 1
    # AI panel, stored AI result, cleared PDF and report status; dashboard and decision are not outputs.
    assert len(handler[0].outputs) == 5  # main view, detail, stored result, PDF file, report status
    assert len(handler[0].inputs) == 1


def test_generate_button_exists():
    demo = app.build_app()

    buttons = [b.value for b in demo.blocks.values() if isinstance(b, gr.Button)]

    assert "Generate AI Insights" in buttons


def test_new_analysis_clears_stale_insights(monkeypatch, tmp_path, go_test_df, go_defect_df):
    monkeypatch.setattr(app, "analyze_release_risk", lambda summary: _ok_result())
    first = _run(_tests_csv(tmp_path, go_test_df), _defect_csv(tmp_path, go_defect_df))
    shown = app.generate_ai_insights(first[STATE])
    assert "Executive summary text." in shown

    second = _run(_tests_csv(tmp_path, go_test_df), _defect_csv(tmp_path, go_defect_df))
    failed = _run(None, _defect_csv(tmp_path, go_defect_df))

    for result in (second, failed):
        assert result[AI_PANEL] == app.AI_IDLE_HTML
        assert result[AI_DETAIL] == app.AI_DETAIL_IDLE
        assert "Executive summary text." not in result[AI_PANEL]


def test_full_path_with_mocked_http(monkeypatch, tmp_path, go_test_df, go_defect_df):
    """Real analyzer, mocked HTTP: valid reply is shown; HTTP failures become messages."""
    settings = OpenRouterSettings(api_key="sk-or-testkey123456", model="test/model")
    monkeypatch.setattr(ai_analyzer, "get_openrouter_settings", lambda: settings)
    state = _analysed_state(tmp_path, go_test_df, go_defect_df)

    class Reply:
        def __init__(self, status, content=""):
            self.status_code = status
            self._content = content

        def json(self):
            return {"choices": [{"message": {"content": self._content}}]}

    import json as _json
    payload = _json.dumps(dict(AI_SECTIONS, top_release_blockers=[
        {"text": "One test failed.", "type": "confirmed", "evidence": ["TC-020", "failed"]}]))
    monkeypatch.setattr(ai_analyzer.requests, "post", lambda url, **kw: Reply(200, payload))
    assert "One test failed." in app.generate_ai_insights(state)

    monkeypatch.setattr(ai_analyzer.requests, "post", lambda url, **kw: Reply(429))
    assert ERROR_MESSAGES["rate_limited"] in app.generate_ai_insights(state)

    def down(url, **kw):
        raise requests.ConnectionError("down")

    monkeypatch.setattr(ai_analyzer.requests, "post", down)
    assert "Could not reach the AI service" in app.generate_ai_insights(state)

    monkeypatch.setattr(ai_analyzer.requests, "post", lambda url, **kw: Reply(200, "not json"))
    assert "could not be validated" in app.generate_ai_insights(state)


def test_full_path_missing_key_makes_no_request(monkeypatch, tmp_path, go_test_df, go_defect_df):
    monkeypatch.setattr(ai_analyzer, "get_openrouter_settings",
                        lambda: OpenRouterSettings(api_key="", model="test/model"))

    def refuse(*args, **kwargs):
        raise AssertionError("network must not be called without a key")

    monkeypatch.setattr(ai_analyzer.requests, "post", refuse)
    state = _analysed_state(tmp_path, go_test_df, go_defect_df)

    assert "OpenRouter key" in app.generate_ai_insights(state)
