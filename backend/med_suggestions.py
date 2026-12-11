"""Medication suggestions for a suspected heart attack (NSTEMI), shaped by the patient's risk factors.

WHY it exists: in the emergency department the treating doctor has to weigh guideline drug choices
against this patient's kidneys, bleeding risk, diabetes, heart-failure signs and home medications, all
at once. This module lays those considerations out, each with the patient facts that triggered it and a
guideline sentence that backs it. Design from reports/Medication safety flags for MI app.md.

How it decides (code, not a language model):
  1. Facts      - eGFR, creatinine clearance, bleeding-risk criteria (ARC-HBR), heart-failure signs and
                  the home medication list are worked out in Python from the record, findings and note.
                  Nothing is asked of the doctor: what can't be found is reported as unknown.
  2. Rules      - one plain function per suggestion. Each returns a suggestion, a "cannot assess"
                  saying what is missing, or nothing.
  3. Citation   - each suggestion carries a fixed guideline statement, which the guideline check
                  (guideline_check.py) verifies against the guideline library. A suggestion is only
                  shown if a guideline sentence, found word for word, supports it. The rest are listed
                  as "no guideline citation found", never silently dropped.

Each suggestion names the medicine (his own drug, when he already takes it) and an action: give,
continue, pause, avoid or hold off. What it never does: give a dose, place an order, or state a
probability (the ML model owns those).
Everything is labelled as a draft for the clinician.
"""
import re

import clinical
import guideline_check
from safety import is_safe_text

LABEL = "DRAFT – requires clinician approval"
CARDS = ["Antithrombotic plan", "Home medicines before angiography", "Heart failure medicines", "Metabolic and prevention"]
ITEMS_SHOWN_PER_CARD = 3  # more than this and doctors stop reading (alert-fatigue evidence in the report)

# Home medicines, by class. Matched as whole words in the medication findings (or the note).
DRUG_CLASSES = {
    "aspirin": ["acetylsalicylic acid", "aspirin", "asa"],
    "p2y12": ["clopidogrel", "ticagrelor", "prasugrel"],
    "anticoagulant": ["warfarin", "apixaban", "rivaroxaban", "dabigatran", "edoxaban"],
    "metformin": ["metformin"],
    "sglt2": ["empagliflozin", "dapagliflozin", "canagliflozin", "ertugliflozin"],
    "glp1": ["semaglutide", "liraglutide", "dulaglutide", "tirzepatide", "exenatide"],
    "insulin": ["insulin", "glargine", "detemir", "degludec", "lispro", "aspart"],
    "beta_blocker": ["bisoprolol", "metoprolol", "atenolol", "carvedilol", "propranolol", "nebivolol"],
    "acei_arb": ["perindopril", "ramipril", "lisinopril", "enalapril", "losartan", "valsartan", "candesartan",
                 "irbesartan", "telmisartan"],
    "diuretic": ["indapamide", "hydrochlorothiazide", "chlorthalidone", "furosemide"],
    "statin": ["atorvastatin", "rosuvastatin", "simvastatin", "pravastatin"],
    "ppi": ["pantoprazole", "omeprazole", "esomeprazole", "rabeprazole", "lansoprazole"],
    "nsaid": ["ibuprofen", "naproxen", "diclofenac", "celecoxib"],
}
_HF_SIGNS = re.compile(r"crackles|rales|pulmonary (vascular )?congestion|pulmonary o?edema|elevated jvp", re.I)


# ---- step 1: facts ----
def _lab(record, test):
    """Latest value of a lab, or None."""
    values = [l for l in record.get("labs") or [] if l["test"] == test and l.get("value") is not None]
    return sorted(values, key=lambda l: l.get("hours") or 0)[-1]["value"] if values else None


def egfr(creatinine_umol, age, sex):
    """CKD-EPI 2021 (race-free) eGFR in mL/min/1.73 m². The kidney rules in the guidelines use it."""
    scr = creatinine_umol / 88.4
    female = sex == "F"
    kappa, alpha = (0.7, -0.241) if female else (0.9, -0.302)
    value = 142 * min(scr / kappa, 1) ** alpha * max(scr / kappa, 1) ** -1.200 * 0.9938 ** age
    return value * 1.012 if female else value


