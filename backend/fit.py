"""What doesn't fit? Shows a doctor which findings their own diagnosis leaves unexplained.

Who does what:
  - The LLM copies the abnormal findings out of the admission note, names the diagnosis the doctor wrote,
    and says which findings each diagnosis would produce. Every finding and diagnosis must be quoted.
  - Fixed rules, not the LLM, decide everything about troponin, and everything about a heart attack's ECG.
    (Asked directly, the LLM said long-standing kidney disease explains a troponin that nearly doubled.)

The slow part runs when the doctor saves a note. New troponin and ECG results need no LLM at all,
so the screen updates the moment they arrive.
"""
import re
from concurrent.futures import ThreadPoolExecutor

import clinical
import llm
import reading
from mi_features import egfr_ckd_epi_2021
from reading import _list, _obj, _pick, _plain, _text, is_negated, is_quoted, locate

MAX_FINDINGS, MAX_OTHERS, VOTES = 12, 2, 3
FITS = ["explained", "possible", "not_explained"]
ECG_SIGNS = {"ST elevation": ("st_segment", "Elevation"), "ST depression": ("st_segment", "Depression"),
             "Inverted T waves": ("t_wave", "Inverted"), "Pathological Q waves": ("q_wave", "Pathological")}

FINDINGS_SCHEMA = _obj({"abnormal": _list(_text("The shortest phrase that says it, word for word"), f"At most {MAX_FINDINGS}")})
FINDINGS_RULES = """You pick out the abnormal findings in a hospital note that a diagnosis has to explain.
- Include: symptoms the patient has now, abnormal examination findings, abnormal imaging, a fast or slow vital sign, low oxygen, a raised NT-proBNP.
- Leave out: anything normal, denied or absent. Past history, long-term conditions, medications, family history. Anything about the ECG or troponin. All other blood tests.
- One finding per entry. Copy it word for word, as short as possible, from one line. Each thing once."""

DIAGNOSES_SCHEMA = _obj({
    "main_diagnosis": _text("The main thing the doctor thinks is wrong, as a short plain name such as Heart failure. Empty if they don't commit to one"),
    "main_quote": _text("The doctor's words that say so, copied word for word"),
    "main_kind": _pick(["heart_attack", "acute", "long_standing"], "long_standing means it was there before today"),
    "main_can_injure_heart": {"type": "boolean", "description": "True if it can raise troponin by injuring heart muscle, as heart failure, a lung clot, sepsis or kidney disease can"},
    "others": _list(_obj({"name": _text("Short plain name"), "kind": _pick(["acute", "long_standing"]), "can_injure_heart": {"type": "boolean"}}),
                    f"At most {MAX_OTHERS}. Other causes worth checking. First, anything else the doctor blames. Never a heart attack, never the main diagnosis")})
DIAGNOSES_RULES = """You read a doctor's reasoning about an emergency patient and name the diagnosis they have settled on. You never judge whether they are right.
Notes are in time order. If the doctor changed their mind, use the latest.
Names are short: Heart failure, Pulmonary embolism, Kidney disease, Pneumonia. Use heart_attack only if the doctor thinks it IS one."""

VERDICT_SCHEMA = _obj({
    "explained": _list({"type": "integer"}, "Numbers of the findings this diagnosis commonly produces"),
    "possible": _list({"type": "integer"}, "Numbers of the findings it can produce, but not typically"),
    "not_explained": _list(_obj({"finding": {"type": "integer"}, "why": _text("At most 10 words. No numbers about risk, no treatment")}),
                           "The findings it does not produce")})
VERDICT_RULES = """You help a doctor test ONE diagnosis. Suppose it is the only new problem this patient has.
Put EVERY numbered finding in exactly one list. Judge each finding by itself.
- explained: doctors often see it with this diagnosis.
- possible: it is seen with this diagnosis in a severe or sudden attack, or now and then.
- not_explained: this diagnosis has no way of causing it, so an experienced doctor seeing it would look for something else as well. Use this for pathological Q waves unless the diagnosis scars heart muscle.
Do not say which diagnosis is right."""

_HEART_ATTACK = re.compile(r"heart attack|myocardial infarction|\bn?stemi\b|\bmi\b|\bacs\b|coronary syndrome", re.I)
_KIDNEYS = re.compile(r"chronic kidney disease|\bCKD\b|chronic renal", re.I)
_NOT_OURS = re.compile(r"troponin|\becg\b|\bt[- ]?waves?\b|\bq[- ]?waves?\b|\bst[- ](segment|elevation|depression)", re.I)  # handled by the rules below


def _is_normal(quote):
    """True for a vital sign in the normal range, which the LLM sometimes picks out anyway."""
    m = re.search(r"\b(heart rate|pulse|hr|respiratory rate|rr)\b\D*(\d+)", quote, re.I)
    return bool(m) and (50 <= int(m[2]) <= 100 if m[1].lower() in ("heart rate", "pulse", "hr") else 12 <= int(m[2]) <= 20)


