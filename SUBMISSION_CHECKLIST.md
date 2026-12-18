# Alternative B submission checklist

The offline demonstration is reproducible. Submission still needs real provider evidence. The terms below distinguish working local behavior from a live check.

| Requirement | Implementation file | Supporting test or evidence | Completion status | Remaining limitations |
|---|---|---|---|---|
| Single local assignment within eight hours | README.md, requirements.txt | Fresh Python 3.11 install and test run | Completed and verified | Time excludes previous prototype |
| Preserve seed cases and rules | tasks/invoices/ | Compared with original download, test_original_seeds_preserved | Completed and verified | Fictional single-line data |
| Six to eight images, two layouts, generation method | scripts/generate_data.py, data/generated/ | Eight images inspected, clean regeneration and hash checks | Completed and verified | Fixed inputs, no random seed |
| Five independent checks and answer key | data/reference/ | EVALUATION.md, test_evaluation, commit 4ffbe9d | Completed and verified | Simulation evidence only |
| Real image extraction, structured output and source IDs | src/model.py, src/schemas.py, prompts/extraction.txt | Mocked SDK image test, scripts/live_check.py | Implemented but unverified | Live attempt returned HTTP 429, insufficient quota |
| Real response files and offline replay | src/model.py, data/replay/ | Mocked full batch replay, altered image and empty-cache tests | Blocked by external dependency | No genuine files or measured model accuracy |
| Distinct live, replay and simulation provenance | src/config.py, src/processing.py, ui/components.py | test_modes_and_models_do_not_share_review_state, test_empty_replay_never_simulates | Completed and verified | Source labels tested offline |
| PO and receipt matching, missing or ambiguous references | src/reconciliation.py | test_clean, test_missing_reference, test_conflicts | Completed and verified | One unambiguous receipt required |
| Integer amounts, quantities, discrepancies, rounding | src/schemas.py, src/reconciliation.py | test_price, test_signed_and_precise, test_quantity_exceptions, test_arithmetic_conflict | Completed and verified | USD full billing only |
| Duplicate exclusion and stable reprocessing | src/reconciliation.py, src/processing.py | test_duplicate_and_reprocessing, test_identity_edits | Completed and verified | First in manifest is original |
| Original evidence, saved findings and human state | src/database.py, src/processing.py | test_correction_and_restart, test_dashboard | Completed and verified | Local SQLite |
| Failure visibility and batch isolation | src/model.py, ui/review.py | test_bad_output, test_timeout_isolated_retry_and_fallback, empty replay CLI | Completed and verified | Synthetic failures plus a live quota rejection |
| Counts, differences, exclusions and actionable insight | ui/overview.py | Chrome inspection, test_dashboard, EVALUATION.md | Completed and verified | Small fictional batch |
| Model-generated draft with source references | prompts/discrepancy.txt, src/model.py | test_note_replay and mocked batch | Implemented but unverified | Live wording needs review |
| Draft fallback, invalidation and recalculation | src/processing.py | test_draft_invalidation_and_transaction, test_timeout_isolated_retry_and_fallback | Completed and verified | Semantic accuracy requires a reviewer |
| Filterable queue, source image, comparisons and corrections | ui/review.py | test_dashboard, test_correction_and_restart | Completed and verified | Browser inspection focused on overview |
| Git history, dependencies, setup, assumptions and time | README.md, requirements.txt, .gitignore | Local history and clean installation | Completed and verified | Local repository only |
| AI usage, correction example and configuration | LLM_USAGE.md, ai-workflow/, skills/, .env.example | Manifest path check and Git snapshots | Completed and verified | Host internals unavailable |
| Minimum demonstration results | scripts/evaluate.py, EVALUATION.md | Eight simulated outcomes plus initial missed PO | Completed and verified | Live evaluation pending |
| 3–5 minute presentation | WALKTHROUGH.md | Timed written demonstration and interview questions | Completed and verified | Written format |
| CSV, reviewer actions and draft revisions | ui/review.py, src/database.py | Streamlit queue test and event history | Optional | Download file interaction not independently checked |
| PDF support | — | PNG and JPEG supported | Optional | PDF omitted |

## Final live evidence

1. Set the approved model and key in the ignored root `.env`. Run `python -m scripts.run_pipeline --mode live`.
2. Inspect extraction and discrepancy events, address failures and compare drafts with the source amounts.
3. Run `python -m scripts.run_pipeline --mode replay` without a key, then `python -m scripts.evaluate --mode replay`. Review every mismatch.
4. Inspect the captures for sensitive information. Include the genuine replay files and report, update live statuses and record actual additional time before submitting.
