"""Plotly figure builders for the Release Dashboard.

Every function takes the ReleaseMetrics produced by ``release_analyzer`` (and the
ReleaseCriteria for the pass-rate chart) and returns a ``plotly.graph_objects.Figure``.
No data is calculated here; the charts only display the numbers already computed.
Missing or empty data returns a placeholder figure instead of raising.
"""
from __future__ import annotations

import plotly.graph_objects as go

GREEN = "#16A34A"
AMBER = "#D97706"
RED = "#DC2626"
NAVY = "#0B1F3A"
TEAL = "#0D9488"
GREY = "#94A3B8"

STATUS_ORDER = ["Passed", "Failed", "Blocked", "Not Run", "Unknown"]
STATUS_COLORS = {"Passed": GREEN, "Failed": RED, "Blocked": AMBER, "Not Run": GREY, "Unknown": GREY}
SEVERITY_ORDER = ["Critical", "High", "Medium", "Low", "Unknown"]
AMBER_BAND_POINTS = 5  # pass rates up to 5 points below the minimum show amber


def empty_figure(title: str, message: str = "No data yet. Run an analysis to see this chart.") -> go.Figure:
    """Placeholder figure shown before analysis or when there is nothing to plot."""
    fig = go.Figure()
    fig.update_layout(
        title=title,
        template="plotly_white",
        height=340,
        xaxis={"visible": False},
        yaxis={"visible": False},
        annotations=[
            {
                "text": message, "x": 0.5, "y": 0.5, "xref": "paper", "yref": "paper",
                "showarrow": False, "font": {"size": 14, "color": "#475569"},
            }
        ],
    )
    return fig


def _pass_color(rate: float, minimum: float) -> str:
    if rate >= minimum:
        return GREEN
    if rate >= minimum - AMBER_BAND_POINTS:
        return AMBER
    return RED


def status_distribution_fig(metrics) -> go.Figure:
    """Test execution status: one bar per status (five categories)."""
    title = "Test execution status"
    counts = [int(metrics.status_counts.get(status, 0)) for status in STATUS_ORDER]
    if sum(counts) == 0:
        return empty_figure(title, "No test cases to chart.")
    fig = go.Figure(
        go.Bar(
            x=STATUS_ORDER,
            y=counts,
            marker_color=[STATUS_COLORS[s] for s in STATUS_ORDER],
            text=counts,
            textposition="outside",
        )
    )
    fig.update_layout(title=title, template="plotly_white", showlegend=False,
                      yaxis_title="Test cases", height=340)
    return fig


def defects_by_severity_fig(metrics) -> go.Figure:
    """Defects per severity, stacked into open and closed."""
    title = "Defects by severity"
    total = {s: int(metrics.severity_counts_all.get(s, 0)) for s in SEVERITY_ORDER}
    if sum(total.values()) == 0:
        return empty_figure(title, "No defects to chart.")
    open_counts = [int(metrics.severity_counts_open.get(s, 0)) for s in SEVERITY_ORDER]
    closed_counts = [total[s] - o for s, o in zip(SEVERITY_ORDER, open_counts)]
    fig = go.Figure(
        [
            go.Bar(name="Open", x=SEVERITY_ORDER, y=open_counts, marker_color=RED),
            go.Bar(name="Closed", x=SEVERITY_ORDER, y=closed_counts, marker_color=GREEN),
        ]
    )
    fig.update_layout(title=title, template="plotly_white", barmode="stack",
                      yaxis_title="Defects", height=340, legend={"orientation": "h", "y": -0.2})
    return fig


def defects_by_module_fig(metrics) -> go.Figure:
    """Defects per module, stacked into open and closed."""
    title = "Defects by module"
    table = metrics.module_table
    if table.empty or int(table["Total_Defects"].sum()) == 0:
        return empty_figure(title, "No defects to chart.")
    open_counts = [int(v) for v in table["Open_Defects"]]
    closed_counts = [int(t) - o for t, o in zip(table["Total_Defects"], open_counts)]
    fig = go.Figure(
        [
            go.Bar(name="Open", x=list(table["Module"]), y=open_counts, marker_color=RED),
            go.Bar(name="Closed", x=list(table["Module"]), y=closed_counts, marker_color=GREEN),
        ]
    )
    fig.update_layout(title=title, template="plotly_white", barmode="stack",
                      yaxis_title="Defects", height=340, legend={"orientation": "h", "y": -0.2})
    return fig


def module_pass_rate_fig(metrics, criteria) -> go.Figure:
    """Pass percentage per module: green at or above the minimum, amber up to 5 points below, red lower.

    Modules with no executed tests (NaN pass rate) are left out of the chart.
    """
    title = "Module-wise test pass percentage"
    table = metrics.module_table
    if table.empty:
        return empty_figure(title, "No module data to chart.")
    rated = table[table["Pass_Rate"].notna()]
    if rated.empty:
        return empty_figure(title, "No module has executed test cases.")
    rates = [float(r) for r in rated["Pass_Rate"]]
    minimum = float(criteria.min_pass_rate)
    fig = go.Figure(
        go.Bar(
            x=list(rated["Module"]),
            y=rates,
            marker_color=[_pass_color(r, minimum) for r in rates],
            text=[f"{r:.1f}%" for r in rates],
            textposition="outside",
        )
    )
    fig.add_hline(y=minimum, line_dash="dash", line_color=NAVY,
                  annotation_text=f"Minimum {minimum:g}%", annotation_position="top left")
    fig.update_layout(title=title, template="plotly_white", showlegend=False,
                      yaxis_title="Pass percentage", height=340)
    fig.update_yaxes(range=[0, 110])
    return fig
