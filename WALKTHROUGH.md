# Hiring-team walkthrough

Allow about four minutes. Open Overview in default Gemini replay. For the correction demonstration start a second terminal with the environment activated and run `PROCESSING_MODE=simulation streamlit run app.py --server.port 8502`. Open port 8502 and reset INV-6 to its original simulated reading. Keep both evaluation reports available. Use the actual mode label throughout.

## 0:00–0:40 · Why this exists

“An invoice can agree with a purchase order and still disagree with a delivery. An accounts-payable reviewer needs evidence for both checks. This local app links the supplier’s document, purchase order and receipt, shows the comparison and saves the human decision. It never executes a payment.

There are eight fictional documents across two layouts. Four came from the pack. I added an excess billed quantity, a short delivery, a correction case and another valid invoice. The dashboard shows $32.50 in potential overcharges. Let’s trace that number.”

## 0:40–1:20 · Where the fields come from

Open **Review queue**, select `clean.png`, and expand the original extraction.

“This demo replays a real Gemini 3.1 Flash-Lite run. I sent seven unique images and reused the reading for the duplicate. Pydantic checks the seven returned fields. I can replay saved responses using the image and configuration hashes. Audit history records the origin, attempts and original output.

Python matches supplier S1 and PO-1, verifies the SKU and joins receipt RC-1. Five units at $20 give $100. The invoice agrees. The two similar purchase orders show why matching by amount would be unreliable.”

Show the extraction event in Audit history, including the returned model version and recorded response text.

## 1:20–2:10 · Trace the differences

Select `wrong-price.png`, then `wrong-quantity.png` and `short-receipt.png`.

“Here INV-2 shows five units at $24. PO-2 sets the price at $20 and RC-2 confirms five units. The stated $120 exceeds the agreed $100 by $20. The draft cites the evidence. The draft replays a separate Gemini request using checked facts. A rejected draft leaves the amounts unchanged.

INV-4 bills seven units where six were ordered and received, adding $12.50. INV-5 agrees on dollars, but its receipt records eight of ten. Two receipt mismatches suggest a concrete review step. Confirm delivery quantities even when the amounts agree.”

## 2:10–2:45 · What stays out

Open `duplicate.png` and `missing-reference.png`.

“The second S1 and INV-1 pair appears as a distinct document. Its face value is visible, but it contributes nothing to the totals. INV-3 lacks an order reference. I leave the expected amount blank because either similar order could look plausible. A processing failure has a separate status and a retry path.”

## 2:45–3:35 · Correct an extraction and reload

Switch to the simulation tab on port 8502. Explain that Gemini read PO-5 correctly. Select `correction.png`. Enter **PO-5**, choose **Save & Recalculate**, then **Mark as Reviewed**. Reload the page, return to INV-6 and show its history.

“The image is valid. I intentionally omitted the PO in one simulated reading. The source shows PO-5. Restoring that field links RC-5 and adds $59.97 to both verified totals. The excess stays at $32.50. The original missed reference remains available. Review status survives a fresh session. If someone changes identity fields, the pipeline also rechecks duplicate relationships.”

## 3:35–4:00 · Evidence and limits

“Forty-one automated checks passed. All 56 fields and eight reconciliation outcomes matched the independently prepared key in genuine replay. The duplicate shares its reading, so only seven images were distinct. I also verified the three draft notes against the records. This is a small fictional evaluation. I would next expand the labeled samples with more challenging supplier layouts.”

## Interview questions

| Question | Short answer |
|---|---|
| Why a vision model? | It reads the original layout and text together. The two templates place related fields differently. |
| Why Pydantic? | One schema defines the structured response and validates manual edits. It rejects missing keys, wrong types and invalid numeric values. |
| Why deterministic finance? | Integer cents make every difference traceable to a quantity, price and source. A model cannot change the ledger. |
| Why SQLite? | Local transactions, stable IDs, image storage and indexed history fit a single-reviewer demo without another service. |
| Why Streamlit? | It provides editable forms, tables and Plotly interactions in Python, keeping business rules independently testable. |
| How do you prevent hallucinated matches? | Require a unique exact supplier and PO, consistent SKU and one supporting receipt. Keep the image visible because even a plausible ID could have been misread. |
| How are duplicates detected? | Compare supplier and invoice number in stable manifest order. The document ID prevents reprocessing from creating a new invoice. |
| How do you handle extraction mistakes? | Preserve the initial reading, validate the edit, recompute the batch and record any changed decisions. Reset restores the original. |
| How do you validate AI results? | Validate field types, compare reference IDs and arithmetic, and check draft numbers and references. A reviewer validates meaning. |
| How do you reproduce results offline? | Use replay with matching real captures. The available simulation uses explicitly separate readings. |
| How would you scale this? | Add access control, encrypted document storage, a transactional shared database, idempotent workers and concurrency checks for reviewers. |
| What would you improve? | Evaluate more suppliers and degraded images, capture field locations and test whether drafts preserve the relationships between numbers. |
