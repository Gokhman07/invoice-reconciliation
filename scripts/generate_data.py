"""Generate fixtures offline. Never import the application or render over the seeds."""

import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tasks/invoices"
OUT = ROOT / "data/generated"
# file, layout, supplier, SKU, agreed quantity, delivered, billed, unit cents
CASES = [
    ("wrong-quantity", "a", "S2", "HUB-2", 6, 6, 7, 1250),
    ("short-receipt", "b", "S2", "ADP-9", 10, 8, 10, 840),
    ("correction", "a", "S3", "KIT-3", 3, 3, 3, 1999),
    ("additional-valid", "b", "S3", "PWR-8", 4, 4, 4, 3125),
]


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2) + "\n")


def generate():
    seed = json.loads((SOURCE / "seed.json").read_text())
    template = json.loads((SOURCE / "invoice.template.json").read_text())
    extra = []
    for i, (name, layout, supplier, sku, ordered, received, billed, unit) in enumerate(CASES, 3):
        po = f"PO-{i}"
        seed["purchase_orders"].append(
            dict(po_id=po, supplier_id=supplier, sku=sku, quantity=ordered, unit_cents=unit)
        )
        seed["receipts"].append(dict(receipt_id=f"RC-{i}", po_id=po, sku=sku, quantity=received))
        extra.append(
            dict(
                template,
                file_id=name,
                invoice_number=f"INV-{i + 1}",
                supplier_id=supplier,
                po_id=po,
                sku=sku,
                layout=layout,
                quantity=billed,
                unit_cents=unit,
                total_cents=billed * unit,
            )
        )
    OUT.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory() as folder:
        tmp = Path(folder)
        save(tmp / "seed.json", {"invoices": extra})
        script = shutil.copy(SOURCE / "render_invoices.py", tmp)
        subprocess.run([sys.executable, script], check=True)
        shutil.copytree(tmp / "images", OUT / "images", dirs_exist_ok=True)
    originals = seed.pop("invoices")
    save(OUT / "records.json", seed)
    paths = [f"tasks/invoices/images/{x['file_id']}.png" for x in originals]
    paths.extend(f"data/generated/images/{x['file_id']}.png" for x in extra)
    save(OUT / "documents.json", paths)
    save(ROOT / "data/reference/transcriptions.json", originals + extra)
    print("Rendered four additions. Preserved four originals.")


if __name__ == "__main__":
    generate()
