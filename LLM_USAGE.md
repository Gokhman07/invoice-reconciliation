# AI use and verification

OpenAI Codex wrote the Python modules, Streamlit interface, prompts, scripts, fixtures, tests and documentation for this repository. The model selected for this session was GPT-6.3 Astra (`gpt-6.3-astra`). The supplied rules, renderer and original four documents are unchanged. The implementation uses no subagents. Codex inspected the existing prototype and original templates, ran the tests, compared the calculations and viewed the dashboard in Chrome.

## Representative task

> Extract invoice data directly from the images using a vision model. Use the structured reference data only to verify extraction accuracy.

The development workflow separated the renderer and reference scorer from the runtime. In live mode Pillow checks the source format, then the SDK sends the image. The prompt says “Never infer an ID from another field.” Python validates the seven fields and matches references. A separate request asks the model to “Use every supplied numeric field exactly once, including repeated quantities and prices.” This makes it possible to reject a draft with a different reference, amount or count. The check cannot verify every semantic relationship. Every draft needs review.

The application supports Gemini and OpenAI models with image and schema support. A single adapter shares cache, failure and provenance handling. The [workflow manifest](ai-workflow/manifest.json) records exact request settings. OpenAI returned an insufficient-quota error during live verification. No extraction or draft was returned. The gateway now stops further requests in that batch while allowing a new batch after quota is restored. Local tests passed synthetic HTTP responses through the actual SDK. The subsequent Gemini 3.1 Flash-Lite run produced seven genuine readings and three genuine drafts. Google's generateContent endpoint received the PNG data and Pydantic-derived JSON schemas. Text from every saved response matched the original in the local live audit.

## What changed after checking

The first reprocessing test in `tests/test_rules.py` failed. The initial batch lacked a `refresh_error` field, while an identical second batch added it with a null value. This changed a record that should have stayed stable. I initialized it on first ingestion and kept individual attempts in the event log. The original equality assertion now passes, including a second batch and duplicate exclusion. Compare commits `2f057e7` and `4d76d7b`.

Chrome also exposed a chart failure. A navigation helper named `go` shadowed the Plotly import. The helper now has a distinct alias and the Streamlit test checks that all three plots render. The same test submits a PO correction and reopens the application with the same database. Reproduce both checks with the following command.

```bash
python -m pytest -v tests/test_rules.py::test_duplicate_and_reprocessing tests/test_dashboard.py
```

The [Gemini evaluation](EVALUATION_REPLAY.md) reports 56/56 fields and 8/8 end-to-end outcomes. One duplicate reuses its original reading. The three drafts correctly reference the price difference, excess units and short delivery respectively. The [simulation](EVALUATION.md) tests a missed PO independently. Gemini read PO-5 correctly, so the simulated miss is absent from the genuine files.
