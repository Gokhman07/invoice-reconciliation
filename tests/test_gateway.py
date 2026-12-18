"""Synthetic SDK transport only. Never put mock recordings in the project cache."""

import io
import json

import httpx
import openai
import pytest
from PIL import Image

from src.config import Settings
from src.model import Gateway, check_note, digest, facts, fallback
from src.processing import Pipeline
from src.schemas import InvoiceExtraction


def transport(handler):
    return openai.OpenAI(
        api_key="unit-test-only",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def response(text):
    return httpx.Response(
        200,
        json={
            "id": "test",
            "object": "response",
            "status": "completed",
            "model": "mock",
            "created_at": 0,
            "output": [
                {
                    "type": "message",
                    "id": "m",
                    "role": "assistant",
                    "status": "completed",
                    "content": [{"type": "output_text", "text": text, "annotations": []}],
                }
            ],
        },
    )


@pytest.mark.parametrize(
    "change",
    [
        dict(quantity=-1),
        dict(quantity=True),
        dict(unit_cents=1.3),
        dict(total_cents=-1),
        dict(supplier_id=""),
        dict(sku="unknown"),
    ],
)
def test_bad_values(pipe, change):
    with pytest.raises(ValueError):
        InvoiceExtraction.model_validate(dict(pipe.store.get("clean")["current"], **change))


@pytest.mark.parametrize("text", ["{oops", "{}", '{"quantity": "3"}'])
def test_bad_output(pipe, tmp_path, text):
    g = Gateway(Settings("live", "mock", tmp_path), transport(lambda req: response(text)))
    img = pipe.store.image("clean")
    result, meta = g.execute("extraction", "a", digest(img), image=img)
    assert result is None and "Invalid model output" in meta["error"] and "raw" in meta
    assert not list(tmp_path.glob("extraction/*.json"))


def test_cache_and_jpeg(pipe, tmp_path, monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    fields = pipe.store.get("clean")["current"]

    def handle(request):
        body = json.loads(request.content)
        assert body["input"][0]["content"][0]["image_url"].startswith("data:image/jpeg;base64,")
        assert body["text"]["format"]["strict"]
        return response(json.dumps(fields))

    stream = io.BytesIO()
    Image.open(io.BytesIO(pipe.store.image("clean"))).save(stream, format="JPEG")
    img = stream.getvalue()
    g = Gateway(Settings("live", "mock", tmp_path), transport(handle))
    assert g.execute("extraction", "x", digest(img), image=img)[0] == fields
    replay = Gateway(Settings("replay", "mock", tmp_path))
    result, meta = replay.execute("extraction", "x", digest(img), image=img)
    assert result == fields and meta["source"] == "replay"
    for other in (img + b"changed", b"bad"):
        assert replay.execute("extraction", "x", digest(other), image=other)[0] is None
    changed = Gateway(Settings("replay", "different", tmp_path))
    assert changed.execute("extraction", "x", digest(img), image=img)[0] is None
    (file,) = tmp_path.glob("extraction/*.json")
    record = json.loads(file.read_text())
    record["response"]["id"] = "altered"
    file.write_text(json.dumps(record))
    assert replay.execute("extraction", "x", digest(img), image=img)[0] is None


def test_timeout_isolated_retry_and_fallback(tmp_path, pipe, monkeypatch):
    monkeypatch.setattr("src.model.time.sleep", lambda _: None)
    wrong = pipe.store.get("wrong-price")["current"]
    calls = []

    def handler(req):
        calls.append(req)
        if len(calls) <= 3:
            raise httpx.ReadTimeout("simulated timeout", request=req)
        if len(calls) == 4:
            return httpx.Response(429, json={"error": {"message": "simulated"}})
        if len(calls) == 5:
            return response(json.dumps(wrong))
        return response(json.dumps({"note": "Pay $999 now"}))

    cfg = Settings("live", "mock", tmp_path)
    p = Pipeline(cfg, tmp_path / "mock.db", Gateway(cfg, transport(handler)))
    p.paths = p.paths[:2]
    first, second = p.batch()
    assert len(first["extraction"]["attempt_errors"]) == 3
    assert first["status"] == "Processing Failed"
    assert second["difference"] == 2000 and "fallback" in second["draft"]["source"]
    assert second["draft"]["error"] and "PO-2" in second["draft"]["text"]
    assert len(calls) == 6
    p.gateway.client = transport(
        lambda req: response(json.dumps(pipe.store.get("clean")["current"]))
    )
    assert p.batch(failed_only=True)[0]["status"] == "Reconciled"
    p.store.close()


def test_note_replay(pipe, tmp_path):
    row = pipe.store.get("wrong-price")
    text = fallback(row)
    check_note(text, facts(row))
    with pytest.raises(ValueError):
        check_note(text.replace("$20.00", "$40.00"), facts(row))
    g = Gateway(
        Settings("live", "mock", tmp_path),
        transport(lambda r: response(json.dumps({"note": text}))),
    )
    args = ("discrepancy", "wrong-price", row["sha"])
    assert g.execute(*args, evidence=facts(row))[0]["note"] == text
    replay = Gateway(Settings("replay", "mock", tmp_path))
    assert replay.execute(*args, evidence=facts(row))[0]["note"] == text
    assert replay.execute(*args, evidence=dict(facts(row), ordered=42))[0] is None


def test_empty_replay_never_simulates(tmp_path):
    p = Pipeline(Settings("replay", "mock", tmp_path), tmp_path / "empty.db")
    assert all(r["status"] == "Processing Failed" and not r["current"] for r in p.batch())
    p.store.close()


def test_simulation_is_bound_to_source(pipe):
    changed = pipe.store.image("clean") + b"changed"
    value, meta = pipe.gateway.execute("extraction", "clean", digest(changed), image=changed)
    assert value is None and "No simulation" in meta["error"]


def test_modes_and_models_do_not_share_review_state(tmp_path):
    assert (
        len(
            {
                Settings(mode, model, tmp_path).db
                for mode in ["live", "replay"]
                for model in ["a", "b"]
            }
        )
        == 4
    )


def test_missing_live_key(tmp_path, monkeypatch, pipe):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    g = Gateway(Settings("live", "test", tmp_path))
    image = pipe.store.image("clean")
    value, meta = g.execute("extraction", "clean", digest(image), image=image)
    assert value is None and "OPENAI_API_KEY" in meta["error"]
    assert not list(tmp_path.glob("extraction/*.json"))


def test_mocked_batch_then_offline_replay(tmp_path, pipe, monkeypatch):
    """Exercise both SDK operations and all eight source IDs without real or shared recordings."""
    import base64
    from src.reconciliation import summarize

    fixtures = {r["sha"]: r for r in pipe.store.rows()}
    calls = []

    def handle(request):
        body = json.loads(request.content)
        content = body["input"][0]["content"][0]
        calls.append(content["type"])
        if content["type"] == "input_image":
            image = base64.b64decode(content["image_url"].split(",")[1])
            return response(json.dumps(fixtures[digest(image)]["original"]))
        evidence = json.loads(content["text"])
        target = next(
            r for r in fixtures.values() if r["current"]["invoice_number"] == evidence["invoice"]
        )
        assert evidence == facts(target)
        return response(json.dumps(dict(note=fallback(target))))

    cfg = Settings("live", "mock", tmp_path / "mock-only")
    p = Pipeline(cfg, tmp_path / "capture.db", Gateway(cfg, transport(handle)))
    first = p.batch()
    assert calls.count("input_image") == 7 and calls.count("input_text") == 3
    assert p.store.get("duplicate")["extraction"]["source"] == "live cache"
    p.store.close()
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    replay = Pipeline(Settings("replay", "mock", cfg.cache), tmp_path / "offline.db")
    replayed = replay.batch()
    assert summarize(replayed) == summarize(first)
    assert all(r["extraction"]["source"] == "replay" for r in replayed)
    assert [r["draft"]["source"] for r in replayed if r["draft"]] == ["replay"] * 3
    replay.store.close()


def test_exhausted_credit_skips_network_until_next_batch(tmp_path, pipe):
    calls = []

    def respond(req):
        calls.append(req)
        if len(calls) == 1:
            return httpx.Response(
                429,
                json={
                    "error": {
                        "code": "credit_balance_exhausted",
                        "type": "insufficient_quota",
                        "message": "Example provider error containing private organization information",
                    }
                },
            )
        return response(json.dumps(pipe.store.get("clean")["current"]))

    cfg = Settings("live", "mock", tmp_path / "cache")
    p = Pipeline(cfg, tmp_path / "quota.db", Gateway(cfg, transport(respond)))
    p.paths = [p.paths[0], p.paths[2]]
    first, second = p.batch()
    assert len(calls) == 1 and "quota exhausted" in first["error"]
    assert second["extraction"]["source"] == "skipped"
    assert "private organization" not in str(p.store.events())
    assert not list(cfg.cache.glob("extraction/*.json"))
    original, duplicate = p.batch(failed_only=True)
    assert len(calls) == 2
    assert original["status"] == "Reconciled" and duplicate["status"] == "Duplicate"
    p.store.close()
