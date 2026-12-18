# Genuine Gemini captures

Seven distinct invoice images and three verified discrepancy prompts were sent to Gemini 3.1 Flash-Lite. The eighth document is byte-identical to the first, so it reuses the same extraction. Each JSON file contains the provider response text, validated fields, model version, token counts, timestamp and input fingerprints. Provider response IDs and opaque follow-up signatures are omitted from these shareable copies. The original response texts were checked against the local SQLite live audit and are unchanged.

The application recomputes checksums and validates response text against the schema and source configuration. The live SQLite database is private and excluded from Git. Simulation data is separate. The included replay needs no API key. The live command reuses matching captures to avoid new charges. For a fresh, isolated single-invoice request use the opt-in smoke test in the root README.
