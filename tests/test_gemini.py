"""The submitted Gemini replay must work without credentials or a network."""

import base64
import json

import httpx
from streamlit.testing.v1 import AppTest

from scripts.evaluate import run
from src.config import ROOT, Settings
from src.model import Gateway, digest
from src.database import Store


def test_full_gemini_replay(tmp_path, monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    for key in ["GEMINI_API_KEY", "OPENAI_API_KEY"]:
        monkeypatch.delenv(key, raising=False)
    report, failures = run("replay", tmp_path)
    assert not failures
    assert "Fields 56/56" in report and "End-to-end 8/8" in report


def test_gemini_dashboard(tmp_path, monkeypatch):
    db = tmp_path / "replay.db"
    monkeypatch.setattr(Settings, "db", property(lambda _: db))
    monkeypatch.setenv("AI_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.1-flash-lite")
    monkeypatch.setenv("PROCESSING_MODE", "replay")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=20).run()
    assert not app.exception and len(app.get("plotly_chart")) == 3
    store = Store(db)
    assert store.get("correction")["current"]["po_id"] == "PO-5"
    assert store.get("wrong-price")["draft"]["source"] == "replay"
    store.close()


def test_gemini_request_and_redaction(pipe, tmp_path, monkeypatch):
    reading = pipe.store.get("clean")["current"]
    source = pipe.store.image("clean")
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")

    def handle(req):
        assert req.url.host == "generativelanguage.googleapis.com"
        assert req.headers["x-goog-api-key"] == "test-only"
        request = json.loads(req.content)
        assert request["generationConfig"]["responseJsonSchema"]["type"] == "object"
        part = request["contents"][0]["parts"][0]["inlineData"]
        assert base64.b64decode(part["data"]) == source
        return httpx.Response(
            200,
            json={
                "responseId": "test",
                "candidates": [
                    {
                        "finishReason": "STOP",
                        "content": {
                            "parts": [{"text": json.dumps(reading), "thoughtSignature": "omitted"}]
                        },
                    }
                ],
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        g = Gateway(Settings("live", "gemini-test", tmp_path, "gemini"), client)
        value, meta = g.execute("extraction", "clean", digest(source), image=source)
    assert value == reading and meta["raw"]["responseId"] == "test"
    record = json.loads(next(tmp_path.glob("extraction/*.json")).read_text())
    assert (
        "thoughtSignature" not in str(record["response"]) and "responseId" not in record["response"]
    )
    assert "test-only" not in str(record)


def test_gemini_nonrecoverable_limit(pipe, tmp_path, monkeypatch):
    calls = []

    def handle(req):
        calls.append(req)
        return httpx.Response(
            429, json={"error": {"details": [{"violations": [{"quotaId": "RequestsPerDay"}]}]}}
        )

    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    img = pipe.store.image("clean")
    with httpx.Client(transport=httpx.MockTransport(handle)) as client:
        g = Gateway(Settings("live", "gemini-test", tmp_path, "gemini"), client)
        for doc in ["clean", "duplicate"]:
            value, meta = g.execute("extraction", doc, digest(img), image=img)
            assert value is None and "quota" in meta["error"]
    assert len(calls) == 1 and meta["source"] == "skipped"
