"""Guideline check: is each statement in the Diagnostic Timeout backed by a clinical guideline?

WHY it exists: the agents argue from the case, but a doctor also needs to know whether published
guidelines agree. Every next step must carry a guideline citation (a hard rule of this project), and
that citation has to be real, not something a language model made up.

The process, for every claim and every suggested test:
  1. Rewrite   - North turns all the statements into general guideline questions in one call, with no
                 patient details. Only these questions ever leave the app.
  2. Gather    - Embed finds the 8 passages in the guideline library nearest in meaning, and Exa
                 searches trusted guideline publishers on the web (web_search.py) for more.
  3. Rerank    - Rerank reads the question with every gathered passage and keeps the best 3. If none is
                 relevant enough we stop at "no guideline found": no language model is asked to guess.
  4. Judge     - North reads only those 3 passages and answers SUPPORTED, CONTRADICTED or NOT ADDRESSED,
                 copying the exact sentence that decided it.
  5. Enforce   - in code, not prompts. A verdict only counts if its sentence is found word for word in
                 one of the 3 passages; that passage is the citation. Any sentence stating a risk number
                 or a dose is dropped. Only tests that are SUPPORTED this way become next steps.

WHY North and one judge: a case has about 9 statements, so the check makes many calls. North is the
hackathon's fast model, and the word-for-word check in step 5 catches a judge that invents support, so
a second judge added time without adding much safety.

Library passages must be marked verified (checked against their source by a person, or taken straight
from the guideline document). Web passages are text Exa read from a trusted publisher's page, and are
labelled "web" so a doctor can tell them apart. The judge never sees anyone's summary of a passage.
"""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

import llm
import web_search
from reading import _list, _obj, _text, is_quoted
from safety import is_safe_text

HERE = Path(__file__).resolve().parent
LIBRARY_DIR = Path(os.environ.get("GUIDELINE_LIBRARY", HERE.parent / "Building" / "guidelines"))
# passages.json: quotes copied by hand. pdf_passages.json: whole guideline PDFs read by Cohere Parse
# (made by Building/guidelines/build_library.py). Either may be missing.
LIBRARY_FILES = ("passages.json", "pdf_passages.json")
NEAREST = 8          # library passages kept after the vector search
KEEP = 3             # passages kept after reranking, and shown to the judges
MIN_RELEVANCE = 0.3  # rerank score below which a passage is off topic. On Mr. Shah, on-topic passages
                     # scored 0.37 to 0.52 and off-topic ones under 0.1.

SUPPORTED, CONTRADICTED, NOT_ADDRESSED = "supported", "contradicted", "not_addressed"
NO_GUIDELINE = "no_guideline"

QUERY_SCHEMA = _obj({"questions": _list(_text("A general guideline question, no patient details"),
                                        "Exactly one per statement, in the same order")})
QUERY_RULES = """You prepare searches of cardiology guidelines (heart attack, chest pain, troponin, ECG).
For each numbered statement, write one general question a guideline could answer, for example
"Do pathological Q waves on ECG indicate myocardial infarction?". Remove patient names, ages and
exact values unless the value is the point. Return exactly one question per statement, in order."""

JUDGE_RULES = """You check one statement from an emergency heart-attack decision aid against guideline passages.
Use only the documents provided, never outside knowledge. Answer in exactly three lines:
VERDICT: SUPPORTED, CONTRADICTED or NOT ADDRESSED
QUOTE: the sentence from a document that decides it, copied exactly. Write NONE if NOT ADDRESSED.
REASON: one plain sentence saying what that document states.
Judge the MAIN POINT of the statement. SUPPORTED means a document backs that main point, even if the
statement adds a detail the document doesn't mention. CONTRADICTED means a document states the opposite of
the main point. If the documents are about something else, answer NOT ADDRESSED.
Never state a probability, percentage or chance, and never mention a drug dose."""

_VERDICT = re.compile(r"VERDICT:\W*(SUPPORTED|CONTRADICTED|NOT ADDRESSED)", re.I)
_QUOTE = re.compile(r"QUOTE:\s*(.+)", re.I)
_REASON = re.compile(r"REASON:\s*(.+)", re.I)


