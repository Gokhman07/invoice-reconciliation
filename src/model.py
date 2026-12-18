"""One audited boundary for vision and note requests. No answer keys are loaded here."""

import base64
import hashlib
import io
import json
import os
import time
from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4

from PIL import Image
from pydantic import ValidationError

from . import gemini
from .config import DATA, ROOT, Settings, read
from .schemas import Draft, InvoiceExtraction, usd


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def digest(data: bytes):
    return hashlib.sha256(data).hexdigest()


def fingerprint(value):
    return digest(json.dumps(value, sort_keys=True).encode())


def facts(row):
    inv, po, rc = row["current"], row["po"], row["receipt"]
    return dict(
        invoice=inv["invoice_number"],
        po=po["po_id"],
        receipt=rc["receipt_id"],
        ordered=po["quantity"],
        received=rc["quantity"],
        billed_quantity=inv["quantity"],
        agreed_unit=usd(po["unit_cents"]),
        billed_unit=usd(inv["unit_cents"]),
        expected=usd(row["expected"]),
        billed=usd(row["billed"]),
        difference=usd(row["difference"], True),
        reasons=row["reasons"],
    )


def fallback(row):
    if not row["verified"]:
        return "Check the source records before relying on this amount. " + ", ".join(
            row["reasons"]
        )
    f = facts(row)
    return (
        (
            "{invoice} bills {billed_quantity} at {billed_unit} for {billed}. "
            "{po} specifies {ordered} at {agreed_unit} for {expected}. "
            "{receipt} confirms {received} received. Difference {difference}. "
            "Please verify the following with the supplier. "
        ).format(**f)
        + ", ".join(f["reasons"])
        + "."
    )


def check_note(note: str, evidence: dict):
    import re

    tokens = r"[+-]?\$[\d,]+\.\d{2}|[A-Za-z]+[\w./-]*-\d+|\d+"
    required = Counter(
        re.findall(tokens, " ".join(str(v) for k, v in evidence.items() if k != "reasons"))
    )
    actual = Counter(re.findall(tokens, note))
    if actual != required or any(evidence[k] not in note for k in ("invoice", "po", "receipt")):
        raise ValueError("Draft numbers or references differ from evidence")
    if len(note) > 800 or re.search(
        r"fraud|theft|dishonest|\bpay\b|payment|intentional|wrongdoing", note, re.I
    ):
        raise ValueError("Draft requires manual review")
    if not re.search(r"verify|confirm|check|review", note, re.I):
        raise ValueError("Draft lacks a review step")


def describe(exc):
    if isinstance(exc, ValidationError):
        return "Invalid model output — " + ", ".join(
            f"{'.'.join(map(str, e['loc']))} {e['type']}" for e in exc.errors()
        )
    if isinstance(exc, (ValueError, FileNotFoundError, RuntimeError)):
        return str(exc)[:240]
    return type(exc).__name__ + " — check input, network or API configuration"


