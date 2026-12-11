"""The heart attack risk model: loading it and scoring a patient record."""
import math
import os
from pathlib import Path

import joblib
import numpy as np

from mi_features import LAB_TESTS, TEXT_FLAGS, VITAL_TYPES, slug, unknown_terms

MODEL_PATH = Path(os.environ.get("MI_MODEL_PATH", Path(__file__).resolve().parent / "artifacts" / "mi_model.joblib"))
if not MODEL_PATH.exists():
    raise FileNotFoundError(f"Model not found. Put mi_model.joblib in {MODEL_PATH.parent}")
model = joblib.load(MODEL_PATH)
THRESHOLDS = model.meta["thresholds"]
_PCT = np.array(model.meta["risk_percentiles"])


# ---- plain names for the model's inputs, for charts ----
LABELS = {
    "age": "Age", "male": "Being male", "trop_first": "First troponin", "trop_peak": "Highest troponin",
    "trop_rise_rel": "How much troponin rose", "trop_delta_abs": "Size of the troponin rise", "trop_last_minus_first": "Change from first to last troponin",
    "trop_log2_rate_per_h": "How fast troponin is rising", "trop_peak_over_url": "Highest troponin against the limit",
    "trop_first_over_url": "First troponin against the limit", "trop_above_url": "Troponin above the limit",
    "has_ecg": "ECG was done", "st_elevation": "ST elevation", "st_depression": "ST depression", "t_inverted": "Inverted T waves",
    "q_pathological": "Pathological Q waves", "ecg_region_named": "ECG change in a named region", "chest": "Chest pain",
    "short_of_breath": "Breathlessness", "sweating": "Sweating", "pain_radiating": "Pain that spreads", "exertional": "Chest pain on exertion",
    "own_cad_history": "Past coronary disease", "dyslipidemia": "High cholesterol", "family_history": "Family history of heart disease",
    "no_complaint_recorded": "No complaint recorded", "ckd": "Kidney disease", "diabetes": "Diabetes", "heart_failure": "Heart failure",
    "creatinine": "Creatinine", "glucose": "Blood sugar", "urea": "Urea", "wbc": "White blood cells", "haemoglobin": "Haemoglobin",
    "potassium": "Potassium", "sodium": "Sodium", "heart_rate": "Heart rate", "systolic_bp": "Blood pressure", "temperature_max": "Temperature",
    "leg_swelling": "Leg swelling", "vomiting": "Vomiting", "egfr": "Kidney function (eGFR)", "log_trop_x_ckd": "High troponin with kidney disease",
    "log_trop_x_low_egfr": "High troponin with weak kidneys", "log_trop_x_st_change": "High troponin with ST changes",
    "log_trop_x_t_or_q": "High troponin with T or Q wave changes", "shock_index": "Heart rate against blood pressure",
    "pulse_pressure": "Pulse pressure", "resp_rate": "Breathing rate", "symptom_count": "Number of symptoms",
    "comorbidity_count": "Number of conditions", "typical_chest_score": "Typical heart attack symptoms",
    **{"cm_" + slug(c): c for c in model.cm_vocab}, **{"ar_" + slug(c): c for c in model.ar_vocab},
}


def label(term):
    return " with ".join(LABELS.get(t, t) for t in term.split(" & "))


def _tier(p):
    if p < THRESHOLDS["clear_below"]:
        return "clear"
    return "act" if p >= THRESHOLDS["act_at_or_above"] else "observe"


def probability(record):
    a, b = model.predict_components(model.frame([record]))
    return float((a[0] + b[0]) / 2)


