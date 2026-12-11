"""How sure the model is about each contribution.

The explainable boosting half of the model is an average of 8 sub-models trained on
different samples of the data. We re-read each one for this patient: how many agree on the
direction of a factor, and how far apart they are. Nothing here changes the prediction.
Contributions come from the boosting model only; the risk figure is its average with the
logistic model.
"""
import copy
import itertools
import math

import numpy as np
import risk  # the team's backend, already on the path

EBM = risk.model.ebm_
BAGS = len(EBM.bagged_intercept_)


def _view(scores):
    """The same model with different term scores, so eval_terms() reads those for this patient."""
    other = copy.copy(EBM)
    other.term_scores_ = scores
    return other


_BAG_VIEWS = [_view([term[b] for term in EBM.bagged_scores_]) for b in range(BAGS)]


def _confidence(points, agree, sd):
    if agree == BAGS and sd <= abs(points) / 2:
        return "High"
    return "Moderate" if agree >= BAGS - 1 else "Low"


def explain(record, top_n=10):
    X = risk.model.frame([record])
    row = X.iloc[0]
    names = list(EBM.term_names_)
    mean = EBM.eval_terms(X[risk.model.features])[0]
    per_bag = np.array([v.eval_terms(X[risk.model.features])[0] for v in _BAG_VIEWS])

    rows = []
    for i in np.argsort(-np.abs(mean))[:top_n]:
        parts = names[i].split(" & ")
        values = [row.get(p) for p in parts]
        recorded = not any(v is None or (isinstance(v, float) and math.isnan(v)) for v in values)
        if "has_ecg" in parts and row.get("has_ecg") == 0:
            recorded = False
        points = float(mean[i])
        agree = int(np.sum(np.sign(per_bag[:, i]) == np.sign(points)))
        sd = float(per_bag[:, i].std())
        rows.append({"factor": names[i], "label": risk.label(names[i]), "points": round(points, 3),
                     "low": round(float(per_bag[:, i].min()), 3), "high": round(float(per_bag[:, i].max()), 3),
                     "agree": agree, "bags": BAGS, "confidence": _confidence(points, agree, sd),
                     "recorded": recorded,
                     "value": round(float(values[0]), 2) if recorded and len(values) == 1 else None})

    logistic, ebm = (float(a[0]) for a in risk.model.predict_components(X))
    totals = per_bag.sum(axis=1) + np.asarray(EBM.bagged_intercept_)
    blends = (logistic + 1 / (1 + np.exp(-totals))) / 2
    return {"contributions": rows,
            "range": {"low": round(float(blends.min()), 4), "high": round(float(blends.max()), 4)},
            "components": {"logistic": round(logistic, 4), "ebm": round(ebm, 4)},
            "thresholds": risk.THRESHOLDS, "groups": groups(record, names, mean)}


# ---- the same factors, gathered into groups a doctor would recognise ----
_HISTORY = {"own_cad_history", "dyslipidemia", "family_history", "ckd", "diabetes", "heart_failure", "comorbidity_count"}
_HISTORY_FLAGS = {"own_cad_history", "dyslipidemia", "family_history"}
_BLOODS = {"creatinine", "glucose", "urea", "wbc", "haemoglobin", "potassium", "sodium", "egfr"}
_VITALS = {"heart_rate", "systolic_bp", "temperature_max", "shock_index", "pulse_pressure", "resp_rate"}
_ECG = {"has_ecg", "st_elevation", "st_depression", "t_inverted", "q_pathological", "ecg_region_named"}
GROUPS = [("troponin", "Troponin"), ("ecg", "ECG"), ("symptoms", "Symptoms"), ("history", "Medical history"), ("bloods", "Other blood tests"), ("vitals", "Vital signs")]


_SAME = {"Kidney disease": "Chronic kidney disease", "Heart failure": "Congestive heart failure"}


def _group(term):
    parts = [p.removesuffix("_missing") for p in term.split(" & ")]
    if any("trop" in p for p in parts):
        return "troponin"
    for p in parts:
        if p in _ECG:
            return "ecg"
        if p in _BLOODS:
            return "bloods"
        if p in _VITALS:
            return "vitals"
        if p in _HISTORY or p.startswith("cm_"):
            return "history"
        if p not in ("age", "male"):
            return "symptoms"
    return "who"


def _without(record, gone):
    """The record as if we had never collected these groups."""
    r = copy.deepcopy(record)
    if "troponin" in gone:
        r["labs"] = [l for l in r["labs"] if l["test"] != "troponin"]
    if "bloods" in gone:
        r["labs"] = [l for l in r["labs"] if l["test"] == "troponin"]
    if "troponin" in gone and "bloods" in gone:
        r["labs"] = []
    if "ecg" in gone:
        r["ecg"] = None
    if "vitals" in gone:
        r["vitals"] = []
    flags = r.get("flags") or {}
    if "symptoms" in gone:
        r["admission_reasons"], flags = [], {k: v for k, v in flags.items() if k in _HISTORY_FLAGS}
    if "history" in gone:
        r["comorbidities"], flags = [], {k: v for k, v in flags.items() if k not in _HISTORY_FLAGS}
    r["flags"] = flags
    return r


def groups(record, names, points):
    """Each group's factors, and the risk without any combination of groups. Every number is a real prediction."""
    out = []
    for key, name in GROUPS:
        mine = sorted(((float(p), n) for p, n in zip(points, names) if _group(n) == key), key=lambda t: -abs(t[0]))
        totals = {}
        for p, n in mine:  # the model holds some facts twice, such as sweating in the note and as the reason for coming in
            label = _SAME.get(risk.label(n), risk.label(n))
            totals[label] = totals.get(label, 0) + p
        out.append({"key": key, "name": name, "points": round(sum(p for p, _ in mine), 3),
                    "factors": [{"label": k, "points": round(p, 3)} for k, p in sorted(totals.items(), key=lambda t: -abs(t[1]))[:5] if abs(p) >= 0.05]})
    keys = [k for k, _ in GROUPS]
    combos = [c for n in range(len(keys) + 1) for c in itertools.combinations(keys, n)]
    a, b = risk.model.predict_components(risk.model.frame([_without(record, c) for c in combos]))
    return {"groups": out, "without": {",".join(sorted(c)): round(float(p), 4) for c, p in zip(combos, (a + b) / 2)}}
