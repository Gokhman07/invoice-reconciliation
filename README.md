# Invoice Reconciliation & Review

A local accounts-payable workbench for Alternative B. It helps a reviewer answer three questions. Which purchase order and receipt support this invoice? Does the billed amount agree? What still needs human verification?

**Demo status** · Eight fictional images, two layouts, six orders and six receipts. The default demo replays actual Gemini 3.1 Flash-Lite responses offline. Seven unique images produced seven readings and three discrepancy drafts. All 56 fields across eight documents matched the independent key. This small, repetitive fixture set cannot establish real-world accuracy.

[Gemini results](EVALUATION_REPLAY.md) · [Simulation and correction](EVALUATION.md) · [Walkthrough](WALKTHROUGH.md) · [AI usage](LLM_USAGE.md) · [Submission checklist](SUBMISSION_CHECKLIST.md)

## Dashboard Overview

Two of the six verified invoices account for $32.50 in potential overcharges.

![Reconciliation dashboard showing invoice statuses, expected and billed amounts, and discrepancy reasons](docs/screenshots/dashboard-overview.png)

## Invoice Details

INV-2 exceeds the agreed total by $20.00. Receipt RC-2 confirms all five units arrived, so the difference comes from the unit price.

![INV-2 beside its extracted fields, with the billed unit price of $24 compared against $20 on PO-2 and a draft discrepancy note](docs/screenshots/invoice-details.png)

## Run locally

Use Python 3.11 or newer. Tested on macOS with Python 3.11.9. Run from the repository root. Copy the example only on first setup to preserve any local settings.

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

