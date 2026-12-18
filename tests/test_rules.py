import pytest

from src.reconciliation import reconcile, summarize
from src.schemas import parse_usd, usd


def test_clean(pipe):
    r = pipe.store.get("clean")
    assert (r["po"]["po_id"], r["receipt"]["receipt_id"]) == ("PO-1", "RC-1")
    assert (r["expected"], r["difference"], r["status"]) == (10000, 0, "Reconciled")


def test_price(pipe):
    r = pipe.store.get("wrong-price")
    assert r["po"]["po_id"] == "PO-2" and r["receipt"]["receipt_id"] == "RC-2"
    assert r["po"]["unit_cents"] == 2000 and r["current"]["unit_cents"] == 2400
    assert (r["expected"], r["billed"], r["difference"]) == (10000, 12000, 2000)
    assert r["status"] == "Discrepant" and "Unit price mismatch" in r["reasons"]


def test_duplicate_and_reprocessing(pipe):
    before = pipe.store.rows()
    pipe.batch()
    assert pipe.store.rows() == before
    dup = pipe.store.get("duplicate")
    assert dup["status"] == "Duplicate" and not dup["verified"]
    assert pipe.store.get("clean")["verified"]
    assert summarize([dup])["billed"] == summarize([dup])["positive"] == 0
    pipe.action("duplicate", "Correction", dict(dup["current"], unit_cents=3000, total_cents=15000))
    assert summarize(pipe.store.rows())["positive"] == 3250


def test_missing_reference(pipe):
    r = pipe.store.get("missing-reference")
    assert r["status"] == "Unresolved"
    assert r["po"] is r["receipt"] is r["expected"] is r["difference"] is None


def test_quantity_exceptions(pipe):
    wrong, short = [pipe.store.get(k) for k in ("wrong-quantity", "short-receipt")]
    assert wrong["difference"] == 1250 and len(wrong["reasons"]) == 2
    assert short["status"] == "Discrepant" and short["difference"] == 0
    assert short["reasons"] == ["Received quantity mismatch"]


@pytest.mark.parametrize(
    "table,change,reason",
    [
        ("receipts", "remove", "Missing receipt"),
        ("receipts", "repeat", "Ambiguous receipt"),
        ("purchase_orders", "repeat", "Ambiguous purchase order"),
        ("receipts", "sku", "Receipt SKU conflict"),
        ("purchase_orders", "sku", "Invoice SKU conflict"),
        ("purchase_orders", "supplier_id", "No matching purchase order"),
    ],
)
def test_conflicts(pipe, table, change, reason):
    records = pipe.records[table]
    if change == "remove":
        records.pop(0)
    elif change == "repeat":
        records.append(records[0])
    else:
        records[0][change] = "OTHER"
    r = reconcile("clean", pipe.store.get("clean")["current"], pipe.records, {})
    assert r["status"] == "Unresolved" and reason in r["reasons"]
    assert r["difference"] is r["expected"] is None


def test_arithmetic_conflict(pipe):
    pipe.action("clean", "Correction", dict(pipe.store.get("clean")["current"], total_cents=10001))
    r = pipe.store.get("clean")
    assert (r["calculated"], r["billed"], r["difference"]) == (10000, 10001, 1)
    assert r["reasons"] == ["Invoice arithmetic mismatch"] and not r["verified"]
    assert summarize(pipe.store.rows())["positive"] == 3250


def test_signed_and_precise(pipe):
    s = summarize(pipe.store.rows())
    assert (s["billed"], s["expected"], s["positive"], s["verified"]) == (51650, 48400, 3250, 5)
    pipe.action(
        "clean",
        "Correction",
        dict(pipe.store.get("clean")["current"], unit_cents=1999, total_cents=9995),
    )
    s = summarize(pipe.store.rows())
    assert (s["negative"], s["positive"], s["net"]) == (-5, 3250, 3245)
    assert usd(-5) == "-$0.05" and parse_usd("19.99") == 1999
    with pytest.raises(ValueError):
        parse_usd("1.005")
