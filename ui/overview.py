from collections import Counter
from html import escape

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from src.reconciliation import summarize
from src.schemas import usd
from .components import export_csv, go as navigate, heading, illustration, invoice_row, section

TEAL = "#08836B"
MINT = "#9BE1C9"
CORAL = "#F47C64"
STATUS_COLORS = {
    "Reconciled": TEAL,
    "Discrepant": CORAL,
    "Duplicate": "#F6BF56",
    "Unresolved": "#9785E7",
    "Processing Failed": "#A6B2BA",
}
ICONS = {
    "positive": "M3 17 10 10l4 4 7-8m-7 0h7v7",
    "billed": "M5 3l3 2 4-2 4 2 3-2v18l-3-2-4 2-4-2-3 2Zm4 6h6m-6 4h4",
    "expected": "M8 5H5v16h14V5h-3M9 3h6v4H9Zm0 11 2 2 4-5",
    "net": "M3 8h17l-4-4m5 12H4l4 4",
}


def wave():
    # A decorative line pattern, independent of invoice values.
    lines = "".join(
        f'<path d="M0 {155 - i} C92 {42 + i * 3} 110 {185 - i * 4} 220 {12 + i * 4}"/>'
        for i in range(30)
    )
    return illustration(
        '<svg viewBox="0 0 220 155" preserveAspectRatio="none" '
        f'aria-hidden="true" fill="none" stroke="#65eeb3" stroke-width=".9">{lines}</svg>',
        "wave",
    )


def metric_icon(key):
    colors = {"positive": "#aff7d5", "billed": "#08785f", "expected": "#7360cc", "net": "#c56a30"}
    return illustration(
        f'<svg viewBox="0 0 24 24" fill="none" stroke="{colors[key]}" stroke-width="1.8" '
        f'stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[key]}"/></svg>',
        "metric-icon",
    )


def metrics(s, verified):
    over = sum(r["difference"] > 0 for r in verified)
    orders = len({(r["po"]["supplier_id"], r["po"]["po_id"]) for r in verified})
    cards = [
        (
            "positive",
            "Potential overcharges",
            f"{over} invoice{'s' if over != 1 else ''} above expected",
        ),
        (
            "billed",
            "Verified billed",
            f"{len(verified)} verified invoice{'s' if len(verified) != 1 else ''}",
        ),
        (
            "expected",
            "Verified expected",
            f"{orders} purchase order{'s' if orders != 1 else ''}",
        ),
        ("net", "Net difference", f"{usd(s['negative'])} in negative differences"),
    ]
    st.html(
        '<div class="metrics">'
        + "".join(
            f'<div class="metric {key}">{wave() if key == "positive" else ""}'
            f'<div class="metric-label">{label}<span>{metric_icon(key)}</span></div>'
            f'<strong>{usd(s[key], key == "net")}</strong><div class="hint">{caption}</div></div>'
            for key, label, caption in cards
        )
        + "</div>"
    )


def chart(fig, height=230, margin=None):
    fig.update_layout(
        height=height,
        margin=margin or dict(l=0, r=0, t=0, b=0),
        font=dict(family="Arial, sans-serif", color="#63716F", size=12),
        paper_bgcolor="white",
        plot_bgcolor="white",
        hoverlabel=dict(bgcolor="#173B33", font_color="white"),
        showlegend=False,
        dragmode=False,
    )
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})


def invoice_status(s):
    section("Invoice status", "All invoices in this batch")
    counts = s["counts"]
    labels = [k for k, v in counts.items() if v]
    pie = go.Figure(
        go.Pie(
            labels=labels,
            values=[counts[k] for k in labels],
            marker=dict(
                colors=[STATUS_COLORS[k] for k in labels],
                line=dict(width=3, color="white"),
            ),
            sort=False,
            hole=0.75,
            textinfo="none",
            direction="clockwise",
            hovertemplate="%{label} · %{value} (%{percent})<extra></extra>",
        )
    )
    for text, size, offset, color in [
        (f"<b>{s['total']}</b>", 34, 9, "#182624"),
        ("Invoices", 13, -18, "#63716F"),
    ]:
        pie.add_annotation(
            x=0.5,
            y=0.5,
            yshift=offset,
            text=text,
            font_size=size,
            font_color=color,
            showarrow=False,
        )
    with st.container(key="distribution"):
        left, right = st.columns([1, 1.1], vertical_alignment="center")
        with left:
            chart(pie, margin=dict(l=0, r=0, t=9, b=9))
        right.html(
            '<div class="legend">'
            + "".join(
                f'<div><i style="background:{STATUS_COLORS[k]}"></i>'
                f"{'Failed' if k == 'Processing Failed' else k}<b>{n}</b>"
                f"<span>{round(100 * n / s['total'], 1):g}%</span></div>"
                for k, n in counts.items()
            )
            + "</div>"
        )


