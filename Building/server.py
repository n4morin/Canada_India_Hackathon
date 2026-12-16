"""One server for the demo: the team's FastAPI app (../backend/main.py), a few endpoints
the screen needs, and the static UI. Nothing in ../backend is changed.

    .venv\\Scripts\\python.exe server.py      then open http://127.0.0.1:8001
"""
import copy
import json
import mimetypes
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

from config import PORT, get_local_ip

HERE = Path(__file__).resolve().parent
BACKEND = HERE.parent / "backend"
sys.path.insert(0, str(BACKEND))

from fastapi import BackgroundTasks, File, UploadFile  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402
from pydantic import BaseModel, Field  # noqa: E402

import careplan  # noqa: E402
import documents  # noqa: E402
import explain  # noqa: E402
import inbox  # noqa: E402
import llm  # noqa: E402
import main as team  # noqa: E402  the team's backend
import reading  # noqa: E402
import review  # noqa: E402
import risk  # noqa: E402
import typos  # noqa: E402
from to_api import UNIT  # noqa: E402

app = team.app
# The flagship model is 4 to 8 times slower on our note reading, and less accurate on "What doesn't fit?" (timed on Mr. Shah).
llm.MODEL = careplan.MODEL
if llm.api_key():
    os.environ.setdefault("CO_API_KEY", llm.api_key())  # the photo reader looks for the key under this name
team.AUTO_TIMEOUT = False  # the screen shows "What doesn't fit?" instead, and results no longer wait for the agents
LOG = HERE / "data" / "overrides.json"  # data/ is gitignored


def _spans(note, items):
    out = []
    for item in items or []:
        at = reading.locate(item["quote"], note or "")
        if at:
            out.append({"start": at[0], "end": at[1], "label": item.get("field") or item.get("category")})
    return out


# ---- the path every patient follows: record, assess, retest, decide ----
def _step(case):
    if case.get("outcome"):
        return "done"
    if not case.get("checked"):
        return "record"
    if not case["doctor_notes"]:
        return "assess"
    if case.get("plan") == "treat":
        return "treat"
    unresolved = any(w["status"] in ("broken", "overdue") and not w["decision"] and (w["at_stake"] or {}).get("matters") for w in case["watches"])
    troponins = sum(l["test"] == "troponin" for l in case["record"]["labs"])
    return "retest" if unresolved or troponins < 2 else "decide"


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
                         "unresolved": unresolved, "step": _step(c), "plan": c.get("plan"),
                         "version": f"{len(c['risk_history'])}.{len(c['watches'])}.{unresolved}.{c['findings'] is not None}.{c['fit_wanted']}.{c['fit'] is not None}.{_step(c)}.{bool(c.get('draft'))}.{(c.get('meds') or {}).get('status')}.{(c.get('meds') or {}).get('step')}.{len(c.get('accepted') or {})}"})
        return rows


@app.get("/ui/options")
def options():
    return {"conditions": risk.model.cm_vocab, "reasons": reading.REASONS, "units": UNIT,
            "llm_key": bool(llm.api_key()),
            "example_note": (BACKEND / "examples" / "doctor_assessment.txt").read_text(encoding="utf-8").strip()}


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


@app.post("/check")
def check_files(files: list[UploadFile] = File(...)):
    """The check stage: turn one upload into a single note — a patient's record often arrives as
    several files (two PDFs, a few photos). Its spelling is checked next; nothing is read until
    the doctor has corrected any typos and continued. Files that fail stay separate so the doctor
    sees what went wrong."""
    def read(f):
        got = documents.parse(f.filename or "file", f.file.read(documents.MAX_BYTES + 1))
        return {"name": f.filename or "file", "text": got.get("text") or "", "error": got.get("error")}
    docs = list(ThreadPoolExecutor(max_workers=4).map(read, files))
    good = [d for d in docs if not d["error"] and d["text"].strip()]
    if not good:
        return docs
    text = "\n\n".join(d["text"].strip() for d in good)
    return [{"name": " + ".join(d["name"] for d in good), "text": text, "error": None},
            *({"name": d["name"], "text": "", "error": d["error"]} for d in docs if d["error"])]


class CheckText(BaseModel):
    name: str = Field("Text", max_length=120)
    text: str = Field(..., min_length=1, max_length=30000)


class CheckTexts(BaseModel):
    items: list[CheckText] = Field(..., min_length=1, max_length=20)


@app.post("/check/texts")
def check_texts(body: CheckTexts):
    """The check stage for text: pasted notes and the examples, checked the same way as files."""
    return [{"name": i.name, "text": i.text, "error": None, "typos": typos.check_note(i.text)} for i in body.items]


def _example(which):
    """The team's example documents: ('mr_shah_arrival.md', its text) or the repeat result."""
    source = "mr_shah_repeat_troponin.txt" if which == "result" else "mr_shah_arrival.md"
    return source, (BACKEND / "examples" / source).read_text(encoding="utf-8")


