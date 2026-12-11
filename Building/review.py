"""The review stage's side panel, with every mention of each point in the note.

The panel mirrors what the screen used to compute from the record, so the doctor sees the same
rows — but each row also carries the spans of all its mentions, so the screen can keep those
highlighted when the doctor clicks the point.
"""
import re

import reading
from to_api import UNIT

from typos import all_spans

NAMES = {"troponin": "Troponin", "creatinine": "Creatinine", "glucose": "Glucose", "urea": "Urea",
         "wbc": "White cells", "haemoglobin": "Haemoglobin", "potassium": "Potassium", "sodium": "Sodium",
         "hr": "Heart rate", "respiratory_rate": "Breathing rate", "temperature": "Temperature"}
UNITS = {"umol": "µmol", "10^9": "10⁹"}
# Best-effort words a note might use for each point. Evidence quotes (word for word) come first.
SYNONYMS = {
    "Chest pain": r"chest (?:pain|pressure|discomfort|tightness)",
    "Chest discomfort": r"chest (?:pain|pressure|discomfort|tightness)",
    "No chest pain": r"denies chest pain|no chest pain|without chest pain",
    "Pain that spreads": r"radiat\w*|spread\w* to (?:the )?(?:arm|jaw|neck|shoulder|back)",
    "Chest pain on exertion": r"exertion\w*",
    "Shortness of breath": r"breathless\w*|dyspnoea|dyspnea",
    "Sweating": r"sweat\w*|diaphor\w*|perspir\w*",
    "Fatigue or weakness": r"fatigue|weakness|tired\w*",
    "Palpitations": r"palpitation\w*",
    "Nausea": r"nause\w*",
    "Vomiting": r"vomit\w*",
    "Cough": r"cough\w*",
    "Coronary disease": r"coronary (?:artery )?disease|ischaemic heart disease|ischemic heart disease|heart attack|myocardial infarction",
    "High cholesterol": r"dyslipid\w*|high cholesterol|hyperlipid\w*|hypercholest\w*",
    "Family history of heart disease": r"famil\w+ history",
    "ST elevation": r"st[- ]?(?:segment )?elevation",
    "ST depression": r"st[- ]?(?:segment )?depression",
    "Inverted T waves": r"t[- ]?wave inversion|inverted t[- ]?wave",
    "Peaked T waves": r"peaked t[- ]?wave",
    "Nonspecific abnormality T waves": r"nonspecific (?:st|t)[- ]?(?:wave|segment)|non-specific (?:st|t)[- ]?(?:wave|segment)",
    "Pathological Q waves": r"q waves?",
    "Normal": r"normal sinus",
}
LAB_WORDS = {"troponin": r"troponin", "creatinine": r"creatinine", "glucose": r"glucose", "urea": r"urea",
             "wbc": r"white (?:blood )?cell|wbc", "haemoglobin": r"haemoglobin|hemoglobin|\bhb\b",
             "potassium": r"potassium", "sodium": r"sodium"}
VITAL_WORDS = {"hr": r"heart rate|pulse", "respiratory_rate": r"respiratory rate", "temperature": r"temperature"}


def _num(v):
    return f"{v:g}" if isinstance(v, (int, float)) and v == v else str(v)


def _unit(u):
    for a, b in UNITS.items():
        u = u.replace(a, b)
    return u or ""


def _words_spans(pattern, note):
    """Spans of every word matching a pattern, so related mentions all light up together."""
    return [(m.start(), m.end()) for m in re.finditer(pattern, note, re.I)] if note else []


def _line_spans(pattern, value, note):
    """Spans of a value on the same line as its name, as in "| Troponin | 185 ng/L |"."""
    out = []
    for v in {_num(value), f"{value:,}"}:
        for m in re.finditer(pattern, note or "", re.I):
            line_at = note.rfind("\n", 0, m.start()) + 1
            line_end = note.find("\n", m.end())
            line = note[line_at:len(note) if line_end < 0 else line_end]
            out += [(line_at + x.start(), line_at + x.end()) for x in re.finditer(rf"(?<![\d.]){re.escape(v)}(?![\d.])", line)]
    return sorted(set(out))


