"""Everything that talks to Cohere. One function: ask_json()."""
import hashlib
import json
import os
import time
from pathlib import Path

import cohere
import httpx
from cohere.errors import GatewayTimeoutError, InternalServerError, ServiceUnavailableError, TooManyRequestsError
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
for _p in (HERE, HERE.parent, HERE.parent.parent):  # first .env found wins for each variable
    load_dotenv(_p / ".env")

MODEL = os.environ.get("COHERE_MODEL", "command-a-03-2025")  # command-a-plus is newer but must think first, which takes about a minute
CACHE = HERE / "artifacts" / "llm_cache"
USE_CACHE = os.environ.get("LLM_CACHE", "1") != "0"
_client = None

# All hackathon keys share one rate limit, so a busy moment returns 429. Waiting and trying again
# (1 s, then 2 s, then 4 s) rides that out instead of failing the request. Same for brief outages.
RETRY_WAITS = (1, 2, 4)
_TRY_AGAIN = (TooManyRequestsError, ServiceUnavailableError, GatewayTimeoutError, InternalServerError,
              httpx.TimeoutException, httpx.ConnectError)


class LLMError(Exception):
    """Cohere is unavailable or gave something unusable. The message is safe to show."""


def _chat_with_retry(**kwargs):
    for wait in RETRY_WAITS + (None,):
        try:
            return _client.chat(**kwargs)
        except _TRY_AGAIN:
            if wait is None:  # out of retries: let ask_json turn it into an LLMError
                raise
            time.sleep(wait)


def api_key():
    return os.environ.get("CO_API_KEY") or os.environ.get("COHERE_API_KEY")


def ask_json(system, user, schema):
    """Ask Cohere for JSON matching `schema`. Identical questions are answered from disk,
    so a rehearsed demo still works if the network or the rate limit lets us down."""
    global _client
    key = hashlib.sha256(json.dumps([MODEL, system, user, schema], sort_keys=True).encode()).hexdigest()[:32]
    cached = CACHE / f"{key}.json"
    if USE_CACHE and cached.exists():
        try:
            return json.loads(cached.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass  # a half-written file from an interrupted run: ask Cohere again and overwrite it
    if not api_key():
        raise LLMError("No Cohere key. Set CO_API_KEY or COHERE_API_KEY, or put it in a .env file.")
    if _client is None:
        _client = cohere.ClientV2(api_key=api_key(), timeout=90, log_warning_experimental_features=False)
    try:
        res = _chat_with_retry(model=MODEL, temperature=0,
                           messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
                           response_format={"type": "json_object", "schema": schema})
    except Exception as e:  # SDK errors can carry request details, so only pass on the type and status
        raise LLMError(f"Cohere request failed ({type(e).__name__}, status {getattr(e, 'status_code', 'none')})") from e
    text = "".join(c.text for c in res.message.content or [] if getattr(c, "type", "") == "text")
    try:
        out = json.loads(text)
    except json.JSONDecodeError as e:
        raise LLMError(f"Cohere's reply wasn't complete JSON (finish reason: {res.finish_reason})") from e
    if USE_CACHE:
        CACHE.mkdir(parents=True, exist_ok=True)
        # Write to a temporary file, then swap it in, so an interruption can never leave half a file behind.
        partial = cached.with_suffix(".tmp")
        partial.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
        partial.replace(cached)
    return out
