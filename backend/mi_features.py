"""Shared feature engineering and model wrapper for the heart attack (MI) model.

Training and the API both go through record_to_features(), so the two can never
compute features differently. Keep this file identical to the one the model was
trained with: the saved model needs it to load.

A patient record is a plain dict:
{
  "age": 64, "sex": "M",
  "comorbidities": ["Diabetes", ...],            # dataset vocabulary
  "admission_reasons": ["Shortness of breath", ...],
  "complaint_text": "free text ...",             # optional
  "flags": {"dyslipidemia": true, ...},          # optional, overrides flags read from the text
  "labs":   [{"test": "troponin", "value": 185, "hours": 0.5}, ...],
  "vitals": [{"type": "hr", "value": 98, "hours": 0.2}, ...],
  "ecg": {"rhythm": "Normal sinus", "st_segment": "Normal", "t_wave": "Inverted",
          "q_wave": "Pathological", "affected_region": null, "conduction_abnormality": null}
}
Lab tests: troponin, creatinine, glucose, haemoglobin, potassium, sodium, urea, wbc.
Vital types: hr, sbp, dbp, respiratory_rate, temperature.
"""
import math
import re

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

LAB_TESTS = ["troponin", "creatinine", "glucose", "haemoglobin", "potassium", "sodium", "urea", "wbc"]
VITAL_TYPES = ["hr", "sbp", "dbp", "respiratory_rate", "temperature"]
TEXT_FLAGS = ["chest_text", "sob_text", "sweat_text", "pain_radiating", "exertional", "own_cad_history",
              "dyslipidemia", "family_history", "no_complaint_recorded"]
CAD = r"coronary artery disease|ischemic heart disease|\bcad\b|\bihd\b"
# sex-specific 99th-percentile cut-offs commonly used for high-sensitivity troponin I (ng/L)
TROP_URL = {"F": 16.0, "M": 34.0}
LOG_COLS = {"trop_first", "trop_peak", "creatinine", "glucose", "trop_peak_over_url", "trop_first_over_url",
            "trop_delta_abs", "urea", "wbc"}


def slug(s):
    return re.sub(r"\W+", "_", str(s)).strip("_").lower()


def text_flags(text):
    t = (text or "").lower()
    sents = re.split(r"(?<=\.)\s+", t)
    return {
        "chest_text": "chest" in t,
        "sob_text": bool(re.search(r"\bsob\b|breathless|shortness of breath", t)),
        "sweat_text": bool(re.search(r"sweat|perspir|diaphor", t)),
        "pain_radiating": "radiat" in t,
        "exertional": "exertion" in t,
        "own_cad_history": any(re.search(CAD, s) and "family" not in s for s in sents),
        "dyslipidemia": bool(re.search(r"dyslipid|lipid disorder", t)),
        "family_history": "family" in t,
        "no_complaint_recorded": "no specific" in t,
    }


def egfr_ckd_epi_2021(creatinine_umol, age, female):
    """CKD-EPI 2021 (race-free) eGFR, mL/min/1.73m2."""
    if creatinine_umol is None or not np.isfinite(creatinine_umol) or creatinine_umol <= 0:
        return np.nan
    scr = creatinine_umol / 88.4
    k, a = (0.7, -0.241) if female else (0.9, -0.302)
    return 142 * min(scr / k, 1) ** a * max(scr / k, 1) ** -1.2 * 0.9938 ** age * (1.012 if female else 1.0)


def _sorted(items):
    return sorted(items or [], key=lambda d: (d.get("hours") is None, d.get("hours") if d.get("hours") is not None else 0.0))


