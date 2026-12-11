"""Heart attack backend.

    uvicorn main:app --port 8001          (from this folder)

Interactive docs: http://localhost:8001/docs
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))  # the saved model needs mi_features to be importable

import copy  # noqa: E402
import itertools  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import threading  # noqa: E402
from typing import Literal  # noqa: E402

from fastapi import BackgroundTasks, FastAPI, HTTPException, Request  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from pydantic import BaseModel, Field, model_validator  # noqa: E402

import clinical  # noqa: E402
import diagnostic_timeout  # noqa: E402
import fit  # noqa: E402
import med_suggestions  # noqa: E402
import llm  # noqa: E402
import reading  # noqa: E402
import risk  # noqa: E402
from to_api import clean  # noqa: E402

app = FastAPI(title="Heart attack backend", version="0.1.0",
              description="Reads a hospital note, estimates heart attack risk, and watches whether what the doctor wrote still holds as results arrive.")
app.add_middleware(CORSMiddleware, allow_origin_regex=r"https?://(localhost|127\.0\.0\.1)(:\d+)?", allow_methods=["*"], allow_headers=["*"])


@app.exception_handler(llm.LLMError)
def llm_failed(_: Request, e: llm.LLMError):
    return JSONResponse(status_code=503, content={"detail": str(e)})


# ---- shapes ----
Test = Literal["troponin", "creatinine", "glucose", "haemoglobin", "potassium", "sodium", "urea", "wbc"]
VitalType = Literal["hr", "sbp", "dbp", "respiratory_rate", "temperature"]


class Lab(BaseModel):
    test: Test
    value: float
    hours: float = Field(0, description="hours since the first blood sample")
    unit: str | None = Field(None, description="leave empty if already in the model's unit (troponin ng/L, creatinine umol/L, others SI)")


class Vital(BaseModel):
    type: VitalType
    value: float
    hours: float = 0
    unit: str | None = None


class ECG(BaseModel):
    st_segment: Literal["Normal", "Elevation", "Depression"] | None = None
    t_wave: Literal["Normal", "Inverted", "Peaked", "Nonspecific abnormality"] | None = None
    q_wave: Literal["Normal", "Pathological"] | None = None
    affected_region: Literal["Anterior", "Inferior", "Lateral", "Diffuse"] | None = None
    rhythm: str | None = None
    conduction_abnormality: str | None = None


class Patient(BaseModel):
    age: float = Field(..., ge=18, le=120)
    sex: Literal["M", "F"]
    comorbidities: list[str] = []
    admission_reasons: list[str] = Field([], max_length=2, description="the 1 or 2 main reasons; the model never saw more")
    flags: dict[str, bool] = {}
    labs: list[Lab] = []
    vitals: list[Vital] = []
    ecg: ECG | None = None
    complaint_text: None = None

    def record(self):
        r = self.model_dump()
        r["labs"] = _clean_or_422(r["labs"], "test")
        r["vitals"] = _clean_or_422(r["vitals"], "type")
        return r


class Note(BaseModel):
    note: str = Field(..., min_length=20, max_length=30000)


class WhatIf(BaseModel):
    base: Patient
    variant: Patient


class NewCase(BaseModel):
    label: str = Field("Patient", max_length=80)
    note: str | None = Field(None, min_length=20, max_length=30000, description="admission note, read by the LLM")
    patient: Patient | None = Field(None, description="or an already structured record, which skips the LLM")

    @model_validator(mode="after")
    def one_of(self):
        if (self.note is None) == (self.patient is None):
            raise ValueError("Send either note or patient, not both")
        return self


class DoctorNote(BaseModel):
    text: str = Field(..., min_length=5, max_length=10000)
    author: str = Field("Doctor", max_length=80)
    hours: float | None = Field(None, ge=0, description="hours since arrival; defaults to the latest time in the case")


class Results(BaseModel):
    hours: float = Field(..., ge=0, description="when these came in. Send hours alone to just move time forward.")
    labs: list[Lab] = Field([], description="each lab's own hours is ignored; the time above is used")
    vitals: list[Vital] = []
    ecg: ECG | None = None


class Decision(BaseModel):
    decision: Literal["stand_by", "revise"]
    reason: str = Field("", max_length=2000)


def _clean_or_422(items, key):
    good, problems = clean(items, key)
    if problems:
        raise HTTPException(422, detail=problems)
    return good


# ---- cases, kept in memory: they disappear when the server restarts ----
CASES: dict[str, dict] = {}
LOCK = threading.RLock()
_case_ids, _watch_ids = itertools.count(1), itertools.count(1)
# When an alert fires, run a Diagnostic Timeout on it automatically. Set AUTO_TIMEOUT=0 to turn this off.
AUTO_TIMEOUT = os.environ.get("AUTO_TIMEOUT", "1") != "0"


def _get(case_id):
    if case_id not in CASES:
        raise HTTPException(404, detail="No such case")
    return CASES[case_id]


def _rescore(case, event):
    s = risk.score(case["record"])
    case["risk"] = s
    case["risk_history"].append({"hours": case["now"], "event": event, "probability": s["probability"], "tier": s["tier"]})


def _recheck(case):
    """Re-check every watch. If any that matter have just failed, raise one alert covering them all."""
    failed = []
    for w in case["watches"]:
        if w["decision"]:  # already dealt with
            continue
        status, fact = clinical.check_watch(w, case["record"], case["now"])
        newly = status in ("broken", "overdue") and status != w["status"]
        w["status"], w["fact"] = status, fact
        if newly and (w["at_stake"] or {}).get("matters"):
            failed.append(w)
    if not failed:
        return None
    alert = {"hours": case["now"], "facts": list(dict.fromkeys(w["fact"] for w in failed)),
             "sentences": [{"watch_id": w["id"], "quote": w["quote"], "author": w["author"], "written_at": w["hours"]} for w in failed]}
    case["alerts"].append(alert)
    return alert


def _timeout_for_alert(case, alert):
    """Run a Diagnostic Timeout for a new alert and attach it. The agents take ~20 s, so they run on a copy
    of the case outside the lock, letting other requests through. If Cohere fails, the alert still goes out."""
    if not alert or not AUTO_TIMEOUT:
        return
    with LOCK:
        snapshot = copy.deepcopy(case)
    try:
        result = diagnostic_timeout.run(snapshot)
    except llm.LLMError as e:
        result = {"label": diagnostic_timeout.LABEL, "error": str(e)}
    with LOCK:
        alert["diagnostic_timeout"] = result
        if "error" not in result:
            case["timeouts"].append(result)


def _load_findings(case, note):
    try:
        found = reading.read_findings(note)
    except llm.LLMError:  # useful, but not worth failing the case over
        found = []
    with LOCK:
        case["findings"] = found


def _load_abnormal(case):
    """Read the note's abnormal findings early, so they are ready by the time the doctor writes something."""
    try:
        found = fit.read_findings(case["note"] or "")
    except llm.LLMError:
        return
    with LOCK:
        case["abnormal"] = found