class Gateway:
    def __init__(self, settings: Settings, client=None):
        self.cfg = settings
        self.client = client
        self.quota_blocked = False

    def request(self, kind, schema, prompt, content, meta):
        if self.cfg.provider == "gemini":
            if self.quota_blocked:
                meta["source"] = "skipped"
                raise RuntimeError(
                    "Skipped after a Gemini access or quota error. Check the first failed request."
                )
            try:
                return gemini.request(self.cfg.model, schema, prompt, content, meta, self.client)
            finally:
                self.quota_blocked = meta.get("block_batch", False)
        import openai

        if self.quota_blocked:
            meta["source"] = "skipped"
            raise RuntimeError(
                "Skipped after OpenAI reported insufficient API quota. Retry after funding."
            )
        if self.client is None:
            if not os.getenv("OPENAI_API_KEY"):
                raise RuntimeError("OPENAI_API_KEY required for live processing")
            self.client = openai.OpenAI(timeout=35, max_retries=0)
        for attempt in range(3):
            try:
                result = self.client.responses.create(
                    model=self.cfg.model,
                    store=False,
                    instructions=prompt,
                    input=[{"role": "user", "content": content}],
                    text={
                        "format": {
                            "type": "json_schema",
                            "name": kind,
                            "strict": True,
                            "schema": schema,
                        }
                    },
                )
                return result.model_dump(mode="json")
            except (openai.APIConnectionError, openai.APIStatusError) as exc:
                status = getattr(exc, "status_code", None)
                meta["attempt_errors"].append([type(exc).__name__, status])
                quota_codes = (
                    "insufficient_quota",
                    "credit_balance_exhausted",
                    "billing_hard_limit_reached",
                )
                if status == 429 and (exc.code in quota_codes or exc.type == "insufficient_quota"):
                    self.quota_blocked = True
                    raise RuntimeError(
                        "OpenAI API quota exhausted (HTTP 429). Check API billing before retrying."
                    ) from None
                if attempt == 2 or (status and status < 500 and status not in (408, 409, 429)):
                    raise RuntimeError(
                        f"OpenAI {type(exc).__name__} (HTTP {status or 'unavailable'})"
                    ) from exc
                time.sleep(2**attempt)

    def execute(self, kind: str, doc: str, sha: str, *, image=None, evidence=None, force=False):
        cfg = self.cfg
        meta = dict(
            mode=cfg.mode,
            provider=cfg.provider if cfg.mode != "simulation" else "simulation",
            model=cfg.model if cfg.mode != "simulation" else "simulation-v1",
            time=now(),
            source=cfg.mode,
            sha256=sha,
            attempt_errors=[],
            kind=kind,
        )
        try:
            cls = InvoiceExtraction if kind == "extraction" else Draft
            content = []
            if image is not None:
                with Image.open(io.BytesIO(image)) as img:
                    if img.format not in ("PNG", "JPEG"):
                        raise ValueError("Expected PNG or JPEG")
                    mime = Image.MIME[img.format]
                    img.load()
                if digest(image) != sha:
                    raise ValueError("Source hash mismatch")
                content = [
                    dict(
                        type="input_image",
                        detail="high",
                        image_url=f"data:{mime};base64," + base64.b64encode(image).decode(),
                    )
                ]
            else:
                content = [dict(type="input_text", text=json.dumps(evidence, sort_keys=True))]
            if cfg.mode == "simulation":
                if kind != "extraction":
                    raise RuntimeError("Simulation uses a local draft")
                if read(DATA / "simulation/hashes.json").get(doc) != sha:
                    raise ValueError("No simulation for this image")
                values = read(DATA / "simulation/readings.json")[doc]
                meta["raw"] = dict(zip(cls.model_fields, values, strict=True))
                return cls.model_validate(meta["raw"]).model_dump(), meta
            prompt = (ROOT / f"prompts/{kind}.txt").read_text()
            schema = cls.model_json_schema()
            config = dict(
                model=cfg.model,
                kind=kind,
                sha256=sha,
                prompt=digest(prompt.encode()),
                schema=fingerprint(schema),
                evidence=evidence,
                provider=cfg.provider,
                api="generateContent-v1beta" if cfg.provider == "gemini" else "responses-v1",
                detail="default" if cfg.provider == "gemini" else "high",
            )
            key = fingerprint(config)
            meta.update(key=key, config=config)
            path = cfg.cache / kind / f"{key}.json"
            cached = cfg.mode == "replay" or (path.exists() and not force)
            if cached:
                if not path.is_file():
                    raise ValueError("No matching live response. Generate the live cache first.")
                record = read(path)
                if (
                    record.get("origin") != "live"
                    or record["config"] != config
                    or record["checksum"] != fingerprint(record["response"])
                ):
                    raise ValueError("Replay provenance or checksum mismatch")
                meta.update(
                    source="replay" if cfg.mode == "replay" else "live cache",
                    captured=record["time"],
                )
                raw = record["response"]
            else:
                raw = self.request(kind, schema, prompt, content, meta)
            meta["raw"] = raw
            if cfg.provider == "gemini":
                parts = [gemini.output_text(raw)]
            else:
                if raw["status"] != "completed":
                    raise ValueError("Model response incomplete")
                parts = [
                    part["text"]
                    for message in raw["output"]
                    if message["type"] == "message"
                    for part in message["content"]
                    if part["type"] == "output_text"
                ]
                if len(parts) != 1:
                    raise ValueError("Model refused or returned no single answer")
            value = cls.model_validate_json(parts[0]).model_dump()
            if evidence is not None:
                check_note(value["note"], evidence)
            if not cached:
                exported = gemini.export_response(raw) if cfg.provider == "gemini" else raw
                record = dict(
                    origin="live",
                    config=config,
                    time=meta["time"],
                    response=exported,
                    checksum=fingerprint(exported),
                    validated=value,
                )
                if cfg.provider == "gemini":
                    record["omitted_metadata"] = ["responseId", "thoughtSignature"]
                path.parent.mkdir(parents=True, exist_ok=True)
                if path.exists():
                    archive = path.parent / "history"
                    archive.mkdir(exist_ok=True)
                    (archive / f"{key}-{uuid4().hex}.json").write_bytes(path.read_bytes())
                tmp = path.with_suffix(f".{uuid4().hex}.tmp")
                tmp.write_text(json.dumps(record, indent=2))
                tmp.replace(path)
            return value, meta
        except Exception as exc:
            meta["error"] = describe(exc)
            return None, meta
