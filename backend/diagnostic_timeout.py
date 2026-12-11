"""Diagnostic Timeout: a deliberate pause before committing to (or ruling out) a heart attack.

Three Cohere agents look at the same case:
  1. Advocate   - argues the case IS a heart attack.
  2. Challenger - argues the strongest alternatives (heart failure, PE, kidney-related troponin...),
                  each with findings for, findings against, and one test that would tell them apart.
  3. Judge      - weighs both sides and names the single test that would settle it.

WHY it exists: anchoring is a classic cause of missed heart attacks ("no chest pain, so not cardiac").
Forcing both sides to be argued from the evidence makes the doctor see what they might be skipping.

Safety rules, enforced in code (not just asked for in the prompts):
  - Every piece of evidence must be a word-for-word quote from the note, the doctor's notes or the
    results sheet, or the exact name of one of the model's risk factors. Anything else is dropped.
  - The risk number is copied from the ML model by code. Any agent text containing a percentage,
    a probability or a dose is dropped.
  - No treatment steps at all: only a test that would tell the diagnoses apart.
  - Everything is labelled as a draft for the clinician.
"""
import os
from concurrent.futures import ThreadPoolExecutor

import clinical
import guideline_check
import llm
import risk
from reading import _list, _obj, _pick, _text, is_quoted
from safety import is_safe_text

LABEL = "DRAFT – requires clinician approval"
GUIDELINE_CHECK = os.environ.get("GUIDELINE_CHECK", "1") != "0"  # set to 0 to skip the guideline check
MAX_POINTS = 5
MAX_ALTERNATIVES = 3

# Free text from an agent is dropped if it states a risk number or a dose (see safety.py).
_is_safe_text = is_safe_text


# ---- what each agent must return ----
_EVIDENCE = _obj({"quote": _text("Words copied exactly from the NOTE, DOCTOR NOTES or RESULTS. Empty if citing a risk factor instead"),
                  "risk_factor": _text("Exact name from RISK FACTORS. Empty if citing a quote instead")})

ADVOCATE_SCHEMA = _obj({"points": _list(_obj({
    "claim": _text("One short sentence. No numbers about risk, no treatment"),
    "evidence": _EVIDENCE}), f"At most {MAX_POINTS}, strongest first")})

CHALLENGER_SCHEMA = _obj({"alternatives": _list(_obj({
    "diagnosis": _text("The alternative diagnosis, in a few words"),
    "supporting": _list(_EVIDENCE, "Findings in this case that fit the alternative"),
    "against": _list(_EVIDENCE, "Findings in this case that argue against the alternative"),
    "distinguishing_test": _text("One test that would tell this apart from a heart attack. A test only, never a treatment")}),
    f"At most {MAX_ALTERNATIVES}, strongest first")})

JUDGE_SCHEMA = _obj({
    "leaning": _pick(["fits_heart_attack", "alternative_more_likely", "undecided"]),
    "agreements": _list(_text(), "Where both sides agree. Short sentences"),
    "disagreements": _list(_text(), "The real points of conflict. Short sentences"),
    "deciding_test": _text("The single test that would best settle it. A test only, never a treatment"),
    "missing_data": _list(_text(), "Information that is not in the case and would matter")})

_SHARED_RULES = """You are part of a diagnostic timeout for an emergency doctor. You are not the decision maker.
- Use only the case below. Never invent findings.
- Every piece of evidence is either a quote copied word for word from NOTE, DOCTOR NOTES or RESULTS, or the exact name of an item in RISK FACTORS.
- A quote is a short phrase from ONE line. Never join words from different lines, and never reword or add numbers.
- Use each piece of evidence once.
- Never state a probability, percentage, odds or chance. The risk model owns all numbers about risk.
- Never recommend treatment, drugs or doses. You may only name tests."""

