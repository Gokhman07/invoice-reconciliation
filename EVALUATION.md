# Alternative B evaluation · Simulation

Eight fictional PNG documents in manifest order, including a byte-identical duplicate. Expected values come from [the frozen key](data/reference/expected.csv) and [independent arithmetic](data/reference/verification.md). Each source links to its image. A dash means unavailable or excluded. The check includes expected and billed cents, inclusion and reasons.

| ID | Source | PO expected | PO observed | Receipt expected | Receipt observed | Status expected | Status observed | Δ expected | Δ observed | Result | Evidence | Failure |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| B1 | [clean.png](tasks/invoices/images/clean.png) | PO-1 | PO-1 | RC-1 | RC-1 | Reconciled | Reconciled | $0.00 | $0.00 | Pass | $100.00 billed / $100.00 expected · matched | — |
| B2 | [wrong-price.png](tasks/invoices/images/wrong-price.png) | PO-2 | PO-2 | RC-2 | RC-2 | Discrepant | Discrepant | +$20.00 | +$20.00 | Pass | $120.00 billed / $100.00 expected · Unit price mismatch | — |
| B3 | [duplicate.png](tasks/invoices/images/duplicate.png) | — | — | — | — | Duplicate | Duplicate | — | — | Pass | $100.00 billed / — expected · Duplicate of clean | — |
| B4 | [missing-reference.png](tasks/invoices/images/missing-reference.png) | — | — | — | — | Unresolved | Unresolved | — | — | Pass | $100.00 billed / — expected · Missing purchase order | — |
| B5 | [wrong-quantity.png](data/generated/images/wrong-quantity.png) | PO-3 | PO-3 | RC-3 | RC-3 | Discrepant | Discrepant | +$12.50 | +$12.50 | Pass | $87.50 billed / $75.00 expected · Ordered quantity mismatch, Received quantity mismatch | — |
| B6 | [short-receipt.png](data/generated/images/short-receipt.png) | PO-4 | PO-4 | RC-4 | RC-4 | Discrepant | Discrepant | $0.00 | $0.00 | Pass | $84.00 billed / $84.00 expected · Received quantity mismatch | — |
| B7 | [correction.png](data/generated/images/correction.png) | PO-5 | PO-5 | RC-5 | RC-5 | Reconciled | Reconciled | $0.00 | $0.00 | Pass | $59.97 billed / $59.97 expected · matched | — |
| B8 | [additional-valid.png](data/generated/images/additional-valid.png) | PO-6 | PO-6 | RC-6 | RC-6 | Reconciled | Reconciled | $0.00 | $0.00 | Pass | $125.00 billed / $125.00 expected · matched | — |
| C0 | [correction.png](data/generated/images/correction.png) | — | — | — | — | Unresolved | Unresolved | — | — | Pass | $59.97 billed / — expected · Missing purchase order | — |

**Reference outcomes** 8/8 documents match across all reconciliation checks. 9/9 table rows pass.

## Simulation scope

C0 is the deliberately missed PO on INV-6. B7 is the same image after entering PO-5, marking reviewed and reopening SQLite. The original null value survives. Before correction, verified billed and expected totals were $516.50 and $484.00. After correction they were $576.47 and $543.97. Positive differences remained $32.50, negative differences $0.00 and net +$32.50.

INV-2 contributes $20.00 and INV-4 contributes $12.50. Both INV-4 and INV-5 differ from recorded deliveries. A price-only review would miss INV-5. Inspect the receipt even on a zero-dollar discrepancy.

## Model evaluation

No live key or genuine captures were available for this run. Real calls observed 0. Model accuracy, real note quality and genuine end-to-end performance are unmeasured. The passing checks measure deterministic logic and the review workflow using labeled simulation. SDK transport tests use isolated mock responses. Run the live batch, then run the replay evaluation for model metrics.

## Scoring method

For replay, compare seven fields per document with the independent image transcriptions (56 fields). A full reading requires all seven. Score eight PO decisions including deliberate abstentions on the duplicate and missing reference. A failed extraction receives no PO credit even when an empty match is expected. Score eight reconciliation outcomes against the table, then require an exact reading, correct outcome and a validated replay draft wherever a discrepancy requires one for end-to-end success. Missing captures count as failures when some captures are present. No manual edits enter replay scoring. The sample is too small and repetitive to estimate performance on other suppliers.