def creatinine_clearance(creatinine_umol, age, sex, weight_kg):
    """Cockcroft-Gault, mL/min. Anticoagulant kidney cut-offs are set on this, not on eGFR."""
    value = (140 - age) * weight_kg / (0.815 * creatinine_umol)
    return value * 0.85 if sex == "F" else value


def _weight(note):
    found = re.search(r"weight\W{0,3}(\d{2,3}(?:\.\d)?)\s*kg", note or "", re.I)
    return float(found.group(1)) if found else None


def home_medicines(case):
    """-> {class: [the words that named it]}. Uses the medication findings, or the note while those load."""
    findings = case.get("findings")
    texts = [f["quote"] for f in findings or [] if f.get("category") == "medication"]
    if not texts:
        texts = (case.get("note") or "").splitlines()
    found = {}
    for text in texts:
        for drug_class, names in DRUG_CLASSES.items():
            for name in names:
                if re.search(rf"\b{re.escape(name)}\b", text, re.I) and not re.search(r"\b(no|not on|denies|stopped)\b", text, re.I):
                    found.setdefault(drug_class, []).append(text.strip())
                    break
    return found


def facts(case):
    """Everything the rules need, worked out from what the app already has. Unknown means None."""
    record, note = case["record"], case.get("note") or ""
    age, sex = record.get("age"), record.get("sex")
    creatinine, hb, glucose = _lab(record, "creatinine"), _lab(record, "haemoglobin"), _lab(record, "glucose")
    weight = _weight(note)
    conditions = set(record.get("comorbidities") or [])  # names from reading.CONDITIONS, backed by the note
    findings_text = " ".join(f["quote"] for f in case.get("findings") or [])
    out = {
        "age": age, "sex": sex, "weight_kg": weight, "creatinine": creatinine, "haemoglobin": hb,
        "glucose": glucose, "potassium": _lab(record, "potassium"), "platelets": _lab(record, "platelets"),
        "egfr": round(egfr(creatinine, age, sex)) if creatinine and age and sex else None,
        "crcl": round(creatinine_clearance(creatinine, age, sex, weight)) if creatinine and age and sex and weight else None,
        "diabetes": "Diabetes" in conditions,
        "kidney_disease": "Chronic kidney disease" in conditions,
        # Not written down is unknown, not "no": the note may simply not mention it.
        "prior_stroke": True if "Cerebrovascular disease" in conditions else None,
        "cancer": True if "Malignancy" in conditions else None,
        "liver_disease": True if "Moderate or severe liver disease" in conditions else None,
        "hf_signs": bool("Congestive heart failure" in conditions or _HF_SIGNS.search(findings_text) or _HF_SIGNS.search(note)),
        "medicines": home_medicines(case),
        # Heart attack pattern from the rule-based troponin checklist (clinical.py), not from a model.
        "nstemi": clinical.injury_or_attack(record)["stage"] in ("fits_attack", "injury_new"),
    }
    # The guidelines advise angiography within 24 h for a confirmed NSTEMI (ESC 2023, IIa A), so that is
    # the plan assumed here. Stated on screen as an assumption, not asked of the doctor.
    out["angiography"] = "within 24 h (assumed from guidelines)" if out["nstemi"] else None
    out["bleeding_risk"] = arc_hbr(out)
    return out


