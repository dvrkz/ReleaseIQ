"""Downloadable PDF release report (ReportLab).

This module only *formats* results that already exist:

* metrics and the Go/No-Go decision come from the analysis state (never recalculated),
* AI insights come from the stored, validated ``AIResult`` (OpenRouter is never called here),
* the PDF is built in memory; ``save_report_temp`` is the only function that touches disk and it
  writes to a private temporary folder, never the project folder.

Nothing here logs report content.
"""
from __future__ import annotations

import atexit
import io
import math
import re
import shutil
import tempfile
from datetime import datetime
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .ai_analyzer import ITEM_SECTIONS

NAVY = colors.HexColor("#0B1F3A")
TEAL = colors.HexColor("#0D9488")
SLATE = colors.HexColor("#475569")
LIGHT = colors.HexColor("#F1F5F9")
GRID = colors.HexColor("#CBD5E1")
AMBER = colors.HexColor("#D97706")
DECISION_COLORS = {
    "GO": colors.HexColor("#16A34A"),
    "CONDITIONAL GO": AMBER,
    "NO-GO": colors.HexColor("#DC2626"),
}

PAGE_MARGIN = 16 * mm
CONTENT_WIDTH = A4[0] - 2 * PAGE_MARGIN
MAX_DEFECT_ROWS = 50  # per severity table; the rest are summarised as "and N more"
MAX_MODULE_ROWS = 100
CELL_LIMIT = 300
TEXT_LIMIT = 1000

AI_NOT_GENERATED = "not_generated"
AI_FAILED = "failed"
AI_GENERATED = "generated"

AI_NOTICE = (
    "AI-generated explanations are advisory. They explain the calculated results but never change "
    "the metrics or the GO / CONDITIONAL GO / NO-GO decision. The final release decision stays "
    "with the human release team."
)
AI_SECTION_TITLES = (
    ("high_risk_modules", "High-risk modules"),
    ("top_release_blockers", "Release blockers"),
    ("possible_defect_patterns", "Defect patterns"),
    ("suggested_corrective_actions", "Recommended actions"),
    ("recommended_retesting_priorities", "Retesting priorities"),
)
assert {key for key, _ in AI_SECTION_TITLES} == set(ITEM_SECTIONS)

REQUIRED_STATE_KEYS = ("metrics", "decision", "project_info")


# ---------------------------------------------------------------------------
# Text safety
# ---------------------------------------------------------------------------

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _safe(value, limit: int = CELL_LIMIT) -> str:
    """Plain text that the built-in PDF font can draw: control characters removed, characters
    outside Windows-1252 replaced with '?', and very long text shortened."""
    text = "" if value is None else str(value)
    text = _CONTROL_CHARS.sub("", text)
    text = text.encode("cp1252", "replace").decode("cp1252").strip()
    if len(text) > limit:
        text = text[: limit - 3].rstrip() + "..."
    return text


def _fit(text: str, width: float, font: str = "Helvetica", size: float = 8) -> str:
    """Insert spaces into any unbroken word wider than ``width`` points, so that very long IDs or
    strings wrap inside their table cell instead of running into the next column."""
    pieces = []
    for word in text.split(" "):
        while word and stringWidth(word, font, size) > width and len(word) > 1:
            cut = len(word) - 1
            while cut > 1 and stringWidth(word[:cut], font, size) > width:
                cut -= 1
            pieces.append(word[:cut])
            word = word[cut:]
        pieces.append(word)
    return " ".join(pieces)


def _markup(value, limit: int = CELL_LIMIT, width: float | None = None, size: float = 8) -> str:
    """Safe text escaped for ReportLab paragraph markup (so uploaded text can never inject tags).

    ``width`` (points) lets over-long unbroken words be wrapped."""
    text = _safe(value, limit)
    if width:
        text = _fit(text, width, size=size)
    return escape(text)


