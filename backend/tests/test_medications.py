"""Medication suggestions (med_suggestions.py). No network: the guideline check is faked."""
import copy
import json
import sys
from pathlib import Path

import pytest

BACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACK))
import guideline_check  # noqa: E402
import med_suggestions as ms  # noqa: E402
from safety import is_safe_text  # noqa: E402

EX = BACK / "examples"
RECORD = json.loads((EX / "mr_shah.expected.json").read_text(encoding="utf-8"))
NOTE = (EX / "mr_shah_note.md").read_text(encoding="utf-8")
# What the findings reader returns for Mr. Shah's medicines and exam (quoted from the note).
FINDINGS = [{"category": "medication", "quote": q} for q in [
    "Perindopril 4 mg PO daily", "Amlodipine 10 mg PO daily", "Bisoprolol 5 mg PO daily", "Indapamide 1.25 mg PO daily",
    "Metformin 500 mg PO BID", "Empagliflozin 10 mg PO daily", "Semaglutide 1 mg SC weekly",
    "Insulin glargine 24 units SC nightly", "Atorvastatin 40 mg PO nightly", "Acetylsalicylic acid 81 mg PO daily",
    "Pantoprazole 40 mg PO daily"]] + [{"category": "examination", "quote": "mild bibasilar inspiratory crackles"}]


def shah(**changes):
    """Mr. Shah after the 3 h troponin, as the app stores him: record names conditions as comorbidities."""
    record = copy.deepcopy(RECORD)
    record["comorbidities"] = ["Chronic kidney disease", "Diabetes", "Peripheral vascular disease"]
    record.update(changes)
    return {"record": record, "note": NOTE, "findings": copy.deepcopy(FINDINGS)}


@pytest.fixture()
def all_cited(monkeypatch):
    """Fake guideline check: every statement is supported by one passage."""
    seen = []
    def check(items):
        seen.extend(items)
        return {"items": [{**i, "verdict": "supported", "evidence": "Guideline sentence.", "reason": "",
                           "sources": [{"id": "g1", "org": "ESC", "year": 2023}]} for i in items], "next_steps": []}
    monkeypatch.setattr(guideline_check, "check", check)
    return seen


def _all_items(result):
    return [i for card in result["cards"] for i in card["items"] + card["more"]]


def test_kidney_numbers_match_hand_calculation():
    assert round(ms.egfr(186, 64, "M")) == 34  # CKD-EPI 2021
    assert round(ms.creatinine_clearance(186, 64, "M", 94)) == 47  # Cockcroft-Gault
    assert ms.creatinine_clearance(186, 64, "F", 94) < ms.creatinine_clearance(186, 64, "M", 94)


def test_mr_shah_facts_come_from_what_the_app_already_has():
    f = ms.facts(shah())
    assert (f["egfr"], f["crcl"], f["weight_kg"]) == (34, 47, 94.0)
    assert f["nstemi"] and f["hf_signs"] and f["diabetes"] and f["kidney_disease"]
    assert f["prior_stroke"] is None  # not in the note: unknown, never assumed "no"
    assert {"metformin", "sglt2", "glp1", "beta_blocker", "aspirin", "statin", "ppi", "acei_arb", "diuretic", "insulin"} <= set(f["medicines"])
    assert "within 24 h" in f["angiography"]  # assumed from the guidelines, not asked of the doctor


def test_mr_shah_is_high_bleeding_risk_on_two_minor_criteria():
    hbr = ms.facts(shah())["bleeding_risk"]
    assert hbr["high"] and hbr["major"] == [] and len(hbr["minor"]) == 2
    assert "previous bleeding" in hbr["unknown"]


def test_one_minor_criterion_is_not_high_bleeding_risk():
    record = copy.deepcopy(RECORD)
    record["labs"] = [l if l["test"] != "haemoglobin" else {**l, "value": 145} for l in record["labs"]]
    case = shah(labs=record["labs"])
    assert not ms.facts(case)["bleeding_risk"]["high"]