def _load_fit(case, wanted):
    """Work out what each diagnosis would explain. Slow, so it runs after the doctor's note is saved."""
    with LOCK:
        note, found, record = case["note"] or "", case.get("abnormal"), copy.deepcopy(case["record"])
        quotes = copy.deepcopy(case["findings"])  # already read, unless it is still loading
        doctor = "\n\n".join(f"[At {d['hours']:g} h]\n{d['text']}" for d in case["doctor_notes"]) or case.get("draft") or ""
        about = (case["doctor_notes"][-1]["text"] if case["doctor_notes"] else doctor).strip()
    try:
        work = fit.work_out(note, doctor, found, record, quotes)
    except llm.LLMError as e:
        work = {"error": str(e)}
    with LOCK:
        if case["fit_wanted"] == wanted:  # a newer note has not been saved meanwhile
            case["fit"], case["fit_about"] = work, about


def _fit_view(case):
    """null until the doctor writes something; then loading, error or ready."""
    if not case["fit_wanted"]:
        return None
    work = case["fit"]
    if work is None:
        return {"status": "loading"}
    if "error" in work:
        return {"status": "error", "error": work["error"]}
    return {"status": "ready", **fit.show(work, case["record"], case["note"])}


def _view(case):
    out = copy.deepcopy({k: v for k, v in case.items() if k not in ("record", "fit", "fit_wanted", "fit_about", "abnormal")})
    out["fit"] = _fit_view(case)
    out["record"] = copy.deepcopy(case["record"])
    out["injury_or_attack"] = clinical.injury_or_attack(case["record"])
    out["build_up"] = risk.build_up(case["record"])
    out["troponin"] = clinical.troponin_chart(case["record"])
    return out


