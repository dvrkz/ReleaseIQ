"""ReleaseIQ - AI-Powered Software Release Readiness Assistant.

Run with:  python app.py   (then open the local URL shown in the terminal)
"""
from __future__ import annotations

import html
from datetime import datetime

import gradio as gr

from src.ai_analyzer import ITEM_SECTIONS, AIResult, analyze_release_risk, build_ai_summary
from src.config import MAX_UPLOAD_MB
from src.data_loader import DataLoadError, load_table
from src.data_validator import (
    validate_defect_report,
    validate_release_info,
    validate_test_report,
)
from src.charts import (
    defects_by_module_fig,
    defects_by_severity_fig,
    empty_figure,
    module_pass_rate_fig,
    status_distribution_fig,
)
from src.release_analyzer import analyze_release
from src.report import (
    AI_FAILED,
    AI_GENERATED,
    ai_report_status,
    build_release_report,
    save_report_temp,
)
from src.risk_engine import ReleaseCriteria, evaluate_release, validate_criteria

DECISION_COLORS = {"GO": "#16A34A", "CONDITIONAL GO": "#D97706", "NO-GO": "#DC2626"}

CSS = """
.riq-header { background: linear-gradient(135deg, #0B1F3A 0%, #13335C 100%);
  border-radius: 12px; padding: 22px 26px; margin-bottom: 8px; }
.riq-header h1 { color: #FFFFFF; margin: 0; font-size: 28px; }
.riq-header p { color: #5EEAD4; margin: 4px 0 0 0; font-size: 15px; }
.riq-card-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
  gap: 12px; margin-bottom: 14px; }
.riq-card { background: #FFFFFF; border: 1px solid #CBD5E1; border-top: 4px solid #0D9488;
  border-radius: 10px; padding: 14px; }
.riq-card .label { color: #475569; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; }
.riq-card .value { color: #0B1F3A; font-size: 26px; font-weight: 700; }
.riq-note { color: #475569; font-size: 13px; }
.riq-box { border-radius: 10px; padding: 14px 18px; margin-bottom: 12px; color: #0B1F3A;
  background: #F8FAFC; border: 1px solid #CBD5E1; }
.riq-error { border-left: 5px solid #DC2626; background: #FEF2F2; }
.riq-warn { border-left: 5px solid #D97706; background: #FFFBEB; }
.riq-ok { border-left: 5px solid #0D9488; background: #F0FDFA; }
.riq-badge { display: inline-block; border-radius: 6px; padding: 1px 8px; font-size: 12px;
  font-weight: 600; margin-right: 6px; color: #FFFFFF; }
.riq-confirmed { background: #0D9488; }
.riq-hypothesis { background: #D97706; }
.riq-evidence { color: #475569; font-size: 12px; margin-left: 6px; }
.riq-coming { text-align: center; padding: 40px; color: #334155; }
.riq-coming h2 { color: #0B1F3A; }
.riq-welcome { border-left: 5px solid #0D9488; background: #F0FDFA; border-radius: 10px;
  padding: 12px 18px; margin-bottom: 8px; color: #0B1F3A; }
.riq-welcome h2 { margin: 0; font-size: 20px; color: #0B1F3A; }
.riq-welcome p { margin: 4px 0 0 0; font-size: 14px; color: #334155; }
"""


def _esc(value) -> str:
    return html.escape(str(value))


def _list_box(title: str, items: list[str], css_class: str) -> str:
    rows = "".join(f"<li>{_esc(i)}</li>" for i in items)
    return f"<div class='riq-box {css_class}'><b>{_esc(title)}</b><ul>{rows}</ul></div>"


def coming_soon(feature: str, detail: str) -> str:
    return (
        "<div class='riq-box riq-coming'>"
        f"<h2>{_esc(feature)}</h2>"
        "<p><b>Coming Soon</b></p>"
        f"<p>{_esc(detail)}</p></div>"
    )


def _read_upload(path, label: str, errors: list[str]):
    try:
        return load_table(path, label)
    except DataLoadError as exc:
        errors.append(str(exc))
        return None


def _summary_html(metrics) -> str:
    cards = [
        ("Total Test Cases", metrics.total_tests),
        ("Passed Tests", metrics.passed),
        ("Failed Tests", metrics.failed),
        ("Blocked Tests", metrics.blocked),
        ("Pass Percentage", f"{metrics.pass_rate:.1f}%"),
        ("Open Critical Defects", metrics.open_critical),
        ("Open High Defects", metrics.open_high),
    ]
    tiles = "".join(
        f"<div class='riq-card'><div class='label'>{_esc(label)}</div>"
        f"<div class='value'>{_esc(value)}</div></div>"
        for label, value in cards
    )
    return (
        f"<div class='riq-card-grid'>{tiles}</div>"
        f"<p class='riq-note'><b>Pass-rate formula:</b> {_esc(metrics.formula)}</p>"
    )


