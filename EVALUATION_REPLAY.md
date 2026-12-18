# Alternative B evaluation · Replay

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

**Reference outcomes** 8/8 documents match across all reconciliation checks. 8/8 table rows pass.

Model `gemini-3.1-flash-lite`. Validated cached readings for 8/8 documents.
- Fields 56/56 (100.0%)
- Exact documents 8/8 (100.0%)
- PO decisions 8/8 (100.0%)
- Reconciliation 8/8 (100.0%)
- End-to-end 8/8 (100.0%)

## Verified financial totals

6 invoices contributed $576.47 billed against $543.97 expected. Positive differences were $32.50, negative differences $0.00 and net +$32.50.

## Replayed drafts

- **wrong-price** · INV-2 bills 5 at $24.00 for $120.00. PO-2 specifies 5 at $20.00 for $100.00. RC-2 records 5 received. Difference +$20.00. Please verify the unit price mismatch.
- **wrong-quantity** · INV-4 bills 7 at $12.50 for $87.50. PO-3 specifies 6 at $12.50 for $75.00. RC-3 records 6 received. Difference +$12.50. This review is requested due to an ordered quantity mismatch and a received quantity mismatch; please verify the billed quantity.
- **short-receipt** · INV-5 bills 10 at $8.40 for $84.00. PO-4 specifies 10 at $8.40 for $84.00. RC-4 records 8 received. Difference $0.00. Please verify the received quantity.

The [separate simulation](EVALUATION.md) exercises the correction and database restart.

## Scoring method

For replay, compare seven fields per document with the independent image transcriptions (56 fields). A full reading requires all seven. Score eight PO decisions including deliberate abstentions on the duplicate and missing reference. A failed extraction receives no PO credit even when an empty match is expected. Score eight reconciliation outcomes against the table, then require an exact reading, correct outcome and a validated replay draft wherever a discrepancy requires one for end-to-end success. Missing captures count as failures when some captures are present. No manual edits enter replay scoring. The sample is too small and repetitive to estimate performance on other suppliers.
