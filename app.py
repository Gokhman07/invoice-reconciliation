import streamlit as st

from src.config import Settings
from src.processing import Pipeline
from ui import overview, review
from ui.components import sidebar, process, heading

st.set_page_config(
    page_title="Invoice Reconciliation & Review", layout="wide", initial_sidebar_state="expanded"
)
st.session_state.setdefault("page", "Overview")
config = Settings.load()
sidebar(config)
pipe = Pipeline(config)
try:
    if message := st.session_state.pop("flash", None):
        st.toast(message)
    rows = pipe.store.rows()
    if not rows and config.mode in ("simulation", "replay"):
        rows = pipe.batch()
    if not rows:
        heading(
            "Invoice Reconciliation & Review",
            "Run the first batch to populate this workspace.",
            config.mode.title(),
        )
        if st.button("Process batch", type="primary"):
            process(pipe)
    else:
        pages = {
            "Overview": overview.render,
            "Review queue": review.queue,
            "Invoice details": review.details,
            "Audit history": review.audit,
        }
        pages[st.session_state.page](pipe, rows)
finally:
    pipe.store.close()
