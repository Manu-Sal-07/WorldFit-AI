"""Talks to the two model APIs. Sampling settings stay at each provider's default."""
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request

from .profiles import ROOT

MODELS = {"groq": "openai/gpt-oss-120b", "gemini": "gemini-3.8-flash"}
KEY_NAMES = {"groq": "GROQ_API_KEY", "gemini": "GEMINI_API_KEY"}
URLS = {"groq": "https://api.groq.com/openai/v1/chat/completions",
        "gemini": "https://generativelanguage.googleapis.com/v1beta/interactions"}
# Groq's limit is 8,000 tokens a minute for prompt and reply together, so leave room for the prompt.
GROQ_MAX_TOKENS = 5500
GEMINI_MAX_TOKENS = 16000
MAX_WAIT_SECONDS = 120
ATTEMPTS = 5

_STRINGS = {"type": "array", "items": {"type": "string"}}
_FIELDS = {"feasible": {"type": "boolean"}, "code": {"type": "string"}, "commands": _STRINGS,
           "steps": _STRINGS, "monthly_cost_inr": {"type": "number"}, "questions": _STRINGS,
           "assumptions": _STRINGS, "explanation": {"type": "string"}}
SCHEMA = {"type": "object", "properties": _FIELDS, "required": list(_FIELDS), "additionalProperties": False}


class StopRun(Exception):
    """Calling must stop now. Finished calls are saved; the same command resumes later."""


class RequestRejected(StopRun):
    def __init__(self, code, body):
        super().__init__(f"the API rejected the request (HTTP {code}): {body[:300]}")
        self.code, self.body = code, body


def load_key(provider, env_file=ROOT / ".env"):
    name = KEY_NAMES[provider]
    value = os.environ.get(name, "")
    if not value and env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, _, found = line.partition("=")
            if key.strip() == name:
                value = found.strip().strip("\"'")
    if not value:
        raise StopRun(f"{name} is not set. Put it in a file named .env in the project folder.")
    return value


def _wait_after_429(headers, body, attempt):
    if re.search(r"per\s?day", body, re.I):
        raise StopRun("daily limit reached")
    found = re.search(r'"retryDelay":\s*"([\d.]+)', body)
    try:
        wait = float(headers.get("retry-after") or (found.group(1) if found else 20 * (attempt + 1)))
    except ValueError:  # retry-after may also be a date
        wait = 60.0
    if wait > MAX_WAIT_SECONDS:
        raise StopRun(f"limit reached, the API asks to wait {wait:.0f} seconds")
    return wait + 1


def _post(url, headers, body, key):
    request = urllib.request.Request(url, json.dumps(body).encode(), {
        "Content-Type": "application/json", "User-Agent": "python-client/1.0", **headers})
    problem = ""
    for attempt in range(ATTEMPTS):
        try:
            with urllib.request.urlopen(request, timeout=180) as response:
                return json.loads(response.read())
        except urllib.error.HTTPError as exc:
            text = exc.read().decode("utf-8", "replace").replace(key, "***")
            problem = f"HTTP {exc.code}"
            if exc.code == 429:
                wait = _wait_after_429(exc.headers, text, attempt)
            elif exc.code >= 500:
                wait = 5 * 2 ** attempt
            else:
                raise RequestRejected(exc.code, text) from None
        except (OSError, http.client.HTTPException, ValueError) as exc:
            problem, wait = type(exc).__name__, 5 * 2 ** attempt
        if attempt < ATTEMPTS - 1:
            time.sleep(wait)
    raise StopRun(f"no usable response after {ATTEMPTS} attempts ({problem})")


def _ask_groq(prompt, key):
    body = {"model": MODELS["groq"], "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": GROQ_MAX_TOKENS,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "answer", "strict": True, "schema": SCHEMA}}}
    try:
        data = _post(URLS["groq"], {"Authorization": f"Bearer {key}"}, body, key)
    except RequestRejected as exc:
        # Groq answers 400 when the model's own output broke the format. That is a reply, not an outage.
        try:
            error = json.loads(exc.body)["error"]
            failed = error["failed_generation"]
        except (ValueError, KeyError, TypeError):
            raise exc from None
        return failed or "", {"finish": "failed_generation", "error": error.get("message")}
    choice = data["choices"][0]
    return choice["message"].get("content") or "", {"finish": choice.get("finish_reason"), "usage": data.get("usage")}


def _ask_gemini(prompt, key):
    body = {"model": MODELS["gemini"], "input": prompt,
            "generation_config": {"max_output_tokens": GEMINI_MAX_TOKENS},
            "response_format": {"type": "text", "mime_type": "application/json", "schema": SCHEMA}}
    data = _post(URLS["gemini"], {"x-goog-api-key": key, "Api-Revision": "2026-05-20"}, body, key)
    text = "".join(part.get("text") or "" for step in data["steps"] if step.get("type") == "model_output"
                   for part in step.get("content") or [])
    return text, {"finish": data.get("status"), "usage": data.get("usage")}


def ask(provider, prompt, key):
    """Return (exact reply text, details about the call)."""
    try:
        return {"groq": _ask_groq, "gemini": _ask_gemini}[provider](prompt, key)
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise StopRun(f"unexpected response layout from {provider}: {exc!r}") from exc