def compare(verified):
    st.html(
        '<div class="chart-heading"><div class="section" role="heading" aria-level="2">'
        'Expected vs billed</div><div class="series">'
        f'<i style="background:{MINT}"></i>Expected<i style="background:{TEAL}"></i>Billed'
        '</div></div><div class="hint">Verified invoices only</div>'
    )
    if not verified:
        st.caption("No verified amounts available.")
        return
    fig = go.Figure()
    for key, color in [("expected", MINT), ("billed", TEAL)]:
        fig.add_bar(
            name=key.title(),
            x=[r["current"]["invoice_number"] for r in verified],
            y=[r[key] / 100 for r in verified],
            marker_color=color,
            customdata=[usd(r[key]) for r in verified],
            hovertemplate="%{customdata}",
        )
    fig.update_yaxes(
        automargin=True,
        tickprefix="$",
        nticks=6,
        gridcolor="#E2E9E7",
        griddash="dot",
        zerolinecolor="#E2E9E7",
        ticklabelstandoff=6,
    )
    fig.update_xaxes(automargin=True, type="category", ticklabelstandoff=8)
    fig.update_layout(bargap=0.42, bargroupgap=0.1, barcornerradius=5, hovermode="x unified")
    chart(fig, margin=dict(l=0, r=5, t=10, b=0))


def differences(verified):
    section("Verified differences", "Billed minus expected for discrepant invoices")
    gaps = sorted(
        [r for r in verified if r["status"] == "Discrepant"],
        key=lambda r: r["difference"],
    )
    if not gaps:
        st.caption("No verified discrepancies in this batch.")
        return
    deltas = [r["difference"] for r in gaps]
    fig = go.Figure(
        go.Bar(
            x=deltas,
            y=[r["current"]["invoice_number"] for r in gaps],
            orientation="h",
            width=0.34,
            marker_color=[CORAL if d > 0 else TEAL for d in deltas],
            text=[usd(d, True) for d in deltas],
            textposition="outside",
            textfont=dict(size=13, color="#263D37"),
            cliponaxis=False,
            hovertemplate="%{y} · %{text}<extra></extra>",
        )
    )
    fig.update_layout(barcornerradius=6)
    fig.update_xaxes(visible=False, range=[min(0, min(deltas)), max(1, max(deltas))])
    fig.update_yaxes(type="category", tickfont_size=13, ticklabelstandoff=12, automargin=True)
    chart(
        fig,
        max(138, 42 * len(gaps)),
        dict(l=74 if min(deltas) < 0 else 0, r=78, t=0, b=0),
    )


def render(pipe, rows):
    s = summarize(rows)
    verified = [r for r in rows if r["verified"]]
    with st.container(horizontal=True, vertical_alignment="center", key="page_actions"):
        heading(
            "Reconciliation overview",
            f"{s['verified']} of {s['total']} invoices verified  ·  All amounts in USD",
        )
        export_csv(pd.DataFrame(map(invoice_row, rows)))
        if st.button("Open review queue", icon=":material/arrow_forward:", type="primary"):
            navigate("Review queue")
    metrics(s, verified)

    left, right = st.columns([1.35, 1])
    with left.container(key="panel_compare"):
        compare(verified)
    with right.container(key="panel_status"):
        invoice_status(s)

    reasons = Counter(
        reason for r in rows if r["status"] == "Discrepant" for reason in r["reasons"]
    )
    left, right = st.columns([1.35, 1])
    with left.container(key="panel_differences"):
        differences(verified)
    with right.container(key="panel_reasons"):
        section("Discrepancy reasons", "An invoice can have multiple findings")
        for reason, n in reasons.most_common():
            st.html(
                f'<div class="reason">{escape(reason)}<b>{n}</b></div><div class="track">'
                f'<div style="width:{100 * n / s["counts"]["Discrepant"]}%"></div></div>'
            )
        if not reasons:
            st.caption("No discrepancy reasons recorded.")

    issues = reasons["Received quantity mismatch"]
    if issues:
        insight = (
            f"{issues} {'invoices differ' if issues > 1 else 'invoice differs'} from recorded "
            "deliveries. Check receipt quantities even when billed and ordered totals agree."
        )
    elif s["counts"]["Unresolved"]:
        insight = "Verify missing or conflicting purchasing references before including these invoices in totals."
    elif s["counts"]["Processing Failed"]:
        insight = "Check processing errors in the queue and retry the failed images."
    elif reasons:
        insight = (
            "Compare flagged amounts with the source images and purchase records before sign-off."
        )
    else:
        return
    st.html(f'<div class="insight"><b>Review priority</b>{insight}</div>')
