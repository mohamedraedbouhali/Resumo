"""Small async client for the LLM API: Grok (xAI) by default, Groq when the key is a Groq key,
a local Ollama model (AI_PROVIDER=local), or no model at all (AI_PROVIDER=script: backend/script_ai.py).

Both are OpenAI-compatible: POST {base}/chat/completions with a Bearer key. The provider is
detected from the key itself (xAI keys start with "xai-", Groq keys with "gsk_"), so pasting
either key in the navbar's API key dialog just works. Every call asks for a JSON object back.
Settings (.env): XAI_API_KEY, GROK_MODEL, optional XAI_BASE_URL.
"""

from __future__ import annotations

import asyncio
import json
import logging
import re

import httpx

from . import settings

PROVIDERS = {
    "xai": {"id": "xai", "name": "Grok (xAI)", "short": "Grok", "base_url": "https://api.x.ai/v1",
            "default_model": "grok-4.7", "console": "https://console.x.ai", "prefix": "xai-"},
    "groq": {"id": "groq", "name": "Groq", "short": "Groq", "base_url": "https://api.groq.com/openai/v1",
             "default_model": "openai/gpt-oss-120b", "console": "https://console.groq.com/keys", "prefix": "gsk_"},
    # no key: a model running on this computer through Ollama (AI_PROVIDER=local in .env)
    "ollama": {"id": "ollama", "name": "Local model (Ollama)", "short": "Local", "base_url": "http://127.0.0.1:11434",
               "default_model": "qwen3-vl:8b-instruct", "console": "https://ollama.com/download", "prefix": ""},
    # no key and no model at all: rules (backend/script_ai.py) do the work (AI_PROVIDER=script in .env)
    "script": {"id": "script", "name": "Script (no AI)", "short": "Script", "base_url": "",
               "default_model": "rules v1", "console": "", "prefix": ""},
}
DEFAULT_MODEL = PROVIDERS["xai"]["default_model"]
log = logging.getLogger("cvmaker.grok")


class GrokError(RuntimeError):
    """A problem the user can act on (missing key, bad model, API down)."""


# ------------------------------------------------------------- settings ----
def api_key() -> str:
    return settings.get("XAI_API_KEY")


def mode() -> str:
    """"script" (rules, no model: the default, the app has no AI settings), or, only when .env says so,
    "cloud" (an API key) or "local" (Ollama on this computer)."""
    m = settings.get("AI_PROVIDER", "script").strip().lower()
    return "local" if m in ("local", "ollama") else "cloud" if m in ("cloud", "api", "grok", "groq") else "script"


def is_local() -> bool:
    """AI_PROVIDER=local: use the model running on this computer (Ollama), no key needed."""
    return mode() == "local"


def is_script() -> bool:
    """AI_PROVIDER=script: no model at all, backend/script_ai.py does the work by rules."""
    return mode() == "script"


def configured() -> bool:
    return is_local() or is_script() or bool(api_key())


def provider(key: str | None = None) -> dict:
    """The provider in use; with an explicit key, the cloud provider that key belongs to."""
    if key is None and is_local():
        return PROVIDERS["ollama"]
    if key is None and is_script():
        return PROVIDERS["script"]
    k = (api_key() if key is None else key).strip()
    return PROVIDERS["groq"] if k.startswith("gsk_") else PROVIDERS["xai"]


def model(key: str | None = None) -> str:
    """The saved model if it belongs to the provider, else that provider's default."""
    if key is None and is_local():
        return settings.get("LOCAL_MODEL") or PROVIDERS["ollama"]["default_model"]
    if key is None and is_script():
        return PROVIDERS["script"]["default_model"]
    p = provider(key)
    saved = settings.get("GROK_MODEL")
    if saved and saved.startswith("grok") == (p["id"] == "xai"):
        return saved
    return p["default_model"]


def base_url(key: str | None = None) -> str:
    if key is None and is_local():
        return settings.get("OLLAMA_URL", PROVIDERS["ollama"]["base_url"]).rstrip("/")
    if key is None and is_script():
        return ""
    return (settings.get("XAI_BASE_URL") or provider(key)["base_url"]).rstrip("/")


def save_settings(key: str | None = None, model_name: str | None = None, mode: str | None = None,
                  local_model: str | None = None) -> None:
    """Write the key / model / mode to .env (local file; a key is only ever sent to its provider's API).
    mode "cloud" uses the key, "local" the Ollama model, "script" the rules (no model)."""
    settings.save(XAI_API_KEY=key, GROK_MODEL=model_name,
                  AI_PROVIDER=None if mode is None else mode if mode in ("local", "script") else "cloud",
                  LOCAL_MODEL=local_model)


