"""Writing the doctor's note, and planning the medicines. Both are drafts for the doctor to change.

All of it runs on Cohere: Command writes and decides, Embed and Rerank find the evidence.

Medicines, for a suspected heart attack:
  1. Facts     - worked out in code from the record: kidney function, signs of heart failure, what they take.
  2. Sources   - sentences from the AHA/ACC and Canadian guidelines (careplan_sources.json, each copied from the
                 published page), plus official drug labels, looked up live (openFDA).
  3. Evidence  - for each medicine, Cohere Embed finds the nearest passages and Cohere Rerank keeps only those
                 that really are about it. A source is never invented: it is one of these, or none.
  4. Decide    - Cohere Command says what to do with EVERY medicine they take, and what to start, and why.
  5. Safety    - fixed rules check each answer, and overrule it where getting it wrong would be dangerous. The
                 doctor is told when that happens. Doses are never shown.
  6. Web       - anything still without a source is searched for in guideline papers (Europe PMC).
"""
import hashlib
import json
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote as _quote

import cohere
import httpx
import numpy as np

import clinical
import llm
import reading
from mi_features import egfr_ckd_epi_2021
from reading import _list, _obj, _pick, _text

MODEL = "command-a-03-2025"  # tested: faster than Command A+ and steadier on these tasks
LIBRARY = json.loads((Path(__file__).resolve().parent / "careplan_sources.json").read_text(encoding="utf-8"))
TIMEOUT = 8
EMBED_MODEL, RERANK_MODEL = "embed-v4.0", "rerank-v4.0-fast"

_DOSE = re.compile(r"\b\d+([.,]\d+)?\s*(mg|mcg|µg|g|units?|iu|ml)\b(?!\s*/)", re.I)
_HF = re.compile(r"crackles|rales|pulmonary (vascular )?congestion|pulmonary o?edema|jvp (is )?elevated|elevated jvp|pitting", re.I)

CLASSES = {
    "aspirin": ["acetylsalicylic acid", "aspirin", "asa"],
    "p2y12": ["clopidogrel", "ticagrelor", "prasugrel"],
    "anticoagulant": ["warfarin", "apixaban", "rivaroxaban", "dabigatran", "edoxaban"],
    "heparin": ["heparin", "enoxaparin", "fondaparinux", "bivalirudin"],
    "metformin": ["metformin"],
    "sglt2": ["empagliflozin", "dapagliflozin", "canagliflozin", "ertugliflozin"],
    "glp1": ["semaglutide", "liraglutide", "dulaglutide", "tirzepatide", "exenatide"],
    "insulin": ["insulin", "glargine", "detemir", "degludec", "lispro", "aspart"],
    "beta_blocker": ["bisoprolol", "metoprolol", "atenolol", "carvedilol", "propranolol", "nebivolol"],
    "ace_arb": ["perindopril", "ramipril", "lisinopril", "enalapril", "losartan", "valsartan", "candesartan", "irbesartan", "telmisartan"],
    "ccb": ["amlodipine", "nifedipine", "diltiazem", "verapamil", "felodipine"],
    "diuretic": ["indapamide", "hydrochlorothiazide", "chlorthalidone", "furosemide"],
    "mra": ["spironolactone", "eplerenone", "finerenone"],
    "statin": ["atorvastatin", "rosuvastatin", "simvastatin", "pravastatin"],
    "ppi": ["pantoprazole", "omeprazole", "esomeprazole", "rabeprazole", "lansoprazole"],
    "nsaid": ["ibuprofen", "naproxen", "diclofenac", "celecoxib", "indomethacin"],
}
NEEDED = [("aspirin", "aspirin"), ("p2y12", "a second antiplatelet"), ("heparin", "an injected blood thinner"), ("statin", "a statin")]  # what every heart attack plan should cover


def exact_link(source):
    """A link that opens on the quoted sentence: the page of a PDF, or highlighted on a web page."""
    if source.get("page"):
        return f"{source['url']}#page={source['page']}"
    start = " ".join(source["quote"].split()[:10]).rstrip(".,;")
    return f"{source['url']}#:~:text={_quote(start, safe='').replace('-', '%2D')}"


def drug_class(text):
    for cls, names in CLASSES.items():
        if any(re.search(rf"\b{re.escape(n)}\b", text, re.I) for n in names):
            return cls
    return None