@app.post("/check/example/{which}")
def check_example(which: Literal["record", "result"]):
    """The check stage for 'Try it with Mr. Shah': the example note with its medications checked."""
    source, text = _example(which)
    return [{"name": source, "text": text, "error": None, "example": which}]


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
        case["note"], case["evidence"], case["checked"] = body.note, body.evidence, True  # the doctor has just been through the form
        if body.note and body.read_by_llm:
            case["findings"] = None
            later.add_task(team._load_findings, case, body.note)
        if body.note:
            later.add_task(team._load_abnormal, case)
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


@app.get("/cases/{case_id}/review")
def case_review(case_id: str):
    """The side panel's rows with every mention of each point in the note, so a click can focus them."""
    with team.LOCK:
        case = team._get(case_id)
        return review.facts(case["record"], case["evidence"], case.get("note"))


# ---- the inbox ----
class Pasted(BaseModel):
    text: str = Field(..., min_length=20, max_length=30000)


@app.get("/inbox")
def see_inbox():
    return inbox.JOBS[-30:]


@app.post("/inbox", status_code=202)
def add_to_inbox(files: list[UploadFile] = File(...)):
    return [inbox.add_file(f.filename or "file", f.file.read(documents.MAX_BYTES + 1)) for f in files]


@app.post("/inbox/text", status_code=202)
def paste_into_inbox(body: Pasted):
    return inbox.add(body.text, "Pasted text")


class CheckedItem(BaseModel):
    text: str = Field(..., min_length=20, max_length=30000)
    example: Literal["record", "result"] | None = None


class InboxChecked(BaseModel):
    items: list[CheckedItem] = Field(..., min_length=1, max_length=20)


def _example_saved(which, text):
    """The team's saved reading of an unedited example, so the demo doesn't need the LLM."""
    if which not in ("record", "result") or text != _example(which)[1]:
        return None
    facts = json.loads((BACKEND / "examples" / "mr_shah.expected.json").read_text(encoding="utf-8"))
    if which == "result":
        repeat = next(lab for lab in facts["labs"] if lab["test"] == "troponin" and lab["hours"] > 0)
        return {"hours": repeat["hours"], "labs": [repeat]}
    facts["labs"] = [l for l in facts["labs"] if l["value"] != 342]  # the repeat has not happened yet
    record, evidence, problems = reading._to_patient(facts, text)
    return {"record": record, "evidence": evidence, "problems": problems}


@app.post("/inbox/checked", status_code=202)
def checked_into_inbox(body: InboxChecked):
    """The check stage's corrected texts, one job each. An unedited example keeps its saved reading."""
    return [inbox.add(i.text, "Checked text", parsed=_example_saved(i.example, i.text)) for i in body.items]


@app.post("/inbox/example/{which}", status_code=202)
def example_into_inbox(which: Literal["record", "result"]):
    examples = BACKEND / "examples"
    facts = json.loads((examples / "mr_shah.expected.json").read_text(encoding="utf-8"))
    repeat = next(lab for lab in facts["labs"] if lab["test"] == "troponin" and lab["hours"] > 0)
    if which == "result":
        source = "mr_shah_repeat_troponin.txt"
        text = (examples / source).read_text(encoding="utf-8")
        return inbox.add(text, source, parsed={"hours": repeat["hours"], "labs": [repeat]})

    source = "mr_shah_arrival.md"
    note = (examples / source).read_text(encoding="utf-8")
    facts["labs"].remove(repeat)
    record, evidence, problems = reading._to_patient(facts, note)
    return inbox.add(note, source, parsed={"record": record, "evidence": evidence, "problems": problems})


@app.delete("/inbox/{job_id}", status_code=204)
def dismiss(job_id: str):
    inbox.JOBS[:] = [j for j in inbox.JOBS if j["id"] != job_id]


# ---- moving along the path ----
@app.post("/cases/{case_id}/checked")
def mark_checked(case_id: str, later: BackgroundTasks):
    """The doctor has checked what we read from the note. Cohere starts on their own note straight away."""
    with team.LOCK:
        case = team._get(case_id)
        case["checked"] = True
        if llm.api_key() and not case["doctor_notes"]:
            later.add_task(_write_note, case_id)
        return team._view(case)


def _write_note(case_id):
    """Write the doctor's note, and work out what else it could be, before they're asked for."""
    with team.LOCK:
        snapshot = copy.deepcopy(team._get(case_id))
    try:
        text = careplan.draft_note(snapshot)
    except llm.LLMError:
        return
    with team.LOCK:
        case = team.CASES.get(case_id)
        if not case or case["doctor_notes"]:
            return
        case["draft"], case["fit"] = text, None
        case["fit_wanted"] += 1
        wanted = case["fit_wanted"]
    team._load_fit(case, wanted)


PLAN_TIER = {"treat": "act", "watch": "observe", "rule_out": "clear"}


# ---- drafts from Cohere: the doctor's note, and the medicines ----
@app.post("/cases/{case_id}/draft_note")
def draft_note(case_id: str):
    with team.LOCK:
        case = copy.deepcopy(team._get(case_id))
    return {"text": careplan.draft_note(case)}