# ---- the guideline library ----
def load_library(folder=None):
    """-> verified passages only. Unverified ones have no checked quote, so they can't be cited."""
    folder = Path(folder or LIBRARY_DIR)
    library = []
    for name in LIBRARY_FILES:
        path = folder / name
        if not path.exists():
            continue
        for p in json.loads(path.read_text(encoding="utf-8")):
            if p.get("verified") and (p.get("quote") or "").strip():
                library.append({**p, "origin": "library"})
    return library


def _search_text(p):
    """What the vector search and rerank compare against: the passage plus where it comes from.
    The summary helps find a passage, but is never shown to the judges as evidence."""
    return f"{p['org']} {p['year']}. {p['title']}. {p.get('section', '')}.\n{p['quote']}\n{p.get('summary', '')}"


def _judge_text(p):
    """What the judges read: the passage text and its source, nothing else."""
    return f"{p['org']} {p['year']}, {p['title']} ({p.get('section', '')}):\n{p['quote']}"


def _unit_rows(vectors):
    """Scale every vector to length 1, so one matrix product gives all the cosine similarities."""
    matrix = np.array(vectors, dtype=np.float32)
    return matrix / np.linalg.norm(matrix, axis=1, keepdims=True)


def _shortlist(question, question_vector, library, library_matrix, web_passages):
    """Steps 2 and 3. -> [(passage, relevance)], best first, only those relevant enough."""
    candidates = []
    if library:
        similarity = library_matrix @ _unit_rows([question_vector])[0]
        nearest = np.argsort(-similarity)[:NEAREST]
        candidates = [library[i] for i in nearest]
    seen = {p["id"] for p in candidates}
    for p in web_passages:
        if p["id"] not in seen:
            seen.add(p["id"])
            candidates.append(p)
    if not candidates:
        return []
    ranked = llm.rerank(question, [_search_text(p) for p in candidates], top_n=KEEP)
    return [(candidates[i], score) for i, score in ranked if score >= MIN_RELEVANCE]


# ---- judging ----
def _line(pattern, text):
    found = pattern.search(text)
    return found.group(1).strip().strip("*\"' ") if found else ""


def _read_verdict(answer, shortlist):
    """Turn the judge's plain-text answer into {verdict, quote, reason, ids}.

    Code decides whether it counts, not the model: its QUOTE must be found word for word in one of the
    shortlisted passages. Those passages become the citations. Cohere's own citations, when it returns
    them, only decide the order (it doesn't always return them, but a quote can always be checked).
    Without a checked quote the verdict becomes NOT ADDRESSED."""
    found = _VERDICT.search(answer["text"])
    verdict = found.group(1).lower().replace(" ", "_") if found else NOT_ADDRESSED
    quote, reason = _line(_QUOTE, answer["text"]), _line(_REASON, answer["text"])
    if verdict == NOT_ADDRESSED or not quote or quote.upper() == "NONE":
        return {"verdict": NOT_ADDRESSED, "quote": "", "reason": "", "ids": []}
    cohere_cited = [i for c in answer["citations"] for i in c["ids"]]
    holding = [p["id"] for p, _ in shortlist if _contains(p["quote"], quote)]
    holding.sort(key=lambda i: 0 if i in cohere_cited else 1)
    if not holding:  # the sentence isn't in any passage it was given: invented or reworded
        return {"verdict": NOT_ADDRESSED, "quote": "", "reason": "", "ids": []}
    return {"verdict": verdict, "quote": quote, "reason": reason, "ids": holding}


def _contains(passage, quote):
    """Word-for-word check that tolerates words a PDF split at a line end ("echocardiog- raphy"):
    the judge may copy the word whole, or with the hyphen kept ("high- sensitivity" -> "high-sensitivity")."""
    for version in (passage, re.sub(r"(\w)- (\w)", r"\1\2", passage), re.sub(r"(\w)- (\w)", r"\1-\2", passage)):
        if is_quoted(quote, version):
            return True
    return False