def _tidy(quote):
    s = re.sub(r"\s+", " ", re.sub(r"[|*#_`]+", " ", quote)).strip(" .,;:-")
    s = s.translate(str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789"))  # the screen's font has no small numbers
    return s[:1].upper() + s[1:]


def read_findings(note):
    """Admission note -> [{id, text, start, end}], in the order they appear."""
    found, seen = [], set()
    for quote in llm.ask_json(FINDINGS_RULES, "Generate JSON for this hospital note.\n\n<note>\n" + note + "\n</note>", FINDINGS_SCHEMA).get("abnormal") or []:
        if not is_quoted(quote, note) or is_negated(quote, note) or _NOT_OURS.search(quote) or _is_normal(quote):
            continue
        at = locate(quote, note)
        if at and _plain(quote) not in seen and not any(at[0] < f["end"] and f["start"] < at[1] for f in found):
            seen.add(_plain(quote))
            found.append({"text": _tidy(quote), "start": at[0], "end": at[1]})
    found.sort(key=lambda f: f["start"])
    return [{"id": f"n{i}", **f} for i, f in enumerate(found[:MAX_FINDINGS])]


def read_diagnoses(doctor_text, note):
    """The doctor's own diagnosis first, then a heart attack, then others worth checking."""
    got = llm.ask_json(DIAGNOSES_RULES, "Generate JSON.\n\n<doctor>\n" + doctor_text + "\n</doctor>\n\n<admission note>\n" + note + "\n</admission note>", DIAGNOSES_SCHEMA)
    out = []
    name, quote = (got.get("main_diagnosis") or "").strip(), got.get("main_quote") or ""
    if got.get("main_kind") == "heart_attack" and not _HEART_ATTACK.search(name):
        name = "Heart attack"
    if name and is_quoted(quote, doctor_text):
        kind = "heart_attack" if _HEART_ATTACK.search(name) else got.get("main_kind") or "acute"  # go by the name: the LLM's label for it slips
        out.append({"name": "Heart attack" if kind == "heart_attack" else name, "kind": kind, "can_injure_heart": bool(got.get("main_can_injure_heart")), "yours": True, "quote": quote.strip(" .,;:")})
    if not any(d["kind"] == "heart_attack" for d in out):
        out.append({"name": "Heart attack", "kind": "heart_attack", "can_injure_heart": True, "yours": False, "quote": ""})
    for o in (got.get("others") or [])[:MAX_OTHERS]:
        o_name = (o.get("name") or "").strip()
        if o_name and _plain(o_name) not in {_plain(d["name"]) for d in out} and not _HEART_ATTACK.search(o_name):
            out.append({"name": o_name[:1].upper() + o_name[1:], "kind": o.get("kind") or "acute", "can_injure_heart": bool(o.get("can_injure_heart")), "yours": False, "quote": ""})
    return out


def _verdicts(diagnosis, votes):
    """Three answers to the same question -> the middle one for each finding, so one odd answer can't decide anything."""
    out = {}
    for key in votes[0]:
        ranked = sorted((v[key] for v in votes), key=lambda v: FITS.index(v[0]))
        out[key] = ranked[len(ranked) // 2]
    if diagnosis["kind"] == "heart_attack":  # by definition: these are the signs of poor blood flow
        out.update({s: ["explained", ""] for s in ECG_SIGNS})
    return out


def _vote(diagnosis, findings, turn):
    """{finding id or ECG sign: [fit, why]}. Anything the LLM skips counts as "possible", so it is never wrongly called unexplained.
    Each turn lists the findings in a different order, because the order sways the answer."""
    items = [(f["id"], f["text"]) for f in findings] + [(s, f"{s} on the ECG") for s in ECG_SIGNS]
    items = [items, items[::-1], items[len(items) // 2:] + items[:len(items) // 2]][turn]
    ask = (f"Generate JSON.\n\nDIAGNOSIS: {diagnosis['name']}\n\nFINDINGS:\n" + "\n".join(f"{i}. {t}" for i, (_, t) in enumerate(items, 1)))
    got = llm.ask_json(VERDICT_RULES, ask, VERDICT_SCHEMA)
    out = {key: ["possible", ""] for key, _ in items}
    for n in got.get("explained") or []:
        if 1 <= n <= len(items):
            out[items[n - 1][0]] = ["explained", ""]
    for row in got.get("not_explained") or []:
        if 1 <= row.get("finding", 0) <= len(items):
            out[items[row["finding"] - 1][0]] = ["not_explained", (row.get("why") or "").strip()]
    return out


# ---- what points to each condition, and away from it ----
# Fixed medical rules for the conditions most often mistaken for a heart attack. Each pattern is matched against findings
# quoted from the note, most telling first. (Asked to choose for itself, Cohere said "no chest pain" points to a heart attack.)
_YES = r"^(?!No )(?!.*\b(not|normal)\b).*"  # the finding is there, not ruled out
EVIDENCE = [
    (r"heart failure", [r"NT-?proBNP|\bBNP", r"crackles|rales", _YES + r"pulmonary.*(congestion|o?edema)", r"JVP (is )?elevated|elevated JVP|raised JVP", _YES + r"(orthopnea|pillows)", _YES + r"(leg swelling|pitting|peripheral o?edema)", r"^Congestive heart failure"],
     [r"^No (leg swelling|peripheral o?edema)", r"JVP not elevated", r"^No orthopnea", r"chest clear|lungs clear"]),
    (r"embol|lung clot|\bPE\b", [r"calf|unilateral|one leg", r"Heart rate 1\d\d", r"SpO2 (8\d|9[0-4])", r"^(Lightheaded|Faint|Syncope)", r"cancer|malignancy|recent surgery|immobil", r"pleuritic"],
     [r"^Heart rate \d\d\b(?!\d)", r"^No leg swelling", r"^No chest pain"]),
    (r"kidney|renal", [r"^Chronic kidney disease", r"Kidney function \(eGFR\) [1-5]?\d$"], []),
    (r"pneumonia|chest infection", [_YES + r"fever", _YES + r"cough", _YES + r"consolidation", r"White blood cell count 1[1-9]"], [r"^No (fever|recent infect)", r"^No cough", r"^No focal consolidation", r"chest clear"]),
    (r"dissection", [r"tearing|ripping", r"back pain", r"widened mediastinum", r"unequal pulses"], [r"^No chest pain", r"mediastinum.*normal"]),
    (r"asthma|copd", [r"^Asthma|COPD", r"wheez", _YES + r"cough"], [r"crackles", r"chest clear", r"^No cough"]),
    (r"anxiety|panic", [r"^Palpitations", r"anxi|panic", r"SpO2 9[6-9]|SpO2 100"], [r"SpO2 (8\d|9[0-4])", r"crackles"]),
    (r"arrhythmia|fibrillation|palpitation|tachycardia", [r"^Palpitations", r"irregular", r"Heart rate 1\d\d"], [r"regular heart rhythm|sinus rhythm", r"^Heart rate \d\d\b(?!\d)"]),
]

COMPARE_SCHEMA = _obj({"points_to": _list(_text(), "2 or 3 findings, word for word"), "points_away": _list(_text(), "1 to 3 findings, word for word. Normal and absent ones count")})
COMPARE_RULES = """You are an experienced emergency doctor weighing one condition. Quote the findings that make it more likely than other causes, and the ones that make it less likely.
- Skip findings that fit almost any illness. If nothing points to it, return an empty list.
- Quote each finding word for word, as short as possible."""


def _facts(note, record, quotes=None):
    """Every finding worth weighing, normal ones included, in the note's own words."""
    out = []
    for f in quotes if quotes else reading.read_findings(note) if note else []:
        if f["category"] in ("medication", "allergy", "not available") or _NOT_OURS.search(f["quote"]):
            continue
        for q in re.split(r"(?<=[a-z])\.\s+", re.sub(r"^chest x-?ray:\s*", "", f["quote"], flags=re.I)):
            m = re.match(r"(?:he |she )?den(?:ies|y|ied)\s+(.+)", q, re.I)
            out += [f"No {p.strip()}" for p in re.split(r",\s*(?:or\s+)?|\s+or\s+(?=recent)", m[1])] if m else [_tidy(q)]
    if record:
        for v in record.get("vitals") or []:
            if v["type"] == "hr" and not v["hours"]:
                out.append(f"Heart rate {v['value']:g}")
        creatinine = next((l["value"] for l in record["labs"] if l["test"] == "creatinine"), None)
        if creatinine:
            out.append(f"Kidney function (eGFR) {egfr_ckd_epi_2021(creatinine, record['age'], record['sex'] == 'F'):.0f}")
    return list(dict.fromkeys(_tidy(x) for x in out if x))


def compare(names, note, record, quotes=None):
    """[(points to, points away)] for each condition, in order."""
    known = _facts(note, record, quotes)
    first = lambda patterns: list(dict.fromkeys(hit for p in patterns for hit in [next((f for f in known if re.search(p, f, re.I)), None)] if hit))[:3]  # noqa: E731
    out = []
    for name in names:
        rule = next((r for r in EVIDENCE if re.search(r[0], name, re.I)), None)
        if rule or _HEART_ATTACK.search(name) or not note:
            out.append((first(rule[1]), first(rule[2])) if rule else ([], []))
            continue
        got = llm.ask_json(COMPARE_RULES, f"Generate JSON.\n\nCONDITION: {name}\n\nRECORD:\n{note}", COMPARE_SCHEMA)
        quoted = lambda key: [_tidy(q) for q in got.get(key) or [] if is_quoted(q, note)][:3]  # noqa: E731
        out.append((quoted("points_to"), quoted("points_away")))
    return out


def work_out(note, doctor_text, findings=None, record=None, quotes=None):
    """The slow part: what each diagnosis would explain."""
    with ThreadPoolExecutor(max_workers=8) as pool:
        job = None if findings is not None else pool.submit(read_findings, note)
        diagnoses = read_diagnoses(doctor_text, note)
        if _KIDNEYS.search(note) and not any(re.search(r"kidney|renal", d["name"], re.I) for d in diagnoses):
            # The classic trap: weak kidneys keep troponin high all the time, so always compare against them.
            diagnoses.append({"name": "Chronic kidney disease", "kind": "long_standing", "can_injure_heart": True, "yours": False, "quote": ""})
        findings = findings if findings is not None else job.result()
        compared = pool.submit(compare, [d["name"] for d in diagnoses], note, record, quotes)
        asked = [(d, [pool.submit(_vote, d, findings, turn) for turn in range(VOTES)]) for d in diagnoses]
        for d, jobs in asked:
            d["verdicts"] = _verdicts(d, [j.result() for j in jobs])
        for d, (to, away) in zip(diagnoses, compared.result()):
            d["points_to"], d["points_away"] = to, away
    return {"findings": findings, "diagnoses": diagnoses}


# ---- troponin: rules from the Fourth Universal Definition, no AI ----
def _troponin(record):
    """[(id, text)] for what troponin shows now."""
    t, limit = clinical.troponins(record), clinical.cutoff(record)
    if not t or max(v for _, v in t) <= limit:
        return []
    out = [("trop_raised", f"Troponin {t[0][1]:g}" if t[0][1] > limit else f"Troponin {max(v for _, v in t):g}")]
    if len(t) > 1 and clinical._changing([v for _, v in t]):
        first, last = t[0][1], t[-1][1]
        word = "rising" if last > first else "falling"
        out.append(("trop_moving", f"Troponin {word} from {first:g} to {last:g}"))
    return out


def _troponin_fit(diagnosis, what):
    if diagnosis["kind"] == "heart_attack":
        return "explained", ""
    if not diagnosis["can_injure_heart"]:
        return "not_explained", "This doesn't injure heart muscle."
    if what == "trop_raised":
        return "explained", ""
    if diagnosis["kind"] == "long_standing":
        return "not_explained", "A long-standing cause gives a steady troponin, not a changing one."
    return "possible", "A sudden illness can do this, but so can a heart attack."


def show(work, record, note):
    """The screen's view, with the latest troponin and ECG added. Instant."""
    findings = [{**f, "line": _line(note or "", f["start"])} for f in work["findings"]]
    ecg = record.get("ecg") or {}
    findings += [{"id": s, "text": s, "line": "ECG"} for s, (field, value) in ECG_SIGNS.items() if ecg.get(field) == value]
    trop = _troponin(record)
    findings += [{"id": i, "text": t, "line": "Troponin results"} for i, t in trop]
    trop_ids = {i for i, _ in trop}
    diagnoses = []
    for d in work["diagnoses"]:
        fits = {}
        for f in findings:
            fit, why = _troponin_fit(d, f["id"]) if f["id"] in trop_ids else d["verdicts"].get(f["id"], ("possible", ""))
            fits[f["id"]] = {"fit": fit, "why": why}
        texts = {f["id"]: f["text"] for f in findings}
        tests = [f["id"] for f in findings if f["id"] in trop_ids or f["id"] in ECG_SIGNS]
        points_to = ([texts["trop_raised"]] if "trop_raised" in trop_ids and d["kind"] == "long_standing" and d["can_injure_heart"] else []) + (d.get("points_to") or [])
        points_away = [texts[i] for i in sorted(tests, key=lambda i: i not in trop_ids) if fits[i]["fit"] == "not_explained"] + (d.get("points_away") or [])
        diagnoses.append({"name": d["name"], "yours": d["yours"], "quote": d["quote"], "fits": fits, "points_to": points_to[:3], "points_away": points_away[:4]})
    return {"findings": findings, "diagnoses": diagnoses}


def _line(note, at):
    """The sentence a finding sits in."""
    start = max(note.rfind("\n", 0, at) + 1, note.rfind(". ", 0, at) + 2 if ". " in note[:at] else 0)
    ends = [e for e in (note.find("\n", at), note.find(". ", at)) if e > 0]
    return _tidy(note[start:min(ends) if ends else None])
