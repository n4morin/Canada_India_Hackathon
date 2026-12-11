"""Which Cohere models does the app really call, and for what?

WHY: the hackathon judges Cohere use, and a model named in a setting but never called earns nothing.
These tests run the whole app (note reading, alert, Diagnostic Timeout, guideline check, medication
suggestions) with Cohere replaced at its lowest level, llm._call, so every real code path above it runs.
Each call is recorded with its method and model, and the tests check every model was used for its job.
No network is needed. tests/test_live_models.py makes the same calls for real, when asked to.
"""
import copy
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

BACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACK))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import diagnostic_timeout  # noqa: E402
import fit  # noqa: E402
import guideline_check  # noqa: E402
import llm  # noqa: E402
import main  # noqa: E402
import reading  # noqa: E402
import web_search  # noqa: E402
from test_backend import ARRIVAL, DOC, FOUND, FULL, NOTE0, TIMEOUT_REPLIES  # noqa: E402

PASSAGES = [{"id": f"p{n}", "org": "ESC", "year": 2023, "title": "ACS guideline", "section": f"{n}", "verified": True,
             "quote": f"Guideline passage number {n} about acute coronary syndrome care and its treatment.", "summary": ""}
            for n in range(5)]


def _text_reply(text):
    block = SimpleNamespace(type="text", text=text)
    return SimpleNamespace(message=SimpleNamespace(content=[block], citations=[]), finish_reason="COMPLETE")


def _json_reply(schema, user):
    """What each JSON-asking part of the app would get back, picked by the schema it asked with."""
    if schema in reading.FACTS_PARTS:
        return copy.deepcopy(FULL if "342" in user else ARRIVAL)
    if schema is reading.FINDINGS_SCHEMA:
        return {"findings": [{"category": "medication", "quote": "Metformin"}]}
    if schema is fit.FINDINGS_SCHEMA:
        return {"abnormal": ["profuse sweating", "Mild bibasilar inspiratory crackles", "Mild pulmonary vascular congestion"]}
    if schema is fit.DIAGNOSES_SCHEMA:
        return {"main_diagnosis": "Heart failure", "main_quote": "likely new heart failure", "main_kind": "acute",
                "main_can_injure_heart": True,
                "others": [{"name": "Kidney disease", "kind": "long_standing", "can_injure_heart": True}]}
    if schema is fit.VERDICT_SCHEMA:
        return {"explained": [1], "possible": [], "not_explained": []}
    if schema is reading.ASSUMPTION_SCHEMA:
        return {"assumptions": [{"quote": q, "check": c, "due_hours": d} for q, c, d in FOUND]}
    if schema is guideline_check.QUERY_SCHEMA:
        return {"questions": [f"question {n}" for n in range(user.count("\n"))]}
    for agent_schema, reply in TIMEOUT_REPLIES:
        if schema is agent_schema:
            return copy.deepcopy(reply)
    raise AssertionError("a JSON request with a schema this test doesn't know")


@pytest.fixture()
def calls(monkeypatch, tmp_path):
    """Replace Cohere (and Exa) at the lowest level and record every call as (what, model)."""
    made = []

    def fake_call(method, **kwargs):
        made.append((method, kwargs["model"]))
        if method == "embed":
            return SimpleNamespace(embeddings=SimpleNamespace(float_=[[1.0, float(len(t) % 7 + 1)] for t in kwargs["texts"]]))
        if method == "rerank":
            return SimpleNamespace(results=[SimpleNamespace(index=i, relevance_score=0.9) for i in range(min(3, len(kwargs["documents"])))])
        if "documents" in kwargs:  # a guideline judge: quote the first passage it was shown, word for word
            passage = kwargs["documents"][0]["data"]["text"].split("\n", 1)[1]
            return _text_reply(f"VERDICT: SUPPORTED\nQUOTE: {passage}\nREASON: The passage says so.")
        schema = kwargs["response_format"]["schema"]
        return _text_reply(json.dumps(_json_reply(schema, kwargs["messages"][1]["content"])))

    def fake_exa(url, json, headers, timeout):
        made.append(("web search", "exa"))
        return SimpleNamespace(status_code=200, json=lambda: {"results": []})

    monkeypatch.setattr(llm, "_call", fake_call)
    monkeypatch.setattr(llm, "USE_CACHE", False)
    monkeypatch.setattr(web_search.httpx, "post", fake_exa)
    monkeypatch.setenv("EXA_API_KEY", "test-key")
    monkeypatch.setenv("WEB_SEARCH", "1")
    monkeypatch.setattr(diagnostic_timeout, "GUIDELINE_CHECK", True)
    (tmp_path / "passages.json").write_text(json.dumps(PASSAGES), encoding="utf-8")
    monkeypatch.setattr(guideline_check, "LIBRARY_DIR", tmp_path)
    main.CASES.clear()
    return made