def _decision_html(decision) -> str:
    color = DECISION_COLORS[decision.status]
    rule_rows = "".join(
        f"<li>{'✅' if r.passed else '❌'} <b>{_esc(r.name)}</b> "
        f"({'mandatory' if r.mandatory else 'advisory'}): {_esc(r.explanation)}</li>"
        for r in decision.rules
    )
    actions = "".join(f"<li>{_esc(a)}</li>" for a in decision.actions)
    return (
        f"<div class='riq-box' style='border-left:8px solid {color}'>"
        f"<h2 style='color:{color};margin:0'>Recommendation: {_esc(decision.status)}</h2>"
        f"<p class='riq-note'>Overall risk: {_esc(decision.overall_risk)} · "
        f"Rule-based result (calculated in Python)</p>"
        f"<p><b>Rule checks</b></p><ul>{rule_rows}</ul>"
        f"<p><b>Recommended actions</b></p><ul>{actions}</ul>"
        f"<p class='riq-note'><i>{_esc(decision.advisory_note)}</i></p></div>"
    )


AI_NOTICE = (
    "AI-generated explanations are advisory. They explain the calculated results but never change "
    "the metrics or the GO / CONDITIONAL GO / NO-GO decision. The final release decision stays "
    "with the human release team."
)
AI_IDLE_HTML = (
    "<div class='riq-box'>Run <b>Analyze Release</b> first, then click <b>Generate AI Insights</b>.</div>"
)
AI_SECTION_TITLES = (
    ("high_risk_modules", "High-risk modules"),
    ("top_release_blockers", "Release blockers"),
    ("possible_defect_patterns", "Defect patterns"),
    ("suggested_corrective_actions", "Recommended actions"),
    ("recommended_retesting_priorities", "Retesting priorities"),
)
assert {key for key, _ in AI_SECTION_TITLES} == set(ITEM_SECTIONS)


def _ai_item_html(item: dict) -> str:
    confirmed = item["type"] == "confirmed"
    badge = (
        f"<span class='riq-badge {'riq-confirmed' if confirmed else 'riq-hypothesis'}'>"
        f"{'Confirmed' if confirmed else 'Hypothesis'}</span>"
    )
    evidence = (
        f"<span class='riq-evidence'>Evidence: {_esc(', '.join(item['evidence']))}</span>"
        if item["evidence"] else ""
    )
    return f"<li>{badge}{_esc(item['text'])}{evidence}</li>"


def render_ai_result(result: AIResult) -> str:
    """HTML for an AIResult: validated sections on success, only the message on failure."""
    if result.status != "ok" or not result.sections:
        return _list_box("AI insights are not available", [result.message], "riq-error")

    sections = result.sections
    parts = [f"<div class='riq-box riq-warn'><b>AI-generated · advisory.</b> {_esc(AI_NOTICE)}</div>"]
    parts.append(
        "<div class='riq-box'><b>Executive summary</b>"
        f"<p>{_esc(sections['executive_summary'])}</p></div>"
    )
    parts.append(
        "<div class='riq-box'><b>Overall risk explanation</b>"
        f"<p>{_esc(sections['overall_risk_explanation']['text'])}</p></div>"
    )
    cited: list[str] = []
    for key, title in AI_SECTION_TITLES:
        items = sections.get(key, [])
        rows = "".join(_ai_item_html(i) for i in items) or "<li>No validated items.</li>"
        parts.append(f"<div class='riq-box'><b>{_esc(title)}</b><ul>{rows}</ul></div>")
        for item in items:
            cited.extend(e for e in item["evidence"] if e not in cited)
    parts.append(
        "<div class='riq-box'><b>Supporting evidence</b>"
        f"<p>{_esc(', '.join(cited)) if cited else 'No evidence was cited.'}</p></div>"
    )
    if result.dropped_items:
        parts.append(
            f"<p class='riq-note'>{result.dropped_items} AI item(s) were removed because they "
            "cited data that was not part of this analysis.</p>"
        )
    return "".join(parts)


def _generate_ai(state):
    """Explain the latest analysis. Returns (panel HTML, AIResult or None when nothing was attempted)."""
    if not state:
        return AI_IDLE_HTML, None
    try:
        summary = build_ai_summary(state["metrics"], state["decision"], state["project_info"])
    except Exception:  # noqa: BLE001 - keep the dashboard and decision untouched
        result = AIResult(status="error", error_code="summary_unavailable",
                          message="The analysis summary could not be prepared for the AI service.")
        return render_ai_result(result), result
    result = analyze_release_risk(summary)
    return render_ai_result(result), result


def generate_ai_insights(state):
    """HTML for the AI panel. Only writes the AI panel, never the results."""
    return _generate_ai(state)[0]