def record_to_features(rec, cm_vocab, ar_vocab):
    nan = np.nan
    female = str(rec.get("sex", "")).strip().upper().startswith("F")
    age = float(rec["age"])
    cms = set(rec.get("comorbidities") or [])
    ars = set(rec.get("admission_reasons") or [])
    flags = text_flags(rec.get("complaint_text"))
    flags.update({k: bool(v) for k, v in (rec.get("flags") or {}).items() if k in TEXT_FLAGS})

    labs = _sorted(rec.get("labs"))
    first = {t: nan for t in LAB_TESTS}
    for l in labs:
        if l["test"] in first and not np.isfinite(first[l["test"]]):
            first[l["test"]] = float(l["value"])
    trop = [l for l in labs if l["test"] == "troponin"]
    if trop:
        vals = [float(l["value"]) for l in trop]
        t_first, t_last, t_max, t_min = vals[0], vals[-1], max(vals), min(vals)
        h0, h1 = trop[0].get("hours"), trop[-1].get("hours")
        span = (h1 - h0) if (h0 is not None and h1 is not None and h1 - h0 > 0) else nan
    else:
        t_first = t_last = t_max = t_min = span = nan

    vit = _sorted(rec.get("vitals"))
    v_first = {t: nan for t in VITAL_TYPES}
    temp_max = nan
    for v in vit:
        if v["type"] in v_first and not np.isfinite(v_first[v["type"]]):
            v_first[v["type"]] = float(v["value"])
        if v["type"] == "temperature":
            temp_max = float(v["value"]) if not np.isfinite(temp_max) else max(temp_max, float(v["value"]))

    ecg = rec.get("ecg") or None
    has_ecg = 1.0 if ecg else 0.0
    ecg = ecg or {}
    st = ecg.get("st_segment")
    f = {}
    f["age"] = age
    f["male"] = 0.0 if female else 1.0
    f["trop_first"] = t_first
    f["trop_peak"] = t_max
    f["trop_rise_rel"] = (t_max - t_min) / t_min if trop and t_min > 0 else (nan if not trop else 0.0)
    f["has_ecg"] = has_ecg
    f["st_elevation"] = float(st == "Elevation")
    f["st_depression"] = float(st == "Depression")
    f["t_inverted"] = float(ecg.get("t_wave") == "Inverted")
    f["q_pathological"] = float(ecg.get("q_wave") == "Pathological")
    f["ecg_region_named"] = float(bool(ecg.get("affected_region")))
    f["chest"] = float("Chest discomfort" in ars or flags["chest_text"])
    f["short_of_breath"] = float("Shortness of breath" in ars or flags["sob_text"])
    f["sweating"] = float("Sweating" in ars or flags["sweat_text"])
    for k in ["pain_radiating", "exertional", "own_cad_history", "dyslipidemia", "family_history", "no_complaint_recorded"]:
        f[k] = float(flags[k])
    f["ckd"] = float("Chronic kidney disease" in cms)
    f["diabetes"] = float("Diabetes" in cms)
    f["heart_failure"] = float("Congestive heart failure" in cms)
    for t in ["creatinine", "glucose", "urea", "wbc", "haemoglobin", "potassium", "sodium"]:
        f[t] = first[t]
    f["heart_rate"], f["systolic_bp"] = v_first["hr"], v_first["sbp"]
    f["temperature_max"] = temp_max
    f["leg_swelling"] = float("Leg swelling" in ars)
    f["vomiting"] = float("Vomiting" in ars)

    url = TROP_URL["F" if female else "M"]
    f["trop_peak_over_url"] = t_max / url
    f["trop_first_over_url"] = t_first / url
    f["trop_above_url"] = float(t_max > url) if trop else nan
    f["trop_delta_abs"] = t_max - t_min
    f["trop_last_minus_first"] = t_last - t_first
    f["trop_log2_rate_per_h"] = math.log2(t_last / t_first) / span if (trop and np.isfinite(span) and t_first > 0) else nan
    f["egfr"] = egfr_ckd_epi_2021(first["creatinine"], age, female)
    lt = math.log1p(t_max) if trop else nan
    f["log_trop_x_ckd"] = lt * f["ckd"]
    f["log_trop_x_low_egfr"] = lt * float(np.isfinite(f["egfr"]) and f["egfr"] < 60)
    f["log_trop_x_st_change"] = lt * min(f["st_elevation"] + f["st_depression"], 1.0)
    f["log_trop_x_t_or_q"] = lt * float(f["t_inverted"] + f["q_pathological"] > 0)
    f["shock_index"] = v_first["hr"] / v_first["sbp"] if v_first["sbp"] else nan
    f["pulse_pressure"] = v_first["sbp"] - v_first["dbp"]
    f["resp_rate"] = v_first["respiratory_rate"]
    f["symptom_count"] = float(len(ars))
    f["comorbidity_count"] = float(len(cms))
    f["typical_chest_score"] = f["chest"] + f["pain_radiating"] + f["exertional"] + f["sweating"]
    for c in cm_vocab:
        f["cm_" + slug(c)] = float(c in cms)
    for c in ar_vocab:
        f["ar_" + slug(c)] = float(c in ars)
    return f


def records_to_frame(records, cm_vocab, ar_vocab, index=None):
    return pd.DataFrame([record_to_features(r, cm_vocab, ar_vocab) for r in records], index=index)


def unknown_terms(rec, cm_vocab, ar_vocab):
    """Names in a record that the model does not recognise (would be silently ignored)."""
    return {"comorbidities": sorted(set(rec.get("comorbidities") or []) - set(cm_vocab)),
            "admission_reasons": sorted(set(rec.get("admission_reasons") or []) - set(ar_vocab)),
            "labs": sorted({l["test"] for l in rec.get("labs") or []} - set(LAB_TESTS)),
            "vitals": sorted({v["type"] for v in rec.get("vitals") or []} - set(VITAL_TYPES))}