def masked_key() -> str:
    return settings.masked(api_key())


def key_problem(code: int, body: str, key: str) -> str | None:
    """A clear message when the provider refused the key (xAI answers a wrong key with HTTP 400)."""
    low = body.lower()
    if code in (401, 403) or (code == 400 and re.search(r"api[ _-]?key", low)):
        p = provider(key)
        hint = ""
        if not key.startswith(("xai-", "gsk_")):
            hint = " It does not look like an xAI key (xai-…) or a Groq key (gsk_…)."
        return f"{p['name']} refused the API key (HTTP {code}).{hint} Check it with the API key button."
    return None


# ---------------------------------------------------------------- calls ----
def parse_json(text: str) -> dict:
    """Parse the model's answer: plain JSON, fenced JSON, or JSON inside some prose."""
    t = text.strip()
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", t)
    try:
        data = json.loads(t)
    except json.JSONDecodeError:
        a, b = t.find("{"), t.rfind("}")
        if a < 0 or b <= a:
            raise ValueError("no JSON object in the answer")
        data = json.loads(t[a:b + 1])
    if not isinstance(data, dict):
        raise ValueError("the answer is not a JSON object")
    return data


def _short(text: str, n: int = 300) -> str:
    text = re.sub(r"\s+", " ", text or "").strip()
    return text[:n] + ("…" if len(text) > n else "")


def _retry_after(r: httpx.Response) -> float | None:
    try:
        return min(60.0, float(r.headers.get("retry-after", "")))
    except ValueError:
        return None


async def chat_json(system: str, user: str, *, task: str = "", temperature: float = 0.2,
                    usage: dict | None = None, timeout: float = 300) -> dict:
    """One chat completion that must return a JSON object. Retries on rate limits,
    server errors, timeouts and invalid JSON; drops parameters a model refuses."""
    if is_local():
        return await _local_chat(system, user, task=task, temperature=temperature, usage=usage)
    if is_script():  # the pipeline calls backend/script_ai.py instead: reaching this is a bug
        raise GrokError(f"Script mode does not call an AI model (task {task or '?'}).")
    key = api_key()
    if not key:
        raise GrokError("No Grok API key yet. Add it with the API key button in the top bar.")
    p, name = provider(key), model(key)
    payload: dict = {
        "model": name,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": temperature,
        "response_format": {"type": "json_object"},
    }
    headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
    url = f"{base_url(key)}/chat/completions"
    last, delay = "", 0.0
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=20)) as client:
        for attempt in range(5):
            if attempt:
                await asyncio.sleep(delay or min(20, 2 * 2 ** (attempt - 1)))
            delay = 0.0
            try:
                r = await client.post(url, headers=headers, json=payload)
            except httpx.TimeoutException:
                last = f"no answer after {timeout:.0f} s"
                continue
            except httpx.HTTPError as exc:
                last = f"network error: {exc}"
                continue
            code, body = r.status_code, r.text
            if code == 200:
                data = r.json()
                if usage is not None:
                    u = data.get("usage") or {}
                    usage["calls"] = usage.get("calls", 0) + 1
                    for k in ("prompt_tokens", "completion_tokens"):
                        usage[k] = usage.get(k, 0) + int(u.get(k) or 0)
                msg = (data.get("choices") or [{}])[0].get("message") or {}
                try:
                    return parse_json(msg.get("content") or "")
                except ValueError as exc:
                    last = f"invalid JSON from the model ({exc})"
                    log.warning("%s: %s", task, last)
                    payload["messages"][0]["content"] = system + "\n\nReturn ONE valid JSON object only."
                    continue
            low = body.lower()
            problem = key_problem(code, body, key)
            if problem:
                raise GrokError(problem)
            if code == 404 or ("model" in low and ("not found" in low or "does not exist" in low
                                                   or "decommissioned" in low)):
                raise GrokError(f"Model '{name}' is not available for this {p['short']} key. "
                                "Pick another model with the API key button (Test lists them).")
            if code == 413 or "request too large" in low:
                raise GrokError(f"The request is too large for '{name}' on your {p['short']} plan (HTTP {code}). "
                                "Pick a model with a higher token limit with the API key button.")
            if code in (400, 422):
                dropped = next((x for x in ("response_format", "temperature") if x in low and x in payload), None)
                if dropped:
                    payload.pop(dropped)
                    log.info("%s: model refused %s, retrying without it", task, dropped)
                    continue
                raise GrokError(f"{p['short']} rejected the request (HTTP {code}): {_short(body)}")
            if code == 429 or code >= 500:
                last = f"HTTP {code}: {_short(body, 150)}"
                delay = _retry_after(r) or 0.0
                continue
            raise GrokError(f"{p['short']} API error (HTTP {code}): {_short(body)}")
    raise GrokError(f"The {p['short']} API failed after several tries ({last}). Try again in a minute.")