def arc_hbr(f):
    """ARC-HBR high bleeding risk: at least 1 major or 2 minor criteria. Only criteria the app can see are
    counted; the rest are listed as unknown, so the doctor knows what could still add to it."""
    major, minor = [], []
    if "anticoagulant" in f["medicines"]:
        major.append("on an oral anticoagulant")
    if f["egfr"] is not None:
        if f["egfr"] < 30:
            major.append(f"eGFR {f['egfr']} (below 30)")
        elif f["egfr"] < 60:
            minor.append(f"eGFR {f['egfr']} (30 to 59)")
    if f["haemoglobin"] is not None:
        low_minor = 130 if f["sex"] == "M" else 120
        if f["haemoglobin"] < 110:
            major.append(f"haemoglobin {f['haemoglobin']:g} g/L (below 110)")
        elif f["haemoglobin"] < low_minor:
            minor.append(f"haemoglobin {f['haemoglobin']:g} g/L (110 to {low_minor - 1})")
    if f["platelets"] is not None and f["platelets"] < 100:
        major.append(f"platelets {f['platelets']:g} (below 100)")
    if f["age"] is not None and f["age"] >= 75:
        minor.append(f"age {f['age']}")
    if "nsaid" in f["medicines"]:
        minor.append("long-term NSAID")
    if f["liver_disease"]:
        major.append("moderate or severe liver disease")
    if f["prior_stroke"]:
        minor.append("previous stroke (major if recent or a brain bleed: check)")
    unknown = ["previous bleeding"]
    if f["cancer"]:
        unknown.append("cancer is recorded: major criterion if active in the last 12 months")
    else:
        unknown.append("active cancer")
    if not f["prior_stroke"]:
        unknown.append("previous stroke or brain bleed")
    if not f["liver_disease"]:
        unknown.append("liver cirrhosis")
    if f["platelets"] is None:
        unknown.append("platelet count")
    return {"high": len(major) >= 1 or len(minor) >= 2, "major": major, "minor": minor, "unknown": unknown}


# ---- step 2: rules ----
# Each rule takes the facts and returns None (doesn't apply) or one suggestion with:
#   medicine  - the drug, by his own home drug name when he already takes it
#   action    - Give, Continue, Pause, Avoid, Hold off, or Cannot assess
#   suggestion, triggers (the facts that fired it), tier (1 = most important), card,
#   statement - the guideline claim the citation must support.
# No doses: the doctor sets those (doses would also make this regulated medical-device software).
GIVE, CONTINUE, PAUSE, AVOID, HOLD_OFF, CANNOT = "Give", "Continue", "Pause", "Avoid", "Hold off", "Cannot assess"


def _item(rule_id, card, tier, medicine, action, suggestion, triggers, statement):
    return {"id": rule_id, "card": card, "tier": tier, "medicine": medicine, "action": action,
            "title": f"{action}: {medicine}", "suggestion": suggestion, "triggers": triggers,
            "statement": statement, "status": "cannot_assess" if action == CANNOT else "suggested"}


def _drug(f, drug_class, fallback):
    """His own drug's name for a class (e.g. "Bisoprolol"), or the fallback if he isn't on one."""
    for text in f["medicines"].get(drug_class, []):
        for name in DRUG_CLASSES[drug_class]:
            if re.search(rf"\b{re.escape(name)}\b", text, re.I):
                return "Aspirin" if name in ("asa", "acetylsalicylic acid") else name.capitalize()
    return fallback


def _high_intensity_statin(f):
    """Atorvastatin 40 to 80 mg or rosuvastatin 20 to 40 mg counts as high intensity. -> True, False or None."""
    for text in f["medicines"].get("statin", []):
        dose = re.search(r"(\d+)\s*mg", text, re.I)
        if dose and re.search(r"atorvastatin", text, re.I):
            return int(dose.group(1)) >= 40
        if dose and re.search(r"rosuvastatin", text, re.I):
            return int(dose.group(1)) >= 20
    return None


def rule_aspirin(f):
    if not f["nstemi"]:
        return None
    on_it = "aspirin" in f["medicines"]
    return _item("aspirin", CARDS[0], 1, "Aspirin", GIVE,
                 "Give an aspirin loading dose now, even though he takes daily aspirin; check when he took the last one."
                 if on_it else "Give an aspirin loading dose now.",
                 ["heart attack pattern on troponin"] + (["already on daily aspirin"] if on_it else []),
                 "Aspirin loading is recommended for patients with acute coronary syndrome, including those already taking aspirin.")


