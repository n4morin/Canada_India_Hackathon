"""    python -m pytest -q         (from backend/; no network needed, Cohere is faked)"""
import copy
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACK))
import llm  # noqa: E402
import main  # noqa: E402
import reading  # noqa: E402

EX = BACK / "examples"
FULL = json.loads((EX / "mr_shah.expected.json").read_text(encoding="utf-8"))
ARRIVAL = copy.deepcopy(FULL)
ARRIVAL["labs"] = [l for l in ARRIVAL["labs"] if l["value"] != 342]
NOTE = (EX / "mr_shah_note.md").read_text(encoding="utf-8")
NOTE0 = (EX / "mr_shah_arrival.md").read_text(encoding="utf-8")
DOC = (EX / "doctor_assessment.txt").read_text(encoding="utf-8")
FOUND = [("Troponin 185 is probably chronic from his kidney disease", "troponin_stays_flat", 0), ("ACS is unlikely", "heart_attack_unlikely", 0),
         ("repeat troponin in 3 hours", "troponin_repeated", 3), ("his wife thinks it is serious", "cannot_check", 0)]  # the last is invented


@pytest.fixture()
def api(monkeypatch):
    def fake(system, user, schema):
        if schema is reading.FACTS_SCHEMA:
            return copy.deepcopy(FULL if "342" in user else ARRIVAL)
        if schema is reading.FINDINGS_SCHEMA:
            return {"findings": [{"category": "medication", "quote": "Metformin"}, {"category": "condition", "quote": "Gout"}]}  # Gout is invented
        return {"assumptions": [{"quote": q, "check": c, "due_hours": d} for q, c, d in FOUND]}
    monkeypatch.setattr(llm, "ask_json", fake)
    main.CASES.clear()
    return TestClient(main.app)


def start(api):
    c = api.post("/cases", json={"label": "Mr. Shah", "note": NOTE0}).json()
    api.post(f"/cases/{c['id']}/doctor_notes", json={"text": DOC, "author": "Dr. Lee", "hours": 1})
    return c["id"]


def result(api, cid, hours, **kw):
    r = api.post(f"/cases/{cid}/results", json={"hours": hours, **kw})
    assert r.status_code == 200, r.text
    return r.json()


def trop(v):
    return {"labs": [{"test": "troponin", "value": v}]}


def test_model_gives_the_same_answer_as_the_workbench(api):
    c = api.post("/cases", json={"note": NOTE}).json()
    assert c["risk"]["probability"] == pytest.approx(0.7914, abs=1e-4) and c["risk"]["tier"] == "act"
    assert c["injury_or_attack"]["stage"] == "fits_attack"
    assert c["problems"] == [] and len(c["evidence"]) == 4
    assert api.get(f"/cases/{c['id']}").json()["findings"] == [{"category": "medication", "quote": "Metformin"}]


def facts(monkeypatch, note, **conditions):
    f = copy.deepcopy(ARRIVAL)
    f["conditions"] = {**dict.fromkeys(f["conditions"], ""), **conditions}
    monkeypatch.setattr(llm, "ask_json", lambda *_: copy.deepcopy(f))
    return reading.read_note(note)


def test_conditions_must_be_in_the_note(monkeypatch):
    r = facts(monkeypatch, "PMH: dyslipidemia and type 2 diabetes.", dementia="Dementia", diabetes="type 2 diabetes")
    assert r["record"]["comorbidities"] == ["Diabetes"] and "dementia" in r["problems"][0]


@pytest.mark.parametrize("note,has_it", [("She does not have diabetes.", False), ("No history of diabetes.", False), ("Denies diabetes.", False),
                                         ("No MI, but has diabetes.", True), ("No known allergies. Diabetes for 10 years.", True), ("Not smoking. Diabetes.", True)])
def test_ruled_out_conditions_are_not_counted(monkeypatch, note, has_it):
    assert (facts(monkeypatch, note, diabetes="diabetes")["record"]["comorbidities"] == ["Diabetes"]) is has_it


@pytest.mark.parametrize("note,kept", [("Troponin T 88 ng/L.", 0), ("hs-cTnT 88 ng/L.", 0), ("Troponin I 88 ng/L.", 1), ("Troponin tested: 88 ng/L.", 1)])
def test_troponin_t_is_left_out(monkeypatch, note, kept):
    assert sum(l["test"] == "troponin" for l in facts(monkeypatch, note)["record"]["labs"]) == kept


def test_build_up_shows_how_the_risk_got_there(api):
    c = api.post("/cases", json={"note": NOTE}).json()
    assert [s["step"] for s in c["build_up"]] == ["Age and sex", "Medical history", "Symptoms", "Vitals and blood tests", "ECG", "First troponin", "Repeat troponin"]
    assert [round(s["probability"] * 100, 1) for s in c["build_up"]] == [0.2, 1.0, 1.9, 6.4, 32.9, 55.6, 79.1]
    assert c["build_up"][-1]["probability"] == c["risk"]["probability"]