def _plan_medicines(case_id, wanted):
    with team.LOCK:
        case = copy.deepcopy(team._get(case_id))
    try:
        if case["findings"] is None:  # still loading in the background
            case["findings"] = []

        def tell(step):
            with team.LOCK:
                now = team.CASES.get(case_id)
                if now and now["meds_wanted"] == wanted:
                    now["meds"] = {"status": "loading", "step": step}
        got = {"status": "ready", **careplan.medicines(case, tell)}
    except llm.LLMError as e:
        got = {"status": "error", "error": str(e)}
    except Exception:  # a background job has no one to raise to
        got = {"status": "error", "error": "We couldn't work out the medicines."}
    with team.LOCK:
        case = team.CASES.get(case_id)
        if case and case["meds_wanted"] == wanted:
            case["meds"] = got


@app.post("/cases/{case_id}/medicines", status_code=202)
def plan_medicines(case_id: str, later: BackgroundTasks):
    """Start working out the medicines. Does nothing if they are already done for these results."""
    with team.LOCK:
        case = team._get(case_id)
        seen = len(case["risk_history"])
        if (case.get("meds") or {}).get("status") not in ("loading", "ready") or case.get("meds_for") != seen:
            case["meds"], case["meds_for"], case["accepted"] = {"status": "loading"}, seen, {}
            case["meds_wanted"] = case.get("meds_wanted", 0) + 1
            later.add_task(_plan_medicines, case_id, case["meds_wanted"])
        return team._view(case)


class MedicineChoice(BaseModel):
    id: str = Field(..., max_length=80)
    choice: Literal["accept", "skip", "none"]


@app.post("/cases/{case_id}/medicines/choice")
def choose_medicine(case_id: str, body: MedicineChoice):
    """Nothing happens to a patient until the doctor says yes to it."""
    with team.LOCK:
        case = team._get(case_id)
        chosen = case.setdefault("accepted", {})
        if body.choice == "none":
            chosen.pop(body.id, None)
        else:
            chosen[body.id] = body.choice
        return team._view(case)


class Plan(BaseModel):
    plan: Literal["treat", "watch", "rule_out"] | None
    reason: str = Field("", max_length=2000)


@app.post("/cases/{case_id}/plan")
def set_plan(case_id: str, body: Plan):
    with team.LOCK:
        case = team._get(case_id)
        case["plan"], case["plan_reason"] = body.plan, body.reason
        return team._view(case)


class Outcome(BaseModel):
    plan: Literal["treat", "watch", "rule_out"]
    reason: str = Field("", max_length=2000)
    handover: str = Field("", max_length=10000)
    author: str = Field("Doctor", max_length=80)


@app.post("/cases/{case_id}/outcome")
def set_outcome(case_id: str, body: Outcome):
    """The doctor decides. If that differs from the score, why goes in the override log."""
    with team.LOCK:
        case = team._get(case_id)
        tier, has_troponin = case["risk"]["tier"], any(l["test"] == "troponin" for l in case["record"]["labs"])
        shown = "observe" if tier == "clear" and not has_troponin else tier
        if PLAN_TIER[body.plan] != shown:
            if len(body.reason.strip()) < 3:
                raise team.HTTPException(422, detail="Say why you disagree with the score.")
            case["override"] = _append({"kind": "override", "case": case["label"], "model_tier": tier, "probability": case["risk"]["probability"],
                                        "tier": PLAN_TIER[body.plan], "reason": body.reason.strip(), "author": body.author})
        case["outcome"] = {**body.model_dump(), "hours": case["now"]}
        return team._view(case)


@app.post("/cases/{case_id}/reopen")
def reopen(case_id: str):
    with team.LOCK:
        case = team._get(case_id)
        case["outcome"] = case["plan"] = None
        return team._view(case)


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


inbox.start()

mimetypes.add_type("text/javascript", ".js")  # Windows can serve .js as text, which breaks modules
@app.middleware("http")
async def fresh_page(request, call_next):
    """The page itself is never cached, so a new build shows up on a normal refresh. The scripts it loads
    have the build's hash in their names, so those can still be cached safely."""
    response = await call_next(request)
    if request.url.path == "/" or request.url.path.endswith(".html"):
        response.headers["Cache-Control"] = "no-cache, must-revalidate"
    return response


app.mount("/", StaticFiles(directory=HERE / "static", html=True), name="ui")

if __name__ == "__main__":
    import uvicorn

    sys.stdout.reconfigure(encoding="utf-8")  # the "←" arrow crashes under cp1252 when output is redirected
    ip = get_local_ip()
    print(f"  Local:   http://localhost:{PORT}")
    print(f"  Network: http://{ip}:{PORT}  ← open this on your phone\n")
    import qrcode  # in .venv: pip install "qrcode[pil]"

    qr_path = HERE / "QRcode.png"
    qrcode.make(f"http://{ip}:{PORT}").save(qr_path)
    print(f"  QR code: {qr_path}\n")
    sys.stdout.flush()
    os.startfile(qr_path)  # pop the QR on screen so the phone can scan it
    uvicorn.run(app, host="0.0.0.0", port=PORT)