def tables_to_records(T):
    """Dataset tables (dict of DataFrames for one split) -> {encounter_num: record}."""
    enc = T["encounters"].set_index("encounter_num")
    if "sex" not in enc.columns and "gender" in enc.columns:  # older copies of the dataset used "gender"
        enc = enc.rename(columns={"gender": "sex"})
    t0 = pd.to_datetime(enc.presentation_time)

    def hrs(df, col):
        return (pd.to_datetime(df[col]) - df.encounter_num.map(t0)).dt.total_seconds() / 3600

    labs = T["labs"].copy()
    labs["hours"] = hrs(labs, "collection_time")
    labs["test"] = labs.test_name.replace({"High-sensitivity troponin I": "troponin"})
    vit = T["vitals"].copy()
    vit["hours"] = hrs(vit, "measurement_time")
    recs = {e: {"age": float(r.age), "sex": r.sex, "comorbidities": [], "admission_reasons": [], "labs": [], "vitals": [],
                "ecg": None, "complaint_text": None} for e, r in enc.iterrows()}
    for e, c in zip(T["comorbidities"].encounter_num, T["comorbidities"].comorbidity):
        recs[e]["comorbidities"].append(c)
    for e, c in zip(T["admission_reasons"].encounter_num, T["admission_reasons"].admission_reason):
        recs[e]["admission_reasons"].append(c)
    for e, t, v, h in zip(labs.encounter_num, labs.test, labs.value, labs.hours):
        recs[e]["labs"].append({"test": t, "value": float(v), "hours": float(h)})
    for e, t, v, h in zip(vit.encounter_num, vit.vital_type, vit.value, vit.hours):
        recs[e]["vitals"].append({"type": t, "value": float(v), "hours": float(h)})
    for e, txt in zip(T["presenting_complaint"].encounter_num, T["presenting_complaint"].complaint_text):
        recs[e]["complaint_text"] = txt
    cols = ["rhythm", "st_segment", "t_wave", "q_wave", "affected_region", "conduction_abnormality"]
    for row in T["ecg"].itertuples(index=False):
        d = {c: getattr(row, c) for c in cols}
        recs[row.encounter_num]["ecg"] = {c: (None if (isinstance(v, float) and math.isnan(v)) else v) for c, v in d.items()}
    return recs


class LogPrep(BaseEstimator, TransformerMixin):
    """Missing-value flags (fixed at fit time) plus log transforms for skewed lab values."""

    def fit(self, X, y=None):
        self.columns_ = list(X.columns)
        self.missing_cols_ = [c for c in X.columns if X[c].isna().any()]
        return self

    def transform(self, X):
        d = X[self.columns_].copy()
        for c in self.missing_cols_:
            d[c + "_missing"] = d[c].isna().astype(float)
        for c in d.columns:
            if c in LOG_COLS:
                d[c] = np.log1p(d[c].clip(lower=0))
        if "trop_rise_rel" in d:
            d["trop_rise_rel"] = np.log1p(d["trop_rise_rel"])
        if "trop_last_minus_first" in d:
            d["trop_last_minus_first"] = np.sign(d["trop_last_minus_first"]) * np.log1p(d["trop_last_minus_first"].abs())
        return d


def make_logistic():
    return make_pipeline(LogPrep(), SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.3, max_iter=5000))


def make_ebm(n_jobs=-1):
    from interpret.glassbox import ExplainableBoostingClassifier
    return ExplainableBoostingClassifier(interactions=10, outer_bags=8, random_state=0, n_jobs=n_jobs)


class MIBlend:
    """Average of a regularised logistic regression and an explainable boosting machine."""

    def __init__(self, features, cm_vocab, ar_vocab):
        self.features, self.cm_vocab, self.ar_vocab = list(features), list(cm_vocab), list(ar_vocab)
        self.meta = {}

    def fit(self, X, y):
        X = X[self.features]
        self.logistic_ = make_logistic().fit(X, y)
        self.ebm_ = make_ebm().fit(X, y)
        return self

    def predict_components(self, X):
        X = X[self.features]
        return self.logistic_.predict_proba(X)[:, 1], self.ebm_.predict_proba(X)[:, 1]

    def predict_proba(self, X):
        a, b = self.predict_components(X)
        p = (a + b) / 2
        return np.column_stack([1 - p, p])

    def frame(self, records):
        return records_to_frame(records, self.cm_vocab, self.ar_vocab)[self.features]

    def ebm_contributions(self, X_row):
        """Exact additive contributions (log-odds) of each EBM term for one patient."""
        scores = self.ebm_.eval_terms(X_row[self.features])[0]
        return dict(zip(self.ebm_.term_names_, map(float, scores)))