def _number(value, spec: str | None = None) -> str:
    """Whole numbers print without decimals; ``spec`` (e.g. '.1f') forces a format."""
    try:
        number = float(value)
    except (TypeError, ValueError):
        return "n/a"
    if math.isnan(number) or math.isinf(number):
        return "n/a"
    if spec:
        return format(number, spec)
    return str(int(number)) if number == int(number) else format(number, "g")


def _format_time(value) -> str:
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S %Z").strip()
    return _safe(value, 40) or "Not recorded"


# ---------------------------------------------------------------------------
# AI state
# ---------------------------------------------------------------------------

def ai_report_status(ai_result) -> str:
    """'generated', 'failed' or 'not_generated' for a stored AIResult (or None)."""
    if ai_result is None:
        return AI_NOT_GENERATED
    if getattr(ai_result, "status", None) == "ok" and getattr(ai_result, "sections", None):
        return AI_GENERATED
    return AI_FAILED


# ---------------------------------------------------------------------------
# Styles and small builders
# ---------------------------------------------------------------------------

def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()["Normal"]

    def make(name: str, **kwargs) -> ParagraphStyle:
        defaults = dict(parent=base, fontName="Helvetica", fontSize=9, leading=12,
                        textColor=NAVY, alignment=TA_LEFT)
        defaults.update(kwargs)
        return ParagraphStyle(name, **defaults)

    return {
        "body": make("body"),
        "note": make("note", fontSize=8, leading=10, textColor=SLATE),
        "cell": make("cell", fontSize=8, leading=10),
        "cell_bold": make("cell_bold", fontName="Helvetica-Bold", fontSize=8, leading=10),
        "head": make("head", fontName="Helvetica-Bold", fontSize=8, leading=10, textColor=colors.white),
        "h1": make("h1", fontName="Helvetica-Bold", fontSize=13, leading=16, spaceBefore=12,
                   spaceAfter=5, textColor=NAVY, keepWithNext=1),
        "h2": make("h2", fontName="Helvetica-Bold", fontSize=10, leading=13, spaceBefore=7,
                   spaceAfter=3, textColor=TEAL, keepWithNext=1),
        "title": make("title", fontName="Helvetica-Bold", fontSize=24, leading=28, textColor=colors.white),
        "subtitle": make("subtitle", fontSize=11, leading=14, textColor=colors.HexColor("#5EEAD4")),
        "bullet": make("bullet", leftIndent=12, bulletIndent=2, spaceAfter=2),
    }


BODY_WIDTH = CONTENT_WIDTH - 24  # usable text width inside a call-out box or bullet
CELL_PADDING = 10  # left + right padding of a table cell


def _p(text, style, limit: int = CELL_LIMIT, width: float | None = None) -> Paragraph:
    return Paragraph(_markup(text, limit, width, style.fontSize), style)


def _table(rows, widths, styles, *, header: bool = True, extra=()) -> Table:
    """Grid table; header cells (first row) become white-on-navy paragraphs."""
    data = []
    for index, row in enumerate(rows):
        cells = []
        for column, cell in enumerate(row):
            if isinstance(cell, str):
                style = styles["head"] if header and index == 0 else styles["cell"]
                cell = _p(cell, style, width=widths[column] - CELL_PADDING)
            cells.append(cell)
        data.append(cells)
    table = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    commands = [
        ("GRID", (0, 0), (-1, -1), 0.5, GRID),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]
    if header:
        commands.append(("BACKGROUND", (0, 0), (-1, 0), NAVY))
        commands.append(("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT]))
    commands.extend(extra)
    table.setStyle(TableStyle(commands))
    return table


def _box(flowables, accent, styles, background=LIGHT) -> Table:
    """A shaded call-out with a thick coloured left edge."""
    box = Table([[flowables]], colWidths=[CONTENT_WIDTH])
    box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), background),
        ("LINEBEFORE", (0, 0), (0, -1), 5, accent),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    return box


