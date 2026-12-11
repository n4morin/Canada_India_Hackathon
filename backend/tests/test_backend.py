"""    python -m pytest -q         (from backend/; no network needed, Cohere is faked)"""
import copy
import json
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

BACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACK))
import diagnostic_timeout  # noqa: E402
import fit  # noqa: E402
import guideline_check  # noqa: E402
import web_search  # noqa: E402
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

# Fake agent replies for the Diagnostic Timeout. Each one mixes good evidence with things the code must drop.
TIMEOUT_REPLIES = [
    (diagnostic_timeout.ADVOCATE_SCHEMA, {"points": [
        {"claim": "Troponin is rising between samples", "evidence": {"quote": "troponin 342 at 3 h", "risk_factor": ""}},
        {"claim": "Q waves point to ischemia", "evidence": {"quote": "", "risk_factor": "Pathological Q waves"}},
        {"claim": "He has crushing chest pain", "evidence": {"quote": "crushing chest pain radiating to jaw", "risk_factor": ""}},  # invented
        {"claim": "Risk of MI is 90 percent", "evidence": {"quote": "", "risk_factor": "Pathological Q waves"}}]}),  # states a number
    (diagnostic_timeout.CHALLENGER_SCHEMA, {"alternatives": [
        {"diagnosis": "Troponin rise from kidney disease", "supporting": [{"quote": "Chronic kidney disease", "risk_factor": ""}],
         "against": [{"quote": "troponin 342 at 3 h", "risk_factor": ""}], "distinguishing_test": "Repeat troponin to see the trend"},
        {"diagnosis": "Aortic dissection", "supporting": [{"quote": "tearing back pain", "risk_factor": ""}],  # invented
         "against": [], "distinguishing_test": "CT angiogram"}]}),
    (diagnostic_timeout.JUDGE_SCHEMA, {"leaning": "fits_heart_attack", "agreements": ["Troponin is above the limit"],
                                      "disagreements": ["Whether the rise is from the kidneys", "Give aspirin 160 mg now"],  # a dose
                                      "deciding_test": "Urgent echocardiogram for a new wall motion abnormality", "missing_data": ["Prior ECG"]}),
]


@pytest.fixture()
def api(monkeypatch):
    def fake(system, user, schema):
        if schema is reading.FACTS_SCHEMA:
            return copy.deepcopy(FULL if "342" in user else ARRIVAL)
        if schema is reading.FINDINGS_SCHEMA:
            return {"findings": [{"category": "medication", "quote": "Metformin"}, {"category": "condition", "quote": "Gout"}]}  # Gout is invented
        for agent_schema, reply in TIMEOUT_REPLIES:
            if schema is agent_schema:
                return copy.deepcopy(reply)
        if schema is fit.FINDINGS_SCHEMA:  # the last four must be dropped: normal, denied, invented, and troponin belongs to the rules
            return {"abnormal": ["profuse sweating", "Heart rate 98", "chest pain", "crushing headache", "High-sensitivity troponin I"]}
        if schema is fit.DIAGNOSES_SCHEMA:
            return {"main_diagnosis": "Heart failure", "main_quote": "likely new heart failure", "main_kind": "acute", "main_can_injure_heart": True,
                    "others": [{"name": "Kidney disease", "kind": "long_standing", "can_injure_heart": True}, {"name": "Heart attack", "kind": "acute", "can_injure_heart": True}]}
        if schema is fit.VERDICT_SCHEMA:
            n = lambda text: next(int(l.split(".")[0]) for l in user.splitlines() if text in l)  # noqa: E731
            return {"explained": [n("sweating")], "possible": [n("Inverted T")], "not_explained": [{"finding": n("Pathological Q"), "why": "No scar"}, {"finding": 99, "why": "x"}]}
        return {"assumptions": [{"quote": q, "check": c, "due_hours": d} for q, c, d in FOUND]}
    monkeypatch.setattr(llm, "ask_json", fake)
    monkeypatch.setattr(diagnostic_timeout, "GUIDELINE_CHECK", False)  # tested on its own below, with its own fakes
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


