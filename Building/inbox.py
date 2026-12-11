"""The inbox: patient records arrive here and read themselves.

Three ways in: drop files on the screen, paste text, or save files into Building/inbox/ (a hospital system
could write there). An admission note becomes a new patient. A lab report is matched to its patient by name.
Files in the folder are read again after a restart, so those patients come back by themselves.
"""
import itertools
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import nullcontext
from pathlib import Path

import pydantic
from fastapi import BackgroundTasks

import documents
import llm
import main as team
import reading

FOLDER = Path(__file__).resolve().parent / "inbox"  # gitignored
JOBS: list[dict] = []
_ids, _at_once = itertools.count(1), threading.Semaphore(4)  # all hackathon keys share one rate limit

RESULT_SCHEMA = reading._obj({
    "hours": {"type": "number", "description": "Hours after the patient's first blood sample. 0 if not stated"},
    "labs": reading._list(reading._obj({"test": reading._pick(["troponin", "creatinine", "glucose", "urea", "wbc", "haemoglobin", "potassium", "sodium"]),
                                        "value": {"type": "number"}, "unit": reading._pick(reading.LAB_UNITS)}), "Only these tests, copied exactly as written")})
RESULT_RULES = "You copy lab results out of a report into JSON. You never interpret, calculate or convert. Leave out anything the report does not give."


def patient_name(text):
    m = re.search(r"\bpatient(?:\s+name)?\b[\s*:_]*:[\s*_]*([^\n*|]{2,60}?)(?=\s{2,}|[\n*|]|$)", text, re.I)
    return m[1].strip(" .,") if m else ""


def _plain_name(s):
    return re.sub(r"[^a-z ]", "", s.lower()).strip()


def _find_patient(name):
    """The most recent patient with this name."""
    with team.LOCK:
        same = [c for c in team.CASES.values() if name and _plain_name(c["label"]) == _plain_name(name)]
        return same[-1] if same else None


def is_result(text):
    return len(text) < 2500 and bool(re.search(r"\b(lab(oratory)?|result)s?\b[^\n]*\breport\b|\breport type\b[^\n]*\blab", text[:300], re.I))


# ---- what each kind of document turns into ----
def _add_result(text, name, parsed):
    case = _find_patient(name)
    if not case:
        raise ValueError(f"No patient called {name or 'that'} yet. Add their admission note first.")
    got = parsed if parsed is not None else llm.ask_json(RESULT_RULES, "Generate JSON for this report.\n\n<report>\n" + text + "\n</report>", RESULT_SCHEMA)
    plain = text.replace(",", "")
    labs = [team.Lab(**l) for l in got.get("labs") or [] if re.search(rf"(?<![\d.]){l['value']:g}(?![\d.])", plain)]  # the number must be in the report
    if not labs:
        raise ValueError("No results found in this report.")
    team.add_results(case["id"], team.Results(hours=max(0, got.get("hours") or 0), labs=labs))
    return case["id"]


_early, _early_pool = {}, ThreadPoolExecutor(max_workers=4)


def prepare(text):
    """Start reading a note while its spelling is still being checked."""
    if llm.api_key() and len(text) >= 20 and text not in _early and not is_result(text):
        _early[text] = _early_pool.submit(reading.read_note, text)


def _read_note(text):
    started = _early.pop(text, None)
    return started.result() if started else reading.read_note(text)


def _add_patient(text, name, parsed):
    try:
        got = _read_note(text)
    except llm.LLMError:
        if parsed is None:
            raise
        got = parsed  # the example still works with no network
    record = got["record"]
    if not re.search(rf"\b{record['age']:g}\b", text):
        got["problems"].append(f"The note doesn't give an age. We guessed {record['age']:g}.")
    later = BackgroundTasks()
    view = team.create_case(team.NewCase(label=name or "New patient", patient=team.Patient(**record)), later)
    with team.LOCK:
        case = team.CASES[view["id"]]
        case["note"], case["evidence"], case["problems"], case["findings"] = text, got["evidence"], got["problems"], None
    for work in (team._load_findings, team._load_abnormal):  # neither is needed to show the patient
        threading.Thread(target=work, args=(case, text) if work is team._load_findings else (case,), daemon=True).start()
    return view["id"]


def _read(job, parsed):
    if job["kind"] == "result":  # its patient may still be arriving
        while any(j["status"] == "reading" and j["kind"] == "record" for j in JOBS[:JOBS.index(job)]):
            time.sleep(0.2)
    try:
        with _at_once if parsed is None else nullcontext():
            add = _add_result if job["kind"] == "result" else _add_patient
            job["case_id"] = add(job["text"], job["label"], parsed)
        job["status"] = "done"
    except llm.LLMError as e:
        job["status"], job["error"] = "error", str(e)
    except pydantic.ValidationError:
        job["status"], job["error"] = "error", "Some details are missing, such as age or sex. Type them in."
    except ValueError as e:
        job["status"], job["error"] = "error", str(e)
    except Exception:  # one bad document must never stop the inbox
        job["status"], job["error"] = "error", "We couldn't read this one. Type it in."


def add(text, source, error=None, *, parsed=None):
    name = patient_name(text)
    job = {"id": f"j{next(_ids)}", "source": source, "label": name, "kind": "result" if is_result(text) else "record",
           "text": text, "status": "error" if error else "reading", "error": error, "case_id": None}
    # Even a job that completes immediately must return its initial status so the UI follows it.
    submitted = job.copy()
    JOBS.append(job)
    if not error:
        threading.Thread(target=_read, args=(job, parsed), daemon=True).start()
    return submitted


def add_file(name, data):
    got = documents.parse(name, data)
    return add(got["text"], name, got["error"])


def _watch():
    """New or changed files in the folder, oldest first so a lab report follows its admission note."""
    seen, last = {}, {}
    while True:
        try:
            files = sorted((f for f in FOLDER.iterdir() if f.is_file() and not f.name.startswith(".")), key=lambda f: f.stat().st_mtime)
            for f in files:
                stamp = (f.stat().st_mtime, f.stat().st_size)
                if last.get(f.name) == stamp and seen.get(f.name) != stamp:  # unchanged since the last look, so fully written
                    seen[f.name] = stamp
                    add_file(f.name, f.read_bytes())
                last[f.name] = stamp
        except OSError:
            pass
        time.sleep(1)


def start():
    FOLDER.mkdir(exist_ok=True)
    threading.Thread(target=_watch, daemon=True).start()