def score(record, top_n=8):
    X = model.frame([record])
    a, b = model.predict_components(X)
    p = float((a[0] + b[0]) / 2)
    terms = sorted(model.ebm_contributions(X).items(), key=lambda kv: -abs(kv[1]))[:top_n]
    n_trop = sum(l["test"] == "troponin" for l in record.get("labs") or [])
    missing = []
    if n_trop == 0:
        missing.append("No troponin yet, so this is without the strongest marker")
    elif n_trop == 1:
        missing.append("Only one troponin, so a rise can't be seen yet")
    if not record.get("ecg"):
        missing.append("No ECG")
    return {
        "probability": round(p, 4),
        "components": {"logistic": round(float(a[0]), 4), "ebm": round(float(b[0]), 4)},
        "tier": _tier(p),
        "percentile": int(np.clip(np.searchsorted(_PCT, p, side="right") - 1, 0, 100)),
        "top_factors": [{"factor": k, "label": label(k), "points": round(v, 3), "direction": "raises" if v > 0 else "lowers"} for k, v in terms],
        "missing": missing,
        "unrecognised": {k: v for k, v in unknown_terms(record, model.cm_vocab, model.ar_vocab).items() if v},
    }


_HISTORY_FLAGS = ("own_cad_history", "family_history", "dyslipidemia")


def build_up(record):
    """How the risk got to where it is: start from age and sex, then add one kind of information at a time.
    Each step is a real prediction. No tiers here, because a tier on half the information would mislead."""
    flags, labs = record.get("flags") or {}, record.get("labs") or []
    trop = sorted((l for l in labs if l["test"] == "troponin"), key=lambda l: l["hours"] or 0)
    other = [l for l in labs if l["test"] != "troponin"]
    conditions, reasons, vitals, ecg = record.get("comorbidities") or [], record.get("admission_reasons") or [], record.get("vitals") or [], record.get("ecg")
    history = {f: flags.get(f, False) for f in _HISTORY_FLAGS}
    symptoms = {f: v for f, v in flags.items() if f not in _HISTORY_FLAGS}
    findings = [v for k, v in (ecg or {}).items() if k in ("st_segment", "t_wave", "q_wave") and v not in (None, "Normal")]

    state = {"age": record["age"], "sex": record["sex"], "comorbidities": [], "admission_reasons": [], "flags": {}, "labs": [], "vitals": [], "ecg": None, "complaint_text": None}
    steps = [("Age and sex", f"{record['age']:g}, {'male' if record['sex'] == 'M' else 'female'}", state)]

    def add(name, detail, **new):
        steps.append((name, detail, {**steps[-1][2], **new}))

    if conditions or any(history.values()):
        add("Medical history", ", ".join(conditions + [LABELS[f] for f in _HISTORY_FLAGS if history[f]]), comorbidities=conditions, flags=history)
    if reasons or any(symptoms.values()):
        add("Symptoms", ", ".join(reasons), admission_reasons=reasons, flags={**steps[-1][2]["flags"], **symptoms})
    if vitals or other:
        add("Vitals and blood tests", "", vitals=vitals, labs=other)
    if ecg:
        names = {"Elevation": "ST elevation", "Depression": "ST depression", "Inverted": "Inverted T waves", "Pathological": "Pathological Q waves"}
        add("ECG", ", ".join(names.get(f, f) for f in findings) or "Nothing abnormal", ecg=ecg)
    for i, l in enumerate(trop):
        add("First troponin" if i == 0 else "Repeat troponin", f"{l['value']:g} ng/L at {l['hours'] or 0:g} h", labs=other + trop[:i + 1])

    a, b = model.predict_components(model.frame([s for _, _, s in steps]))
    ps = [float(p) for p in (a + b) / 2]
    return [{"step": name, "detail": detail, "probability": round(p, 4), "change": round(p - ps[i - 1], 4) if i else None,
             "logistic": round(float(a[i]), 4), "ebm": round(float(b[i]), 4)}
            for i, ((name, detail, _), p) in enumerate(zip(steps, ps))]


def info():
    meta = {k: v for k, v in model.meta.items() if k not in ("risk_percentiles", "features")}
    return {"file": MODEL_PATH.name, **meta, "n_features": len(model.features),
            "comorbidities": model.cm_vocab, "admission_reasons": model.ar_vocab,
            "lab_tests": LAB_TESTS, "vital_types": VITAL_TYPES, "flags": TEXT_FLAGS}


def features(record):
    """The numbers the model actually sees, for transparency."""
    row = model.frame([record]).iloc[0]
    return {k: (None if math.isnan(v) else float(v)) for k, v in row.items()}
