from .config import DATA, ROOT, Settings, read
from .database import Store
from .model import Gateway, describe, digest, facts, fallback, fingerprint, now
from .reconciliation import reconcile
from .schemas import InvoiceExtraction


class Pipeline:
    """One fixed document manifest per workspace. Modes have separate databases."""

    def __init__(self, settings: Settings, db_path=None, gateway=None):
        self.cfg = settings
        self.store = Store(db_path or settings.db)
        self.gateway = gateway or Gateway(settings)
        self.paths = [ROOT / p for p in read(DATA / "generated/documents.json")]
        self.records = read(DATA / "generated/records.json")
        if len({p.stem for p in self.paths}) != len(self.paths):
            raise ValueError("Source filenames must have unique stems")

    def batch(self, failed_only=False, progress=None):
        # Allow a later manual retry while avoiding more billable calls in a blocked batch.
        self.gateway.quota_blocked = False
        prior = {r["id"]: r for r in self.store.rows()}
        pending = []
        for index, path in enumerate(self.paths):
            doc = path.stem
            old = prior.get(doc)
            if progress:
                progress(index, len(self.paths), path.name)
            if old and failed_only and old["status"] != "Processing Failed":
                continue
            image = b""
            try:
                image = path.read_bytes()
                sha = digest(image)
                if old and old["original"] and old["sha"] != sha:
                    raise ValueError(
                        "Changed image. Assign a new source ID to preserve original evidence."
                    )
                fields, meta = self.gateway.execute("extraction", doc, sha, image=image)
            except Exception as exc:
                fields = None
                meta = dict(
                    source=self.cfg.mode, time=now(), model=self.cfg.model, error=describe(exc)
                )
            # An original and all edits survive reprocessing. Failed refreshes are visible.
            if old and old["original"]:
                row = old
                row["refresh_error"] = meta.get("error")
                image = None
                if fields and fields != row["original"]:
                    row["refresh_error"] = (
                        "New reading differs. Original retained. Compare the audit event."
                    )
                    meta["new_reading"] = fields
            else:
                row = dict(
                    id=doc,
                    filename=path.name,
                    position=index,
                    sha=digest(image),
                    original=fields,
                    current=fields,
                    review="Open",
                    draft=None,
                    error=meta.get("error"),
                    refresh_error=None,
                    mode=self.cfg.mode,
                    extraction={k: v for k, v in meta.items() if k != "raw"},
                )
            pending.append((row, "Extraction failed" if not fields else "Extracted", meta, image))
        with self.store.db:
            self.store.references(self.records)
            for args in pending:
                self.store.save(*args)
            self.recalculate(refresh_notes=not failed_only)
        if progress:
            progress(len(self.paths), len(self.paths), "Complete")
        return self.store.rows()

    def recalculate(self, refresh_notes=False):
        seen = {}
        for row in self.store.rows():
            result = reconcile(row["id"], row["current"], self.records, seen)
            signature = fingerprint([row["current"], result])
            if row.get("signature") == signature:
                draft = row["draft"]
                if refresh_notes and draft and (draft["error"] or self.cfg.mode == "replay"):
                    self.write_note(row)
                continue
            row.update(result, signature=signature, review="Open", draft=None)
            self.store.save(row, "Reconciled records")
            if row["status"] == "Discrepant":
                self.write_note(row)

    def write_note(self, row, force=False):
        if row["status"] != "Discrepant":
            raise ValueError("Only discrepancies need a draft")
        meta = dict(source=row["mode"], time=now())
        generated = None
        if row["verified"] and self.cfg.mode != "simulation":
            generated, meta = self.gateway.execute(
                "discrepancy", row["id"], row["sha"], evidence=facts(row), force=force
            )
        row["draft"] = dict(
            text=generated["note"] if generated else fallback(row),
            source=meta["source"] if generated else "Deterministic fallback",
            error=meta.get("error"),
            time=meta["time"],
        )
        self.store.save(row, "Draft generated" if generated else "Local draft", meta)

    def action(self, doc, action, values=None):
        with self.store.db:
            row = self.store.get(doc)
            if action == "Regenerate":
                self.write_note(row, force=True)
                return
            if action == "Reviewed":
                if not row["current"]:
                    raise ValueError("Retry the failed document first")
                row["review"] = "Reviewed"
            elif action in ("Correction", "Reset"):
                fields = row["original"] if action == "Reset" else values
                row["current"] = InvoiceExtraction.model_validate(fields).model_dump()
                row["review"] = "Open"
            else:
                raise ValueError("Unknown review action")
            self.store.save(row, action)
            self.recalculate()
