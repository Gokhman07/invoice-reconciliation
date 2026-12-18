# Alternative B submission checklist

The offline demonstration is reproducible. Gemini completed the live run. The repository includes the [key-free replay results](EVALUATION_REPLAY.md) and ten genuine response files.

| Requirement | Implementation file | Supporting test or evidence | Completion status | Remaining limitations |
|---|---|---|---|---|
| Single local assignment within eight hours | README.md, requirements.txt | Fresh Python 3.11 install and test run | Completed and verified | Time excludes previous prototype |
| Preserve seed cases and rules | tasks/invoices/ | Compared with original download, test_original_seeds_preserved | Completed and verified | Fictional single-line data |
| Six to eight images, two layouts, generation method | scripts/generate_data.py, data/generated/ | Eight images inspected, clean regeneration and hash checks | Completed and verified | Fixed inputs, no random seed |
| Five independent checks and answer key | data/reference/ | EVALUATION.md, test_evaluation, commit 4ffbe9d | Completed and verified | Simulation evidence only |
| Real image extraction, structured output and source IDs | src/model.py, src/schemas.py, prompts/extraction.txt | Seven genuine Gemini captures, test_full_gemini_replay | Completed and verified | OpenAI alternative had insufficient quota |
| Real response files and offline replay | src/model.py, data/replay/ | EVALUATION_REPLAY.md, test_full_gemini_replay | Completed and verified | Seven unique documents |
| Distinct live, replay and simulation provenance | src/config.py, src/processing.py, ui/components.py | test_modes_and_models_do_not_share_review_state, test_empty_replay_never_simulates | Completed and verified | Gemini live and replay verified |
| PO and receipt matching, missing or ambiguous references | src/reconciliation.py | test_clean, test_missing_reference, test_conflicts | Completed and verified | One unambiguous receipt required |
| Integer amounts, quantities, discrepancies, rounding | src/schemas.py, src/reconciliation.py | test_price, test_signed_and_precise, test_quantity_exceptions, test_arithmetic_conflict | Completed and verified | USD full billing only |
| Duplicate exclusion and stable reprocessing | src/reconciliation.py, src/processing.py | test_duplicate_and_reprocessing, test_identity_edits | Completed and verified | First in manifest is original |
| Original evidence, saved findings and human state | src/database.py, src/processing.py | test_correction_and_restart, test_dashboard | Completed and verified | Local SQLite |
| Failure visibility and batch isolation | src/model.py, ui/review.py | test_bad_output, test_timeout_isolated_retry_and_fallback, empty replay CLI | Completed and verified | Synthetic failures plus a live quota rejection |
| Counts, differences, exclusions and actionable insight | ui/overview.py | Chrome inspection, test_dashboard, EVALUATION.md | Completed and verified | Small fictional batch |
| Model-generated draft with source references | prompts/discrepancy.txt, src/model.py | Three recorded Gemini notes, test_full_gemini_replay | Completed and verified | Reviewer confirms meaning |
| Draft fallback, invalidation and recalculation | src/processing.py | test_draft_invalidation_and_transaction, test_timeout_isolated_retry_and_fallback | Completed and verified | Semantic accuracy requires a reviewer |
| Filterable queue, source image, comparisons and corrections | ui/review.py | test_dashboard, test_correction_and_restart | Completed and verified | Browser inspection focused on overview |
| Git history, dependencies, setup, assumptions and time | README.md, requirements.txt, .gitignore | Local history and clean installation | Completed and verified | Local repository only |
| AI usage, correction example and configuration | LLM_USAGE.md, ai-workflow/, skills/, .env.example | Manifest path check and Git snapshots | Completed and verified | Host internals unavailable |
| Minimum demonstration results | scripts/evaluate.py, EVALUATION.md | Eight simulated outcomes plus initial missed PO | Completed and verified | Intentional correction uses simulation |
| 3–5 minute presentation | WALKTHROUGH.md | Timed written demonstration and interview questions | Completed and verified | Written format |
| CSV, reviewer actions and draft revisions | ui/review.py, src/database.py | Streamlit queue test and event history | Optional | Download file interaction not independently checked |
| PDF support | — | PNG and JPEG supported | Optional | PDF omitted |

## Live evidence

Gemini processed the unique images. The repeated INV-1 reused the same reading. All three notes were checked against the source records. The shared copies preserve model text and omit response IDs and opaque follow-up metadata. The run was reproduced without either provider key. See [the replay report](EVALUATION_REPLAY.md) and [capture notes](data/replay/README.md). Confirm that the hiring team accepts Gemini as the live provider.
