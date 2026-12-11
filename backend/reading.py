"""The two things the LLM reads: the admission note, and the doctor's own reasoning."""
import re
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait

import llm
from to_api import to_api_payload


# ---- small helpers for writing schemas (Cohere needs every object to list required fields) ----
def _obj(props, **kw):
    return {"type": "object", "properties": props, "required": list(props), **kw}


def _list(items, desc=""):
    return {"type": "array", "items": items, "description": desc}


def _text(desc=""):
    return {"type": "string", "description": desc}


def _pick(options, desc=""):
    return {"type": "string", "enum": options, "description": desc}


# ---- what the model can use ----
# Each condition is its own field holding a quote, rather than a pick from a list. Given a list, the LLM
# invented dementia for a patient with dyslipidemia, because it had to choose something.
CONDITIONS = {  # field: (the model's name for it, what counts)
    "aids_hiv": ("AIDS/HIV", "AIDS or HIV"),
    "stroke": ("Cerebrovascular disease", "Stroke, TIA or other cerebrovascular disease"),
    "kidney_disease": ("Chronic kidney disease", "Chronic kidney disease (CKD)"),
    "lung_disease": ("Chronic pulmonary disease, including COPD", "COPD, emphysema, asthma or other chronic lung disease. Sleep apnea does not count"),
    "heart_failure": ("Congestive heart failure", "PREVIOUSLY diagnosed heart failure. New or suspected heart failure does not count"),
    "dementia": ("Dementia", "Dementia or Alzheimer's. Dyslipidemia is not dementia"),
    "diabetes": ("Diabetes", "Diabetes of any type"),
    "paralysis": ("Hemiplegia or paraplegia", "Hemiplegia or paraplegia"),
    "cancer": ("Malignancy", "Cancer"),
    "mild_liver_disease": ("Mild liver disease", "Mild liver disease"),
    "severe_liver_disease": ("Moderate or severe liver disease", "Cirrhosis or other moderate or severe liver disease"),
    "peptic_ulcer": ("Peptic ulcer disease", "Peptic ulcer. Reflux (GERD) does not count"),
    "artery_disease_limbs": ("Peripheral vascular disease", "Peripheral arterial disease (PAD) or peripheral vascular disease (PVD)"),
    "rheumatic_disease": ("Rheumatic/connective-tissue disease", "Rheumatoid arthritis, lupus or other connective-tissue disease. Osteoarthritis does not count"),
}
REASONS = ["Abdominal pain", "Chest discomfort", "Chills", "Cough", "Diarrhea", "Fatigue or weakness", "Feeling feverish", "Heartburn", "Leg swelling",
           "Lightheadedness", "Nausea", "Palpitations", "Reduced exercise tolerance", "Reduced urine output", "Shortness of breath", "Sweating", "Vomiting"]
LAB_UNITS = ["ng/L", "pg/mL", "ng/mL", "umol/L", "mg/dL", "mg/dL BUN", "mmol/L", "mEq/L", "g/L", "g/dL", "10^9/L", "10^3/uL", "/uL"]
_yes = lambda d: {"type": "boolean", "description": d}  # noqa: E731

FACTS_SCHEMA = _obj({
    "age": {"type": "number"},
    "sex": _pick(["M", "F"]),
    "reason_for_admission": _text("The reason for admission or chief complaint, copied word for word"),
    "main_reason_1": _pick(REASONS + ["Other"], "The first reason in that line, in these words. Dyspnea is Shortness of breath; diaphoresis is Sweating"),
    "main_reason_2": _pick(REASONS + ["Other", "None"], "The second reason in that line. None if it gives only one"),
    "conditions": _obj({k: _text(desc) for k, (_, desc) in CONDITIONS.items()},
                       description="For each condition the patient already has, the words from the note that say so. Empty string if not mentioned, denied, or only a relative has it"),
    "flags": _obj({
        "chest_text": _yes("Chest pain, pressure or discomfort is reported. False if denied"),
        "sob_text": _yes("Breathlessness is reported. False if denied"),
        "sweat_text": _yes("Sweating is reported. False if denied"),
        "pain_radiating": _yes("CHEST PAIN that spreads, for example to the arm or jaw"),
        "exertional": _yes("CHEST PAIN brought on by exertion. Breathlessness on exertion does not count"),
        "own_cad_history": _yes("The patient's OWN coronary artery disease, ischemic heart disease or past heart attack. Artery disease in the legs does not count"),
        "family_history": _yes("Coronary disease or heart attack in the family"),
        "dyslipidemia": _yes("Dyslipidemia or high cholesterol"),
        "no_complaint_recorded": _yes("The note gives no presenting complaint at all")}),
    "labs": _list(_obj({"test": _pick(["troponin", "creatinine", "glucose", "urea", "wbc", "haemoglobin", "potassium", "sodium"]),
                        "value": {"type": "number"}, "unit": _pick(LAB_UNITS),
                        "hours": {"type": "number", "description": "Hours after the first blood sample. 0 for initial results"}}),
                  "Only these tests, copied exactly as written. Every high-sensitivity troponin I, never troponin T. Leave out any not in the note"),
    "vitals": _list(_obj({"type": _pick(["hr", "sbp", "dbp", "respiratory_rate", "temperature"]), "value": {"type": "number"},
                          "unit": _pick(["beats/min", "mmHg", "breaths/min", "C", "F"]),
                          "hours": {"type": "number", "description": "0 for initial vital signs"}})),
    "ecg": _obj({"done": {"type": "boolean"},
                 "st_segment": _pick(["Normal", "Elevation", "Depression", "Not stated"]),
                 "t_wave": _pick(["Normal", "Inverted", "Peaked", "Nonspecific abnormality", "Not stated"]),
                 "q_wave": _pick(["Normal", "Pathological", "Not stated"]),
                 "affected_region": _pick(["Anterior", "Inferior", "Lateral", "Diffuse", "Not stated"]),
                 "rhythm": _pick(["Normal sinus", "Sinus tachycardia", "Sinus bradycardia", "Atrial fibrillation", "Not stated"]),
                 "conduction_abnormality": _pick(["LBBB", "RBBB", "Not stated"])}),
})
# The same facts, asked for in parts at the same time: one long answer takes about 10 seconds, three short ones about 4.
FACTS_PARTS = [_obj({k: FACTS_SCHEMA["properties"][k] for k in part}) for part in (
    ("age", "sex", "reason_for_admission", "main_reason_1", "main_reason_2", "conditions"), ("flags", "vitals", "ecg"), ("labs",))]