@app.get("/health")
def health():
    return {"status": "ok", "model": risk.MODEL_PATH.name, "llm": llm.MODEL, "llm_key": bool(llm.api_key()), "cases": len(CASES)}


@app.get("/model/info")
def model_info():
    return risk.info()


@app.post("/read")
def read(body: Note):
    """Note -> patient record and findings, without scoring it. Waits for both."""
    return {**reading.read_note(body.note), "findings": reading.read_findings(body.note)}


@app.post("/predict")
def predict(patient: Patient):
    """Risk for one structured patient."""
    r = patient.record()
    return {**risk.score(r), "build_up": risk.build_up(r), "injury_or_attack": clinical.injury_or_attack(r),
            "troponin": clinical.troponin_chart(r), "model_inputs": risk.features(r)}


@app.post("/what_if")
def what_if(body: WhatIf):
    a, b = risk.score(body.base.record()), risk.score(body.variant.record())
    return {"base": a, "variant": b, "change": round(b["probability"] - a["probability"], 4)}


@app.post("/cases", status_code=201)
def create_case(body: NewCase, later: BackgroundTasks):
    """Start following a patient, from a note or a structured record.
    `findings` is null while it loads in the background; get the case again to see it."""
    if body.note is not None:
        got = {**reading.read_note(body.note), "findings": None}  # slow, so done outside the lock
    else:
        got = {"record": body.patient.record(), "evidence": [], "problems": [], "findings": []}
    record = got.pop("record")
    case = {"id": f"c{next(_case_ids)}", "label": body.label,
            "now": max([0] + [x["hours"] or 0 for x in record["labs"] + record["vitals"]]),
            "record": record, "note": body.note, **got, "risk": None, "risk_history": [], "doctor_notes": [], "watches": [], "alerts": [],
            "timeouts": [], "fit": None, "fit_wanted": 0, "medications": None}
    _rescore(case, "Arrival")
    with LOCK:
        CASES[case["id"]] = case
        if body.note is not None:
            later.add_task(_load_findings, case, body.note)
            later.add_task(_load_abnormal, case)
        return _view(case)


@app.get("/cases")
def list_cases():
    """The ward list: patients with something unresolved first, then by risk."""
    with LOCK:
        rows = [{"id": c["id"], "label": c["label"], "now": c["now"], "probability": c["risk"]["probability"], "tier": c["risk"]["tier"],
                 "stage": clinical.injury_or_attack(c["record"])["stage"],
                 "unresolved": sum(w["status"] in ("broken", "overdue") and not w["decision"] and bool((w["at_stake"] or {}).get("matters")) for w in c["watches"])}
                for c in CASES.values()]
    return sorted(rows, key=lambda r: (-r["unresolved"], -r["probability"]))


@app.get("/cases/{case_id}")
def get_case(case_id: str):
    with LOCK:
        return _view(_get(case_id))


@app.delete("/cases/{case_id}", status_code=204)
def delete_case(case_id: str):
    with LOCK:
        _get(case_id)
        del CASES[case_id]