ADVOCATE_RULES = _SHARED_RULES + "\nYour job: make the strongest honest case that this patient is having a heart attack (acute myocardial infarction)."
CHALLENGER_RULES = _SHARED_RULES + """
Your job: make the strongest honest case for the alternatives that this case actually supports, such as heart failure,
pulmonary embolism, or a troponin rise from kidney disease or another non-ischemic cause. For each, give findings for and against."""
JUDGE_RULES = _SHARED_RULES + "\nYour job: weigh the advocate and the challenger fairly. Say where they agree, where they truly disagree, and which single test would settle it."


# ---- building the case text the agents read ----
def results_sheet(record):
    """The structured results as plain lines, so agents can quote them like the note."""
    lines = []
    # The trend is written by code (not the agents), so "troponin rose" can be quoted as one checked line.
    trop = clinical.troponins(record)
    if len(trop) >= 2:
        (t0, first), (t1, last) = trop[0], trop[-1]
        direction = "rose" if last > first else "fell" if last < first else "stayed"
        lines.append(f"troponin {direction} from {first:g} to {last:g} ng/L between {t0:g} h and {t1:g} h")
    for lab in record.get("labs") or []:
        lines.append(f"{lab['test']} {lab['value']:g} at {lab['hours'] or 0:g} h")
    for v in record.get("vitals") or []:
        lines.append(f"{v['type']} {v['value']:g} at {v['hours'] or 0:g} h")
    ecg = record.get("ecg") or {}
    ecg_parts = [f"{k.replace('_', ' ')} {v}" for k, v in ecg.items() if v]
    if ecg_parts:
        lines.append("ECG: " + ", ".join(ecg_parts))
    return "\n".join(lines)


def _sources(case):
    """Every text an agent is allowed to quote, by name."""
    return {"note": case.get("note") or "",
            "doctor notes": "\n\n".join(d["text"] for d in case.get("doctor_notes") or []),
            "results": results_sheet(case["record"])}


def _case_text(case, factor_names):
    src = _sources(case)
    stage = clinical.injury_or_attack(case["record"])["summary"]  # rule-based, no AI
    return (f"<NOTE>\n{src['note'] or '(no note)'}\n</NOTE>\n\n"
            f"<DOCTOR NOTES>\n{src['doctor notes'] or '(none yet)'}\n</DOCTOR NOTES>\n\n"
            f"<RESULTS>\n{src['results'] or '(none)'}\n</RESULTS>\n\n"
            f"<RISK FACTORS>\n" + "\n".join(factor_names) + "\n</RISK FACTORS>\n\n"
            f"<TROPONIN CHECKLIST>\n{stage}\n</TROPONIN CHECKLIST>")


# ---- checking what the agents said ----
def _check_evidence(ev, sources, factor_names):
    """-> verified evidence dict, or None if it can't be backed up."""
    quote, factor = (ev.get("quote") or "").strip(), (ev.get("risk_factor") or "").strip()
    if quote:
        for name, text in sources.items():
            if is_quoted(quote, text):
                return {"quote": quote, "source": name}
    if factor in factor_names:
        return {"risk_factor": factor}
    return None


def _check_points(points, sources, factor_names, dropped):
    good = []
    for p in points[:MAX_POINTS]:
        claim = p.get("claim") or ""
        ev = _check_evidence(p.get("evidence") or {}, sources, factor_names)
        if not _is_safe_text(claim):
            dropped.append(f"advocate: dropped a claim that stated a risk number or dose: \"{claim}\"")
        elif ev is None:
            dropped.append(f"advocate: dropped a claim whose evidence isn't in the case: \"{claim}\"")
        else:
            good.append({"claim": claim, "evidence": ev})
    return good


def _checked_unique(items, sources, factor_names):
    """Keep evidence that can be backed up, each piece only once."""
    good = []
    for item in items:
        ev = _check_evidence(item, sources, factor_names)
        if ev and ev not in good:
            good.append(ev)
    return good