def run_ai_insights(state):
    """Button handler: AI panel, the stored AIResult for the report, and a cleared report.

    The previous PDF is cleared because it was built before these insights existed.
    """
    panel, result = _generate_ai(state)
    return panel, result, None, REPORT_IDLE_HTML


REPORT_IDLE_HTML = (
    "<div class='riq-box'>Run <b>Analyze Release</b> first, then click <b>Generate PDF Report</b>.</div>"
)
REPORT_AI_NOTES = {
    AI_GENERATED: "AI insights are included (AI-generated, advisory).",
    AI_FAILED: "AI insight generation had failed, so the report states that and contains no AI content.",
}
REPORT_AI_DEFAULT_NOTE = (
    "AI insights were not generated, so the report says so. "
    "Use the AI Risk Insights tab first to include them."
)


def generate_pdf_report(state, ai_result):
    """Build the PDF from the stored analysis and stored AI result (no recalculation, no AI call)."""
    if not state:
        return None, _list_box("No report created", ["Please analyze a release first."], "riq-warn")
    try:
        pdf = build_release_report(state, ai_result, datetime.now().astimezone())
        path = save_report_temp(pdf, state["project_info"])
    except Exception:  # noqa: BLE001 - never show a traceback or report content
        return None, _list_box("The PDF report could not be created",
                               ["Run Analyze Release again, then retry."], "riq-error")
    note = REPORT_AI_NOTES.get(ai_report_status(ai_result), REPORT_AI_DEFAULT_NOTE)
    return path, _list_box("Report ready: use the download link below", [note], "riq-ok")


def _placeholder_figures():
    return (
        empty_figure("Test execution status"),
        empty_figure("Defects by severity"),
        empty_figure("Defects by module"),
        empty_figure("Module-wise test pass percentage"),
    )


def _failed_outputs(status_html: str):
    """Outputs when analysis cannot run: no stale numbers and no stale charts."""
    return (status_html, "", "", "", "", *_placeholder_figures(), None, AI_IDLE_HTML,
            None, None, REPORT_IDLE_HTML)


def run_release_analysis(project_name, release_version, release_date,
                         test_file, defect_file,
                         min_pass, max_critical, max_high, max_blocked):
    """Validate uploads, calculate metrics and the Go/No-Go decision.

    Returns: status, summary, decision (Analysis tab); summary and decision again
    (Dashboard tab); four Plotly figures; the session state dict (or None); a reset AI panel;
    then a cleared stored AI result, PDF file and report status. Earlier AI insights and reports
    are stale once a new analysis runs.
    """
    errors: list[str] = []
    warnings: list[str] = []

    info, info_errors = validate_release_info(project_name, release_version, release_date)
    errors.extend(info_errors)
    criteria, criteria_errors = validate_criteria(min_pass, max_critical, max_high, max_blocked)
    errors.extend(criteria_errors)
    if criteria is None:
        criteria = ReleaseCriteria()

    test_df = _read_upload(test_file, "Test execution report", errors)
    defect_df = _read_upload(defect_file, "Current defect report", errors)

    if test_df is not None:
        test_report = validate_test_report(test_df)
        errors.extend(test_report.errors)
        warnings.extend(test_report.warnings)
    else:
        test_report = None
    if defect_df is not None:
        defect_report = validate_defect_report(defect_df)
        errors.extend(defect_report.errors)
        warnings.extend(defect_report.warnings)
    else:
        defect_report = None

    if errors or test_report is None or defect_report is None:
        return _failed_outputs(_list_box("Please fix the following before analysing:", errors, "riq-error"))

    metrics = analyze_release(test_report.data, defect_report.data)
    decision = evaluate_release(metrics, criteria)

    status_items = [
        f"Analysis complete for {info['project_name']} · release {info['release_version']} "
        f"(planned {info['planned_date']})."
    ]
    status_html = _list_box("Analysis complete", status_items, "riq-ok")
    if warnings:
        status_html += _list_box("Data warnings (analysis still ran)", warnings, "riq-warn")

    summary_html = _summary_html(metrics)
    decision_html = _decision_html(decision)
    figures = (
        status_distribution_fig(metrics),
        defects_by_severity_fig(metrics),
        defects_by_module_fig(metrics),
        module_pass_rate_fig(metrics, criteria),
    )
    state = {"metrics": metrics, "decision": decision, "criteria": criteria, "project_info": info,
             "analysed_at": datetime.now().astimezone()}
    return (status_html, summary_html, decision_html,
            summary_html, decision_html, *figures, state, AI_IDLE_HTML,
            None, None, REPORT_IDLE_HTML)


