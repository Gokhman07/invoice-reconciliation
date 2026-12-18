from html import escape

import streamlit as st

from src.config import ROOT
from src.reconciliation import STATUSES

COLORS = dict(zip(STATUSES, ("#098466", "#CE404B", "#BC760E", "#697992", "#831D37")))
PAGES = {
    "Overview": "space_dashboard",
    "Review queue": "list_alt",
    "Invoice details": "description",
    "Audit history": "history",
}


def go(page, doc=None):
    st.session_state.page = page
    if doc:
        st.session_state.selected = doc
    st.rerun()


def sidebar(config):
    mode = config.mode
    st.html((ROOT / "ui/styles.css").read_text().join(("<style>", "</style>")))
    with st.sidebar:
        st.html("""<div class="brand">
        <div>Invoice Review<small>Accounts payable</small></div></div>
        <div class="label">Workspace</div>""")
        for name, icon in PAGES.items():
            if st.button(
                name,
                icon=f":material/{icon}:",
                width="stretch",
                type="primary" if st.session_state.page == name else "secondary",
            ):
                go(name)
        help_text = {
            "live": "Model requests may incur charges. Matching responses are reused.",
            "replay": "Saved model responses. No network calls.",
            "simulation": "Fictional readings and local drafts. No AI calls.",
        }
        if mode != "simulation":
            help_text[mode] = escape(config.model) + " · " + help_text[mode]
        st.html(
            f'<div class="mode"><i class="dot"></i><b>{mode.title()} mode</b>'
            f"<small>{help_text[mode]}</small><small>Local SQLite · USD</small></div>"
        )


def badge(status):
    color = COLORS.get(status, "#28599C")
    return (
        f'<span class="pill" style="background:{color}14;color:{color}">'
        f'<i class="dot" style="background:{color}"></i>{escape(status)}</span>'
    )


def heading(title, subtitle, status=None):
    st.html(
        f'<div class="hero"><div><div class="kicker">Accounts payable</div>'
        f'<div class="title">{escape(title)}</div><div class="sub">{escape(subtitle)}</div>'
        f"</div>{badge(status) if status else ''}</div>"
    )


def section(name, sub=""):
    st.html(f'<div class="section">{escape(name)}</div><div class="hint">{escape(sub)}</div>')


def process(pipe, failed=False):
    bar = st.progress(0, text="Preparing documents")
    pipe.batch(failed, lambda i, n, name: bar.progress(i / n, text=f"{i} / {n} · {name}"))
    st.session_state.flash = "Processing complete. See audit history for individual attempts."
    st.rerun()