def _check_alternatives(alternatives, sources, factor_names, dropped):
    good = []
    for alt in alternatives[:MAX_ALTERNATIVES]:
        name = alt.get("diagnosis") or ""
        supporting = _checked_unique(alt.get("supporting") or [], sources, factor_names)
        against = _checked_unique(alt.get("against") or [], sources, factor_names)
        test = alt.get("distinguishing_test") or ""
        if not _is_safe_text(test):
            test = ""
        if not _is_safe_text(name) or not supporting:
            dropped.append(f"challenger: dropped \"{name}\" because nothing in the case supports it")
            continue
        good.append({"diagnosis": name, "supporting": supporting, "against": against, "distinguishing_test": test})
    return good


def _safe_list(items, who, dropped):
    good = []
    for text in items:
        if _is_safe_text(text):
            good.append(text)
        else:
            dropped.append(f"{who}: dropped \"{text}\" because it stated a risk number or dose")
    return good


# ---- the timeout itself ----
def run(case):
    """Run the three agents on a case and return a checked, draft-labelled result.
    Raises llm.LLMError if Cohere can't be reached, so the caller decides how to show that."""
    score = risk.score(case["record"])
    factor_names = [f["label"] for f in score["top_factors"]]
    case_text = _case_text(case, factor_names)
    sources = _sources(case)
    dropped = []

    # The advocate and challenger don't depend on each other, so ask both at once to halve the wait.
    with ThreadPoolExecutor(max_workers=2) as pool:
        advocate_job = pool.submit(llm.ask_json, ADVOCATE_RULES, case_text, ADVOCATE_SCHEMA)
        challenger_job = pool.submit(llm.ask_json, CHALLENGER_RULES, case_text, CHALLENGER_SCHEMA)
        advocate, challenger = advocate_job.result(), challenger_job.result()

    points = _check_points(advocate.get("points") or [], sources, factor_names, dropped)
    alternatives = _check_alternatives(challenger.get("alternatives") or [], sources, factor_names, dropped)

    # The judge sees only the evidence that survived checking.
    debate = "<ADVOCATE>\n" + "\n".join(f"- {p['claim']}" for p in points) + "\n</ADVOCATE>\n\n<CHALLENGER>\n"
    debate += "\n".join(f"- {a['diagnosis']}: test to tell apart: {a['distinguishing_test'] or 'none given'}" for a in alternatives)
    debate += "\n</CHALLENGER>"
    judge = llm.ask_json(JUDGE_RULES, case_text + "\n\n" + debate, JUDGE_SCHEMA)

    deciding_test = judge.get("deciding_test") or ""
    if not _is_safe_text(deciding_test):
        deciding_test = ""
    return {
        **_result(case, score, points, alternatives, judge, deciding_test, dropped),
        "guideline_check": _guideline_check(points, alternatives, deciding_test),
    }


def _guideline_check(points, alternatives, deciding_test):
    """Check every claim and test against the guideline library (see guideline_check.py).
    A failure here doesn't throw away the debate: the error is shown in its place."""
    if not GUIDELINE_CHECK:
        return None
    items = [{"kind": "claim", "statement": p["claim"]} for p in points]
    tests = [(a["distinguishing_test"], a["diagnosis"]) for a in alternatives] + [(deciding_test, "deciding test")]
    seen = set()
    for test, purpose in tests:
        if test and test not in seen:
            seen.add(test)
            items.append({"kind": "test", "statement": test, "for": purpose})
    try:
        return guideline_check.check(items)
    except llm.LLMError as e:
        return {"error": str(e)}


def _result(case, score, points, alternatives, judge, deciding_test, dropped):
    return {
        "label": LABEL,
        "hours": case["now"],
        # Copied from the ML model by code. The agents never see or write this number.
        "model": {"probability": score["probability"], "tier": score["tier"]},
        "for_heart_attack": points,
        "alternatives": alternatives,
        "verdict": {
            "leaning": judge.get("leaning", "undecided"),
            "agreements": _safe_list(judge.get("agreements") or [], "judge", dropped),
            "disagreements": _safe_list(judge.get("disagreements") or [], "judge", dropped),
            "deciding_test": deciding_test,
            "missing_data": _safe_list(judge.get("missing_data") or [], "judge", dropped),
        },
        "dropped": dropped,  # shown for transparency: what the code refused and why
    }
