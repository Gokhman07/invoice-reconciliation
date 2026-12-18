import json
import sqlite3
from pathlib import Path

from .model import now


class Store:
    def __init__(self, path: Path):
        self.db = sqlite3.connect(path, timeout=10)
        self.db.row_factory = sqlite3.Row
        self.db.executescript("""
        PRAGMA foreign_keys=ON;
        CREATE TABLE IF NOT EXISTS documents(
          id TEXT PRIMARY KEY, position INTEGER NOT NULL, filename TEXT NOT NULL,
          sha TEXT NOT NULL, image BLOB NOT NULL, state TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS purchase_orders(
          position INTEGER PRIMARY KEY, po_id TEXT, supplier_id TEXT, record TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS receipts(
          position INTEGER PRIMARY KEY, receipt_id TEXT, po_id TEXT, record TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(
          seq INTEGER PRIMARY KEY, at TEXT NOT NULL, doc TEXT REFERENCES documents(id),
          action TEXT NOT NULL, snapshot TEXT NOT NULL, metadata TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS history ON events(doc,seq);
        """)

    def references(self, records):
        for table, cols in (
            ("purchase_orders", ("po_id", "supplier_id")),
            ("receipts", ("receipt_id", "po_id")),
        ):
            self.db.execute(f"DELETE FROM {table}")
            self.db.executemany(
                f"INSERT INTO {table} VALUES(?,?,?,?)",
                [(i, r[cols[0]], r[cols[1]], json.dumps(r)) for i, r in enumerate(records[table])],
            )

    def save(self, row, action, meta=None, image=None):
        state = json.dumps(row)
        if image is not None:
            self.db.execute(
                """INSERT INTO documents VALUES(?,?,?,?,?,?)
                ON CONFLICT(id) DO UPDATE SET state=excluded.state, position=excluded.position,
                filename=excluded.filename, sha=excluded.sha, image=excluded.image""",
                (row["id"], row["position"], row["filename"], row["sha"], image, state),
            )
        else:
            self.db.execute("UPDATE documents SET state=? WHERE id=?", (state, row["id"]))
        self.db.execute(
            "INSERT INTO events(at,doc,action,snapshot,metadata) VALUES(?,?,?,?,?)",
            (now(), row["id"], action, state, json.dumps(meta or {})),
        )

    def rows(self):
        return [
            json.loads(r[0])
            for r in self.db.execute("SELECT state FROM documents ORDER BY position")
        ]

    def get(self, doc):
        return json.loads(
            self.db.execute("SELECT state FROM documents WHERE id=?", (doc,)).fetchone()[0]
        )

    def image(self, doc):
        return self.db.execute("SELECT image FROM documents WHERE id=?", (doc,)).fetchone()[0]

    def events(self, doc=None):
        return [
            dict(r) | dict(snapshot=json.loads(r["snapshot"]), metadata=json.loads(r["metadata"]))
            for r in self.db.execute(
                "SELECT * FROM events WHERE (? IS NULL OR doc=?) ORDER BY seq DESC", (doc, doc)
            )
        ]

    def close(self):
        self.db.close()