def test_undetectable_first_troponin_does_not_crash(api):
    # A first troponin of 0 used to divide by zero, breaking this case and the whole ward list.
    patient = {"age": 64, "sex": "M", "labs": [{"test": "troponin", "value": 0}]}
    cid = api.post("/cases", json={"patient": patient}).json()["id"]
    out = result(api, cid, 3, **trop(40))
    assert "up from 0" in out["case"]["injury_or_attack"]["checks"][1]["detail"]
    assert api.get("/cases").status_code == 200
    rising = {**patient, "labs": [{"test": "troponin", "value": 0, "hours": 0}, {"test": "troponin", "value": 50, "hours": 3}]}
    assert api.post("/predict", json=rising).status_code == 200


class _FakeCohere:
    """Says "too busy" a set number of times, then answers."""
    def __init__(self, busy_times):
        self.busy_times, self.calls = busy_times, 0

    def chat(self, **kwargs):
        self.calls += 1
        self.last_request = kwargs
        if self.calls <= self.busy_times:
            raise llm.TooManyRequestsError(body=None)
        text = type("Text", (), {"type": "text", "text": '{"ok": true}'})()
        return type("Res", (), {"message": type("Msg", (), {"content": [text]})(), "finish_reason": "COMPLETE"})()


@pytest.fixture()
def real_llm(monkeypatch):
    monkeypatch.setenv("CO_API_KEY", "test-key")
    monkeypatch.setattr(llm, "USE_CACHE", False)
    monkeypatch.setattr(llm.time, "sleep", lambda s: None)  # don't actually wait in tests


def test_rate_limit_is_retried(real_llm, monkeypatch):
    fake = _FakeCohere(busy_times=2)
    monkeypatch.setattr(llm, "_client", fake)
    assert llm.ask_json("s", "u", {}) == {"ok": True} and fake.calls == 3


def test_rate_limit_gives_up_with_a_clear_error(real_llm, monkeypatch):
    fake = _FakeCohere(busy_times=99)
    monkeypatch.setattr(llm, "_client", fake)
    with pytest.raises(llm.LLMError, match="TooManyRequestsError"):
        llm.ask_json("s", "u", {})
    assert fake.calls == len(llm.RETRY_WAITS) + 1


@pytest.mark.parametrize("model, sends_thinking", [("command-a-plus-05-2026", True),
                                                    ("command-a-03-2025", False),
                                                    ("north-internal-experimental", False)])
def test_thinking_cap_goes_only_to_models_that_accept_it(real_llm, monkeypatch, model, sends_thinking):
    # Command A+ refuses requests with thinking switched off; older models refuse the setting entirely.
    fake = _FakeCohere(busy_times=0)
    monkeypatch.setattr(llm, "_client", fake)
    monkeypatch.setattr(llm, "MODEL", model)
    llm.ask_json("s", "u", {})
    if sends_thinking:
        assert fake.last_request["thinking"] == {"type": "enabled", "token_budget": llm.THINKING_BUDGET}
    else:
        assert "thinking" not in fake.last_request


def test_half_written_cache_is_ignored(real_llm, monkeypatch, tmp_path):
    monkeypatch.setattr(llm, "USE_CACHE", True)
    monkeypatch.setattr(llm, "CACHE", tmp_path)
    monkeypatch.setattr(llm, "_client", _FakeCohere(busy_times=0))
    assert llm.ask_json("s", "u", {}) == {"ok": True}  # writes the cache
    (cached,) = tmp_path.glob("*.json")
    cached.write_text('{"ok": tr', encoding="utf-8")  # as if the laptop died mid-write
    assert llm.ask_json("s", "u", {}) == {"ok": True}
    assert json.loads(cached.read_text(encoding="utf-8")) == {"ok": True}


