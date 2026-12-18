"""Evaluate in an isolated database so prior human edits cannot change scores."""

import argparse
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from src.config import DATA, ROOT, Settings, read
from src.processing import Pipeline
from src.reconciliation import summarize
from src.schemas import InvoiceExtraction, usd


def compare(case, row):
    po = (row["po"] or {}).get("po_id", "")
    receipt = (row["receipt"] or {}).get("receipt_id", "")
    expected = {k: int(case[k]) if case[k] else None for k in ("expected", "billed", "difference")}
    checks = dict(
        PO=po == case["po"],
        receipt=receipt == case["receipt"],
        status=row["status"] == case["status"],
        reasons="|".join(row["reasons"]) == case["reason"],
        inclusion=row["verified"] == bool(case["po"]),
    )
    checks.update({k: row[k] == v for k, v in expected.items()})
    failed = [k for k, ok in checks.items() if not ok]
    problem = (row["error"] or ", ".join(failed) or "—").replace("|", "/")
    cells = [
        case["po"],
        po,
        case["receipt"],
        receipt,
        case["status"],
        row["status"],
        usd(expected["difference"], True),
        usd(row["difference"], True),
        "FAIL" if failed else "Pass",
        f"{usd(row['billed'])} billed / {usd(row['expected'])} expected · "
        + (", ".join(row["reasons"]) or "matched"),
        problem,
    ]
    return " | ".join(c or "—" for c in cells), checks["PO"], not failed


