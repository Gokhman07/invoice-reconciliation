from streamlit.testing.v1 import AppTest

from src.config import Settings, ROOT
from src.database import Store


def test_dashboard(tmp_path, monkeypatch):
    db = tmp_path / "ui.db"
    monkeypatch.setattr(Settings, "db", property(lambda _: db))
    monkeypatch.setenv("PROCESSING_MODE", "simulation")

    def start():
        app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
        assert not app.exception
        assert len(app.get("plotly_chart")) == 3
        return app

    def click(name):
        next(b for b in app.button if b.label == name).click().run()
        assert not app.exception

    app = start()
    click("Review queue")
    app.text_input[0].input("correction").run()
    assert len(app.dataframe[0].value) == 1
    click("Open invoice")
    po = next(field for field in app.text_input if field.label == "Purchase order ID")
    assert po.value == ""
    po.input("PO-5")
    click("Save & Recalculate")
    click("Mark as Reviewed")
    app = start()
    store = Store(db)
    r = store.get("correction")
    assert r["status"] == "Reconciled" and r["review"] == "Reviewed"
    click("Invoice details")
    app.selectbox[0].select("correction").run()
    click("Reset to Original Extraction")
    assert store.get("correction")["status"] == "Unresolved"
    app.selectbox[0].select("wrong-price").run()
    click("Regenerate Draft Note")
    click("Return to review queue")
    click("Process batch")
    click("Audit history")
    assert len(app.dataframe[0].value) > 16
    store.close()