def build_app() -> gr.Blocks:
    with gr.Blocks(title="ReleaseIQ") as demo:
        gr.HTML(
            "<div class='riq-welcome'><h2>Welcome to ReleaseIQ</h2>"
            "<p>Upload your reports to analyze release risks and make smarter Go/No-Go decisions.</p></div>"
        )
        gr.HTML(
            "<div class='riq-header'><h1>ReleaseIQ</h1>"
            "<p>AI-Powered Software Release Readiness Assistant</p></div>"
        )
        with gr.Tabs():
            with gr.Tab("Release Analysis"):
                with gr.Row():
                    with gr.Column(scale=1):
                        project_name = gr.Textbox(label="Project name", placeholder="e.g. Online Banking Platform")
                        release_version = gr.Textbox(label="Release version", placeholder="e.g. 2.4.0")
                        release_date = gr.Textbox(label="Planned release date (YYYY-MM-DD)", placeholder="2027-01-15")
                        test_file = gr.File(
                            label="Test execution report (.csv or .xlsx)",
                            file_types=[".csv", ".xlsx"], type="filepath",
                        )
                        defect_file = gr.File(
                            label="Current defect report (.csv or .xlsx)",
                            file_types=[".csv", ".xlsx"], type="filepath",
                        )
                        with gr.Accordion("Release criteria", open=False):
                            min_pass = gr.Number(label="Minimum test pass rate (%)", value=95)
                            max_critical = gr.Number(label="Maximum open critical defects", value=0, precision=0)
                            max_high = gr.Number(label="Maximum open high-severity defects", value=2, precision=0)
                            max_blocked = gr.Number(label="Maximum blocked tests", value=0, precision=0)
                        analyze_btn = gr.Button("Analyze Release", variant="primary")
                        gr.Markdown(f"Accepted: .csv or .xlsx, up to {MAX_UPLOAD_MB} MB each.")
                    with gr.Column(scale=2):
                        status_out = gr.HTML()
                        summary_out = gr.HTML()
                        decision_out = gr.HTML()

            with gr.Tab("Release Dashboard"):
                dash_summary_out = gr.HTML()
                dash_decision_out = gr.HTML()
                with gr.Row():
                    status_plot = gr.Plot(value=empty_figure("Test execution status"))
                    severity_plot = gr.Plot(value=empty_figure("Defects by severity"))
                with gr.Row():
                    module_defect_plot = gr.Plot(value=empty_figure("Defects by module"))
                    pass_rate_plot = gr.Plot(value=empty_figure("Module-wise test pass percentage"))
            with gr.Tab("AI Risk Insights"):
                gr.HTML(f"<div class='riq-box riq-warn'><b>AI-generated · advisory.</b> {_esc(AI_NOTICE)}</div>")
                ai_btn = gr.Button("Generate AI Insights", variant="primary")
                ai_out = gr.HTML(AI_IDLE_HTML)
            with gr.Tab("Historical Defect Intelligence"):
                gr.HTML(coming_soon("Historical Defect Intelligence", "Similar historical defect search will appear here."))
            with gr.Tab("Release Report"):
                gr.HTML(
                    "<div class='riq-box'>Create a PDF from the current analysis. It reuses the calculated "
                    "results and any AI insights already generated; nothing is recalculated and the AI "
                    "service is not called again.</div>"
                )
                report_btn = gr.Button("Generate PDF Report", variant="primary")
                report_status = gr.HTML(REPORT_IDLE_HTML)
                report_file = gr.File(label="Release Readiness Report (PDF)", interactive=False)
            with gr.Tab("Demo Data Generator"):
                gr.HTML(coming_soon("Demo Data Generator", "Synthetic demo datasets will be generated here."))

        analysis_state = gr.State(None)  # metrics, decision and criteria for later tabs
        ai_state = gr.State(None)  # the validated AIResult from Generate AI Insights, for the report
        analyze_btn.click(
            run_release_analysis,
            inputs=[project_name, release_version, release_date, test_file, defect_file,
                    min_pass, max_critical, max_high, max_blocked],
            outputs=[status_out, summary_out, decision_out,
                     dash_summary_out, dash_decision_out,
                     status_plot, severity_plot, module_defect_plot, pass_rate_plot,
                     analysis_state, ai_out, ai_state, report_file, report_status],
            show_progress="full",
        )
        ai_btn.click(run_ai_insights, inputs=[analysis_state],
                     outputs=[ai_out, ai_state, report_file, report_status], show_progress="full")
        report_btn.click(generate_pdf_report, inputs=[analysis_state, ai_state],
                         outputs=[report_file, report_status], show_progress="full")
    return demo


if __name__ == "__main__":
    app = build_app()
    app.queue()
    app.launch(
        server_name="127.0.0.1",
        server_port=7860,
        share=False,
        max_file_size=f"{MAX_UPLOAD_MB}mb",
        theme=gr.themes.Soft(primary_hue="teal", neutral_hue="slate"),
        css=CSS,
    )
