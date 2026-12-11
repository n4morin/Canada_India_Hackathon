"""Check medication names against RxNorm (https://www.nlm.nih.gov/research/umls/rxnorm/index.html).

RxNav's free REST API does the work:
- /spellingsuggestions is the official typo suggester; for a real medication it returns the
  name itself, and for a misspelling it returns the correction.
- /rxcui.json?name= and /approximateTerm cover names the suggester doesn't know (brands), and
  never flag a name whose closest match has no visible name (a licensed-source quirk, such as
  "asprin", which some source vocabularies contain as-is).

If the API can't vouch for a correction, the name is left alone: a missing flag is safe, a wrong
one is not.
"""
import json
import urllib.parse
import urllib.request

BASE = "https://rxnav.nlm.nih.gov/REST"
_cache: dict[str, dict] = {}  # names repeat between notes; RxNav is a shared service


def _get(path, key):
    req = urllib.request.Request(f"{BASE}/{path}", headers={"User-Agent": "CARE-demo/1.0 (hackathon)"})
    with urllib.request.urlopen(req, timeout=8) as r:
        return json.load(r).get(key) or {}


def check(name: str) -> dict:
    """{"state": "ok" | "typo" | "unknown", "suggestion": str | None}"""
    key = " ".join(name.split()).lower()
    if not key or key in _cache:
        return _cache.get(key) or {"state": "unknown", "suggestion": None}
    out = {"state": "unknown", "suggestion": None}
    try:
        got = _get("spellingsuggestions.json?name=" + urllib.parse.quote(key), "suggestionGroup")["suggestionList"]
        best = [s for s in got.get("suggestion") or [] if s.strip()]
        if best:
            # A name RxNorm suggests is valid; the international spelling can rank above the exact one
            out = {"state": "ok", "suggestion": None} if any(b.lower() == key for b in best) else {"state": "typo", "suggestion": best[0]}
        elif _get("rxcui.json?name=" + urllib.parse.quote(key), "idGroup").get("rxnormId"):
            out = {"state": "ok", "suggestion": None}  # an exact concept the suggester doesn't list (a brand)
        else:
            got = _get("approximateTerm.json?term=" + urllib.parse.quote(key) + "&maxEntries=5", "approximateGroup")
            top, named = (got.get("candidate") or [{}])[0], [c for c in got.get("candidate") or [] if c.get("name")]
            if top.get("name"):  # only trust a correction RxNav will actually name
                best = named[0]["name"].strip()
                out = {"state": "ok", "suggestion": None} if best.lower() == key else {"state": "typo", "suggestion": best}
    except Exception:  # no network, or RxNav is down: never flag a name we couldn't check
        return out
    _cache[key] = out
    return out