Open [the local dashboard](http://127.0.0.1:8501). The first visit loads Gemini replay automatically. No credentials are needed. Stop the server with Ctrl+C before switching modes. For later sessions activate the same environment and run `streamlit run app.py`.

| Setting | Default | Use |
|---|---|---|
| PROCESSING_MODE | replay | replay, simulation or live |
| AI_PROVIDER | gemini | gemini or openai |
| GEMINI_MODEL | gemini-3.1-flash-lite | Model used for the included captures |
| GEMINI_API_KEY | empty | Private Google AI Studio key for new Gemini requests |
| OPENAI_MODEL | gpt-4.1-mini | Set the hiring team’s approved image and Structured Outputs capable model |
| OPENAI_API_KEY | empty | Add only to the local environment for new OpenAI requests |

Process environment takes precedence over `.env`. The CLI's explicit mode takes precedence over both. Restart the server after configuration changes. Keep the provider, model and prompts unchanged for the included replay. Separate databases isolate the providers. Confirm the hiring team permits the selected model before using confidential inputs.

### Offline simulation

```bash
python -m scripts.run_pipeline --mode simulation
python -m scripts.evaluate
python -m pytest -v
PROCESSING_MODE=simulation streamlit run app.py
```

Simulation uses hand-transcribed mock readings tied to the eight image hashes and local draft text. INV-6 has a deliberate missed PO. No external request occurs. Running the batch again preserves edits. The evaluator uses its own temporary database, so a reviewer can rerun it at any time.

### Live model calls and recording

In the private root `.env`, set `GEMINI_API_KEY` for the default provider. For OpenAI instead, set `AI_PROVIDER=openai`, `OPENAI_API_KEY` and `OPENAI_MODEL`. The earlier OpenAI request returned HTTP 429 for quota. Gemini completed the live run. Keep this file private. Only the fictional images and verified findings are intended for transmission. Live requests may incur charges.

```bash
python -m scripts.run_pipeline --mode live
PROCESSING_MODE=live streamlit run app.py
```

After an explicit insufficient-quota error, the batch skips further network requests. Cached responses remain usable. Once API access is restored, retry the batch.

The batch writes successful provider responses, validated values and metadata to `data/replay/extraction/` and `data/replay/discrepancy/`. Identical image bytes can share one recording, while the ledger retains both document IDs. Repeating the batch reuses valid captures. Review any errors and use **Retry failed invoices** or `python -m scripts.run_pipeline --mode live --retry-failed`. For rejected drafts use **Regenerate Draft Note** in live mode to request another version. A full run retries failed drafts. Previous accepted versions are archived.

The separate paid smoke test `python -m scripts.live_check` sends only the wrong-price image and its findings, then verifies replay in a temporary directory. It bypasses the shared cache and discards its temporary captures. The regular live command will reuse the included matching responses. To record a completely fresh batch, use a separate working copy with an empty data/replay directory and an approved key.

### Key-free replay

Keep the same model, prompts, schemas, images and captures. Remove the key from the environment and local file if desired. A reviewer with the captured files needs no credentials.

```bash
python -m scripts.run_pipeline --mode replay
python -m scripts.evaluate --mode replay
PROCESSING_MODE=replay streamlit run app.py
```

Replay checks the input SHA-256, operation, model, prompt digest, schema digest, API configuration, note evidence and response checksum. It revalidates the raw response. A missing or corrupt reading fails visibly. Missing or rejected notes fall back to a labeled deterministic draft. The CLI exits nonzero on processing or note errors. Replay evaluation writes `EVALUATION_REPLAY.md` separately. Checksums detect accidental changes. They do not authenticate the origin of a file.

The [shared recordings](data/replay/README.md) omit provider response IDs and opaque continuation signatures. The original text was verified against the private live audit. The three draft notes were checked for source IDs, quantities, amounts and appropriate follow-up requests. Never copy the local database, key or mock transport outputs into the replay folder.

## Review workflow

1. **Overview** shows all five processing statuses, positive differences, negative differences, net, invoice totals, reasons and receipt exceptions. Hover on a chart for values.
2. **Review queue** filters by status, supplier or search text. Select a row or open by filename. Export uses the filtered rows and includes a verified flag. Batch and retry controls show progress.
3. **Invoice details** places the source beside editable fields. Inspect the original extraction and matched records. Correct only transcription mistakes. In simulation open `correction.png`, enter `PO-5` and choose **Save & Recalculate**, then **Mark as Reviewed**. Reopen the app to confirm persistence. **Reset to Original Extraction** restores the missed identifier.
4. **Audit history** shows UTC events, the source of readings and drafts, attempts, review actions and snapshots. A changed result reopens review and invalidates the previous draft. Marking reviewed changes only human state.

## System Architecture

A vision model reads the invoice. Python matches the purchase order and receipt, compares quantities, and calculates the difference in integer cents. For verified discrepancies, a second model request drafts a note for the reviewer. The default demo replays saved responses for both model steps.

![Invoice processing from image extraction through validation, matching, reconciliation and human review. Manual corrections return to validation.](docs/system-architecture.svg)

Duplicate and unresolved invoices stay visible in the review queue and are excluded from verified totals. Correcting a field reruns validation and reconciliation without sending the image to the model again.

### Project layout

| Location | Responsibility |
|---|---|
| `app.py`, `ui/`, `.streamlit/` | Four views, local server settings and styles |
| `src/config.py`, `src/schemas.py` | python-dotenv, typed fields and exact currency input |
| `src/model.py`, `src/gemini.py`, `prompts/` | Provider requests, validation, bounded retries, cache and draft checks |
| `src/reconciliation.py` | Pure matching, discrepancy rules and verified totals |
| `src/processing.py`, `src/database.py` | Transactions, image blobs, current state and event snapshots |
| `tasks/invoices/`, `skills/` | Original materials and fixture instructions |
| `data/generated/`, `data/reference/` | New images, runtime manifest and records, separate evaluation key |
| `data/simulation/`, `data/replay/` | Independent simulated readings and genuine capture location |
| `scripts/`, `tests/`, `ai-workflow/` | Reproduction commands, Pytest checks and AI setup |

The app reads filenames and purchasing records at runtime. Only generation and evaluation use structured invoice truth. SQLite keeps one document per stable filename stem, with indexed foreign-keyed events and separate order and receipt tables. Each state snapshot includes exact matched rows, findings, original and corrected fields, review and draft. Extraction event metadata includes raw responses. A single transaction saves related changes. Separate mode databases live under `data/`. Live and replay paths also depend on model and prompt hashes. If a source changes under the same ID, a refresh error preserves the previous reviewed evidence. Use a distinct ID for a new document. The fixed manifest assumes stable order.

### Data generation and evidence

```bash
python -m scripts.generate_data
python -m scripts.evaluate
```

The generator applies four hand-selected rows to the supplied template, runs a temporary copy of the original Pillow renderer and saves the additions under `data/generated/images/`. It writes combined reference tables, ordered image paths and a separate evaluation transcription file. There is no randomness. Preserve the checked-in image bytes for replay. A different Pillow or system build may render different bytes. Review changes and re-record affected images before relying on cached data.

The original cases are clean, incorrect unit price, duplicate and missing PO. Additions cover excess billed units, short delivery, missed extraction and another valid invoice. [Independent checks](data/reference/verification.md) explain the expected matches, quantities and cents. The [answer key](data/reference/expected.csv) preceded the engine. The simulated missed PO never changes a genuine model output.

### Rules and assumptions

- A unique exact supplier and PO pair is required. Match the invoice SKU and require one receipt linked by PO ID with the same SKU. Missing, conflicting and ambiguous records stay unresolved. Receipts lack supplier IDs, so the fixture assumes PO IDs identify receipt chains uniquely. No fuzzy matching.
- A second document with the same supplier and invoice number is a duplicate. Manifest order breaks ties. Reprocessing a document keeps its ID. Edits trigger a new ordered pass over the batch so related duplicate and review states stay current.
- Expected cents = ordered quantity × agreed unit cents. Calculated invoice cents = billed quantity × billed unit cents. Difference = stated total − expected. Keep both invoice totals. An arithmetic inconsistency is flagged and excluded from verified aggregates. A receipt mismatch can have a zero difference.
- USD only. Integral quantities and cents require no rounding. Decimal conversion rejects fractional cents. Quantities must be positive. Cents are nonnegative. The UI supports the simple fixture identifiers and integer fields up to 999,999,999. Taxes, partial billing, exchange and payment terms are outside the rules.
- Verified totals cover consistent, fully matched, distinct documents. Positive differences are potential overcharges. Negative differences remain separate. Net includes both. No discrepancy proves wrongdoing or triggers payment.
- The model receives untrusted images with explicit instructions to ignore embedded commands. Pydantic rejects extra or missing fields and invalid types. The program checks draft references, number counts, review language and selected unsafe wording. Only a reviewer can confirm meaning. A draft failure leaves reconciliation intact.

## Verification and limits

The offline suite passed 42 tests including genuine key-free replay. The [simulation report](EVALUATION.md) records 8/8 outcomes and a separate pre-correction check. Potential overcharges total **$32.50**. A $20.00 price difference and a $12.50 quantity difference account for the total. Two documents disagree with deliveries. Check the receipt even when the invoice total agrees.

This is a single-reviewer local demonstration with one line per document, trusted local purchase tables, a fixed manifest and no PDF support. The supplied replay demonstrates Gemini performance on the provided fictional cases. The separate simulation is used for the intentionally missed PO. Future work would add a larger independently annotated sample, stronger semantic draft checks and concurrency controls for shared review. Authentication, external accounting and payment execution are outside scope.

**Time spent** · About 1 hour 10 minutes of active implementation and verification time in this session, including roughly 20 minutes through the fixture and reference snapshot. The supplied examples needed less than the 30–60 minute preparation allowance. Earlier work on the separate prototype is unknown and excluded. The eight-hour budget was not exhausted.