# ---- Diagnostic Timeout ----
def test_alert_comes_with_a_diagnostic_timeout(api):
    cid = start(api)
    out = result(api, cid, 3, **trop(342))
    t = out["alert"]["diagnostic_timeout"]
    assert t["label"] == "DRAFT â€“ requires clinician approval"
    # the number comes from the model, not the agents
    assert t["model"]["probability"] == out["case"]["risk"]["probability"]
    claims = [p["claim"] for p in t["for_heart_attack"]]
    assert claims == ["Troponin is rising between samples", "Q waves point to ischemia"]  # invented and numeric ones dropped
    assert t["for_heart_attack"][0]["evidence"] == {"quote": "troponin 342 at 3 h", "source": "results"}
    assert [a["diagnosis"] for a in t["alternatives"]] == ["Troponin rise from kidney disease"]  # invented one dropped
    assert t["alternatives"][0]["supporting"][0]["source"] == "note"
    assert t["verdict"]["disagreements"] == ["Whether the rise is from the kidneys"]  # the dose was dropped
    assert t["verdict"]["deciding_test"].startswith("Urgent echocardiogram")
    assert len(t["dropped"]) == 4
    assert out["case"]["timeouts"] == [t]


def test_no_alert_means_no_timeout(api):
    cid = start(api)
    out = result(api, cid, 3, **trop(190))  # flat troponin: nothing broken
    assert out["alert"] is None and out["case"]["timeouts"] == []


def test_timeout_can_be_turned_off(api, monkeypatch):
    monkeypatch.setattr(main, "AUTO_TIMEOUT", False)
    cid = start(api)
    out = result(api, cid, 3, **trop(342))
    assert out["alert"] and "diagnostic_timeout" not in out["alert"]


def test_alert_still_arrives_if_cohere_fails_during_the_timeout(api, monkeypatch):
    cid = start(api)

    def down(*_):
        raise llm.LLMError("Cohere request failed")
    monkeypatch.setattr(llm, "ask_json", down)
    out = result(api, cid, 3, **trop(342))
    assert out["alert"]["sentences"] and "error" in out["alert"]["diagnostic_timeout"]


def test_timeout_on_demand(api):
    cid = start(api)
    r = api.post(f"/cases/{cid}/diagnostic_timeout")
    assert r.status_code == 200 and r.json()["model"]["probability"] == api.get(f"/cases/{cid}").json()["risk"]["probability"]
    assert api.post("/cases/nope/diagnostic_timeout").status_code == 404


@pytest.mark.parametrize("text, safe", [
    ("Troponin is rising", True), ("SpO2 94% on room air", True), ("Creatinine 168 umol/L", True),
    ("Probability of MI is high", False), ("There is a 60% risk of infarction", False), ("Give aspirin 160 mg", False),
    ("Start 5000 units of heparin", False), ("", False)])
def test_agent_text_filter(text, safe):
    assert diagnostic_timeout._is_safe_text(text) is safe


def test_results_sheet_has_a_quotable_troponin_trend():
    record = {"labs": [{"test": "troponin", "value": 185, "hours": 0}, {"test": "troponin", "value": 342, "hours": 3}], "vitals": [], "ecg": None}
    assert "troponin rose from 185 to 342 ng/L between 0 h and 3 h" in diagnostic_timeout.results_sheet(record)


def test_repeated_evidence_is_kept_once():
    sources = {"note": "JVP not elevated.", "doctor notes": "", "results": ""}
    same = {"quote": "JVP not elevated.", "risk_factor": ""}
    assert diagnostic_timeout._checked_unique([same, same, same], sources, []) == [{"quote": "JVP not elevated.", "source": "note"}]


# ---- What doesn't fit? ----
def fits(case, name):
    d = next(d for d in case["fit"]["diagnoses"] if d["name"] == name)
    return {f["text"]: d["fits"][f["id"]]["fit"] for f in case["fit"]["findings"]}


def test_fit_starts_when_the_doctor_writes(api):
    c = api.post("/cases", json={"label": "Mr. Shah", "note": NOTE0}).json()
    assert c["fit"] is None
    case = api.get(f"/cases/{start(api)}").json()
    assert case["fit"]["status"] == "ready"
    assert [d["name"] for d in case["fit"]["diagnoses"]] == ["Heart failure", "Heart attack", "Kidney disease"]  # no second heart attack
    assert [d["yours"] for d in case["fit"]["diagnoses"]] == [True, False, False]


def test_fit_keeps_only_real_abnormal_findings(api):
    texts = [f["text"] for f in api.get(f"/cases/{start(api)}").json()["fit"]["findings"]]
    assert texts == ["Profuse sweating", "Inverted T waves", "Pathological Q waves", "Troponin 185"]


