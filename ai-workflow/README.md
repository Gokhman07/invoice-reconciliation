# AI workflow used during this exercise

## Tools and models

OpenAI Codex implemented this repository. The developer identified GPT-6.3 Astra (`gpt-6.3-astra`) as the model selected for this session. The host build, internal model snapshot and private runtime settings are unavailable for export. The older local prototype was inspected, then left in the original workspace. Its tool settings and claims are outside this implementation.

The submitted provider is [Gemini 3.1 Flash-Lite](https://ai.google.dev/gemini-api/docs/models/gemini-3.1-flash-lite) via the [generateContent REST API](https://ai.google.dev/api/generate-content). The adapter in `src/gemini.py` sends inline image bytes or verified facts with a JSON schema via HTTPX, using a 45-second timeout and up to three attempts. For short rate limits it honors the server delay. Successful results are replayable from `data/replay/`.

The alternative OpenAI adapter uses the OpenAI Python SDK 2.8.1 with Responses, image input at high detail and strict JSON Schema for both operations. The configurable default is `gpt-4.1-mini`. Use the model approved by the hiring team. No temperature or token limit override. The SDK receives a 35-second timeout per attempt and zero SDK retries. The gateway attempts transient failures up to three times with one and two second backoffs. Requests set `store=False`. See the [model page](https://developers.openai.com/api/docs/models/gpt-4.1-mini/) and [Structured Outputs guide](https://developers.openai.com/api/docs/guides/structured-outputs/).

## Configuration files

The [manifest](manifest.json) follows the original nine categories. Paths inside it are relative to this folder. The initial commit preserves the templates. Git history records successive prompts, validation and workflow changes. [Installed packages](installed.txt) captures the local Python runtime dependencies. The optional formatter was Ruff 0.14.5. Copy the root environment example to `.env` at the repository root. The copy here records the same sanitized names. Configuration is read from the environment first, then the file. No extension, custom agent, hook or personal settings file is needed.

The supplied [fixture skill](../skills/generate-assignment-data/SKILL.md) was read as instructions for the additional cases. It was never installed globally. The browser and shell were used for development verification only. No access to those tools is needed to run the application. Host policy, private directories, personal identity, provider credentials and unrelated settings are omitted.

## One workflow example

The development request included “Re-evaluate affected duplicate relationships when a reviewer corrects identifying fields.” That led to a complete ordered pass after every correction. The identity edit test changes the first invoice number, checks that the duplicate becomes eligible and reopens, then resets the number to restore the relationship. The [LLM usage note](../LLM_USAGE.md) describes the reprocessing defect caught during verification.

## Reproduce or replay

Use Python 3.11 and the [root instructions](../README.md). From the repository root, run `python -m pytest -v` then `python -m scripts.evaluate` for the offline checks. To create real captures, configure an approved key and run `python -m scripts.run_pipeline --mode live`. With those files and the identical model setting, use `python -m scripts.run_pipeline --mode replay` without a key. The default provider is Gemini and the default mode is replay. OpenAI requests encountered exhausted quota. The submitted Gemini run succeeded. Simulation has its own readings, labels and database.

## Decisions and limitations

Typed model results and strict amount checks put facts under program control. Retaining prompts, the source hash, validated values, provider response and review events makes a result inspectable. Cached responses give repeatability when a provider model changes. Since model aliases can change, record the provider-returned model field when reviewing a live run. A human must still verify transcription and meaning.