def _bullets(items, styles, limit: int = TEXT_LIMIT) -> list:
    return [Paragraph(_markup(item, limit, BODY_WIDTH, 9), styles["bullet"], bulletText="•") for item in items]


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------

def _title_block(styles) -> Table:
    block = Table(
        [[Paragraph("ReleaseIQ", styles["title"])],
         [Paragraph("Release Readiness Report", styles["subtitle"])]],
        colWidths=[CONTENT_WIDTH],
    )
    block.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (0, 0), 12),
        ("BOTTOMPADDING", (0, 1), (0, 1), 12),
        ("BOTTOMPADDING", (0, 0), (0, 0), 0),
        ("TOPPADDING", (0, 1), (0, 1), 2),
    ]))
    return block


def _details_section(state, generated_at, styles) -> list:
    info = state["project_info"]
    rows = [
        ["Project name", _safe(info.get("project_name"), 100)],
        ["Release version", _safe(info.get("release_version"), 50)],
        ["Planned release date", _safe(info.get("planned_date"), 20)],
        ["Analysis timestamp", _format_time(state.get("analysed_at"))],
        ["Report generated", _format_time(generated_at)],
    ]
    cells = [[_p(label, styles["cell_bold"]), _p(value, styles["cell"])] for label, value in rows]
    table = _table(cells, [45 * mm, CONTENT_WIDTH - 45 * mm], styles, header=False,
                   extra=[("BACKGROUND", (0, 0), (0, -1), LIGHT)])
    return [Paragraph("Release details", styles["h1"]), table]


def _recommendation_section(state, styles) -> list:
    decision = state["decision"]
    color = DECISION_COLORS.get(decision.status, SLATE)
    status_style = ParagraphStyle("status", parent=styles["body"], fontName="Helvetica-Bold",
                                  fontSize=20, leading=24, textColor=color)
    inner = [
        Paragraph("FINAL GO / NO-GO RECOMMENDATION", styles["note"]),
        Paragraph(_markup(decision.status), status_style),
        Paragraph(f"Overall risk: <b>{_markup(decision.overall_risk)}</b> &middot; "
                  "Rule-based result calculated in Python (not AI)", styles["body"]),
        Spacer(1, 4),
        Paragraph("Reasons", styles["h2"]),
        *_bullets(decision.reasons, styles),
        Spacer(1, 2),
        Paragraph(_markup(decision.advisory_note, TEXT_LIMIT, BODY_WIDTH), styles["note"]),
    ]
    return [Paragraph("Final recommendation", styles["h1"]), _box(inner, color, styles)]


def _test_section(state, styles) -> list:
    m = state["metrics"]
    rows = [
        ["Total test cases", "Passed", "Failed", "Blocked", "Not run", "Unknown", "Pass %"],
        [str(m.total_tests), str(m.passed), str(m.failed), str(m.blocked), str(m.not_run),
         str(m.unknown_tests), f"{_number(m.pass_rate, '.1f')}%"],
    ]
    width = CONTENT_WIDTH / 7
    table = _table(rows, [width] * 7, styles)
    return [
        Paragraph("Test execution summary", styles["h1"]), table, Spacer(1, 3),
        Paragraph(f"<b>Pass-rate formula:</b> {_markup(m.formula, TEXT_LIMIT, BODY_WIDTH)}", styles["note"]),
    ]


def _module_section(state, styles) -> list:
    table = state["metrics"].module_table
    head = ["Module", "Tests", "Passed", "Failed", "Blocked", "Not run", "Pass %",
            "Open Critical", "Open High"]
    rows = [head]
    records = table.to_dict("records") if table is not None else []
    for record in records[:MAX_MODULE_ROWS]:
        rate = _number(record.get("Pass_Rate"), ".1f")
        rows.append([
            _safe(record.get("Module"), 60), _number(record.get("Total_Tests")),
            _number(record.get("Passed")), _number(record.get("Failed")),
            _number(record.get("Blocked")), _number(record.get("Not_Run")),
            rate if rate == "n/a" else f"{rate}%",
            _number(record.get("Open_Critical")), _number(record.get("Open_High")),
        ])
    flow: list = [Paragraph("Module-wise execution summary", styles["h1"])]
    if len(rows) == 1:
        flow.append(Paragraph("No module data is available.", styles["body"]))
        return flow
    first = 40 * mm
    other = (CONTENT_WIDTH - first) / 8
    flow.append(_table(rows, [first] + [other] * 8, styles))
    if len(records) > MAX_MODULE_ROWS:
        flow.append(Paragraph(f"Showing {MAX_MODULE_ROWS} of {len(records)} modules.", styles["note"]))
    return flow