FACTS_RULES = """You copy facts out of hospital notes into JSON. You never interpret, diagnose, calculate or convert.
- Denied means no. "Denies chest pain" means chest_text is false.
- Never guess. Leave a condition empty, a lab out, or an ECG detail "Not stated" if the note doesn't say.
- Copy quotes word for word."""

# ---- what the model can't use, but a doctor would want ----
# Only the note's own words, with no summary field: asked to summarise, the LLM called normal results abnormal.
FINDINGS_SCHEMA = _obj({"findings": _list(_obj({
    "category": _pick(["symptom", "condition", "medication", "allergy", "test result", "examination", "imaging", "lifestyle", "family history", "not available"]),
    "quote": _text("The shortest phrase that says it, word for word")}))})
FINDINGS_RULES = """You pick out phrases from a hospital note that matter when asking whether the patient is having a heart attack. You never interpret, diagnose or advise.
- Copy phrases word for word, as short as possible. Never say whether a result is high, low or abnormal.
- One entry per medication, with its dose. One entry per condition.
- Include symptoms, including ones the patient denies, and anything the note says is missing or unavailable.
- Test results: only NT-proBNP, lactate and oxygen saturation.
- Each thing once. At most 35 entries."""

# ---- what the doctor is assuming ----
CHECKS = {
    "troponin_stays_flat": "The author blames a raised troponin on something long-standing or other than a heart attack, such as kidney disease. If true, a repeat should be about the same.",
    "troponin_stays_normal": "The author relies on a normal troponin as reassurance.",
    "heart_attack_unlikely": "The author says a heart attack or ACS is unlikely, or has settled on a different diagnosis.",
    "ecg_not_ischemic": "The author relies on the ECG showing no sign of a heart attack.",
    "troponin_repeated": "The author plans to repeat the troponin.",
    "cannot_check": "Any other assumption that matters to the diagnosis but that a troponin or ECG can't test.",
}
ASSUMPTION_SCHEMA = _obj({"assumptions": _list(_obj({
    "quote": _text("The shortest phrase that carries the assumption, copied word for word"),
    "check": _pick(list(CHECKS)),
    "due_hours": {"type": "number", "description": "For troponin_repeated: hours from now it is due. Otherwise 0"}}))})
ASSUMPTION_RULES = """A doctor has written their reasoning about a patient. Find the assumptions their diagnosis depends on, so they can be checked later against new results. You never judge whether the doctor is right.
- quote must be copied word for word. Use the shortest phrase that carries the assumption.
- Only include what the doctor actually wrote. If the text states facts without drawing conclusions, return an empty list.
- One entry per assumption, each with the single best check.
Checks:
""" + "\n".join(f"- {k}: {v}" for k, v in CHECKS.items())


def _plain(s):
    """Ignore case, spacing and markdown when comparing quotes. The words must still match."""
    return re.sub(r"[\s|*#_`\\-]+", " ", s.replace("’", "'").replace("‑", "-")).strip().lower()


def is_quoted(quote, text):
    return bool(_plain(quote)) and _plain(quote) in _plain(text)


