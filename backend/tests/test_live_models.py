"""One real call to every model the app uses, with the keys in backend/.env.

    set RUN_LIVE_MODELS=1        (PowerShell: $env:RUN_LIVE_MODELS=1)
    python -m pytest -q tests/test_live_models.py

Skipped unless RUN_LIVE_MODELS=1, so the normal test run stays offline and free. WHY it exists: the
offline tests prove the app calls each model; this proves each model actually answers on our key
(hackathon-only models such as North can be switched off, and keys can expire).
Synthetic text only.
"""
import os
import sys
from pathlib import Path

import pytest

BACK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACK))
import guideline_check  # noqa: E402
import llm  # noqa: E402
import web_search  # noqa: E402

pytestmark = pytest.mark.skipif(os.environ.get("RUN_LIVE_MODELS") != "1", reason="set RUN_LIVE_MODELS=1 to call the real models")
DOCS = [{"id": "esc", "text": "ESC 2023: Parenteral anticoagulation is recommended for all ACS patients at the time of diagnosis."}]


@pytest.fixture(autouse=True)
def no_cache(monkeypatch):
    monkeypatch.setattr(llm, "USE_CACHE", False)  # a cached answer would prove nothing


def test_command_a_plus_answers_json():
    out = llm.ask_json("Reply with JSON.", "Generate JSON with ok set to true.",
                       {"type": "object", "properties": {"ok": {"type": "boolean"}}, "required": ["ok"]})
    assert out["ok"] is True


def test_north_judges_with_documents():
    out = llm.ask_with_documents(guideline_check.JUDGE_RULES, "STATEMENT: Anticoagulation is recommended in ACS.", DOCS, llm.FAST_MODEL)
    assert "SUPPORTED" in out["text"].upper()


def test_embed_returns_vectors():
    vectors = llm.embed(["troponin rise in kidney disease"], "search_query")
    assert len(vectors) == 1 and len(vectors[0]) > 100


def test_rerank_puts_the_relevant_passage_first():
    ranked = llm.rerank("anticoagulation in acute coronary syndrome", ["Statins lower cholesterol.", DOCS[0]["text"]], top_n=2)
    assert ranked[0][0] == 1


def test_parse_reads_a_page():
    pytest.importorskip("pymupdf")
    sys.path.insert(0, str(BACK.parent / "Building"))
    import documents  # noqa: E402

    png = BACK.parent / "Building" / "tests" / "sample_admission_note.png"
    assert "ADMISSION" in documents.parse_image_bytes(png.read_bytes(), "image/png").upper()


def test_exa_finds_trusted_guideline_pages():
    if not web_search.enabled():
        pytest.skip("no EXA_API_KEY in .env")
    passages = web_search.search("Is parenteral anticoagulation recommended in acute coronary syndrome?")
    assert passages and all(web_search._is_trusted(p["url"]) for p in passages)