def _run_whole_case():
    api = TestClient(main.app)
    case = api.post("/cases", json={"label": "Mr. Shah", "note": NOTE0}).json()
    api.post(f"/cases/{case['id']}/doctor_notes", json={"text": DOC, "author": "Dr. Lee", "hours": 1})
    alert = api.post(f"/cases/{case['id']}/results", json={"hours": 3, "labs": [{"test": "troponin", "value": 342}]}).json()["alert"]
    medications = api.post(f"/cases/{case['id']}/medications").json()
    return alert, medications


def test_every_cohere_model_is_used(calls):
    alert, medications = _run_whole_case()
    assert alert["diagnostic_timeout"]["guideline_check"]["items"]
    assert medications["cards"]
    used = {model for _, model in calls}
    assert used == {llm.MODEL, llm.FAST_MODEL, llm.EMBED_MODEL, llm.RERANK_MODEL, "exa"}
    assert (llm.MODEL, llm.FAST_MODEL, llm.EMBED_MODEL, llm.RERANK_MODEL) == (
        "command-a-plus-05-2026", "north-internal-experimental", "embed-v5.0-pro", "rerank-v5.0-pro")


def test_each_model_does_its_own_job(calls):
    _run_whole_case()
    jobs = {}
    for method, model in calls:
        jobs.setdefault(model, set()).add(method)
    assert jobs[llm.MODEL] == {"chat"}            # Command A+: note reading and the three timeout agents
    assert jobs[llm.FAST_MODEL] == {"chat"}       # North: search questions and the guideline judge
    assert jobs[llm.EMBED_MODEL] == {"embed"}     # Embed: the guideline library and the questions
    assert jobs[llm.RERANK_MODEL] == {"rerank"}   # Rerank: best passages for each question
    assert jobs["exa"] == {"web search"}          # Exa: trusted guideline websites


def test_command_a_plus_does_the_reasoning_and_north_the_quick_calls(calls):
    alert, medications = _run_whole_case()
    heavy = sum(1 for _, m in calls if m == llm.MODEL)
    quick = sum(1 for _, m in calls if m == llm.FAST_MODEL)
    # Command A+ reads facts, note findings, and the doctor's assumptions; it also runs the fit
    # workflow (abnormal findings, diagnoses, and 3 votes per diagnosis) and the three timeout agents.
    assert heavy == 19  # the facts are read in three parts at once
    # North: one question-writing call per guideline check (timeout, medications), then one judge call
    # for every statement checked.
    timeout_statements = len(alert["diagnostic_timeout"]["guideline_check"]["items"])
    medication_statements = sum(1 for c in medications["cards"] for i in c["items"] + c["more"] if i["status"] == "suggested")
    medication_statements += len(medications["uncited"])
    assert quick == 2 + timeout_statements + medication_statements


def test_parse_model_reads_guideline_pdfs(monkeypatch, tmp_path):
    """Cohere Parse runs in the guideline library builder (Building/guidelines/build_library.py)."""
    pymupdf = pytest.importorskip("pymupdf")
    building = BACK.parent / "Building"
    sys.path.insert(0, str(building / "guidelines"))
    sys.path.insert(0, str(building))
    import build_library  # noqa: E402
    import documents  # noqa: E402

    sent = []
    def fake_post(url, headers, json, timeout):
        sent.append(json["model"])
        text = ("Parenteral anticoagulation is recommended for all patients with acute coronary syndrome at the time of "
                "diagnosis, according to this guideline page, which was read by Cohere Parse for the library.")
        return SimpleNamespace(status_code=200, json=lambda: {"pages": [{"markdown": {"content": text}}]})
    monkeypatch.setattr(documents.requests, "post", fake_post)
    monkeypatch.setenv("CO_API_KEY", "test-key")

    pdf = tmp_path / "guide.pdf"
    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "A guideline page")
    doc.save(pdf)
    passages = build_library.build(tmp_path)
    assert sent == ["parse-v5.0"] and passages and passages[0]["section"] == "page 1"
