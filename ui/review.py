import pandas as pd
import streamlit as st

from src.reconciliation import STATUSES
from src.schemas import usd, parse_usd, InvoiceExtraction
from .components import COLORS, go, heading, process, section


def label(r):
    return f"{(r['current'] or {}).get('invoice_number', 'Failed')} · {r['filename']}"


def queue(pipe, rows):
    heading(
        "Review queue",
        "Select a row to inspect its source and review the match.",
        pipe.cfg.mode.title(),
    )
    a, b, c = st.columns([1.35, 1, 1])
    term = a.text_input("Search", placeholder="Invoice, PO, file or reason").strip().lower()
    status = b.selectbox("Reconciliation status", ["All", *STATUSES])
    supplier = c.selectbox(
        "Supplier", ["All"] + sorted({r["current"]["supplier_id"] for r in rows if r["current"]})
    )
    visible, table = [], []
    for r in rows:
        inv = r["current"] or {}
        line = {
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
        if (
            status in ("All", r["status"])
            and supplier in ("All", line["Supplier"])
            and term in " ".join(map(str, line.values())).lower()
        ):
            table.append(line)
            visible.append(r)
    df = pd.DataFrame(table)
    a, b, c = st.columns(3)
    if a.button("Process batch", icon=":material/sync:", width="stretch", type="primary"):
        process(pipe)
    if b.button(
        "Retry failed invoices",
        icon=":material/refresh:",
        width="stretch",
        disabled=not any(r["status"] == "Processing Failed" for r in rows),
    ):
        process(pipe, True)
    c.download_button(
        "Export filtered CSV",
        df.to_csv(index=False).encode("utf-8-sig"),
        "review.csv",
        "text/csv",
        disabled=df.empty,
        icon=":material/download:",
        width="stretch",
    )
    if df.empty:
        st.info("No invoices match these filters.")
        return
    section(f"{len(table)} invoices", "Scroll across for filenames, reasons and processing errors.")
    selection = st.dataframe(
        df.style.map(
            lambda status: f"color: {COLORS[status]}; background-color: {COLORS[status]}12",
            subset=["Status"],
        ),
        hide_index=True,
        width="stretch",
        on_select="rerun",
        selection_mode="single-row",
        key="table" + str([r["id"] for r in visible]),
    )
    if selection.selection.rows:
        go("Invoice details", visible[selection.selection.rows[0]]["id"])
    for line in table:
        if line["Error"]:
            st.warning(line["Source"] + " · " + line["Error"])
    chosen = st.selectbox("Open by filename", visible, format_func=label)
    if st.button("Open invoice", type="primary"):
        go("Invoice details", chosen["id"])


def act(pipe, doc, action, values=None):
    pipe.action(doc, action, values)
    st.session_state.flash = f"{action} saved · {doc}"
    st.rerun()


def details(pipe, rows):
    ids = [r["id"] for r in rows]
    options = {r["id"]: label(r) for r in rows}
    if st.session_state.get("selected") not in ids:
        st.session_state.selected = ids[0]
    doc = st.selectbox("Source document", ids, format_func=options.get, key="selected")
    r = pipe.store.get(doc)
    heading(label(r), f"{r['mode'].title()} · {r['review']} · Document ID {doc}", r["status"])
    if st.button("Return to review queue", icon=":material/arrow_back:"):
        go("Review queue")
    if r["error"] or r.get("refresh_error"):
        st.error(r["error"] or r["refresh_error"])
    inv = r["current"]
    left, right = st.columns(2)
    with left.container(key="panel_source"):
        section("Source invoice", r["filename"])
        image = pipe.store.image(doc)
        if image and inv:
            st.image(image, width="stretch")
        elif image:
            try:
                st.image(image, width="stretch")
            except Exception:
                st.caption("Unreadable source image")
        st.caption(
            f"{r['extraction']['source']} · {r['extraction']['model']} · {r['extraction']['time']}"
        )
        with st.expander(
            "Original extraction and source hash", expanded=bool(inv and inv != r["original"])
        ):
            st.code(r["sha"])
            st.json(r["original"] or {})
    if not inv:
        with right:
            if st.button("Retry failed invoices"):
                process(pipe, True)
        return
    with right:
        with st.form(f"edit-{doc}-{r['signature']}"):
            section(
                "Extracted fields",
                "Correct transcription errors using the image. Leave absent PO IDs blank.",
            )
            if doc == "correction" and r["mode"] == "simulation":
                st.caption("Simulated extraction error · The original reading missed a printed PO.")
            vals = {}
            a, b = st.columns(2)
            for col, key, name in [
                (a, "invoice_number", "Invoice number"),
                (b, "supplier_id", "Supplier ID"),
                (a, "po_id", "Purchase order ID"),
                (b, "sku", "SKU"),
            ]:
                vals[key] = col.text_input(name, value=inv[key] or "").strip() or None
            vals["quantity"] = st.number_input(
                "Quantity", value=inv["quantity"], min_value=1, step=1
            )
            a, b = st.columns(2)
            unit = a.text_input("Unit price (USD)", usd(inv["unit_cents"])[1:].replace(",", ""))
            total = b.text_input(
                "Invoice total (USD)", usd(inv["total_cents"])[1:].replace(",", "")
            )
            if st.form_submit_button("Save & Recalculate", type="primary", width="stretch"):
                try:
                    vals.update(unit_cents=parse_usd(unit), total_cents=parse_usd(total))
                    act(
                        pipe, doc, "Correction", InvoiceExtraction.model_validate(vals).model_dump()
                    )
                except ValueError as exc:
                    st.error(str(exc))
        if st.button("Reset to Original Extraction", width="stretch"):
            act(pipe, doc, "Reset")
    po, rc = r["po"] or {}, r["receipt"] or {}
    with st.container(key="panel_evidence"):
        section(
            "Supporting records",
            f"Purchase order {po.get('po_id', '—')} · Receipt {rc.get('receipt_id', '—')}",
        )

        def compare(value, others):
            return (
                "—"
                if None in others
                else "Match"
                if all(x == value for x in others)
                else "Mismatch"
            )

        st.table(
            pd.DataFrame(
                [
                    [
                        "SKU",
                        po.get("sku", "—"),
                        rc.get("sku", "—"),
                        inv["sku"],
                        compare(inv["sku"], [po.get("sku"), rc.get("sku")]),
                    ],
                    [
                        "Quantity",
                        str(po.get("quantity", "—")),
                        str(rc.get("quantity", "—")),
                        str(inv["quantity"]),
                        compare(inv["quantity"], [po.get("quantity"), rc.get("quantity")]),
                    ],
                    [
                        "Unit price",
                        usd(po.get("unit_cents")),
                        "—",
                        usd(inv["unit_cents"]),
                        compare(inv["unit_cents"], [po.get("unit_cents")]),
                    ],
                    [
                        "Total",
                        usd(r["expected"]),
                        "—",
                        usd(r["billed"]),
                        usd(r["difference"], True),
                    ],
                ],
                columns=["Field", "Ordered", "Received", "Billed", "Result"],
            ).set_index("Field")
        )
        expected = (
            f"{po['quantity']} × {usd(po['unit_cents'])} = {usd(r['expected'])}"
            if r["expected"] is not None
            else "unavailable"
        )
        st.text(
            f"Expected {expected}   ·   Invoice line {inv['quantity']} × {usd(inv['unit_cents'])} = {usd(r['calculated'])}"
        )
        if r["reasons"]:
            st.warning(" · ".join(r["reasons"]))
        if not r["verified"]:
            st.caption("Excluded from verified financial totals.")
        with st.expander("Reference records"):
            st.json({"purchase_order": po, "receipt": rc})
    if r["draft"]:
        draft = r["draft"]
        with st.container(key="panel_draft"):
            section("Draft discrepancy note", draft["source"] + " · " + draft["time"])
            st.text(draft["text"])
            if draft["error"]:
                st.warning(draft["error"])
            if st.button("Regenerate Draft Note"):
                act(pipe, doc, "Regenerate")
    if st.button("Mark as Reviewed", type="primary", disabled=r["review"] == "Reviewed"):
        act(pipe, doc, "Reviewed")
    with st.expander("Correction and review history"):
        changes = [
            e for e in pipe.store.events(doc) if e["action"] in ("Correction", "Reset", "Reviewed")
        ]
        if not changes:
            st.caption("No reviewer changes yet.")
        for e in changes:
            st.write(e["at"], e["action"])
            st.json(e["snapshot"]["current"])


def audit(pipe, rows):
    heading(
        "Processing & audit history", "Newest first · All timestamps in UTC", pipe.cfg.mode.title()
    )
    description = {
        "live": "Model requests may incur charges. Matching responses are reused.",
        "replay": "Saved model responses. No network calls.",
        "simulation": "Fictional readings and local drafts. No AI calls.",
    }[pipe.cfg.mode]
    model = "" if pipe.cfg.mode == "simulation" else f"{pipe.cfg.model} · "
    st.caption(f"{model}{description} · Local SQLite · USD")
    doc = st.selectbox("Document", ["All"] + [r["id"] for r in rows])
    events = pipe.store.events(None if doc == "All" else doc)
    lines = []
    for e in events:
        r, m = e["snapshot"], e["metadata"]
        lines.append(
            {
                "UTC": e["at"][:19].replace("T", " "),
                "Document": e["doc"],
                "Action": e["action"],
                "Result": r.get("status", "Pending"),
                "Review": r["review"],
                "Mode": r["mode"],
                "Source": m.get("source", r["extraction"]["source"]),
                "Model": m.get("model", r["extraction"]["model"]),
                "Attempt errors": len(m.get("attempt_errors", [])),
                "Error": m.get("error", ""),
            }
        )
    st.dataframe(pd.DataFrame(lines), width="stretch", hide_index=True)
    idx = st.selectbox(
        "Inspect event",
        range(len(events)),
        format_func=lambda i: f"#{events[i]['seq']} · {events[i]['doc']} · {events[i]['action']}",
    )
    event = events[idx]
    st.caption(
        "State captured at this event. A correction is followed by a recalculation event when findings change."
    )
    st.json(event["snapshot"], expanded=1)
    with st.expander("Request metadata, retry errors and original response"):
        st.json(event["metadata"])