def _defect_summary_section(state, styles) -> list:
    m = state["metrics"]
    totals = _table(
        [["Total defects", "Open", "Closed"],
         [str(m.total_defects), str(m.open_defects), str(m.closed_defects)]],
        [CONTENT_WIDTH / 3] * 3, styles,
    )
    rows = [["Severity", "All defects", "Open defects"]]
    for severity, count in m.severity_counts_all.items():
        rows.append([_safe(severity, 30), str(count), str(m.severity_counts_open.get(severity, 0))])
    by_severity = _table(rows, [CONTENT_WIDTH / 3] * 3, styles)
    return [Paragraph("Defect summary", styles["h1"]), totals, Spacer(1, 6), by_severity]


def _defect_list(title: str, frame, styles) -> list:
    flow: list = [Paragraph(title, styles["h2"])]
    records = frame.to_dict("records") if frame is not None else []
    if not records:
        flow.append(Paragraph("None.", styles["body"]))
        return flow
    rows = [["Defect ID", "Severity", "Module", "Status", "Description"]]
    for record in records[:MAX_DEFECT_ROWS]:
        rows.append([
            _safe(record.get("Defect_ID"), 60), _safe(record.get("Severity"), 20),
            _safe(record.get("Module"), 60), _safe(record.get("Status"), 20),
            _safe(record.get("Description"), CELL_LIMIT),
        ])
    widths = [24 * mm, 18 * mm, 30 * mm, 16 * mm]
    widths.append(CONTENT_WIDTH - sum(widths))
    flow.append(_table(rows, widths, styles))
    if len(records) > MAX_DEFECT_ROWS:
        flow.append(Paragraph(
            f"Showing {MAX_DEFECT_ROWS} of {len(records)} defects; {len(records) - MAX_DEFECT_ROWS} more not listed.",
            styles["note"]))
    return flow


def _open_defects_section(state, styles) -> list:
    m = state["metrics"]
    return [
        Paragraph("Open Critical and High defects", styles["h1"]),
        *_defect_list(f"Open Critical defects ({m.open_critical})", m.open_critical_defects, styles),
        *_defect_list(f"Open High defects ({m.open_high})", m.open_high_defects, styles),
    ]


def _rules_section(state, styles) -> list:
    decision = state["decision"]
    c = decision.criteria
    triggered = decision.triggered
    flow: list = [
        Paragraph("Risk rules evaluation", styles["h1"]),
        Paragraph(
            f"<b>Criteria used:</b> minimum pass rate {_number(c.min_pass_rate)}% &middot; "
            f"maximum open Critical {_number(c.max_open_critical)} &middot; "
            f"maximum open High {_number(c.max_open_high)} &middot; "
            f"maximum blocked tests {_number(c.max_blocked)}", styles["body"]),
        Spacer(1, 4),
    ]
    summary = (f"{len(triggered)} of {len(decision.rules)} rules triggered: "
               + ", ".join(r.rule_id for r in triggered)) if triggered else "No rules were triggered."
    flow.append(Paragraph(_markup(summary), styles["h2"]))

    rows = [["Rule", "Check", "Type", "Actual", "Limit", "Result", "Explanation"]]
    extra = []
    for index, rule in enumerate(decision.rules, start=1):
        result_color = "#DC2626" if not rule.passed else "#16A34A"
        label = "TRIGGERED" if not rule.passed else "Passed"
        rows.append([
            _safe(rule.rule_id, 10), _safe(rule.name, 60),
            "Mandatory" if rule.mandatory else "Advisory",
            _number(rule.actual), _number(rule.limit),
            Paragraph(f"<font color='{result_color}'><b>{label}</b></font>", styles["cell"]),
            _safe(rule.explanation, CELL_LIMIT),
        ])
        if not rule.passed:
            extra.append(("BACKGROUND", (0, index), (-1, index), colors.HexColor("#FEF2F2")))
    widths = [11 * mm, 30 * mm, 19 * mm, 14 * mm, 14 * mm, 21 * mm]
    widths.append(CONTENT_WIDTH - sum(widths))
    flow.append(_table(rows, widths, styles, extra=extra))
    return flow