LOCAL_DOWN = ("The local model is not reachable. Start Ollama (or install it from ollama.com), "
              "or switch back to an API key with the API key button.")


async def _local_chat(system: str, user: str, *, task: str, temperature: float, usage: dict | None) -> dict:
    """Ollama's own /api/chat: lets us ask for a context window big enough for a whole CV + offer."""
    name = model()
    payload = {"model": name, "stream": False, "format": "json",
               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
               "options": {"temperature": temperature, "num_ctx": int(settings.get("OLLAMA_NUM_CTX", "16384"))}}
    timeout = float(settings.get("OLLAMA_TIMEOUT", "1200"))  # local models are slower than cloud APIs
    last = ""
    async with httpx.AsyncClient(timeout=httpx.Timeout(timeout, connect=10)) as client:
        for attempt in range(3):
            try:
                r = await client.post(f"{base_url()}/api/chat", json=payload)
            except httpx.ConnectError as exc:
                raise GrokError(LOCAL_DOWN) from exc
            except httpx.TimeoutException:
                last = f"no answer after {timeout:.0f} s"
                continue
            if r.status_code == 404 or "not found" in r.text.lower():
                raise GrokError(f"The local model '{name}' is not installed. Run:  ollama pull {name}  "
                                "or pick an installed model with the API key button.")
            if r.status_code != 200:
                last = f"HTTP {r.status_code}: {_short(r.text, 150)}"
                continue
            data = r.json()
            if usage is not None:
                usage["calls"] = usage.get("calls", 0) + 1
                usage["prompt_tokens"] = usage.get("prompt_tokens", 0) + int(data.get("prompt_eval_count") or 0)
                usage["completion_tokens"] = usage.get("completion_tokens", 0) + int(data.get("eval_count") or 0)
            try:
                return parse_json((data.get("message") or {}).get("content") or "")
            except ValueError as exc:
                last = f"invalid JSON from the model ({exc})"
                log.warning("%s: %s", task, last)
                payload["messages"][0]["content"] = system + "\n\nReturn ONE valid JSON object only."
    raise GrokError(f"The local model failed after several tries ({last}).")


async def local_models() -> list[str]:
    """Models installed in Ollama (raises a clear error when Ollama is not running)."""
    url = settings.get("OLLAMA_URL", PROVIDERS["ollama"]["base_url"]).rstrip("/")
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            r = await client.get(f"{url}/api/tags")
    except httpx.HTTPError as exc:
        raise GrokError(LOCAL_DOWN) from exc
    if r.status_code != 200:
        raise GrokError(f"Ollama answered HTTP {r.status_code}.")
    names = [m.get("name", "") for m in r.json().get("models", [])]
    names = [n for n in names if n and "embed" not in n]
    if not names:
        raise GrokError("Ollama runs but has no model yet. Install one, e.g.:  ollama pull qwen3:8b")
    return names


async def list_models(key: str | None = None) -> list[str]:
    """Models available to `key` (default: the saved key). Also used to test a key before saving it."""
    if not key and is_local():
        return await local_models()
    if not key and is_script():
        return [PROVIDERS["script"]["default_model"]]
    key = (key or "").strip() or api_key()
    if not key:
        raise GrokError("No Grok API key yet.")
    async with httpx.AsyncClient(timeout=30) as client:
        r = await client.get(f"{base_url(key)}/models", headers={"Authorization": f"Bearer {key}"})
    problem = key_problem(r.status_code, r.text, key)
    if problem:
        raise GrokError(problem)
    if r.status_code != 200:
        raise GrokError(f"Could not list models (HTTP {r.status_code}): {_short(r.text)}")
    ids = [m.get("id", "") for m in r.json().get("data", []) if m.get("active", True) is not False]
    skip = ("image", "imagine", "video", "whisper", "tts", "playai", "guard", "embed")
    return sorted((i for i in ids if i and not any(s in i for s in skip)), reverse=True)
