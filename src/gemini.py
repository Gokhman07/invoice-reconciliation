"""Google Gemini Developer API. Only the fixed Google endpoint receives the Gemini key."""

import copy
import os
import re
import time

import httpx


def request(model: str, schema: dict, prompt: str, content: list, meta: dict, client=None) -> dict:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError(
            "Set GEMINI_API_KEY in the private .env file for Gemini live processing."
        )
    if not re.fullmatch(r"gemini-[A-Za-z0-9.-]+", model):
        raise ValueError("Invalid GEMINI_MODEL name")
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    part = content[0]
    if part["type"] == "input_image":
        prefix, data = part["image_url"].split(",", 1)
        part = {"inlineData": {"mimeType": prefix[5:].split(";")[0], "data": data}}
    else:
        part = {"text": part["text"]}
    payload = {
        "systemInstruction": {"parts": [{"text": prompt}]},
        "contents": [{"role": "user", "parts": [part]}],
        "generationConfig": {"responseMimeType": "application/json", "responseJsonSchema": schema},
    }
    post = client.post if client is not None else httpx.post
    for attempt in range(3):
        delay = 2**attempt
        try:
            response = post(
                url,
                json=payload,
                headers={"x-goog-api-key": key},
                timeout=45,
                follow_redirects=False,
            )
        except httpx.TransportError as exc:
            meta["attempt_errors"].append([type(exc).__name__, None])
            if attempt == 2:
                raise RuntimeError("Gemini network or timeout error") from None
        else:
            status = response.status_code
            if status == 200:
                return response.json()
            meta["attempt_errors"].append(["Gemini", status])
            # Never log headers or provider error bodies, which can contain sensitive data.
            if status == 429:
                try:
                    details = response.json()["error"].get("details", [])
                    for item in details:
                        if "retryDelay" in item:
                            delay = max(delay, float(item["retryDelay"].rstrip("s")) + 1)
                        if any(
                            "perday" in v.get("quotaId", "").lower()
                            for v in item.get("violations", [])
                        ):
                            delay = 61
                except (TypeError, ValueError, AttributeError, KeyError):
                    pass
                if delay > 60 or attempt == 2:
                    meta["block_batch"] = True
                    raise RuntimeError(
                        "Gemini quota or rate limit reached (HTTP 429). Check project limits."
                    )
            elif status in (400, 401, 403, 404):
                if status != 400:
                    meta["block_batch"] = True
                raise RuntimeError(
                    f"Gemini HTTP {status}. Check the key, model access and request format."
                )
            elif attempt == 2 or status not in (408, 500, 502, 503, 504):
                raise RuntimeError(f"Gemini request failed (HTTP {status})")
        time.sleep(delay)


def output_text(raw: dict) -> str:
    candidates = raw.get("candidates", [])
    if len(candidates) != 1 or candidates[0].get("finishReason") != "STOP":
        raise ValueError("Gemini returned an incomplete or blocked response")
    parts = candidates[0]["content"]["parts"]
    text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
    if not text:
        raise ValueError("Gemini returned no structured answer")
    return text


def export_response(raw: dict) -> dict:
    """Drop opaque follow-up state and request IDs only from the shareable replay copy."""
    result = copy.deepcopy(raw)
    result.pop("responseId", None)
    for candidate in result.get("candidates", []):
        for part in candidate.get("content", {}).get("parts", []):
            part.pop("thoughtSignature", None)
    return result