@app.post("/cases/{case_id}/doctor_notes")
def add_doctor_note(case_id: str, body: DoctorNote, later: BackgroundTasks):
    """The doctor writes as usual. We find what their reasoning depends on and watch it, silently."""
    with LOCK:
        _get(case_id)
    found = reading.find_assumptions(body.text)
    with LOCK:
        case = _get(case_id)
        hours = case["now"] if body.hours is None else body.hours
        case["now"] = max(case["now"], hours)
        case["doctor_notes"].append({"text": body.text, "author": body.author, "hours": hours})
        for a in found:
            if a["check"] == "ecg_not_ischemic" and re.search(r"invert|inversion|q[- ]?wave|st[- ]depression", a["quote"], re.I):
                continue  # they are describing the ECG's changes, not relying on it being clear
            start, end = reading.locate(a["quote"], body.text) or (None, None)
            case["watches"].append({"id": f"w{next(_watch_ids)}", "quote": a["quote"], "check": a["check"], "due_hours": a["due_hours"],
                                    "note": len(case["doctor_notes"]) - 1, "start": start, "end": end,  # where to highlight it
                                    "author": body.author, "hours": hours, "status": "waiting", "fact": "", "decision": None,
                                    "at_stake": clinical.what_is_at_stake(case["record"], a["check"])})
        if case["fit"] is None or case.get("fit_about") != body.text.strip():  # not already worked out from the draft
            case["fit"], case["fit_wanted"] = None, case["fit_wanted"] + 1
            later.add_task(_load_fit, case, case["fit_wanted"])
        alert = _recheck(case)
    _timeout_for_alert(case, alert)
    with LOCK:
        return {"alert": alert, "case": _view(case)}


@app.post("/cases/{case_id}/results")
def add_results(case_id: str, body: Results):
    """New results arrive. `alert` is null unless they break something the doctor wrote."""
    labs = _clean_or_422([{**l.model_dump(), "hours": body.hours} for l in body.labs], "test")
    vitals = _clean_or_422([{**v.model_dump(), "hours": body.hours} for v in body.vitals], "type")
    with LOCK:
        case = _get(case_id)
        case["now"] = max(case["now"], body.hours)
        if labs or vitals or body.ecg:
            r = case["record"]
            r["labs"], r["vitals"] = r["labs"] + labs, r["vitals"] + vitals
            if body.ecg:
                r["ecg"] = {**(r["ecg"] or {}), **body.ecg.model_dump(exclude_none=True)}
            what = [f"{l['test']} {l['value']:g}" for l in labs] + [f"{v['type']} {v['value']:g}" for v in vitals] + (["ECG"] if body.ecg else [])
            _rescore(case, ", ".join(what))
        alert = _recheck(case)
    _timeout_for_alert(case, alert)
    with LOCK:
        return {"alert": alert, "case": _view(case)}


@app.post("/cases/{case_id}/diagnostic_timeout")
def run_diagnostic_timeout(case_id: str):
    """On demand: three agents argue for a heart attack, for the alternatives, and judge.
    Evidence must be quoted from the case; the risk number comes from the model, never the agents."""
    with LOCK:
        snapshot = copy.deepcopy(_get(case_id))
    result = diagnostic_timeout.run(snapshot)  # Cohere failure -> 503 via the LLMError handler
    with LOCK:
        _get(case_id)["timeouts"].append(result)
    return result


@app.post("/cases/{case_id}/medications")
def medication_suggestions(case_id: str):
    """On demand: medication suggestions shaped by this patient's risk factors, each backed by a
    guideline sentence found word for word. No doses, no orders; a draft for the clinician."""
    with LOCK:
        snapshot = copy.deepcopy(_get(case_id))
    result = med_suggestions.suggest(snapshot)  # Cohere failure -> 503 via the LLMError handler
    with LOCK:
        _get(case_id)["medications"] = result
    return result


@app.post("/cases/{case_id}/watches/{watch_id}/decision")
def decide(case_id: str, watch_id: str, body: Decision):
    """The doctor stands by what they wrote, or revises it. Either way it stops being flagged."""
    with LOCK:
        case = _get(case_id)
        w = next((w for w in case["watches"] if w["id"] == watch_id), None)
        if not w:
            raise HTTPException(404, detail="No such watch")
        w["decision"] = {"decision": body.decision, "reason": body.reason, "hours": case["now"]}
        return _view(case)
