import pytest

from src.processing import Pipeline
from src.reconciliation import summarize


def test_correction_and_restart(pipe, tmp_path):
    original = pipe.store.get("correction")["original"]
    assert original["po_id"] is None
    pipe.action("correction", "Correction", dict(original, po_id="PO-5"))
    pipe.action("correction", "Reviewed")
    pipe.store.close()
    reopened = Pipeline(pipe.cfg, tmp_path / "test.db")
    rows = reopened.batch()
    r = reopened.store.get("correction")
    assert r["status"] == "Reconciled" and r["difference"] == 0 and r["review"] == "Reviewed"
    assert r["current"]["po_id"] == "PO-5" and r["original"] == original
    assert summarize(rows)["billed"] == 57647 and summarize(rows)["expected"] == 54397
    reopened.action("correction", "Reset")
    assert reopened.store.get("correction")["status"] == "Unresolved"
    assert "Correction" in [e["action"] for e in reopened.store.events("correction")]
    reopened.store.close()


def test_identity_edits(pipe):
    pipe.action("duplicate", "Reviewed")
    pipe.action(
        "clean", "Correction", dict(pipe.store.get("clean")["current"], invoice_number="NEW")
    )
    assert pipe.store.get("duplicate")["status"] == "Reconciled"
    assert pipe.store.get("duplicate")["review"] == "Open"
    pipe.action("clean", "Reset")
    assert pipe.store.get("duplicate")["status"] == "Duplicate"


def test_draft_invalidation_and_transaction(pipe):
    r = pipe.store.get("wrong-price")
    with pytest.raises(ValueError):
        pipe.action("wrong-price", "Correction", dict(r["current"], quantity=0))
    assert pipe.store.get("wrong-price") == r
    pipe.action("wrong-price", "Regenerate")
    assert pipe.store.events("wrong-price")[0]["action"] == "Local draft"
    pipe.action("wrong-price", "Correction", dict(r["current"], po_id=None))
    assert pipe.store.get("wrong-price")["draft"] is None
