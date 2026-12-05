"""Optional Gemini integration.

The whole app works without it — recommendations, resume parsing, cover letters
and interview prep all have local fallbacks. When GEMINI_API_KEY is present in
the environment, the writing-heavy and coaching features upgrade to Gemini AI.

Calls go over plain REST with `requests`, so no extra package is required.
Every failure (no key, bad key, quota, timeout, network) returns None and the
caller silently falls back to the local implementation.
"""
import json
import os
import re

try:
    import requests
except ImportError:  # pragma: no cover
    requests = None

API_ROOT = "https://generativelanguage.googleapis.com/v1beta"
TIMEOUT = 30

# Ordered fastest/most reliable first; the winner is cached for the process.
MODEL_CANDIDATES = [
    "gemini-3.5-flash-lite",
    "gemini-flash-lite-latest",
    "gemini-3.5-flash",
    "gemini-flash-latest",
    "gemini-3-flash-preview",
]

_working_model = None


def get_api_key():
    return (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()


def is_enabled():
    """True when a key is configured — used to show 'AI' vs 'template' in the UI."""
    return bool(get_api_key()) and requests is not None


def active_model():
    """Return the active working model or configured fallback."""
    return _working_model or (os.environ.get("GEMINI_MODEL") or "").strip() or MODEL_CANDIDATES[0]


def _models_to_try():
    configured = (os.environ.get("GEMINI_MODEL") or "").strip()
    order = []
    if _working_model:
        order.append(_working_model)
    if configured:
        order.append(configured)
    order += MODEL_CANDIDATES
    seen, out = set(), []
    for m in order:
        if m and m not in seen:
            seen.add(m)
            out.append(m)
    return out


def list_models():
    """Return the model names this key can actually use. [] on any failure."""
    key = get_api_key()
    if not key or requests is None:
        return []
    try:
        resp = requests.get(
            f"{API_ROOT}/models",
            headers={"x-goog-api-key": key},
            timeout=TIMEOUT,
        )
        resp.raise_for_status()
        out = []
        for m in resp.json().get("models", []):
            if "generateContent" in (m.get("supportedGenerationMethods") or []):
                out.append(str(m.get("name", "")).replace("models/", ""))
        return out
    except Exception:
        return []


def generate(prompt, system=None, max_tokens=1200, temperature=0.7):
    """Ask Gemini for text. Returns the string, or None so callers can fall back."""
    global _working_model
    key = get_api_key()
    if not key or requests is None or not prompt:
        return None

    # Give thinking-capable models enough headroom so reasoning tokens don't
    # truncate the visible reply.
    effective_tokens = max(int(max_tokens or 1200), 1200)

    body = {
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": temperature,
            "maxOutputTokens": effective_tokens,
        },
    }
    if system:
        body["systemInstruction"] = {"parts": [{"text": system}]}

    for model in _models_to_try():
        try:
            resp = requests.post(
                f"{API_ROOT}/models/{model}:generateContent",
                headers={"x-goog-api-key": key, "Content-Type": "application/json"},
                json=body,
                timeout=TIMEOUT,
            )
            if resp.status_code in (400, 404):
                continue  # model not available to this key — try the next one
            resp.raise_for_status()
            data = resp.json()
            candidates = data.get("candidates") or []
            if not candidates:
                continue
            parts = (candidates[0].get("content") or {}).get("parts") or []
            text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
            if not text:
                text = "".join(p.get("text", "") for p in parts).strip()
            if text:
                _working_model = model
                return text
        except Exception:
            continue
    return None


def generate_json(prompt, system=None, max_tokens=1500, temperature=0.4):
    """Ask Gemini for JSON and parse it cleanly. Returns dict/list or None."""
    raw = generate(prompt, system=system, max_tokens=max_tokens, temperature=temperature)
    if not raw:
        return None

    cleaned = raw.strip()
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()

    try:
        return json.loads(cleaned)
    except Exception:
        # Try extracting the first JSON object or array
        match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", cleaned)
        if match:
            try:
                return json.loads(match.group(1))
            except Exception:
                return None
    return None