def _judge(statement, shortlist):
    """Step 4: North judges the statement against the shortlisted passages only."""
    documents = [{"id": p["id"], "text": _judge_text(p)} for p, _ in shortlist]
    answer = llm.ask_with_documents(JUDGE_RULES, f"STATEMENT: {statement}", documents, llm.FAST_MODEL)
    return _read_verdict(answer, shortlist)


def _source(p, score):
    return {"id": p["id"], "origin": p["origin"], "org": p["org"], "year": p["year"], "title": p["title"],
            "section": p.get("section", ""), "quote": p["quote"], "url": p.get("url", ""), "relevance": round(score, 3)}


def _unique_sources(sources):
    """Guideline PDFs repeat some sentences (a recommendation in the text and again in a summary table),
    so the same words can come from two passages. Cite them once."""
    unique, seen = [], set()
    for source in sources:
        key = (source["org"], source["year"], " ".join(source["quote"].split()[:30]))
        if key not in seen:
            seen.add(key)
            unique.append(source)
    return unique


def _check_one(item, question, question_vector, library, library_matrix, web_passages):
    shortlist = _shortlist(question, question_vector, library, library_matrix, web_passages)
    result = {**item, "question": question, "verdict": NO_GUIDELINE, "evidence": "", "reason": "",
              "sources": [], "judge": llm.FAST_MODEL}
    if not shortlist:
        result["reason"] = "No guideline passage found on this."
        return result
    verdict = _judge(item["statement"], shortlist)
    if verdict["verdict"] == NOT_ADDRESSED:
        result["reason"] = "The closest guideline passages don't address this."
        return result
    scores = {p["id"]: (p, score) for p, score in shortlist}
    result.update({
        "verdict": verdict["verdict"],
        "evidence": verdict["quote"],  # checked: these exact words are in a cited passage
        "reason": verdict["reason"] if is_safe_text(verdict["reason"]) else "",
        "sources": _unique_sources([_source(*scores[i]) for i in verdict["ids"]]),
    })
    return result


# ---- the whole check ----
def _web_passages(questions):
    """Step 2, web half: one Exa search per question, all at once. -> (passages per question, status)."""
    if not web_search.enabled():
        return [[] for _ in questions], "off (no EXA_API_KEY)"
    try:
        with ThreadPoolExecutor(max_workers=4) as pool:
            return list(pool.map(web_search.search, questions)), "on"
    except web_search.WebSearchError as e:
        return [[] for _ in questions], f"failed, library only: {e}"


def check(items):
    """items: [{"kind": "claim" or "test", "statement": text, ...}] -> {items, next_steps, ...}.

    Raises llm.LLMError if Cohere fails, so the caller can show the error instead of a half-done check.
    If Exa fails, the check carries on with the library and says so in "web_search"."""
    library = load_library()
    if not items:
        return {"library_size": len(library), "web_search": "not needed", "items": [], "next_steps": []}

    # Step 1, for all statements in one call.
    numbered = "\n".join(f"{n + 1}. {item['statement']}" for n, item in enumerate(items))
    questions = llm.ask_json(QUERY_RULES, "Generate the JSON questions for these statements:\n" + numbered, QUERY_SCHEMA,
                             model=llm.FAST_MODEL).get("questions") or []
    if len(questions) != len(items):  # miscounted: fall back to searching with the statements themselves
        questions = [item["statement"] for item in items]

    web, web_status = _web_passages(questions)
    library_matrix = _unit_rows(llm.embed([_search_text(p) for p in library], "search_document")) if library else None
    question_vectors = llm.embed(questions, "search_query") if library else [[] for _ in questions]

    with ThreadPoolExecutor(max_workers=6) as pool:
        jobs = [pool.submit(_check_one, item, q, v, library, library_matrix, w)
                for item, q, v, w in zip(items, questions, question_vectors, web)]
        checked = [job.result() for job in jobs]

    # The hard rule: a test only becomes a next step if a cited, word-for-word checked guideline supports it.
    next_steps = [{"test": c["statement"], "evidence": c["evidence"], "citations": [s["id"] for s in c["sources"]]}
                  for c in checked if c["kind"] == "test" and c["verdict"] == SUPPORTED and c["sources"]]
    return {"library_size": len(library), "web_search": web_status, "items": checked, "next_steps": next_steps}