def test_fit_uses_rules_for_troponin(api):
    cid = start(api)
    case = result(api, cid, 3, **trop(342))["case"]
    moving = "Troponin rising from 185 to 342"
    assert fits(case, "Heart attack")[moving] == "explained"
    assert fits(case, "Heart failure")[moving] == "possible"
    assert fits(case, "Kidney disease")[moving] == "not_explained"  # long-standing causes don't change
    assert fits(case, "Heart failure")["Pathological Q waves"] == "not_explained"
    assert fits(case, "Heart attack")["Pathological Q waves"] == "explained"  # by definition, whatever the LLM says


def test_fit_troponin_not_changing(api):
    case = result(api, start(api), 3, **trop(190))["case"]
    assert not any("rising" in f["text"] for f in case["fit"]["findings"])


def test_fit_failure_is_shown_not_raised(api, monkeypatch):
    cid = start(api)

    def down(*_):
        raise llm.LLMError("Cohere is down")
    monkeypatch.setattr(fit.llm, "ask_json", down)
    main._load_fit(main.CASES[cid], main.CASES[cid]["fit_wanted"])
    assert api.get(f"/cases/{cid}").json()["fit"]["status"] == "error"


def test_one_odd_answer_is_outvoted():
    votes = [{"a": ["explained", ""]}, {"a": ["not_explained", "odd"]}, {"a": ["explained", ""]}]
    assert fit._verdicts({"kind": "acute"}, votes)["a"][0] == "explained"


@pytest.mark.parametrize("name, kind", [("Heart attack", "acute"), ("NSTEMI", "acute"), ("Cardiac event", "heart_attack")])
def test_heart_attack_is_listed_once(monkeypatch, name, kind):
    reply = {"main_diagnosis": name, "main_quote": "I think so.", "main_kind": kind, "main_can_injure_heart": True, "others": []}
    monkeypatch.setattr(llm, "ask_json", lambda *_: reply)
    got = fit.read_diagnoses("I think so.", "")
    assert [(d["name"], d["kind"], d["yours"]) for d in got] == [("Heart attack", "heart_attack", True)]
# ---- guideline check ----
PASSAGES = [
    {"id": "q-waves", "org": "ESC", "year": 2018, "title": "Universal definition", "section": "ECG", "verified": True,
     "quote": "Pathological Q waves are a sign of prior myocardial infarction.", "summary": ""},
    {"id": "rule-out", "org": "ACC/AHA", "year": 2021, "title": "Chest pain", "section": "Troponin", "verified": True,
     "quote": "A single hs-cTn value below the limit of quantitation can rule out myocardial infarction.", "summary": ""},
    {"id": "unchecked", "org": "CCS", "year": 2020, "title": "ACS", "section": "", "verified": False, "quote": "", "summary": "x"},
]


def _answer(verdict, ids, quote="Pathological Q waves are a sign of prior myocardial infarction.", reason="The passage says so."):
    text = f"VERDICT: {verdict}\nQUOTE: {quote}\nREASON: {reason}"
    return {"text": text, "citations": [{"text": reason, "ids": ids}] if ids else []}


@pytest.fixture()
def library(tmp_path, monkeypatch):
    (tmp_path / "passages.json").write_text(json.dumps(PASSAGES), encoding="utf-8")
    monkeypatch.setattr(guideline_check, "LIBRARY_DIR", tmp_path)
    monkeypatch.setattr(llm, "ask_json", lambda system, user, schema, model=None: {"questions": ["q"] * user.count("\n")})
    monkeypatch.setattr(llm, "embed", lambda texts, input_type: [[1.0, 0.0] for _ in texts])
    monkeypatch.setattr(web_search, "enabled", lambda: False)  # the web is tested separately below
    return tmp_path


def _judge(monkeypatch, answer):
    """Fake the North judge. Returns the list of models it was asked with."""
    calls = []
    def ask(system, user, documents, model=None, budget=None):
        calls.append(model)
        return answer
    monkeypatch.setattr(llm, "ask_with_documents", ask)
    return calls


def test_only_verified_passages_are_in_the_library(library):
    (library / "pdf_passages.json").write_text(json.dumps([{**PASSAGES[0], "id": "from-pdf"}]), encoding="utf-8")
    assert [p["id"] for p in guideline_check.load_library()] == ["q-waves", "rule-out", "from-pdf"]