def rule_p2y12(f):
    if not f["nstemi"]:
        return None
    triggers = ["heart attack pattern on troponin", f"angiography {f['angiography']}"]
    if f["prior_stroke"]:
        choice = "Ticagrelor (not prasugrel, because of his previous stroke)"
        triggers.append("previous stroke")
    elif f["age"] is not None and f["age"] >= 75 or f["weight_kg"] is not None and f["weight_kg"] < 60:
        choice = "Ticagrelor (prasugrel needs caution at age 75 or over, or under 60 kg)"
    else:
        choice = "Ticagrelor or prasugrel"
    text = (f"Give a second antiplatelet at the time of PCI, not before: {choice}, in preference to clopidogrel. "
            "Hold off routine pretreatment while angiography is expected within 24 h.")
    if f["bleeding_risk"]["high"]:
        text += " His high bleeding risk is another reason not to pretreat."
        triggers.append("high bleeding risk (ARC-HBR)")
    if not f["prior_stroke"]:
        text += " Check there has been no stroke or TIA before choosing prasugrel."
    return _item("p2y12", CARDS[0], 1, choice.split(" (")[0], HOLD_OFF + " until PCI", text, triggers,
                 "Routine pre-treatment with a P2Y12 receptor inhibitor in NSTE-ACS patients in whom coronary anatomy is not known and early invasive management is planned is not recommended.")


def rule_bleeding(f):
    hbr = f["bleeding_risk"]
    if not f["nstemi"] or not hbr["high"]:
        return None
    ppi = _drug(f, "ppi", None)
    text = "High bleeding risk: plan a shorter course of dual antiplatelet therapy after PCI and radial access."
    text += f" Continue {ppi} to protect the stomach." if ppi else " Add a proton pump inhibitor to protect the stomach."
    return _item("bleeding", CARDS[0], 1, ppi or "Proton pump inhibitor", CONTINUE if ppi else GIVE, text,
                 hbr["major"] + hbr["minor"],
                 "In patients at high bleeding risk, a shorter duration of dual antiplatelet therapy should be considered after PCI.")


def rule_anticoagulant(f):
    if not f["nstemi"]:
        return None
    triggers = ["heart attack pattern on troponin"]
    text = "Give unfractionated heparin now, as angiography is expected early."
    if f["crcl"] is not None:
        triggers.append(f"creatinine clearance about {f['crcl']} mL/min")
        text += f" If enoxaparin or fondaparinux is used instead, creatinine clearance is about {f['crcl']} mL/min."
    else:
        text += " Weight is unknown, so creatinine clearance can't be worked out for enoxaparin or fondaparinux."
    return _item("anticoagulant", CARDS[0], 2, "Unfractionated heparin", GIVE, text, triggers,
                 "Parenteral anticoagulation is recommended for all patients with acute coronary syndrome at the time of diagnosis.")


def rule_metformin(f):
    if "metformin" not in f["medicines"] or not f["angiography"] or f["egfr"] is None or f["egfr"] >= 60:
        return None
    if f["egfr"] <= 30:
        action = PAUSE
        text = f"Pause metformin at the time of contrast (eGFR {f['egfr']}), and restart once kidney function is stable."
    else:
        action = CONTINUE
        text = (f"Continue metformin: eGFR {f['egfr']} is above the hold threshold of 30 in Canadian radiology guidance. "
                "Pause it if acute kidney injury develops, and recheck kidney function after the procedure.")
    return _item("metformin", CARDS[1], 1, "Metformin", action, text,
                 [f"eGFR {f['egfr']}", "on metformin", "contrast expected"] + (["heart failure signs"] if f["hf_signs"] else []),
                 "In patients with eGFR of 30 or below or acute kidney injury, metformin should be held at the time of contrast administration.")