def run(mode, folder):
    config = Settings.load(mode)
    db = folder / "evaluation.db"
    pipeline = Pipeline(config, db)
    cases = list(csv.DictReader((DATA / "reference/expected.csv").read_text().splitlines()))
    ground = {r["file_id"]: r for r in read(DATA / "reference/transcriptions.json")}
    rows = pipeline.batch()
    assert [r["id"] for r in rows] == [c["file_id"] for c in cases]
    initial = summarize(rows)
    n = len(rows)
    extra = []
    if mode == "simulation":
        before = pipeline.store.get("correction")
        missed = dict(
            cases[6],
            po="",
            receipt="",
            status="Unresolved",
            expected="",
            difference="",
            reason="Missing purchase order",
        )
        extra.append(("C0", missed, before))
        pipeline.action("correction", "Correction", dict(before["current"], po_id="PO-5"))
        pipeline.action("correction", "Reviewed")
        pipeline.store.close()
        pipeline = Pipeline(config, db)
        rows = pipeline.store.rows()
        saved = pipeline.store.get("correction")
        assert saved["original"]["po_id"] is None and saved["review"] == "Reviewed"
        assert (initial["billed"], initial["expected"], initial["positive"]) == (51650, 48400, 3250)
        totals = summarize(rows)
        assert (totals["billed"], totals["expected"], totals["positive"]) == (57647, 54397, 3250)
    pipeline.store.close()
    report = [
        f"# Alternative B evaluation · {mode.title()}",
        "",
        "Eight fictional PNG documents in manifest order, including a byte-identical duplicate. "
        "Expected values come from [the frozen key](data/reference/expected.csv) and "
        "[independent arithmetic](data/reference/verification.md). Each source links to its image. "
        "A dash means unavailable or excluded. The check includes expected and billed cents, inclusion and reasons.",
        "",
        "| ID | Source | PO expected | PO observed | Receipt expected | Receipt observed | Status expected | Status observed | Δ expected | Δ observed | Result | Evidence | Failure |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    po_hits = matches = fields = docs = end = 0
    failed_cases = []
    pairs = [(f"B{i}", c, r) for i, (c, r) in enumerate(zip(cases, rows), 1)] + extra
    for index, case, row in pairs:
        cells, po_ok, ok = compare(case, row)
        path = pipeline.paths[row["position"]].relative_to(ROOT)
        report.append(f"| {index} | [{row['filename']}]({path}) | {cells} |")
        if not ok:
            failed_cases.append(index)
        if index == "C0":
            continue
        hits = sum(
            (row["original"] or {}).get(k, object()) == ground[row["id"]][k]
            for k in InvoiceExtraction.model_fields
        )
        complete = hits == len(InvoiceExtraction.model_fields)
        fields += hits
        docs += complete
        po_hits += bool(po_ok and row["original"])
        matches += ok
        draft_ok = case["status"] != "Discrepant" or (
            row["draft"] and not row["draft"]["error"] and row["draft"]["source"] == "replay"
        )
        end += int(bool(ok and complete and draft_ok))
    report.extend(
        [
            "",
            f"**Reference outcomes** {matches}/{n} documents match across all reconciliation checks. "
            f"{len(pairs) - len(failed_cases)}/{len(pairs)} table rows pass.",
            "",
        ]
    )
    if mode == "simulation":
        report.extend(
            [
                "## Simulation scope",
                "",
                "C0 is the deliberately missed PO on INV-6. B7 is the same image after entering PO-5, marking reviewed and reopening SQLite. "
                "The original null value survives. Before correction, verified billed and expected totals were $516.50 and $484.00. "
                "After correction they were $576.47 and $543.97. Positive differences remained $32.50, negative differences $0.00 and net +$32.50.",
                "",
                "INV-2 contributes $20.00 and INV-4 contributes $12.50. Both INV-4 and INV-5 differ from recorded deliveries. "
                "A price-only review would miss INV-5. Inspect the receipt even on a zero-dollar discrepancy.",
                "",
                "## Model evaluation",
                "",
                "The [separate Gemini replay evaluation](EVALUATION_REPLAY.md) measures real model results. "
                "This report isolates the deterministic rules and reviewer workflow. "
                "The submitted Gemini reading correctly includes PO-5. Only simulation omits that field.",
            ]
        )
    else:
        captured = sum(r["original"] is not None for r in rows)
        report.extend(
            [f"Model `{config.model}`. Validated cached readings for {captured}/{n} documents."]
        )
        if captured:
            for name, hits, denom in [
                ("Fields", fields, 7 * n),
                ("Exact documents", docs, n),
                ("PO decisions", po_hits, n),
                ("Reconciliation", matches, n),
                ("End-to-end", end, n),
            ]:
                report.append(f"- {name} {hits}/{denom} ({100 * hits / denom:.1f}%)")
        else:
            report.append("No valid captures. Model accuracy is unavailable.")
        for r in rows:
            if r["draft"] and r["draft"]["error"]:
                report.append(f"- Draft fallback for {r['id']} — {r['draft']['error']}")
        if end != n:
            failed_cases.append("end-to-end")
        report.extend(
            [
                "",
                "## Verified financial totals",
                "",
                f"{initial['verified']} invoices contributed {usd(initial['billed'])} billed against "
                f"{usd(initial['expected'])} expected. Positive differences were {usd(initial['positive'])}, "
                f"negative differences {usd(initial['negative'])} and net {usd(initial['net'], True)}.",
                "",
                "## Replayed drafts",
                "",
            ]
        )
        for row in rows:
            if row["draft"] and row["draft"]["source"] == "replay":
                report.append(f"- **{row['id']}** · {row['draft']['text']}")
        report.extend(
            [
                "",
                "The [separate simulation](EVALUATION.md) exercises the correction and database restart.",
            ]
        )
    report.extend(
        [
            "",
            "## Scoring method",
            "",
            "For replay, compare seven fields per document with the independent image transcriptions (56 fields). "
            "A full reading requires all seven. Score eight PO decisions including deliberate abstentions on the duplicate and missing reference. "
            "A failed extraction receives no PO credit even when an empty match is expected. Score eight reconciliation outcomes against the table, "
            "then require an exact reading, correct outcome and a validated replay draft wherever a discrepancy requires one for end-to-end success. "
            "Missing captures count as failures when some captures are present. No manual edits enter replay scoring. "
            "The sample is too small and repetitive to estimate performance on other suppliers.",
        ]
    )
    return "\n".join(report) + "\n", failed_cases


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("simulation", "replay"), default="simulation")
    mode = parser.parse_args().mode
    path = ROOT / ("EVALUATION.md" if mode == "simulation" else "EVALUATION_REPLAY.md")
    with TemporaryDirectory() as tmp:
        report, failures = run(mode, Path(tmp))
    path.write_text(report)
    print(path.name, "failed checks", failures)
    raise SystemExit(int(bool(failures)))