def _row(label, value, spans, note, key):
    """One panel row: its own words first, then the panel's canonical name as a fallback."""
    spans = spans or all_spans(label, note) or _words_spans(SYNONYMS.get(label, r"\b\B"), note)
    kept, end = [], -1
    for a, b in sorted(spans, key=lambda s: (s[0], -s[1])):  # a mention inside another adds nothing
        if a >= end:
            kept.append([a, b])
            end = b
    return {"key": key, "label": label, "value": value, "spans": kept}


def facts(record, evidence, note):
    """The panel as sections of rows, mirroring what the screen shows, each with its spans."""
    f = record.get("flags") or {}
    late = lambda h: f" at {_num(h)} h" if h else ""  # noqa: E731
    quotes = {}
    for item in evidence or []:
        quotes.setdefault(item.get("field") or "", []).append(item.get("quote") or "")
    by_quote = lambda label: sorted({s for q in quotes.get(label, []) for s in all_spans(q, note)})  # noqa: E731

    reasons = [r for r in record.get("admission_reasons") or []]
    symptoms = list(reasons)
    if f.get("chest_text") and "Chest pain" not in symptoms:
        symptoms.append("Chest pain")
    if f.get("pain_radiating"):
        symptoms.append("Pain that spreads")
    if f.get("exertional"):
        symptoms.append("Chest pain on exertion")
    if not f.get("chest_text"):
        symptoms.append("No chest pain")
    line = quotes and next((q for q in quotes.get(", ".join(reasons), [])), None)  # the note's reason-for-admission line
    symptom_spans = lambda s: sorted(set(all_spans(s, note)) | (set(all_spans(line, note)) if line and s in reasons else set()))  # noqa: E731

    vitals = record.get("vitals") or []
    latest = lambda t: ([v for v in vitals if v["type"] == t] or [None])[-1]  # noqa: E731
    hr, rr, temp = latest("hr"), latest("respiratory_rate"), latest("temperature")
    sbp, dbp = latest("sbp"), latest("dbp")
    bp_row = dbp and sbp and (_row("Blood pressure", f"{_num(sbp['value'])}/{_num(dbp['value'])} mmHg",
                                   sorted(set(all_spans(f"{_num(sbp['value'])}/{_num(dbp['value'])}", note))
                                          | set(_line_spans(r"blood pressure", sbp["value"], note))), note, "v-bp"))

    ecg = record.get("ecg") or {}
    ecg_findings = []
    if ecg.get("st_segment") and ecg["st_segment"] != "Normal":
        ecg_findings.append(f"ST {ecg['st_segment'].lower()}")
    if ecg.get("t_wave") and ecg["t_wave"] != "Normal":
        ecg_findings.append("Inverted T waves" if ecg["t_wave"] == "Inverted" else f"{ecg['t_wave']} T waves")
    if ecg.get("q_wave") == "Pathological":
        ecg_findings.append("Pathological Q waves")

    labs = sorted(record.get("labs") or [], key=lambda l: (l["test"] != "troponin", l["hours"]))
    vital_rows = [_row(NAMES[v["type"]], f"{_num(v['value'])} {'°C' if v['type'] == 'temperature' else '/min'}",
                       _line_spans(VITAL_WORDS[v["type"]], v["value"], note), note, f"v-{v['type']}")
                  for v in (hr, rr, temp) if v]
    if bp_row:
        vital_rows.append(bp_row)
    sections = [
        ("Symptoms", [_row(s, "", symptom_spans(s), note, f"s{i}") for i, s in enumerate(symptoms)]),
        ("History", [_row(h, "", sorted(by_quote(h)), note, f"h{i}") for i, h in
                     enumerate(list(record.get("comorbidities") or []) + [v for k, v in
                     (("own_cad_history", "Coronary disease"), ("dyslipidemia", "High cholesterol"),
                      ("family_history", "Family history of heart disease")) if f.get(k)])]),
        ("ECG", [_row(x, "", [], note, f"e{i}") for i, x in
                 enumerate(ecg_findings or (["Normal"] if ecg else ["Not done"]))]),
        ("Bloods", [_row(NAMES.get(l["test"], l["test"]), f"{_num(l['value'])} {_unit(UNIT.get(l['test'], ''))}{late(l['hours'])}",
                     _line_spans(LAB_WORDS.get(l["test"], r"\b\B"), l["value"], note), note, f"b{i}") for i, l in enumerate(labs)]),
        ("Vital signs", vital_rows),
    ]
    return [{"name": name, "rows": rows} for name, rows in sections if rows]