def rule_sglt2(f):
    if "sglt2" not in f["medicines"] or not f["nstemi"]:
        return None
    drug = _drug(f, "sglt2", "SGLT2 inhibitor")
    return _item("sglt2", CARDS[1], 1, drug, PAUSE,
                 f"Pause {drug} during this acute admission and check ketones, even if glucose is normal. Restart when he is eating and stable.",
                 [f"on {drug}", "acute serious illness", "likely fasting for angiography"],
                 "Treatment with empagliflozin should be interrupted in patients hospitalized for acute serious medical illness, and ketone levels monitored.")


def rule_glp1(f):
    if "glp1" not in f["medicines"] or not f["angiography"]:
        return None
    drug = _drug(f, "glp1", "GLP-1 drug")
    return _item("glp1", CARDS[1], 2, drug, CONTINUE,
                 f"Continue {drug} (a weekly dose can't be held in time), but tell the sedation team: stomach contents "
                 "are more likely to be retained, so plan the airway with that in mind.",
                 [f"on {drug}", "sedation likely for angiography"],
                 "Patients taking GLP-1 receptor agonists are more likely to have retained gastric contents before sedation or anesthesia.")


def rule_acei_contrast(f):
    on_them = [c for c in ("acei_arb", "diuretic") if c in f["medicines"]]
    if not on_them or not f["angiography"] or f["egfr"] is None or f["egfr"] >= 60:
        return None
    names = [_drug(f, c, c) for c in on_them]
    text = f"Continue {' and '.join(names)} around contrast: routinely stopping them doesn't protect the kidneys."
    if f["hf_signs"]:
        text += " Give IV fluids cautiously, because he has signs of heart failure."
    return _item("acei_contrast", CARDS[1], 3, " and ".join(names), CONTINUE, text,
                 [f"eGFR {f['egfr']}"] + [f"on {n}" for n in names] + (["heart failure signs"] if f["hf_signs"] else []),
                 "Withholding ACE inhibitors or diuretics before contrast is not routinely recommended to prevent contrast-associated acute kidney injury.")


def rule_beta_blocker(f):
    if not f["nstemi"] or not f["hf_signs"]:
        return None
    drug = _drug(f, "beta_blocker", None)
    if drug:
        text = (f"Hold off increasing {drug}, and pause it if blood pressure falls or heart failure worsens: signs of "
                "acute heart failure are a reason not to push beta-blockade early. Reassess after 24 h.")
    else:
        text = "Avoid starting a beta-blocker now: signs of acute heart failure are a reason not to start one early. Reassess after 24 h."
    return _item("beta_blocker", CARDS[2], 1, drug or "Beta-blocker", HOLD_OFF if drug else AVOID, text,
                 ["crackles or lung congestion"] + ([f"on {drug}"] if drug else []),
                 "Beta-blockers should not be started early in patients with signs of acute heart failure or at risk of cardiogenic shock.")


def rule_mra(f):
    if not f["nstemi"] or not (f["diabetes"] or f["hf_signs"]):
        return None
    return _item("mra", CARDS[2], 3, "Spironolactone or eplerenone", CANNOT,
                 "Can't decide yet: these are indicated only if heart pumping strength (LVEF) is 40% or less. "
                 "An echocardiogram would tell; mind his kidney function and potassium if started.",
                 (["diabetes"] if f["diabetes"] else []) + (["heart failure signs"] if f["hf_signs"] else []), "")


def rule_glucose(f):
    if f["glucose"] is None or f["glucose"] < 11.1:
        return None
    insulin = "insulin" in f["medicines"]
    text = f"Glucose is {f['glucose']:g} mmol/L: give insulin as needed to bring it under control, checking glucose often."
    if insulin:
        text += " Continue his basal insulin but watch for low glucose while he is fasting."
    return _item("glucose", CARDS[3], 1, "Insulin", GIVE if not insulin else CONTINUE, text,
                 [f"glucose {f['glucose']:g} mmol/L"] + (["on insulin"] if insulin else []),
                 "Glucose monitoring is recommended in patients with acute coronary syndrome and hyperglycaemia, avoiding hypoglycaemia.")


