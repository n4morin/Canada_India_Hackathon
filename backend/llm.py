"""Everything that talks to Cohere: ask_json(), ask_with_documents(), embed() and rerank()."""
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

# The hackathon's flagship model. COHERE_CHAT_MODEL is the name the handbook uses; COHERE_MODEL is the older name.
MODEL = os.environ.get("COHERE_CHAT_MODEL") or os.environ.get("COHERE_MODEL") or "command-a-plus-05-2026"
# Command A+ always thinks before answering and refuses to switch it off. Left uncapped it took about
# 2 minutes to read Mr. Shah's note; capped at 2048 thinking tokens it took about 11 s with the same values.
# A 512 cap was faster still but dropped a lab result, so 2048 it is.
THINKING_BUDGET = int(os.environ.get("COHERE_THINKING_BUDGET", "2048"))
EMBED_MODEL = os.environ.get("COHERE_EMBED_MODEL", "embed-v5.0-pro")
RERANK_MODEL = os.environ.get("COHERE_RERANK_MODEL", "rerank-v5.0-pro")
# The hackathon's fast model. It runs the guideline check, which makes many small calls per case.
FAST_MODEL = os.environ.get("COHERE_FAST_MODEL", "north-internal-experimental")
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


def _with_retry(method, **kwargs):
    for wait in RETRY_WAITS + (None,):
        try:
            return method(**kwargs)
        except _TRY_AGAIN:
            if wait is None:  # out of retries: _call turns it into an LLMError
                raise
            time.sleep(wait)


def thinks(model):
    """Reasoning models need the thinking setting; older models reject it."""
    return model.startswith("command-a-plus") or "reasoning" in model


def api_key():
    return os.environ.get("CO_API_KEY") or os.environ.get("COHERE_API_KEY")


def _cache_path(*parts):
    """Same question -> same file name, so a repeat is answered from disk."""
    key = hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()[:32]
    return CACHE / f"{key}.json"


def _read_cache(path):
    """-> the saved answer, or None if there isn't a usable one."""
    if not (USE_CACHE and path.exists()):
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None  # a half-written file from an interrupted run: ask Cohere again and overwrite it


def _write_cache(path, value):
    if USE_CACHE:
        CACHE.mkdir(parents=True, exist_ok=True)
        # Write to a temporary file, then swap it in, so an interruption can never leave half a file behind.
        partial = path.with_suffix(".tmp")
        partial.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
        partial.replace(path)


def _connect():
    global _client
    if not api_key():
        raise LLMError("No Cohere key. Set CO_API_KEY or COHERE_API_KEY, or put it in a .env file.")
    if _client is None:
        _client = cohere.ClientV2(api_key=api_key(), timeout=90, log_warning_experimental_features=False)


def _call(method, **kwargs):
    """Call one Cohere method (chat, embed, rerank) with retries, and hide request details on failure."""
    _connect()
    try:
        return _with_retry(getattr(_client, method), **kwargs)
    except Exception as e:  # SDK errors can carry request details, so only pass on the type and status
        raise LLMError(f"Cohere request failed ({type(e).__name__}, status {getattr(e, 'status_code', 'none')})") from e


def _chat_request(model, budget, system, user):
    request = {"model": model, "temperature": 0,
               "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]}
    if budget and thinks(model):
        request["thinking"] = {"type": "enabled", "token_budget": budget}
    return request


def _text_of(res):
    # Reasoning models put a "thinking" block before the answer: keep only the text blocks.
    return "".join(c.text for c in res.message.content or [] if getattr(c, "type", "") == "text")


def ask_json(system, user, schema, model=None):
    """Ask Cohere for JSON matching `schema`. Identical questions are answered from disk,
    so a rehearsed demo still works if the network or the rate limit lets us down."""
    model = model or MODEL
    budget = THINKING_BUDGET if thinks(model) else None
    cached = _cache_path(model, budget, system, user, schema)
    saved = _read_cache(cached)
    if saved is not None:
        return saved
    request = _chat_request(model, budget, system, user)
    request["response_format"] = {"type": "json_object", "schema": schema}
    res = _call("chat", **request)
    try:
        out = json.loads(_text_of(res))
    except json.JSONDecodeError as e:
        raise LLMError(f"Cohere's reply wasn't complete JSON (finish reason: {res.finish_reason})") from e
    _write_cache(cached, out)
    return out


def ask_with_documents(system, user, documents, model=None, budget=None):
    """Ask a question about `documents` ([{"id", "text"}]) and get Cohere's own citations back.

    WHY plain text and not JSON: Cohere only returns citations for plain-text answers. The citations
    are what prove a sentence came from a guideline, so we keep them and parse the text ourselves.
    -> {"text": ..., "citations": [{"text": span of the answer, "ids": [document ids it came from]}]}"""
    model = model or MODEL
    budget = budget or THINKING_BUDGET
    cached = _cache_path("documents", model, budget if thinks(model) else None, system, user, documents)
    saved = _read_cache(cached)
    if saved is not None:
        return saved
    request = _chat_request(model, budget, system, user)
    request["documents"] = [{"id": d["id"], "data": {"text": d["text"]}} for d in documents]
    res = _call("chat", **request)
    citations = []
    for c in res.message.citations or []:
        ids = []
        for source in c.sources or []:
            doc = getattr(source, "document", None) or {}
            doc_id = doc.get("id") if isinstance(doc, dict) else None
            if doc_id and doc_id not in ids:
                ids.append(doc_id)
        citations.append({"text": c.text, "ids": ids})
    out = {"text": _text_of(res), "citations": citations}
    _write_cache(cached, out)
    return out


def embed(texts, input_type):
    """Texts -> vectors. input_type is "search_document" for the library and "search_query" for questions."""
    vectors = []
    for start in range(0, len(texts), 96):  # Cohere takes at most 96 texts per call
        batch = texts[start:start + 96]
        cached = _cache_path("embed", EMBED_MODEL, input_type, batch)
        saved = _read_cache(cached)
        if saved is None:
            res = _call("embed", model=EMBED_MODEL, texts=batch, input_type=input_type, embedding_types=["float"])
            saved = [list(v) for v in res.embeddings.float_]
            _write_cache(cached, saved)
        vectors.extend(saved)
    return vectors


def rerank(query, texts, top_n):
    """-> [(index into texts, relevance 0-1)], best first. Rerank reads query and text together,
    so it is more precise than comparing vectors, but too slow to run over a whole library."""
    cached = _cache_path("rerank", RERANK_MODEL, query, texts, top_n)
    saved = _read_cache(cached)
    if saved is None:
        res = _call("rerank", model=RERANK_MODEL, query=query, documents=texts, top_n=top_n)
        saved = [[r.index, r.relevance_score] for r in res.results]
        _write_cache(cached, saved)
    return [(i, score) for i, score in saved]