def test_mr_shah_gets_every_card_with_citations(all_cited):
    out = ms.suggest(shah())
    ids = {i["id"] for i in _all_items(out)}
    assert ids == {"aspirin", "p2y12", "bleeding", "anticoagulant", "metformin", "sglt2", "glp1", "acei_contrast",
                   "beta_blocker", "mra", "glucose", "statin", "acei"}
    assert [c["card"] for c in out["cards"]] == ms.CARDS
    assert all(len(c["items"]) <= ms.ITEMS_SHOWN_PER_CARD for c in out["cards"])
    for item in _all_items(out):
        assert item["status"] == "cannot_assess" or item["sources"]  # cited, or honestly can't be assessed
    assert out["label"] == "DRAFT – requires clinician approval"
    assert "probability" not in json.dumps(out["guideline_scores"])


def test_no_guideline_citation_means_not_shown(monkeypatch):
    def nothing(items):
        return {"items": [{**i, "verdict": "no_guideline", "evidence": "", "reason": "No guideline passage found on this.",
                           "sources": []} for i in items], "next_steps": []}
    monkeypatch.setattr(guideline_check, "check", nothing)
    out = ms.suggest(shah())
    assert [i["id"] for i in _all_items(out)] == ["mra"]  # only the "cannot assess" item, which recommends nothing
    assert len(out["uncited"]) == 12 and all(u["verdict"] == "no_guideline" for u in out["uncited"])


def test_suggestions_never_state_a_dose_or_probability(all_cited):
    variants = [shah(), shah(age=80), shah(sex="F"), shah(comorbidities=["Cerebrovascular disease", "Diabetes"])]
    for case in variants:
        for item in _all_items(ms.suggest(case)):
            assert is_safe_text(item["suggestion"]), item["suggestion"]


def test_prior_stroke_rules_out_prasugrel(all_cited):
    out = ms.suggest(shah(comorbidities=["Cerebrovascular disease", "Diabetes", "Chronic kidney disease"]))
    p2y12 = next(i for i in _all_items(out) if i["id"] == "p2y12")
    assert "not prasugrel" in p2y12["suggestion"] and "previous stroke" in p2y12["triggers"]
    assert p2y12["medicine"] == "Ticagrelor"


def test_metformin_advice_follows_the_egfr_threshold(all_cited):
    above = next(i for i in _all_items(ms.suggest(shah())) if i["id"] == "metformin")
    assert above["action"] == "Continue" and "Continue metformin" in above["suggestion"]
    record = copy.deepcopy(RECORD)
    record["labs"] = [l if l["test"] != "creatinine" else {**l, "value": 240} for l in record["labs"]]
    below = next(i for i in _all_items(ms.suggest(shah(labs=record["labs"]))) if i["id"] == "metformin")
    assert below["action"] == "Pause" and "Pause metformin" in below["suggestion"]


def test_every_suggestion_names_a_medicine_and_an_action(all_cited):
    out = ms.suggest(shah())
    actions = {"Give", "Continue", "Pause", "Avoid", "Hold off", "Hold off until PCI", "Cannot assess"}
    for item in _all_items(out):
        assert item["medicine"] and item["action"] in actions, item
    plan = {row["medicine"]: row["action"] for row in out["plan"]}
    # His own home drugs are named, not just the drug class.
    assert plan["Empagliflozin"] == "Pause"
    assert plan["Atorvastatin"] == "Continue"
    assert plan["Aspirin"] == "Give"


def test_without_a_heart_attack_pattern_only_glucose_applies(all_cited):
    record = copy.deepcopy(RECORD)
    record["labs"] = [l for l in record["labs"] if not (l["test"] == "troponin" and l["value"] == 342)]  # one sample only
    out = ms.suggest(shah(labs=record["labs"]))
    assert [i["id"] for i in _all_items(out)] == ["glucose"]


def test_medicines_are_read_from_the_note_while_findings_load():
    case = shah()
    case["findings"] = None
    assert "metformin" in ms.home_medicines(case) and "sglt2" in ms.home_medicines(case)


def test_a_denied_medicine_does_not_count():
    case = {"findings": [{"category": "medication", "quote": "Not on warfarin"},
                         {"category": "medication", "quote": "Apixaban stopped last year"}], "note": ""}
    assert "anticoagulant" not in ms.home_medicines(case)
