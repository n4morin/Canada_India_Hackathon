"""One server for the demo: the team's FastAPI app (../backend/main.py), a few endpoints
the screen needs, and the static UI. Nothing in ../backend is changed.

    .venv\\Scripts\\python.exe server.py      then open http://127.0.0.1:8001
"""
import json
import mimetypes
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent / "backend"
sys.path.insert(0, str(BACKEND))

from fastapi import BackgroundTasks, File, UploadFile  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import documents  # noqa: E402
import explain  # noqa: E402
import llm  # noqa: E402
import main as team  # noqa: E402  the team's backend
import reading  # noqa: E402
import risk  # noqa: E402
from to_api import UNIT  # noqa: E402

app = team.app
LOG = HERE / "data" / "overrides.json"  # data/ is gitignored


def _spans(note, items):
    out = []
    for item in items or []:
        at = reading.locate(item["quote"], note or "")
        if at:
            out.append({"start": at[0], "end": at[1], "label": item.get("field") or item.get("category")})
    return out


@app.get("/board")
def board():
    """One row per patient. The screen decides the order and the colour."""
    with team.LOCK:
        rows = []
        for c in team.CASES.values():
            record = c["record"]
            trop = [l["hours"] or 0 for l in record["labs"] if l["test"] == "troponin"]
            raising = next((f["label"] for f in c["risk"]["top_factors"] if f["points"] > 0), "")
            unresolved = sum(w["status"] in ("broken", "overdue") and not w["decision"]
                             and bool((w["at_stake"] or {}).get("matters")) for w in c["watches"])
            rows.append({"id": c["id"], "label": c["label"], "age": record["age"], "sex": record["sex"],
                         "probability": c["risk"]["probability"], "tier": c["risk"]["tier"], "reason": raising,
                         "has_troponin": bool(trop),
                         "last_troponin_h": max(trop) if trop else None,
                         "unresolved": unresolved,
                         "version": f"{len(c['risk_history'])}.{len(c['watches'])}.{unresolved}.{c['findings'] is not None}"})
        return rows


@app.get("/ui/options")
def options():
    return {"conditions": risk.model.cm_vocab, "reasons": reading.REASONS, "units": UNIT,
            "llm_key": bool(llm.api_key())}


@app.post("/explain")
def explain_patient(patient: team.Patient):
    return explain.explain(patient.record())


@app.get("/cases/{case_id}/explain")
def explain_case(case_id: str):
    with team.LOCK:
        record = team._get(case_id)["record"]
        return explain.explain(record)


@app.post("/documents/text")
def document_text(files: list[UploadFile] = File(...)):
    return [documents.parse(f.filename or "file", f.file.read(documents.MAX_BYTES + 1)) for f in files]


@app.post("/read_note")
def read_note(body: team.Note):
    """Note -> proposed record for the doctor to check. Nothing is scored yet."""
    got = reading.read_note(body.note)
    return {**got, "spans": _spans(body.note, got["evidence"])}


class Confirmed(BaseModel):
    label: str = Field("Patient", min_length=1, max_length=80)
    patient: team.Patient
    note: str | None = Field(None, max_length=30000)
    evidence: list[dict] = []
    read_by_llm: bool = False


@app.post("/cases/confirmed", status_code=201)
def create_confirmed(body: Confirmed, later: BackgroundTasks):
    """Score a record the doctor has checked, keeping the note it came from."""
    view = team.create_case(team.NewCase(label=body.label, patient=body.patient), later)
    with team.LOCK:
        case = team.CASES[view["id"]]
        case["note"], case["evidence"] = body.note, body.evidence
        if body.note and body.read_by_llm:
            case["findings"] = None
            later.add_task(team._load_findings, case, body.note)
        return team._view(case)


@app.post("/examples/arrival", status_code=201)
def example_arrival(later: BackgroundTasks):
    """The team's synthetic example, using their saved reading of the note, so no key is needed."""
    examples = BACKEND / "examples"
    note = (examples / "mr_shah_arrival.md").read_text(encoding="utf-8")
    facts = json.loads((examples / "mr_shah.expected.json").read_text(encoding="utf-8"))
    facts["labs"] = [l for l in facts["labs"] if l["value"] != 342]  # the repeat has not happened yet
    record, evidence, _ = reading._to_patient(facts, note)
    return create_confirmed(Confirmed(label="Mr. Shah (example)", patient=team.Patient(**record),
                                      note=note, evidence=evidence), later)


@app.get("/cases/{case_id}/highlights")
def highlights(case_id: str):
    with team.LOCK:
        case = team._get(case_id)
        return _spans(case["note"], (case["evidence"] or []) + (case["findings"] or []))


# ---- overrides and the learning report ----
def _log():
    return json.loads(LOG.read_text(encoding="utf-8")) if LOG.exists() else []


def _append(entry):
    with team.LOCK:
        entries = _log() + [{"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **entry}]
        LOG.parent.mkdir(exist_ok=True)
        LOG.write_text(json.dumps(entries, indent=1), encoding="utf-8")
        return entries[-1]


class Override(BaseModel):
    tier: Literal["clear", "observe", "act"]
    reason: str = Field(..., min_length=3, max_length=2000)
    author: str = Field("Doctor", max_length=80)


@app.post("/cases/{case_id}/override")
def override(case_id: str, body: Override):
    with team.LOCK:
        case = team._get(case_id)
        case["override"] = _append({"kind": "override", "case": case["label"], "model_tier": case["risk"]["tier"],
                                    "probability": case["risk"]["probability"], **body.model_dump()})
        return team._view(case)


@app.get("/overrides")
def overrides():
    return _log()


PROPOSAL_SCHEMA = reading._obj({"summary": reading._text("Two sentences at most on the pattern in the overrides"),
                                "proposals": reading._list(reading._obj({
                                    "title": reading._text("A change to consider, under 12 words"),
                                    "why": reading._text("Which overrides support it")}))})
PROPOSAL_RULES = """Clinicians overrode a risk tool. Summarise the pattern in their reasons and suggest at most 3 changes
for a clinician to approve or reject. Use only what the log says. Never estimate a patient's risk."""


@app.post("/learning-report")
def learning_report():
    """The LLM summarises override reasons. Nothing is retrained."""
    rows = [{k: e[k] for k in ("model_tier", "tier", "reason")} for e in _log() if e["kind"] == "override"]
    if not rows:
        return {"summary": "No overrides logged yet.", "proposals": []}
    return llm.ask_json(PROPOSAL_RULES, "Generate JSON for this override log:\n" + json.dumps(rows), PROPOSAL_SCHEMA)


class ProposalDecision(BaseModel):
    title: str = Field(..., max_length=300)
    decision: Literal["approved", "rejected"]


@app.post("/learning-report/decision")
def proposal_decision(body: ProposalDecision):
    return _append({"kind": "proposal", **body.model_dump()})


@app.get("/guidelines")
def guidelines():
    """Only passages whose quoted text was checked against the source page."""
    path = HERE / "guidelines" / "passages.json"
    passages = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    return [p for p in passages if p["verified"] and p["quote"]]


mimetypes.add_type("text/javascript", ".js")  # Windows can serve .js as text, which breaks modules
app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="ui")

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8001)