def test_a_cited_supported_test_becomes_a_next_step(library, monkeypatch):
    monkeypatch.setattr(llm, "rerank", lambda q, texts, top_n: [(0, 0.8), (1, 0.1)])
    calls = _judge(monkeypatch, _answer("SUPPORTED", ["q-waves"]))
    out = guideline_check.check([{"kind": "test", "statement": "Repeat ECG for Q waves", "for": "deciding test"}])
    assert calls == [llm.FAST_MODEL]  # one judge, the fast North model
    (item,) = out["items"]
    assert item["verdict"] == "supported" and [s["id"] for s in item["sources"]] == ["q-waves"]
    assert item["sources"][0]["quote"] == PASSAGES[0]["quote"]
    assert out["next_steps"] == [{"test": "Repeat ECG for Q waves", "evidence": PASSAGES[0]["quote"], "citations": ["q-waves"]}]


def test_nothing_relevant_means_no_judge_is_asked(library, monkeypatch):
    monkeypatch.setattr(llm, "rerank", lambda q, texts, top_n: [(0, 0.05), (1, 0.01)])
    calls = _judge(monkeypatch, _answer("SUPPORTED", ["q-waves"]))
    out = guideline_check.check([{"kind": "claim", "statement": "Sweating is a symptom"}])
    assert out["items"][0]["verdict"] == "no_guideline" and calls == [] and out["next_steps"] == []


def test_a_quote_from_a_passage_that_was_not_shortlisted_does_not_count(library, monkeypatch):
    monkeypatch.setattr(llm, "rerank", lambda q, texts, top_n: [(1, 0.8)])  # only the rule-out passage
    _judge(monkeypatch, _answer("SUPPORTED", []))  # quotes the Q-wave passage, which it was never shown
    out = guideline_check.check([{"kind": "test", "statement": "Echo"}])
    assert out["items"][0]["verdict"] == "no_guideline" and out["next_steps"] == []


def test_the_quote_is_enough_when_cohere_returns_no_citations(library, monkeypatch):
    monkeypatch.setattr(llm, "rerank", lambda q, texts, top_n: [(0, 0.8)])
    _judge(monkeypatch, _answer("SUPPORTED", []))
    item = guideline_check.check([{"kind": "claim", "statement": "Q waves"}])["items"][0]
    assert item["verdict"] == "supported" and [s["id"] for s in item["sources"]] == ["q-waves"]


def test_contradicted_is_shown_but_never_a_next_step(library, monkeypatch):
    monkeypatch.setattr(llm, "rerank", lambda q, texts, top_n: [(1, 0.7)])
    _judge(monkeypatch, _answer("CONTRADICTED", ["rule-out"], PASSAGES[1]["quote"]))
    out = guideline_check.check([{"kind": "test", "statement": "Single troponin rules in"}])
    assert out["items"][0]["verdict"] == "contradicted" and out["items"][0]["sources"] and out["next_steps"] == []


def test_guideline_reason_with_a_dose_is_dropped(library, monkeypatch):
    monkeypatch.setattr(llm, "rerank", lambda q, texts, top_n: [(0, 0.8)])
    _judge(monkeypatch, _answer("SUPPORTED", ["q-waves"], reason="Give aspirin 160 mg."))
    assert guideline_check.check([{"kind": "claim", "statement": "Q waves"}])["items"][0]["reason"] == ""


def test_timeout_includes_the_guideline_check(api, monkeypatch):
    monkeypatch.setattr(diagnostic_timeout, "GUIDELINE_CHECK", True)
    seen = []
    monkeypatch.setattr(guideline_check, "check", lambda items: seen.extend(items) or {"items": [], "next_steps": []})
    cid = start(api)
    out = api.post(f"/cases/{cid}/diagnostic_timeout").json()
    assert out["guideline_check"] == {"items": [], "next_steps": []}
    kinds = [i["kind"] for i in seen]
    assert "claim" in kinds and "test" in kinds  # claims and tests (including the deciding test) are all checked


