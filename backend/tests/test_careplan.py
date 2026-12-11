"""    python -m pytest -q tests/test_careplan.py      (no network: Cohere and the drug labels are faked)"""
import sys
from pathlib import Path

import pytest

BACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACK))
import careplan  # noqa: E402
import llm  # noqa: E402


def case(meds, **extra):
    record = {"age": 64, "sex": "M", "comorbidities": ["Chronic kidney disease"], "admission_reasons": ["Shortness of breath"], "flags": {}, "vitals": [],
              "labs": [{"test": "troponin", "value": 185, "hours": 0}, {"test": "troponin", "value": 342, "hours": 3}, {"test": "creatinine", "value": 186, "hours": 0}],
              "ecg": {"t_wave": "Inverted"}}
    return {"record": {**record, **extra}, "note": "Mild bibasilar inspiratory crackles.", "findings": [{"category": "medication", "quote": m} for m in meds], "doctor_notes": []}


@pytest.fixture()
def plan(monkeypatch):
    said = {"home": [], "new": []}

    def fake(system, user, schema, model=None):
        return {"findings": [], "medicines": said["home" if schema is careplan.HOME_SCHEMA else "new"]}
    monkeypatch.setattr(llm, "ask_json", fake)
    monkeypatch.setattr(careplan, "_get", lambda *a, **k: None)
    monkeypatch.setattr(careplan, "find_evidence", lambda names, sources: {})

    def run(meds, home=(), new=(), **extra):
        said["home"], said["new"] = list(home), list(new)
        return careplan.medicines(case(meds, **extra))
    return run


def new(name, **kw):
    return {"medicine": name, "does": "", "when": "now", "why": "", "facts": [], "source": "", "watch": "", **kw}


def action(p, name):
    return next(m for m in p["home"] if m["name"] == name)["action"]


def test_safety_rules_do_not_depend_on_cohere(plan):
    p = plan(["Metformin 500 mg PO BID", "Empagliflozin 10 mg", "Acetylsalicylic acid 81 mg", "Ibuprofen 400 mg", "Bisoprolol 5 mg"])
    assert {n: action(p, n) for n in ("Metformin", "Empagliflozin", "Acetylsalicylic acid", "Ibuprofen", "Bisoprolol")} == {
        "Metformin": "pause", "Empagliflozin": "pause", "Acetylsalicylic acid": "change", "Ibuprofen": "stop", "Bisoprolol": "keep"}


def test_the_doctor_is_told_when_cohere_is_overruled(plan):
    said = {"headline": "x", "why": "", "facts": [], "watch": ""}
    p = plan(["Empagliflozin 10 mg", "Metformin 500 mg"], home=[{"n": 1, "action": "keep", **said}, {"n": 2, "action": "stop", **said}])
    got = {m["name"]: (m["action"], m["rule"], m["cohere"]) for m in p["home"]}
    assert got == {"Empagliflozin": ("pause", "overruled", "keep"), "Metformin": ("pause", "agreed", "stop")}


def test_metformin_shows_that_guidelines_disagree(plan):
    m = plan(["Metformin 500 mg"])["home"][0]
    assert m["also"]["id"] == "car-metformin"


def test_every_home_medicine_is_answered_for(plan):
    p = plan(["Amlodipine 10 mg", "Pantoprazole 40 mg"], home=[{"n": 1, "action": "keep", "headline": "Keep", "why": "", "facts": [], "source": "", "watch": ""}])
    assert action(p, "Pantoprazole") == "check"  # Cohere forgot it, so the doctor is told to look


@pytest.mark.parametrize("name, home, extra", [("Clopidogrel", ["Ticagrelor 90 mg"], {}), ("Prasugrel", [], {"comorbidities": ["Cerebrovascular disease"]}), ("Prasugrel", [], {"age": 80}),
                                               ("Metoprolol", [], {}), ("Ibuprofen", [], {}), ("Spironolactone", [], {}), ("Fondaparinux", [], {})])
def test_unsafe_new_medicines_are_left_out(plan, name, home, extra):
    p = plan(home, new=[new(name)], **extra)
    assert not p["new"] and p["left_out"][0]["name"] == name


def test_allergies_are_respected(plan):
    c = case([])
    c["findings"] = [{"category": "allergy", "quote": "Ticagrelor (rash)"}]
    assert careplan._new_problem("p2y12", "Ticagrelor", careplan.facts(c)[0], set()) == "allergy"


def test_doses_are_dropped(plan):
    m = plan([], new=[new("Ticagrelor", why="Give 180 mg now. It stops clots."), new("Nitroglycerin", why="Give 5 mg. Eases pain.")])["new"][1]
    assert m["why"] == "Eases pain." and m["source"] is None


def test_gaps_are_pointed_out(plan):
    assert plan([])["missing"] == ["aspirin", "a second antiplatelet", "an injected blood thinner", "a statin"]


def test_draft_note_keeps_only_numbers_in_the_record(monkeypatch):
    monkeypatch.setattr(llm, "ask_json", lambda *a, **k: {"summary": "64M, breathless. Heart rate 150.", "findings": ["Troponin 185 to 342", "Oxygen 80%"], "likely": "Heart attack.",
                                                          "consider": [], "plan": ["Aspirin 160 mg", "Repeat ECG"]})
    assert careplan.draft_note(case([])) == "64M, breathless.\nKey findings: Troponin 185 to 342.\nMost likely: Heart attack.\nPlan: Repeat ECG."


def test_conditions_are_weighed_the_right_way(monkeypatch):
    import fit
    said = [("symptom", "acute onset of shortness of breath"), ("symptom", "denies chest pain or pressure"), ("symptom", "denies fever, cough, orthopnea, leg swelling, or recent infectious symptoms"),
            ("examination", "JVP not elevated"), ("examination", "Mild bibasilar inspiratory crackles"), ("imaging", "Chest X-ray: Mild pulmonary vascular congestion. No focal consolidation"), ("test result", "SpO2 94% on room air"),
            ("condition", "Chronic kidney disease, stage G3b")]
    monkeypatch.setattr(fit.reading, "read_findings", lambda note: [{"category": c, "quote": q} for c, q in said])
    record = {"age": 64, "sex": "M", "vitals": [{"type": "hr", "value": 98, "hours": 0}], "labs": [{"test": "creatinine", "value": 186, "hours": 0}]}
    hf, pe, ckd, mi = fit.compare(["Heart failure", "Pulmonary embolism", "Kidney disease", "Heart attack"], "note", record)
    assert hf == (["Mild bibasilar inspiratory crackles", "Mild pulmonary vascular congestion"], ["No leg swelling", "JVP not elevated", "No orthopnea"])
    assert pe == (["SpO2 94% on room air"], ["Heart rate 98", "No leg swelling", "No chest pain or pressure"])
    assert ckd[0] == ["Chronic kidney disease, stage G3b", "Kidney function (eGFR) 34"] and mi == ([], [])


def test_a_slow_answer_is_asked_for_again(monkeypatch):
    import threading

    import reading
    stuck, seen = threading.Event(), []

    def fake(system, user, part):
        seen.append(part)
        if part is reading.FACTS_PARTS[0] and seen.count(part) == 1:
            stuck.wait(5)  # the first try hangs
        return {k: k for k in part["properties"]}
    monkeypatch.setattr(reading, "SLOW", 0.1)
    monkeypatch.setattr(reading.llm, "ask_json", fake)
    assert set(reading._facts("x")) == set(reading.FACTS_SCHEMA["properties"])  # came from the second try
    stuck.set()