# ---- the facts ----
def home_medicines(case):
    """-> [{n, name, taking, class}], in the note's own words."""
    quotes = [f["quote"] for f in case.get("findings") or [] if f["category"] == "medication"]
    if not quotes and case.get("note"):
        quotes = [f["quote"] for f in reading.read_findings(case["note"]) if f["category"] == "medication"]
    out, seen = [], set()
    for q in quotes:
        plain = re.sub(r"\s+", " ", re.sub(r"[|*#_`]+", " ", q)).strip(" .,;-")
        m = re.match(r"^(?P<name>[A-Za-z][A-Za-z \-/]*?)(?=\s+\d|\s+(?:inhaler|daily|nightly|weekly|as needed|po\b|sc\b)|$)", plain, re.I)
        name = (m["name"] if m else plain).strip()
        if not name or name.lower() in seen or re.match(r"(no|none|nil)\b", plain, re.I):
            continue
        seen.add(name.lower())
        out.append({"n": len(out) + 1, "name": name[:1].upper() + name[1:], "taking": plain[len(name):].strip(), "class": drug_class(plain)})
    return out


def facts(case):
    """-> ({key: value} for the rules, [{id, text}] for Cohere and the screen)."""
    r, note = case["record"], case.get("note") or ""
    last = lambda t: next((l["value"] for l in sorted(r["labs"], key=lambda l: -(l["hours"] or 0)) if l["test"] == t), None)  # noqa: E731
    female, conditions = r["sex"] == "F", set(r["comorbidities"])
    creat, glucose, k, hb = last("creatinine"), last("glucose"), last("potassium"), last("haemoglobin")
    kidney = egfr_ckd_epi_2021(creat, r["age"], female) if creat else None
    heart_failure = "Congestive heart failure" in conditions or any(_HF.search(s) and not re.search(r"\b(no|not|without)\b", s, re.I) for s in re.split(r"(?<=[.])\s+|\n", note))
    trop = clinical.troponins(r)
    lines = [f"{r['age']:g}-year-old {'woman' if female else 'man'}"]
    if len(trop) > 1 and trop[0][1] > 0:
        lines.append(f"Troponin went from {trop[0][1]:g} to {trop[-1][1]:g}")
    elif trop:
        lines.append(f"Troponin {trop[-1][1]:g}")
    ecg = clinical.ecg_signs(r)
    if ecg:
        lines.append("ECG: " + ", ".join(ecg))
    if kidney:
        lines.append(f"Kidney function (eGFR) {kidney:.0f}" + (", weak" if kidney < 60 else ""))
    if heart_failure:
        lines.append("Signs of heart failure")
    lines += [c for c in r["comorbidities"] if c not in ("Chronic kidney disease",)]
    if glucose and glucose >= 11.1:
        lines.append(f"High blood sugar ({glucose:g} mmol/L)")
    if k and (k >= 5 or k < 3.5):
        lines.append(f"Potassium {k:g}")
    if hb and hb < (120 if female else 130):
        lines.append(f"Low haemoglobin ({hb:g} g/L)")
    for f in case.get("findings") or []:
        if f["category"] == "allergy":
            lines.append("Allergy: " + f["quote"])
        elif re.match(r"hypertension", f["quote"], re.I):
            lines.append("High blood pressure")
    sat = re.search(r"SpO\W?[2₂][^0-9\n]{0,12}(\d{2,3})\s*%", note)
    if sat:
        lines.append(f"Oxygen {sat[1]}%")
    weight = re.search(r"weight\W{0,5}(\d{2,3}(?:\.\d)?)\s*kg", note, re.I)
    keys = {"egfr": kidney, "heart_failure": heart_failure, "stroke": "Cerebrovascular disease" in conditions, "age": r["age"],
            "weight": float(weight[1]) if weight else None, "st_elevation": (r.get("ecg") or {}).get("st_segment") == "Elevation",
            "he": "She" if female else "He", "his": "Her" if female else "His", "breathless": "Shortness of breath" in r["admission_reasons"] or bool((r.get("flags") or {}).get("sob_text")),
            "allergies": " ".join(f["quote"] for f in case.get("findings") or [] if f["category"] == "allergy")}
    lines = list(dict.fromkeys(lines))
    return keys, [{"id": f"F{i}", "text": t} for i, t in enumerate(lines, 1)]