def test_guideline_check_failure_keeps_the_debate(api, monkeypatch):
    monkeypatch.setattr(diagnostic_timeout, "GUIDELINE_CHECK", True)
    def down(items):
        raise llm.LLMError("Cohere request failed")
    monkeypatch.setattr(guideline_check, "check", down)
    out = api.post(f"/cases/{start(api)}/diagnostic_timeout").json()
    assert out["guideline_check"] == {"error": "Cohere request failed"} and out["for_heart_attack"]


def test_a_quote_that_is_not_in_the_cited_passage_does_not_count(library, monkeypatch):
    monkeypatch.setattr(llm, "rerank", lambda q, texts, top_n: [(0, 0.8)])
    _judge(monkeypatch, _answer("SUPPORTED", ["q-waves"], quote="Q waves always mean an acute heart attack."))
    out = guideline_check.check([{"kind": "test", "statement": "ECG"}])
    assert out["items"][0]["verdict"] == "no_guideline" and out["next_steps"] == []


EXA_RESULTS = [
    {"url": "https://www.onlinecjc.ca/article/ccs-acs", "title": "CCS ACS guideline", "publishedDate": "2020-05-01",
     "highlights": ["Echocardiography is recommended to assess regional wall motion."]},
    {"url": "https://someblog.com/heart", "title": "My heart blog", "highlights": ["Echo is great."]},  # not trusted
    {"url": "https://onlinecjc.ca.evil.com/x", "title": "Look-alike", "highlights": ["Echo."]},  # look-alike domain
]


@pytest.mark.parametrize("url, trusted", [
    ("https://www.onlinecjc.ca/article/x", True), ("https://ccs.ca/guidelines", True), ("https://www.ahajournals.org/doi/1", True),
    ("https://academic.oup.com/eurheartj/article/40", True), ("https://academic.oup.com/other-journal/1", False),
    ("https://onlinecjc.ca.evil.com/x", False), ("https://notccs.ca/x", False), ("https://someblog.com/heart", False)])
def test_only_trusted_sites_count(url, trusted):
    assert web_search._is_trusted(url) is trusted


def test_web_results_join_the_check_and_untrusted_ones_are_dropped(library, monkeypatch):
    monkeypatch.setenv("EXA_API_KEY", "test-key")
    monkeypatch.setattr(web_search, "enabled", lambda: True)
    monkeypatch.setattr(llm, "USE_CACHE", False)
    sent = []
    def exa(url, json, headers, timeout):
        sent.append(json)
        return type("R", (), {"status_code": 200, "json": lambda self: {"results": EXA_RESULTS}})()
    monkeypatch.setattr(web_search.httpx, "post", exa)
    seen = []
    def rerank(q, texts, top_n):
        seen.extend(texts)
        return [(len(texts) - 1, 0.9)]  # the web passage is last, after the library ones
    monkeypatch.setattr(llm, "rerank", rerank)
    quote = EXA_RESULTS[0]["highlights"][0]
    web_id = web_search._to_passage(EXA_RESULTS[0])["id"]
    _judge(monkeypatch, _answer("SUPPORTED", [web_id], quote))
    out = guideline_check.check([{"kind": "test", "statement": "Echocardiogram for wall motion", "for": "deciding test"}])
    (body,) = sent
    assert out["web_search"] == "on" and body["query"] == web_search.OFFICIAL_SOURCE + "q"  # only the general question
    assert body["objective"] and body["contents"] == {"highlights": True} and "numResults" not in body
    assert not any("blog" in t or "Look-alike" in t for t in seen)
    (source,) = out["items"][0]["sources"]
    assert source["origin"] == "web" and source["org"] == "onlinecjc.ca"
    assert out["next_steps"][0]["citations"] == [web_id]


def test_web_failure_falls_back_to_the_library(library, monkeypatch):
    monkeypatch.setattr(web_search, "enabled", lambda: True)
    def down(question):
        raise web_search.WebSearchError("Exa search failed (status 500)")
    monkeypatch.setattr(web_search, "search", down)
    monkeypatch.setattr(llm, "rerank", lambda q, texts, top_n: [(0, 0.8)])
    _judge(monkeypatch, _answer("SUPPORTED", ["q-waves"]))
    out = guideline_check.check([{"kind": "claim", "statement": "Q waves"}])
    assert out["web_search"].startswith("failed") and out["items"][0]["verdict"] == "supported"
