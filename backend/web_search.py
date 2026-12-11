"""Bounded web search with Exa: finds guideline text the local library doesn't have.

WHY: the guideline library holds a few hand-checked quotes, which can't back most claims. Exa searches
the web for us, but ONLY on trusted guideline publishers (TRUSTED_SITES), so a blog or forum can never
become a citation. Exa only finds pages: Cohere still reranks what comes back and does all the judging.

Privacy: only the general question written by guideline_check step 1 is sent (for example "Do
pathological Q waves indicate myocardial infarction?"), never the note or any patient detail.

Needs EXA_API_KEY in backend/.env (free starter tier). Without it, the check uses the library alone.
The request follows Exa's build-with-exa guidance: the plain /search request with highlights, plus an
objective (this search is one step of a pipeline) and the official-source sentence (guideline questions).
Plain HTTP through httpx, which the backend already has, so no new package is needed.
"""
import hashlib
import os

import httpx

import llm  # for the .env loading and the shared disk cache

SEARCH_URL = "https://api.exa.ai/search"
# Exa's guidance: a clinical-guideline question should be settled by an official source, so start the
# query with this sentence. It is only for research questions like ours, not for looking up a page.
OFFICIAL_SOURCE = "Prefer a specific primary or official answer page. "
# Exa's guidance: a search that is one step of a pipeline should say what it is for, so Exa can rank
# the right documents first and pull the right text into the highlights.
OBJECTIVE = ("Find the clinical practice guideline text that answers this question for an emergency doctor "
             "assessing a possible heart attack. Rank official guideline documents and their recommendation "
             "statements first; exclude news, patient leaflets and opinion pieces. Pull the recommendation "
             "sentence itself, with its class of recommendation and level of evidence if stated.")
# A hard allowlist, as the hackathon handbook asks ("include_domains restricted to trusted medical sites").
TRUSTED_SITES = [
    "ccs.ca",                    # Canadian Cardiovascular Society
    "onlinecjc.ca",              # Canadian Journal of Cardiology, where CCS guidelines are published
    "escardio.org",              # European Society of Cardiology
    "academic.oup.com/eurheartj",  # European Heart Journal, where ESC guidelines are published
    "ahajournals.org",           # American Heart Association journals
    "heart.org",                 # American Heart Association
    "jacc.org",                  # Journal of the American College of Cardiology
    "acc.org",                   # American College of Cardiology
    "nice.org.uk",               # UK National Institute for Health and Care Excellence
    "who.int",                   # World Health Organization
    "pmc.ncbi.nlm.nih.gov",      # PubMed Central, open full texts of published papers
]


def api_key():
    return os.environ.get("EXA_API_KEY")


def enabled():
    return bool(api_key()) and os.environ.get("WEB_SEARCH", "1") != "0"


def _domain(url):
    return url.split("//", 1)[-1].split("/", 1)[0].removeprefix("www.")


def _is_trusted(url):
    """Checked again in code, in case Exa ever returns a page outside the list."""
    address = url.split("//", 1)[-1].removeprefix("www.")
    host = address.split("/", 1)[0]
    for site in TRUSTED_SITES:
        if "/" in site:  # a path on a site, such as academic.oup.com/eurheartj
            if address == site or address.startswith(site + "/"):
                return True
        elif host == site or host.endswith("." + site):  # the site itself or one of its subdomains
            return True
    return False


def search(question):
    """-> passages shaped like the library's, from trusted sites only. Raises WebSearchError on failure."""
    body = {"query": OFFICIAL_SOURCE + question, "objective": OBJECTIVE, "type": "auto",
            "includeDomains": TRUSTED_SITES, "contents": {"highlights": True}}
    cached = llm._cache_path("exa", body)
    saved = llm._read_cache(cached)
    if saved is None:
        try:
            res = httpx.post(SEARCH_URL, json=body, headers={"x-api-key": api_key()}, timeout=60)
        except httpx.HTTPError as e:
            raise WebSearchError(f"Exa could not be reached ({type(e).__name__})") from e
        if res.status_code != 200:
            raise WebSearchError(f"Exa search failed (status {res.status_code})")
        saved = res.json().get("results") or []
        llm._write_cache(cached, saved)
    return [p for p in (_to_passage(r) for r in saved) if p]


def _to_passage(result):
    """One Exa result -> one passage. The quote is the page text Exa picked as most relevant."""
    url = result.get("url") or ""
    highlights = [h.strip() for h in result.get("highlights") or [] if h and h.strip()]
    if not url or not highlights or not _is_trusted(url):
        return None
    return {
        "id": "web-" + hashlib.sha256(url.encode()).hexdigest()[:10],
        "org": _domain(url),
        "year": (result.get("publishedDate") or "")[:4],
        "title": result.get("title") or url,
        "url": url,
        "section": "web page",
        "quote": " … ".join(highlights),
        "summary": "",
        "origin": "web",  # so the screen can show it differently from the hand-checked library
    }


class WebSearchError(Exception):
    """Exa is unavailable. The guideline check carries on with the library alone."""