def _actions_section(state, styles) -> list:
    return [Paragraph("Recommended actions", styles["h1"]),
            *_bullets(state["decision"].actions, styles)]


def _ai_item_flowables(item, styles) -> Paragraph:
    kind = "Confirmed" if item.get("type") == "confirmed" else "Hypothesis"
    tag_color = "#0D9488" if kind == "Confirmed" else "#D97706"
    evidence = item.get("evidence") or []
    suffix = (f" <font size='7' color='#475569'>Evidence: {_markup(', '.join(evidence), 200, BODY_WIDTH, 7)}</font>"
              if evidence else "")
    text = f"<font color='{tag_color}'><b>[{kind}]</b></font> {_markup(item.get('text'), 400, BODY_WIDTH, 9)}{suffix}"
    return Paragraph(text, styles["bullet"], bulletText="•")


def _ai_section(ai_result, styles) -> list:
    flow: list = [Paragraph("AI-generated insights", styles["h1"])]
    status = ai_report_status(ai_result)

    if status == AI_NOT_GENERATED:
        flow.append(_box([
            Paragraph("<b>AI INSIGHTS NOT GENERATED</b>", styles["body"]),
            Paragraph("No AI insights were generated for this analysis, so none are included. "
                      "Click Generate AI Insights on the AI Risk Insights tab, then create the report "
                      "again to include them. The metrics and recommendation in this report are "
                      "rule-based and do not depend on AI.", styles["body"]),
        ], AMBER, styles, colors.HexColor("#FFFBEB")))
        return flow

    if status == AI_FAILED:
        message = getattr(ai_result, "message", "") or "The AI service did not return usable insights."
        flow.append(_box([
            Paragraph("<b>AI INSIGHT GENERATION FAILED</b>", styles["body"]),
            Paragraph(_markup(message, 500, BODY_WIDTH, 9), styles["body"]),
            Paragraph("No AI content is included in this report. The metrics and recommendation are "
                      "rule-based and unaffected.", styles["body"]),
        ], colors.HexColor("#DC2626"), styles, colors.HexColor("#FEF2F2")))
        return flow

    sections = ai_result.sections
    flow.append(_box([
        Paragraph("<b>AI-GENERATED &middot; ADVISORY</b>", styles["body"]),
        Paragraph(_markup(AI_NOTICE, 500), styles["body"]),
    ], AMBER, styles, colors.HexColor("#FFFBEB")))
    flow.append(Paragraph("Executive summary", styles["h2"]))
    flow.append(_p(sections.get("executive_summary"), styles["body"], TEXT_LIMIT, BODY_WIDTH))
    flow.append(Paragraph("Overall risk explanation", styles["h2"]))
    explanation = sections.get("overall_risk_explanation") or {}
    flow.append(_p(explanation.get("text"), styles["body"], TEXT_LIMIT, BODY_WIDTH))

    cited: list[str] = []
    for key, title in AI_SECTION_TITLES:
        items = sections.get(key) or []
        flow.append(Paragraph(title, styles["h2"]))
        if not items:
            flow.append(Paragraph("No validated items.", styles["body"]))
        for item in items:
            flow.append(_ai_item_flowables(item, styles))
            cited.extend(e for e in item.get("evidence", []) if e not in cited)
    flow.append(Paragraph("Supporting evidence", styles["h2"]))
    flow.append(_p(", ".join(cited) if cited else "No evidence was cited.", styles["body"], TEXT_LIMIT, BODY_WIDTH))
    dropped = getattr(ai_result, "dropped_items", 0)
    if dropped:
        flow.append(Paragraph(
            f"{int(dropped)} AI item(s) were removed because they cited data that was not part of "
            "this analysis.", styles["note"]))
    return flow