def rule_statin(f):
    if not f["nstemi"]:
        return None
    drug = _drug(f, "statin", None)
    high = _high_intensity_statin(f)
    if drug and high:
        action, text = CONTINUE, f"Continue {drug}: his current dose already counts as high intensity. Check LDL to see if more lowering is needed."
    elif drug:
        action, text = GIVE, f"Increase {drug} to a high-intensity dose."
    else:
        action, text = GIVE, "Give a high-intensity statin (atorvastatin or rosuvastatin) as early as possible."
    return _item("statin", CARDS[3], 2, drug or "Atorvastatin or rosuvastatin", action, text,
                 ["heart attack pattern on troponin"] + ([f"on {drug}"] if drug else []),
                 "High-intensity statin therapy is recommended as early as possible for all patients with acute coronary syndrome.")


def rule_acei(f):
    if not f["nstemi"] or not (f["diabetes"] or f["kidney_disease"]):
        return None
    drug = _drug(f, "acei_arb", None)
    reasons = (["diabetes"] if f["diabetes"] else []) + (["kidney disease"] if f["kidney_disease"] else [])
    return _item("acei", CARDS[3], 3, drug or "ACE inhibitor", CONTINUE if drug else GIVE,
                 (f"Continue {drug}: an ACE inhibitor is recommended with his " if drug else "Give an ACE inhibitor: recommended with ")
                 + " and ".join(reasons) + ". Watch potassium and kidney function.",
                 reasons,
                 "ACE inhibitors improve outcomes in patients after myocardial infarction who also have diabetes, chronic kidney disease or hypertension.")


RULES = [rule_aspirin, rule_p2y12, rule_bleeding, rule_anticoagulant, rule_metformin, rule_sglt2, rule_glp1,
         rule_acei_contrast, rule_beta_blocker, rule_mra, rule_glucose, rule_statin, rule_acei]


# ---- step 3: citations, and the whole thing ----
def suggest(case):
    """-> {label, facts, guideline_scores, cards, uncited}. Raises llm.LLMError if Cohere fails."""
    f = facts(case)
    # Our own templates, but checked anyway: a suggestion that states a dose or a risk number is never shown.
    items = [item for item in (rule(f) for rule in RULES) if item and is_safe_text(item["suggestion"])]

    to_check = [i for i in items if i["status"] == "suggested"]
    checked = guideline_check.check([{"kind": "medication", "statement": i["statement"]} for i in to_check])["items"] if to_check else []
    shown, uncited = [], []
    for item, check in zip(to_check, checked):
        if check["verdict"] == guideline_check.SUPPORTED:
            shown.append({**item, "evidence": check["evidence"], "sources": check["sources"]})
        else:  # the hard rule: no guideline citation, no suggestion. Listed so nothing disappears silently.
            uncited.append({"id": item["id"], "title": item["title"], "verdict": check["verdict"],
                            "reason": check["reason"], "sources": check["sources"]})
    shown += [i for i in items if i["status"] == "cannot_assess"]

    cards = []
    for name in CARDS:
        in_card = sorted([i for i in shown if i["card"] == name], key=lambda i: i["tier"])
        if in_card:
            cards.append({"card": name, "items": in_card[:ITEMS_SHOWN_PER_CARD], "more": in_card[ITEMS_SHOWN_PER_CARD:]})
    # One line per medicine, for a doctor who reads nothing else: what to do, and whether it is cited.
    plan = [{"medicine": i["medicine"], "action": i["action"], "cited": bool(i.get("sources")), "card": i["card"]}
            for card in cards for i in card["items"] + card["more"]]
    return {
        "label": LABEL,
        "plan": plan,
        "facts": {k: v for k, v in f.items() if k not in ("bleeding_risk", "medicines")} | {"medicines": sorted(f["medicines"])},
        # Separate from the ML probability on purpose: these are guideline criteria, not a chance of MI.
        "guideline_scores": {"bleeding_risk_arc_hbr": f["bleeding_risk"], "egfr": f["egfr"], "creatinine_clearance": f["crcl"]},
        "cards": cards,
        "uncited": uncited,
    }