def test_build_up_skips_what_is_missing(api):
    r = api.post("/predict", json={"age": 40, "sex": "F"}).json()
    assert [s["step"] for s in r["build_up"]] == ["Age and sex"] and r["troponin"] == {"unit": "ng/L", "limit": 16, "points": []}
    assert [c["reached"] for c in r["injury_or_attack"]["checks"]] == [True, False, False]


def test_chart_data(api):
    cid = start(api)
    c = result(api, cid, 3, **trop(342))["case"]
    assert c["troponin"] == {"unit": "ng/L", "limit": 34, "points": [{"hours": 0, "value": 185}, {"hours": 3, "value": 342}]}
    assert all(x["reached"] for x in c["injury_or_attack"]["checks"])
    for w in c["watches"]:
        assert c["doctor_notes"][w["note"]]["text"][w["start"]:w["end"]].lower() == w["quote"].lower()


def test_every_model_input_has_a_plain_name():
    assert [f for f in main.risk.model.features if f not in main.risk.LABELS] == []


def test_rising_troponin_breaks_what_the_doctor_wrote(api):
    cid = start(api)
    before = api.get(f"/cases/{cid}").json()
    assert before["alerts"] == [] and before["injury_or_attack"]["stage"] == "injury_unclear"
    out = result(api, cid, 3, **trop(342))
    quotes = [s["quote"] for s in out["alert"]["sentences"]]
    assert quotes == [FOUND[0][0], FOUND[1][0]] and out["alert"]["facts"] == ["Troponin 342 ng/L at 3 h, up 85% from 185"]
    assert out["case"]["risk"]["probability"] > before["risk"]["probability"]
    assert out["case"]["injury_or_attack"]["stage"] == "fits_attack"


def test_flat_troponin_stays_silent(api):
    out = result(api, start(api), 3, **trop(190))
    assert out["alert"] is None
    assert {w["status"] for w in out["case"]["watches"]} == {"holds"}
    assert out["case"]["injury_or_attack"]["stage"] == "injury_stable"


def test_same_alert_is_not_repeated(api):
    cid = start(api)
    assert result(api, cid, 3, **trop(342))["alert"]
    assert result(api, cid, 4, **trop(400))["alert"] is None


def test_forgotten_repeat_is_noticed(api):
    cid = start(api)
    assert result(api, cid, 3.5)["alert"] is None  # due at hour 4
    assert "due at 4 h" in result(api, cid, 5)["alert"]["facts"][0]


def test_quotes_the_doctor_never_wrote_are_dropped(api):
    watches = api.get(f"/cases/{start(api)}").json()["watches"]
    assert [w["quote"] for w in watches] == [f[0] for f in FOUND[:3]]


def test_doctor_can_stand_by_it(api):
    cid = start(api)
    for s in result(api, cid, 3, **trop(342))["alert"]["sentences"]:
        assert api.post(f"/cases/{cid}/watches/{s['watch_id']}/decision", json={"decision": "stand_by", "reason": "Known chronic"}).status_code == 200
    assert api.get("/cases").json()[0]["unresolved"] == 0


def test_list_puts_unresolved_patients_first(api):
    cid = start(api)
    api.post("/cases", json={"label": "Higher risk, nothing unresolved", "note": NOTE})
    result(api, cid, 3, **trop(250))
    rows = api.get("/cases").json()
    assert rows[0]["id"] == cid and rows[0]["unresolved"] and rows[1]["probability"] > rows[0]["probability"]


def test_units_are_converted_and_nonsense_refused(api):
    cid = start(api)
    out = result(api, cid, 2, labs=[{"test": "troponin", "value": 0.342, "unit": "ng/mL"}])
    assert out["case"]["record"]["labs"][-1]["value"] == 342
    assert api.post(f"/cases/{cid}/results", json={"hours": 3, "labs": [{"test": "creatinine", "value": 186, "unit": "mg/dL"}]}).status_code == 422


def test_bad_requests(api):
    assert api.post("/cases", json={"label": "x"}).status_code == 422
    assert api.post("/predict", json={"age": 64, "sex": "X"}).status_code == 422
    assert api.post("/predict", json={"age": 64, "sex": "M", "admission_reasons": ["Cough", "Nausea", "Chills"]}).status_code == 422
    assert api.get("/cases/nope").status_code == 404


def test_works_without_the_llm(api, monkeypatch):
    def down(*_):
        raise llm.LLMError("Cohere request failed")
    monkeypatch.setattr(llm, "ask_json", down)
    assert api.post("/cases", json={"note": NOTE}).status_code == 503
    r = api.post("/cases", json={"patient": {"age": 64, "sex": "M", "labs": [{"test": "troponin", "value": 185}]}})
    assert r.status_code == 201 and 0 < r.json()["risk"]["probability"] < 1
