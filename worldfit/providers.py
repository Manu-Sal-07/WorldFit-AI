"""Talks to Groq, which serves both models. They get the same request; other settings stay at the default."""
import http.client
import json
import os
import re
import time
import urllib.error
import urllib.request

from .profiles import ROOT

MODELS = {"gpt-oss": "openai/gpt-oss-120b", "qwen": "qwen/qwen3.8-27b"}
KEY_NAME = "GROQ_API_KEY"
URL = "https://api.groq.com/openai/v1/chat/completions"
# The limit is 8,000 tokens a minute for prompt and reply together, so leave room for the prompt.
MAX_TOKENS = 5500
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


def load_key(env_file=ROOT / ".env"):
    value = os.environ.get(KEY_NAME, "")
    if not value and env_file.exists():
        for line in env_file.read_text(encoding="utf-8-sig").splitlines():
            key, _, found = line.partition("=")
            if key.strip() == KEY_NAME:
                value = found.strip().strip("\"'")
    if not value:
        raise StopRun(f"{KEY_NAME} is not set. Put it in a file named .env in the project folder.")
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


def _ask_groq(model, prompt, key):
    body = {"model": model, "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": MAX_TOKENS,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "answer", "strict": True, "schema": SCHEMA}}}
    try:
        data = _post(URL, {"Authorization": f"Bearer {key}"}, body, key)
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


def ask(name, prompt, key):
    """Return (exact reply text, details about the call)."""
    try:
        return _ask_groq(MODELS[name], prompt, key)
    except (KeyError, IndexError, TypeError, AttributeError) as exc:
        raise StopRun(f"unexpected response layout from Groq: {exc!r}") from exc