# ---------------------------------------------------------------------------
# Public interface
# ---------------------------------------------------------------------------

def build_release_report(analysis_state, ai_result, generated_at) -> bytes:
    """Return the Release Readiness Report as PDF bytes.

    ``analysis_state`` is the dict kept by the app after an analysis (metrics, decision, criteria,
    project_info, analysed_at). ``ai_result`` is the stored AIResult, or None when no AI insights
    were generated. Nothing is recalculated and no AI request is made. Raises ValueError when
    there is no analysis to report on.
    """
    if not analysis_state or any(key not in analysis_state for key in REQUIRED_STATE_KEYS):
        raise ValueError("Please analyze a release first.")

    styles = _styles()
    info = analysis_state["project_info"]
    footer_text = _safe(f"ReleaseIQ - {info.get('project_name', '')} v{info.get('release_version', '')}", 90)

    def draw_footer(canvas, doc) -> None:
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(SLATE)
        canvas.drawString(PAGE_MARGIN, 9 * mm, footer_text)
        canvas.drawRightString(A4[0] - PAGE_MARGIN, 9 * mm, f"Page {doc.page}")
        canvas.restoreState()

    story: list = [
        _title_block(styles),
        *_details_section(analysis_state, generated_at, styles),
        *_recommendation_section(analysis_state, styles),
        *_test_section(analysis_state, styles),
        *_module_section(analysis_state, styles),
        *_defect_summary_section(analysis_state, styles),
        *_open_defects_section(analysis_state, styles),
        *_rules_section(analysis_state, styles),
        *_actions_section(analysis_state, styles),
        *_ai_section(ai_result, styles),
    ]

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer, pagesize=A4, leftMargin=PAGE_MARGIN, rightMargin=PAGE_MARGIN,
        topMargin=PAGE_MARGIN, bottomMargin=18 * mm,
        title=_safe(f"ReleaseIQ Release Readiness Report - {info.get('project_name', '')}", 150),
        author="ReleaseIQ", invariant=1,  # invariant: same input -> identical bytes
    )
    doc.build(story, onFirstPage=draw_footer, onLaterPages=draw_footer)
    return buffer.getvalue()


# ---------------------------------------------------------------------------
# Temporary file for the Gradio download component
# ---------------------------------------------------------------------------

_temp_dirs: list[str] = []


def _cleanup_temp_dirs() -> None:
    for path in _temp_dirs:
        shutil.rmtree(path, ignore_errors=True)
    _temp_dirs.clear()


atexit.register(_cleanup_temp_dirs)


def report_filename(project_info: dict) -> str:
    def part(value: str) -> str:
        return re.sub(r"[^A-Za-z0-9._-]+", "_", _safe(value, 40)).strip("._") or "release"

    return f"ReleaseIQ_Report_{part(project_info.get('project_name', ''))}_{part(project_info.get('release_version', ''))}.pdf"


def save_report_temp(pdf_bytes: bytes, project_info: dict) -> str:
    """Write the PDF into a new private (owner-only) temporary folder and return its path.

    Never writes inside the project folder. The folder is removed when the app exits.
    """
    folder = tempfile.mkdtemp(prefix="releaseiq_report_")
    _temp_dirs.append(folder)
    path = Path(folder) / report_filename(project_info)
    path.write_bytes(pdf_bytes)
    return str(path)