# ---- Cohere Embed and Rerank ----
_cohere, _cohere_lock = None, threading.Lock()


def _cohere_call(kind, key, call):
    """Call Cohere, keeping the answer on disk, and waiting out a busy moment (every hackathon key shares one limit)."""
    global _cohere
    cached = llm.CACHE / (f"{kind}-" + hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:28] + ".json")
    if llm.USE_CACHE and cached.exists():
        try:
            return json.loads(cached.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    if not llm.api_key():
        raise llm.LLMError("No Cohere key.")
    with _cohere_lock:
        if _cohere is None:
            _cohere = cohere.ClientV2(api_key=llm.api_key(), timeout=40, log_warning_experimental_features=False)
    for wait in (1, 2, 4, None):
        try:
            out = call(_cohere)
            break
        except Exception as e:
            if wait is None or getattr(e, "status_code", None) not in (429, 500, 502, 503, 504):
                raise llm.LLMError(f"Cohere {kind} failed ({type(e).__name__})") from e
            time.sleep(wait)
    if llm.USE_CACHE:
        llm.CACHE.mkdir(parents=True, exist_ok=True)
        partial = cached.with_suffix(f".{threading.get_ident()}.tmp")
        partial.write_text(json.dumps(out), encoding="utf-8")
        partial.replace(cached)
    return out


def embed(texts, kind):
    return _cohere_call("embed", [EMBED_MODEL, kind, texts], lambda c: [list(v) for v in c.embed(model=EMBED_MODEL, texts=texts, input_type=kind, embedding_types=["float"]).embeddings.float_])


def rerank(query, texts, top):
    """-> [[index, relevance from 0 to 1]], best first."""
    return _cohere_call("rerank", [RERANK_MODEL, query, texts, top], lambda c: [[r.index, r.relevance_score] for r in c.rerank(model=RERANK_MODEL, query=query, documents=texts, top_n=top).results])


def find_evidence(names, sources):
    """{medicine: id of the passage that best backs a decision about it, or None}. Embed narrows it down, Rerank decides."""
    if not names:
        return {}
    ids = list(sources)
    passages = [f"{sources[i]['title']}. {sources[i]['section']}. {sources[i]['quote']}" for i in ids]
    asks = {n: f"What should be done with {n} ({(drug_class(n) or 'medicine').replace('_', ' ')}) in a patient having a heart attack?" for n in names}
    docs, queries = np.array(embed(passages, "search_document")), np.array(embed(list(asks.values()), "search_query"))
    near = np.argsort(-(queries @ docs.T) / (np.linalg.norm(queries, axis=1)[:, None] * np.linalg.norm(docs, axis=1)[None, :]), axis=1)[:, :5]

    def best(i):
        name = names[i]
        cls = drug_class(name)
        about = [j for j in near[i] if any(re.search(rf"\b{re.escape(w)}", passages[j], re.I) for w in WORDS.get(cls, []) + [name.split()[-1]])]  # it must actually mention this kind of medicine
        if not about:
            return name, None
        at, score = rerank(asks[name], [passages[j] for j in about], 1)[0]
        return name, ids[about[at]] if score >= 0.2 else None
    with ThreadPoolExecutor(max_workers=5) as pool:
        return dict(pool.map(best, range(len(names))))


# How guidelines refer to each kind of medicine.
WORDS = {"aspirin": ["aspirin", "acetylsalicylic"], "p2y12": ["P2Y12", "ticagrelor", "prasugrel", "dual antiplatelet"], "heparin": ["UFH", "heparin", "anticoag"], "anticoagulant": ["anticoag"],
         "metformin": ["metformin"], "sglt2": ["SGLT"], "glp1": ["GLP-1", "aspiration"], "beta_blocker": ["beta.blocker"], "ace_arb": ["ACE inhibitor"], "statin": ["statin"], "ppi": ["PPI", "proton"],
         "nsaid": ["nonsteroidal"], "mra": ["mineralocorticoid"]}


# ---- live sources ----
def _get(url, **params):
    """A public web page or database, kept on disk so a rehearsed demo works offline. None if it can't be reached."""
    cached = llm.CACHE / ("web-" + hashlib.sha256((url + json.dumps(params, sort_keys=True)).encode()).hexdigest()[:24] + ".json")
    if llm.USE_CACHE and cached.exists():
        try:
            return json.loads(cached.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            pass
    try:
        res = httpx.get(url, params=params, timeout=TIMEOUT)
        out = res.json() if res.status_code == 200 else None
    except (httpx.HTTPError, ValueError):
        return None
    if out is not None and llm.USE_CACHE:
        llm.CACHE.mkdir(parents=True, exist_ok=True)
        cached.write_text(json.dumps(out), encoding="utf-8")
    return out


# Only where the official label changes the plan, and what to look for in it.
LABEL_QUESTIONS = {
    "metformin": "Stop metformin at the time of iodinated contrast imaging in patients with eGFR between 30 and 60 or heart failure",
    "sglt2": "Temporarily discontinue while food and fluids are restricted, before surgery or procedures, or in acute illness, because of ketoacidosis",
    "glp1": "Delayed stomach emptying, pulmonary aspiration during general anesthesia or deep sedation",
}


def drug_label(text):
    """The sentence in a medicine's official US label that matters most here, or None."""
    cls = drug_class(text)
    if cls not in LABEL_QUESTIONS:
        return None
    word = next(n for n in CLASSES[cls] if re.search(rf"\b{re.escape(n)}\b", text, re.I))
    got = _get("https://api.fda.gov/drug/label.json", search=f'openfda.generic_name:"{word}" AND openfda.product_type:"HUMAN PRESCRIPTION DRUG"', limit=8)
    if not got or not got.get("results"):
        return None
    entry = min(got["results"], key=lambda e: len(e.get("openfda", {}).get("substance_name") or "x" * 9))  # the medicine alone, not a combination pill
    body = re.sub(r"\s+", " ", " ".join(" ".join(entry.get(k, [])) for k in ("warnings_and_cautions", "warnings", "drug_interactions")))
    body = re.sub(r"\[ ?see[^\]]*\]|\( ?\d[\d., ]*\)", "", body)
    sentences = []
    for x in re.split(r"(?<=[a-z0-9)\]²])\s?[.;]\s+(?=[A-Z])|\s\d+\.\d+\s(?=[A-Z])|\s•\s", body):
        x = re.sub(r"\s+", " ", x).strip(" .•")
        if 60 < len(x) < 420 and x[0].isupper() and x not in sentences:
            sentences.append(x)
    if not sentences:
        return None
    at, score = rerank(LABEL_QUESTIONS[cls], sentences[:150], 1)[0]
    if score < 0.3:
        return None
    return {"id": f"label-{cls}", "org": "Official drug label (FDA)", "year": (entry.get("effective_time") or "")[:4], "title": f"{word.capitalize()} prescribing information",
            "section": "", "url": f"https://dailymed.nlm.nih.gov/dailymed/drugInfo.cfm?setid={entry.get('set_id', '')}", "quote": sentences[at] + "."}


_JOURNALS = ["Circulation", "J Am Coll Cardiol", "Can J Cardiol", "Eur Heart J", "Hypertension", "Diabetes Care"]


def search_papers(medicine):
    """Guideline papers on one medicine, from Europe PMC. Only the medicine's name is sent, nothing about the patient."""
    word = re.sub(r"[^A-Za-z ]", "", medicine).strip().split(" or ")[0]
    query = (f'({word}) AND ("myocardial infarction" OR "acute coronary syndrome") AND (TITLE:guideline OR TITLE:guidelines OR TITLE:"scientific statement" OR TITLE:consensus) '
             f'AND ({" OR ".join(f"JOURNAL:{json.dumps(j)}" for j in _JOURNALS)}) AND FIRST_PDATE:[2017 TO 2027]')
    got = _get("https://www.ebi.ac.uk/europepmc/webservices/rest/search", query=query, format="json", resultType="core", pageSize=5)
    options = []
    for p in (got or {}).get("resultList", {}).get("result", []):
        abstract = re.sub(r"<[^>]+>", " ", p.get("abstractText") or "")
        for s in re.split(r"(?<=[a-z)])\.\s+(?=[A-Z])", re.sub(r"\s+", " ", abstract)):
            if word.lower() in s.lower() and 50 < len(s) < 330:
                options.append((s.strip(" .") + ".", p))
    if not options:
        return None
    best = rerank(f"Should {word} be used in a heart attack?", [s for s, _ in options], 1)
    if not best or best[0][1] < 0.35:
        return None
    s, p = options[best[0][0]]
    return {"id": "web-" + str(p.get("id")), "org": p.get("journalTitle") or p.get("journalInfo", {}).get("journal", {}).get("medlineAbbreviation") or "Journal", "year": p.get("pubYear", ""),
            "title": p.get("title", "").strip("."), "section": "found by search", "url": f"https://doi.org/{p['doi']}" if p.get("doi") else f"https://europepmc.org/article/MED/{p.get('id')}", "quote": s}


# ---- what Cohere is asked ----
_SHARED = """You help an emergency doctor plan medicines for a patient being treated as a heart attack. A heart catheter test with contrast dye is expected within a day.
- Use the FACTS, and what the GUIDELINES say. Point at facts by id.
- Never write a dose, a percentage or a chance.
- Plain, short English a tired doctor reads in two seconds. Write to the doctor, about "he" or "she"."""
HOME_SCHEMA = _obj({"medicines": _list(_obj({
    "n": {"type": "integer", "description": "The medicine's number"},
    "action": _pick(["keep", "change", "pause", "stop"]),
    "headline": _text("What to do, at most 7 words, e.g. Stop before the contrast dye"),
    "why": _text("Why for THIS patient, one or two short sentences"),
    "facts": _list(_text(), "Ids of the facts behind this, such as F4. At most 3"),
    "watch": _text("What to watch for, at most 10 words, or empty")}), "Every medicine, once each")})
HOME_RULES = _SHARED + "\nFor EVERY medicine they take at home, say whether to keep, change, pause or stop it now. Pause means restart later."
NEW_SCHEMA = _obj({"medicines": _list(_obj({
    "medicine": _text("One specific medicine, generic name only"),
    "does": _text("What it does, at most 6 words, e.g. Stops new clots forming"),
    "when": _pick(["now", "at the catheter test", "before going home", "only if needed"]),
    "why": _text("Why for THIS patient, one or two short sentences"),
    "facts": _list(_text(), "Ids of the facts behind this. At most 3"),
    "watch": _text("What to watch for in THIS patient, at most 10 words, or empty")}), "At most 5, most urgent first")})
NEW_RULES = _SHARED + """
Say which NEW medicines to start. Choose one specific medicine per job.
- Never repeat a medicine, or a kind of medicine, they already take.
- A heart attack needs a second antiplatelet and an injected blood thinner. Leave out anything they don't need."""


def _ask(rules, schema, case_text):
    return llm.ask_json(rules, "Generate JSON.\n\n" + case_text, schema, model=MODEL).get("medicines") or []


def _no_dose(text):
    """Drop any sentence with a dose in it."""
    return " ".join(s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s and not _DOSE.search(s))


# ---- fixed safety rules, which overrule Cohere ----
def _home_rule(m, k):
    """-> (action, headline, why, source id) where getting it wrong would be dangerous, else None."""
    cls, he, his = m["class"], k["he"], k["his"]
    if cls == "metformin" and k["egfr"] and k["egfr"] < 60:
        return "pause", "Stop before the contrast dye", f"{his} kidneys are weak (eGFR {k['egfr']:.0f}). With the dye, metformin can build up and make the blood dangerously acidic.", "label-metformin"
    if cls == "sglt2":
        return "pause", f"Pause while {he.lower()}'s unwell", "While sick or fasting for a procedure, this drug can make the blood acidic even when sugar looks normal.", "dc-sglt2"
    if cls == "glp1":
        return "keep", "Keep, but warn the sedation team", f"It slows the stomach, so {he.lower()} may still have food in it if sedated for the catheter test.", "label-glp1"
    if cls == "nsaid":
        return "stop", "Stop it", "Painkillers like this raise the risk of another heart attack and bleeding.", "aha-nsaid"
    if cls == "aspirin":
        return "change", "Give a loading dose now", f"{his} daily aspirin isn't enough in a heart attack. {he} still needs the first big dose.", "aha-aspirin"
    if cls == "beta_blocker" and k["heart_failure"]:
        return "keep", "Keep, but don't increase it", f"{he} has signs of heart failure, so pushing this drug up now could make it worse.", "aha-beta-blocker"
    if cls == "diuretic":
        return "keep", "Keep, but watch blood pressure", "Stopping it for the dye doesn't protect the kidneys, and fluid could build up.", "car-diuretic"
    if cls == "ace_arb":
        return "keep", "Keep, but watch potassium", "It helps the heart recover, and stopping it for the dye doesn't protect the kidneys.", "aha-ace"
    if cls == "anticoagulant":
        return "change", "Ask cardiology before anything else", f"{he} already takes a blood thinner, so adding more could cause serious bleeding.", "aha-anticoagulant"
    if cls == "statin":
        strong = re.search(r"atorvastatin\s*(40|80)|rosuvastatin\s*(20|40)", f"{m['name']} {m['taking']}", re.I)
        return ("keep", "Keep, it's already high strength", "A heart attack calls for a high-strength statin, and this is one.", "aha-statin") if strong else ("change", "Raise it to high strength", "A heart attack calls for a high-strength statin.", "aha-statin")
    return None


def _new_rule(cls, k):
    """The same for new medicines: -> (when, why, source id, watch) or None."""
    if cls == "p2y12":
        return ("at the catheter test", "Guidelines only suggest giving it early if the test is more than a day away.", "aha-p2y12-early",
                f"It can cause breathlessness, which {k['he'].lower()} already has" if k["breathless"] else "Bleeding")
    if cls == "ezetimibe":
        return "before going home", "It lowers cholesterol further, on top of a statin. It isn't urgent.", "aha-statin", ""
    if cls == "heparin":
        weak = k["egfr"] and k["egfr"] < 60
        return "now", "It stops the clot growing until the catheter test." + (f" It suits {k['his'].lower()} weak kidneys because they don't clear it." if weak else ""), "aha-anticoagulant", "Bleeding"
    return None


_ATTACK = r"^Troponin|^ECG"
# A second source worth seeing: (id, what to say about it).
ALSO = {"metformin": ("car-metformin", "Guidelines disagree on this:"),
        "aspirin": ("tc-aspirin", ""), "sglt2": ("label-sglt2", ""), "ace_arb": ("car-ace", "")}
RULE_FACTS = {"metformin": r"Kidney|heart failure", "sglt2": r"Diabetes|Kidney", "glp1": r"Diabetes", "nsaid": _ATTACK, "aspirin": _ATTACK, "statin": _ATTACK, "p2y12": _ATTACK,
              "heparin": r"^Troponin|^ECG|Kidney", "beta_blocker": r"heart failure", "anticoagulant": _ATTACK, "diuretic": r"Kidney|heart failure|blood pressure", "ace_arb": r"Kidney|Diabetes|blood pressure|Potassium"}


def _new_problem(cls, name, k, home_classes):
    """Why a new medicine must not be shown, or None."""
    if cls and cls in home_classes:
        return "already taking one like it"
    if k["allergies"] and any(w.lower() in k["allergies"].lower() for w in re.findall(r"[A-Za-z]{5,}", name)):
        return "allergy"
    if re.search("prasugrel", name, re.I) and (k["stroke"] or k["age"] >= 75 or (k["weight"] or 99) < 60):
        return "not safe after a stroke, from age 75, or under 60 kg"
    if cls == "beta_blocker" and k["heart_failure"]:
        return "signs of heart failure"
    if cls == "heparin" and "fondaparinux" in name.lower():
        return "not on its own for the catheter test"
    if cls == "heparin" and "enoxaparin" in name.lower() and k["egfr"] and k["egfr"] < 30:
        return "kidneys too weak"
    if cls == "mra":
        return "needs a heart ultrasound first"
    if cls in ("nsaid", "metformin"):
        return "not safe in a heart attack"
    if re.search(r"oxygen|morphine|fentanyl", name, re.I):
        return "guidelines advise against using it routinely"
    return None


SAME = {"pause": "pause", "stop": "pause", "keep": "keep", "change": "change"}  # pausing and stopping both mean not giving it now


def medicines(case, tell=lambda step: None):
    """-> {home, new, left_out, missing, work}. `tell` hears each step as it starts. Raises llm.LLMError if Cohere can't be reached."""
    k, fact_list = facts(case)
    tell("read")
    home = home_medicines(case)
    tell("find")
    with ThreadPoolExecutor(max_workers=4) as pool:
        labels = [l for l in pool.map(_safe_label, [m["name"] for m in home]) if l]
    sources = {s["id"]: s for s in LIBRARY + labels}
    evidence = find_evidence([m["name"] for m in home], sources)

    tell("decide")
    text = ("FACTS:\n" + "\n".join(f"{f['id']}. {f['text']}" for f in fact_list) + "\n\nTAKES AT HOME:\n" + ("\n".join(f"{m['n']}. {m['name']} {m['taking']}" for m in home) or "Nothing")
            + "\n\nGUIDELINES:\n" + "\n".join(f"- {s['quote']}" for s in sources.values()))
    half = (len(home) + 1) // 2
    with ThreadPoolExecutor(max_workers=3) as pool:  # split up, because long lists take longest
        jobs = [pool.submit(_ask, HOME_RULES, HOME_SCHEMA, text + "\n\nANSWER ONLY FOR THESE: " + ", ".join(f"{m['n']}. {m['name']}" for m in part)) for part in (home[:half], home[half:]) if part]
        new_job = pool.submit(_ask, NEW_RULES, NEW_SCHEMA, text)
        said_home, said_new = [x for job in jobs for x in job.result()], new_job.result()

    tell("check")
    known, texts = {f["id"] for f in fact_list}, {f["id"]: f["text"] for f in fact_list}
    tidy = lambda x: {"why": _no_dose(x.get("why")), "watch": _no_dose(x.get("watch")), "facts": [i for i in x.get("facts") or [] if i in known][:3]}  # noqa: E731
    by_n = {x.get("n"): x for x in said_home}
    out_home = []
    for m in home:
        x = by_n.get(m["n"])
        item = {"id": f"home{m['n']}", **m, "action": x["action"] if x else "check", "headline": (_no_dose(x["headline"]) if x else "") or "Check this one yourself", **tidy(x or {}), "source": evidence.get(m["name"]), "rule": None}
        rule = _home_rule(m, k)
        if rule:
            action, headline, why, source = rule
            agreed = bool(x) and SAME[x["action"]] == SAME.get(action, action)
            item.update({"action": action, "headline": headline, "why": why, "rule": "agreed" if agreed else "overruled", "cohere": x["action"] if x else None, "source": source if source in sources else item["source"]})
        out_home.append(item)

    home_classes = {m["class"] for m in home if m["class"]}
    out_new, seen, left_out = [], set(), []
    for x in said_new:
        name = re.sub(r"\(.*?\)", "", x.get("medicine") or "").strip()
        cls = drug_class(name) or name.lower()
        if not name or cls in seen:
            continue
        problem = _new_problem(cls, name, k, home_classes)
        if problem:
            left_out.append({"name": name, "because": problem})
            continue
        seen.add(cls)
        item = {"id": f"new-{re.sub(r'[^a-z]+', '-', name.lower())}", "name": name[:1].upper() + name[1:].lower(), "class": cls, "action": "start", "headline": x.get("when", "now"), "does": _no_dose(x.get("does")), **tidy(x), "source": None, "rule": None}
        rule = _new_rule(cls, k)
        if rule:
            item.update({"rule": "agreed" if item["headline"] == rule[0] else "overruled", "cohere": item["headline"]})
            item.update(dict(zip(("headline", "why", "source", "watch"), rule)))
        out_new.append(item)
    unsourced = [i for i in out_new if not i["source"]]
    evidence = find_evidence([i["name"] for i in unsourced], sources)
    with ThreadPoolExecutor(max_workers=4) as pool:  # last resort: search guideline papers
        found = dict(zip([i["name"] for i in unsourced if not evidence.get(i["name"])], pool.map(_safe_search, [i["name"] for i in unsourced if not evidence.get(i["name"])])))
    for i in unsourced:
        paper = found.get(i["name"])
        if paper:
            sources[paper["id"]] = paper
        i["source"] = evidence.get(i["name"]) or (paper and paper["id"])

    covered = home_classes | {i["class"] for i in out_new}
    items = out_home + out_new
    for i in items:
        i["facts"] = [texts[f] for f in i["facts"]]
        if i["rule"] and i["class"] in RULE_FACTS:
            i["facts"] = [t for t in texts.values() if re.search(RULE_FACTS[i["class"]], t)]
        i["source"] = sources.get(i["source"])
        if i["source"]:
            i["source"] = {**i["source"], "url": exact_link(i["source"])}
        also, note = ALSO.get(i["class"], (None, ""))
        if i["rule"] and also in sources and not (also == "car-metformin" and (k["egfr"] or 0) <= 30):
            i["also"] = {**sources[also], "url": exact_link(sources[also]), "note": note}
    order = ["stop", "pause", "change", "check", "keep"]
    out_home.sort(key=lambda i: order.index(i["action"]))
    return {"home": out_home, "new": out_new, "left_out": left_out, "missing": [name for cls, name in NEEDED if cls not in covered],
            "work": {"medicines": len(home), "passages": len(sources), "sourced": sum(bool(i["source"]) for i in items), "overruled": sum(i["rule"] == "overruled" for i in items) + len(left_out)}}


def _safe_label(name):
    try:
        return drug_label(name)
    except llm.LLMError:
        return None


def _safe_search(name):
    try:
        return search_papers(name)
    except llm.LLMError:
        return None


# ---- the doctor's note ----
NOTE_SCHEMA = _obj({
    "summary": _text("One sentence: who they are and what brought them in"),
    "findings": _list(_text(), "The 3 to 6 abnormal findings that matter most, a few words each, most important first"),
    "likely": _text("The most likely cause and what points to it, in one short sentence"),
    "consider": _list(_text(), "One or two other causes worth checking. The name only"),
    "plan": _list(_text(), "One to three next bedside tests, such as a repeat troponin, a repeat ECG or a heart ultrasound. Never a medicine or a scan with dye")})
NOTE_RULES = """You write an emergency doctor's note for them to check. Use the doctor's own clipped style, such as "64M with acute breathlessness and sweating."
- Use only what's in the record. Copy numbers exactly. Never invent a finding.
- Don't settle on one cause too early. If it isn't clear, say so.
- Never mention a risk score, a model or AI. Never name a medicine or a dose."""


def draft_note(case):
    """A first draft of the doctor's note. Raises llm.LLMError if Cohere can't be reached."""
    r = case["record"]
    trop = clinical.troponins(r)
    results = "\n".join([f"Troponin {v:g} ng/L at {h:g} h (normal below {clinical.cutoff(r):g})" for h, v in trop] + ["ECG: " + (", ".join(clinical.ecg_signs(r)) or "nothing abnormal" if r.get("ecg") else "not done")])
    source = (case.get("note") or f"{r['age']:g}-year-old {'woman' if r['sex'] == 'F' else 'man'}. {', '.join(r['admission_reasons'] + r['comorbidities'])}.") + "\n\nRESULTS SO FAR:\n" + results
    earlier = "\n\n".join(d["text"] for d in case["doctor_notes"])
    got = llm.ask_json(NOTE_RULES, "Generate JSON.\n\nRECORD:\n" + source + (f"\n\nTHE DOCTOR'S EARLIER NOTE, now out of date. Write the updated note:\n{earlier}" if earlier else ""), NOTE_SCHEMA, model=MODEL)
    allowed = set(re.findall(r"\d+(?:\.\d+)?", (source + earlier).replace(",", ""))) | {f"{r['age']:g}"}
    if len(trop) > 1 and trop[0][1]:
        allowed.add(str(round((trop[-1][1] / trop[0][1] - 1) * 100)))

    def checked(text):  # drop any sentence with a number that isn't in the record, or a dose
        return " ".join(s for s in re.split(r"(?<=[.!?])\s+", (text or "").strip()) if s and not _DOSE.search(s) and set(re.findall(r"\d+(?:\.\d+)?", s.replace(",", ""))) <= allowed)
    items = lambda xs: [c for c in (checked(x).rstrip(".") for x in xs or []) if c]  # noqa: E731
    findings, consider, plan = items(got.get("findings"))[:6], items(got.get("consider"))[:2], items(got.get("plan"))[:3]
    findings = [x if i == 0 or not re.match(r"[A-Z][a-z]", x) else x[0].lower() + x[1:] for i, x in enumerate(findings)]
    lines = [checked(got.get("summary")), f"Key findings: {', '.join(findings)}." if findings else "", f"Most likely: {checked(got.get('likely'))}" if checked(got.get("likely")) else "",
             f"Also consider: {', '.join(consider)}." if consider else "", f"Plan: {'. '.join(plan)}." if plan else ""]
    return "\n".join(x for x in lines if x).translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789"))  # the screen's font has no small numbers