def locate(quote, text):
    """(start, end) of a quote in the text, so a screen can highlight exactly those words. None if it can't be found."""
    words = [re.escape(w) for w in _plain(quote).split()]
    m = re.search(r"[\s|*#_`\\-]+".join(words), text.replace("\u2019", "'").replace("\u2011", "-"), re.I) if words else None
    return (m.start(), m.end()) if m else None


def is_negated(quote, note):
    """True if every mention of the quote is ruled out, as in "does not have diabetes"."""
    no = r"\b(no|not|denies|denied|without|never|negative)\b"
    if re.search(no, quote, re.I):
        return True
    text, q = _plain(note), _plain(quote)
    spots = [m.start() for m in re.finditer(re.escape(q), text)]

    def ruled_out(i):
        before = re.split(r"[.;:,]|\b(?:but|however|has)\b", text[:i])[-1]
        return bool(re.search(no, " ".join(before.split()[-5:])))
    return bool(spots) and all(ruled_out(i) for i in spots)


def _to_patient(facts, note):
    """The LLM's facts -> the shape to_api_payload expects, keeping only what the note backs up."""
    problems, evidence, conditions = [], [], []
    for field, (name, _) in CONDITIONS.items():
        quote = facts["conditions"][field].strip()
        if not quote:
            continue
        if is_quoted(quote, note) and is_negated(quote, note):
            problems.append(f"conditions.{field}: the note says the patient does not have this (\"{quote}\")")
        elif is_quoted(quote, note):
            conditions.append(name)
            evidence.append({"field": name, "quote": quote})
        else:
            problems.append(f"conditions.{field}: \"{quote}\" is not in the note word for word")
    reasons = [r for r in (facts["main_reason_1"], facts["main_reason_2"]) if r in REASONS]
    if reasons and is_quoted(facts["reason_for_admission"], note):
        evidence.insert(0, {"field": ", ".join(reasons), "quote": facts["reason_for_admission"]})
    patient = {"age": facts["age"], "sex": facts["sex"], "admission_reasons": reasons, "comorbidities": conditions,
               "flags": facts["flags"], "labs": facts["labs"], "vitals": facts["vitals"], "ecg": facts["ecg"]}
    record, more = to_api_payload({"patient": patient})
    return record, evidence, problems + more


_POOL = ThreadPoolExecutor(max_workers=16)
SLOW = 5  # seconds. Cohere usually answers within 4, but now and then takes far longer


def _facts(ask):
    """Every part at once. If one is slow, ask again and take whichever answer comes first."""
    call = lambda part: _POOL.submit(llm.ask_json, FACTS_RULES, ask, part)  # noqa: E731
    tries = [[call(part)] for part in FACTS_PARTS]
    _, late = wait([t[0] for t in tries], timeout=SLOW)
    for t, part in zip(tries, FACTS_PARTS):
        if t[0] in late:
            t.append(call(part))
    out = {}
    for t in tries:
        done, _ = wait(t, return_when=FIRST_COMPLETED)
        out.update(done.pop().result())
    return out


def read_note(note):
    """Admission note -> patient record for the model, with the words that back it up."""
    ask = "Generate a JSON record of this hospital note.\n\n<note>\n" + note + "\n</note>"
    record, evidence, problems = _to_patient(_facts(ask), note)
    if problems:  # one chance to fix it, told exactly what was wrong
        retry = ask + "\n\nA previous attempt had these problems. Correct them:\n- " + "\n- ".join(problems)
        record, evidence, problems = _to_patient(_facts(retry), note)
    if re.search(r"troponin[\s-]*t\b|\bhs-?c?tnt\b", note, re.I):
        if re.search(r"troponin[\s-]*i\b|\bhs-?c?tni\b", note, re.I):
            problems.append("The note gives both troponin T and troponin I. Check that only troponin I was used.")
        else:
            record["labs"] = [l for l in record["labs"] if l["test"] != "troponin"]
            problems.append("The note gives troponin T, but the model only understands troponin I, so it was left out.")
    return {"record": record, "evidence": evidence, "problems": problems}


def read_findings(note):
    """Admission note -> everything relevant that the model can't use. Slower, so run it in the background."""
    out = llm.ask_json(FINDINGS_RULES, "Generate a JSON list of the findings in this hospital note.\n\n<note>\n" + note + "\n</note>", FINDINGS_SCHEMA)
    seen, good = set(), []
    for f in out["findings"]:
        if _plain(f["quote"]) not in seen and is_quoted(f["quote"], note):
            seen.add(_plain(f["quote"]))
            good.append(f)
    return good


def find_assumptions(text):
    """Doctor's reasoning -> assumptions to watch. Anything not word for word in the text is dropped."""
    out = llm.ask_json(ASSUMPTION_RULES, "Generate a JSON list of the assumptions in this text.\n\n<text>\n" + text + "\n</text>", ASSUMPTION_SCHEMA)
    return [a for a in out["assumptions"] if is_quoted(a["quote"], text)]
