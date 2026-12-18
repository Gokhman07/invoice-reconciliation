"""Pure rules. Document order determines the first occurrence of an invoice."""

from collections import Counter

from .schemas import InvoiceExtraction

STATUSES = ("Reconciled", "Discrepant", "Duplicate", "Unresolved", "Processing Failed")


def reconcile(doc_id: str, fields: dict | None, records: dict, seen: dict) -> dict:
    result = dict(
        status="Unresolved",
        po=None,
        receipt=None,
        expected=None,
        billed=None,
        calculated=None,
        difference=None,
        verified=False,
        reasons=[],
    )

    def stop(reason, status="Unresolved"):
        result["status"] = status
        result["reasons"].append(reason)
        return result

    if fields is None:
        return stop("Invalid or unavailable extraction", "Processing Failed")
    inv = InvoiceExtraction.model_validate(fields)
    result.update(billed=inv.total_cents, calculated=inv.quantity * inv.unit_cents)
    key = inv.supplier_id, inv.invoice_number
    if key in seen:
        return stop(f"Duplicate of {seen[key]}", "Duplicate")
    seen[key] = doc_id
    reasons = result["reasons"]
    if result["calculated"] != inv.total_cents:
        reasons.append("Invoice arithmetic mismatch")
    if not inv.po_id:
        return stop("Missing purchase order")
    orders = [
        p
        for p in records["purchase_orders"]
        if p["supplier_id"] == inv.supplier_id and p["po_id"] == inv.po_id
    ]
    if len(orders) != 1:
        return stop("Ambiguous purchase order" if orders else "No matching purchase order")
    po = orders[0]
    result["po"] = po
    if po["sku"] != inv.sku:
        return stop("Invoice SKU conflict")
    receipts = [r for r in records["receipts"] if r["po_id"] == inv.po_id]
    if len(receipts) != 1:
        return stop("Ambiguous receipt" if receipts else "Missing receipt")
    receipt = receipts[0]
    result["receipt"] = receipt
    if receipt["sku"] != po["sku"]:
        return stop("Receipt SKU conflict")
    if inv.unit_cents != po["unit_cents"]:
        reasons.append("Unit price mismatch")
    if inv.quantity != po["quantity"]:
        reasons.append("Ordered quantity mismatch")
    if inv.quantity != receipt["quantity"]:
        reasons.append("Received quantity mismatch")
    expected = po["quantity"] * po["unit_cents"]
    result.update(
        status="Discrepant" if reasons else "Reconciled",
        expected=expected,
        difference=inv.total_cents - expected,
        verified=result["calculated"] == inv.total_cents,
    )
    return result


def summarize(rows: list[dict]) -> dict:
    counts = Counter(r["status"] for r in rows)
    verified = [r for r in rows if r["verified"]]
    differences = [r["difference"] for r in verified]
    return dict(
        counts={s: counts[s] for s in STATUSES},
        total=len(rows),
        billed=sum(r["billed"] for r in verified),
        expected=sum(r["expected"] for r in verified),
        positive=sum(d for d in differences if d > 0),
        negative=sum(d for d in differences if d < 0),
        net=sum(differences),
        verified=len(verified),
    )
