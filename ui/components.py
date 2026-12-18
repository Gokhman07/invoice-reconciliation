from base64 import b64encode
from html import escape

import pandas as pd
import streamlit as st

from src.config import ROOT
from src.reconciliation import STATUSES
from src.schemas import usd

COLORS = dict(zip(STATUSES, ("#08785F", "#B83C2B", "#925809", "#6150AE", "#515C6D")))
PAGES = {
    "Overview": "grid_view",
    "Review queue": "inbox",
    "Invoice details": "description",
    "Audit history": "history",
}


def go(page, doc=None):
    st.session_state.page = page
    if doc:
        st.session_state.selected = doc
    st.rerun()


def illustration(svg, css_class):
    # Streamlit strips inline SVG tags from st.html. Keep local artwork self-contained.
    image = svg.replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
    data = b64encode(image.encode()).decode()
    return f'<img class="{css_class}" alt="" src="data:image/svg+xml;base64,{data}">'


def navigation(mode):
    st.html(f"<style>{(ROOT / 'ui/styles.css').read_text()}</style>")
    with st.container(key="navigation", horizontal=True, vertical_alignment="center", gap=None):
        logo = illustration(
            """<svg viewBox="0 0 36 36" width="36" height="36" aria-hidden="true">
              <rect width="36" height="36" fill="#075846" rx="10"/>
              <path d="M7 12 18 6l11 6-11 6Z" fill="#b1f5d9"/>
              <path d="m7 16 11 6 11-6v4l-11 6-11-6Z" fill="#66ddaf"/>
              <path d="m7 23 11 6 11-6" stroke="#fff" fill="none" stroke-width="2"/>
            </svg>""",
            "logo",
        )
        st.html(
            f'<div class="brand">{logo}Invoice Review</div>',
            width="content",
        )
        with st.container(key="tabs", horizontal=True, gap=None):
            for name, icon in PAGES.items():
                if st.button(
                    name,
                    icon=f":material/{icon}:",
                    type="primary" if st.session_state.page == name else "secondary",
                ):
                    go(name)
        st.html(
            f'<div class="account"><span class="mode"><i></i>{escape(mode.title())} mode</span>'
            '<span class="avatar" title="Accounts payable">AP</span></div>',
            width="content",
        )


def badge(status):
    color = COLORS[status]
    return (
        f'<span class="pill" style="background:{color}10;color:{color}">'
        f'<i style="background:{color}"></i>{escape(status)}</span>'
    )


def heading(title, subtitle, status=None):
    st.html(
        f'<div class="hero"><div><div class="title" role="heading" aria-level="1">{escape(title)}</div>'
        f'<div class="sub">{escape(subtitle)}</div></div>{badge(status) if status else ""}</div>'
    )


def section(name, sub=""):
    st.html(
        f'<div class="section" role="heading" aria-level="2">{escape(name)}</div>'
        f'<div class="hint">{escape(sub)}</div>'
    )


def invoice_row(r):
    inv = r["current"] or {}
    return {
        "Invoice": inv.get("invoice_number", "—"),
        "Status": r["status"],
        "Review": r["review"],
        "Supplier": inv.get("supplier_id", "—"),
        "PO": inv.get("po_id") or "—",
        "Expected": usd(r["expected"]),
        "Billed": usd(r["billed"]),
        "Difference": usd(r["difference"], True),
        "Verified": r["verified"],
        "Source": r["filename"],
        "Reasons": ", ".join(r["reasons"]),
        "Error": r["error"] or r.get("refresh_error") or (r["draft"] or {}).get("error") or "",
    }


def export_csv(df: pd.DataFrame, label="Export CSV"):
    st.download_button(
        label,
        df.to_csv(index=False).encode("utf-8-sig"),
        "review.csv",
        "text/csv",
        disabled=df.empty,
        icon=":material/download:",
        on_click="ignore",
    )


def process(pipe, failed=False):
    bar = st.progress(0, text="Preparing documents")
    pipe.batch(failed, lambda i, n, name: bar.progress(i / n, text=f"{i} / {n} · {name}"))
    st.session_state.flash = "Processing complete. See audit history for individual attempts."
    st.rerun()
