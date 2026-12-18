from collections import Counter

import plotly.graph_objects as go
import streamlit as st

from src.reconciliation import summarize
from src.schemas import usd
from .components import COLORS, heading, section, go as navigate


def chart(fig, height=235):
    fig.update_layout(
        height=height,
        margin=dict(l=8, r=26, t=10, b=8),
        font=dict(color="#415778", size=13),
        paper_bgcolor="white",
        plot_bgcolor="white",
        hoverlabel=dict(bgcolor="#112848", font_color="white"),
    )
    st.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})


def render(pipe, rows):
    s = summarize(rows)
    heading(
        "Invoice Reconciliation & Review",
        "Overview of the current batch · All amounts in USD",
        pipe.cfg.mode.title(),
    )
    counts = s["counts"]
    cards = {"Total invoices": s["total"], **counts}
    st.html(
        '<div class="tiles">'
        + "".join(
            f'<div class="tile"><div class="hint"><i class="dot" style="background:{COLORS.get(k, "#285bb2")}"></i>'
            f"{k.replace('Processing Failed', 'Failed').replace('Duplicate', 'Duplicates')}</div>"
            f"<strong>{v}</strong></div>"
            for k, v in cards.items()
        )
        + "</div>"
    )
    sums = [
        ("Potential overcharges", "positive"),
        ("Verified billed", "billed"),
        ("Verified expected", "expected"),
        ("Negative differences", "negative"),
        ("Net difference", "net"),
    ]
    st.html(
        '<div class="financial">'
        + "".join(
            f'<div class="amount"><span class="hint">{label}</span><b>{usd(s[key], key == "net")}</b></div>'
            for label, key in sums
        )
        + "</div>"
    )
    st.html(
        f'<div class="hint">{s["verified"]} of {len(rows)} invoices support verified totals. '
        "Potential overcharges include positive differences only.</div>"
    )
    left, right = st.columns([1, 1.2])
    with left.container(key="panel_status"):
        section("Invoice status", "Distribution across the batch")
        labels = [k for k, v in counts.items() if v]
        pie = go.Figure(
            go.Pie(
                labels=labels,
                values=[counts[k] for k in labels],
                marker=dict(colors=[COLORS[k] for k in labels], line=dict(width=3, color="white")),
                sort=False,
                hole=0.73,
                textinfo="none",
                direction="clockwise",
                hovertemplate="%{label} · %{value}<extra></extra>",
                domain=dict(x=[0, 0.52]),
            )
        )
        pie.update_layout(
            annotations=[
                dict(
                    x=0.26,
                    y=0.5,
                    xanchor="center",
                    yanchor="middle",
                    text=f"<b>{len(rows)}</b>",
                    font_size=30,
                    showarrow=False,
                )
            ],
            showlegend=False,
        )
        for j, k in enumerate(labels):
            pie.add_annotation(
                x=0.56,
                y=0.5 + (len(labels) - 1 - 2 * j) * 0.085,
                xanchor="left",
                yanchor="middle",
                text=f'<span style="color:{COLORS[k]}">●</span>  {k}   <b>{counts[k]}</b>',
                showarrow=False,
                font_size=13,
            )
        chart(pie)
    verified = [r for r in rows if r["verified"]]
    with right.container(key="panel_differences"):
        section("Verified differences", "Billed less expected by invoice")
        gaps = sorted(
            [r for r in verified if r["status"] == "Discrepant"], key=lambda r: r["difference"]
        )
        if gaps:
            deltas = [r["difference"] for r in gaps]
            labels = [r["current"]["invoice_number"] for r in gaps]
            fig = go.Figure(
                go.Bar(
                    x=deltas,
                    y=labels,
                    orientation="h",
                    width=0.42,
                    marker_color=["#ce404b" if d > 0 else "#3373b9" for d in deltas],
                    text=[usd(d, True) for d in deltas],
                    textposition="outside",
                    cliponaxis=False,
                    hovertemplate="%{y} · %{text}<extra></extra>",
                )
            )
            fig.update_xaxes(
                visible=False, range=[min(0, min(deltas)) * 1.4, max(1, max(deltas)) * 1.4]
            )
            fig.update_yaxes(type="category", tickfont_size=13, automargin=True)
            chart(fig)
        else:
            st.caption("No verified discrepancies in this batch.")
    reasons = Counter(
        reason for r in rows if r["status"] == "Discrepant" for reason in r["reasons"]
    )
    issues = reasons["Received quantity mismatch"]
    if issues:
        insight = (
            f"{issues} {'invoices differ' if issues > 1 else 'invoice differs'} from recorded deliveries. Check receipt quantities before closing "
            "a review, even when the billed and ordered totals agree."
        )
    elif counts["Unresolved"]:
        insight = "Verify missing or conflicting purchasing references before including these invoices in totals."
    elif counts["Processing Failed"]:
        insight = "Check processing errors in the queue and retry the failed images."
    else:
        insight = "Compare the flagged amounts with the source images and purchase records before sign-off."
    st.html(f'<div class="insight"><b>Review priority</b>{insight}</div>')
    left, right = st.columns([1, 1.2])
    with left.container(key="panel_reasons"):
        section("Discrepancy reasons", "An invoice can have multiple findings")
        for reason, n in reasons.most_common():
            st.html(
                f'<div class="reason">{reason}<b>{n}</b></div><div class="track">'
                f'<div style="width:{100 * n / counts["Discrepant"]}%"></div></div>'
            )
        if not reasons:
            st.caption("No discrepancy reasons recorded.")
        if st.button("Open review queue", icon=":material/arrow_forward:", type="primary"):
            navigate("Review queue")
    with right.container(key="panel_compare"):
        section("Expected vs billed", "Verified invoices only")
        if verified:
            fig = go.Figure()
            for key, color in [("expected", "#96b8e5"), ("billed", "#285db5")]:
                fig.add_bar(
                    name=key.title(),
                    x=[r["current"]["invoice_number"] for r in verified],
                    y=[r[key] for r in verified],
                    marker_color=color,
                    customdata=[usd(r[key]) for r in verified],
                    hovertemplate="%{customdata}",
                )
            high = max(max(r["expected"], r["billed"]) for r in verified)
            step = max(100, (high // 400 + 1) * 100)
            ticks = list(range(0, high + 1, step))
            fig.update_yaxes(
                automargin=True,
                tickvals=ticks,
                ticktext=[usd(t) for t in ticks],
                gridcolor="#edf1f6",
            )
            fig.update_xaxes(automargin=True)
            fig.update_layout(legend=dict(orientation="h", y=1.24), bargap=0.35)
            chart(fig, 205)
