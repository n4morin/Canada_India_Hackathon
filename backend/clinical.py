"""The logic, with no AI in it:

1. injury_or_attack(): the checklist from the Fourth Universal Definition of Myocardial Infarction.
   Raised troponin means heart injury. A heart attack also needs troponin to be changing, plus a
   sign of poor blood flow to the heart.
2. Watches: checks whether something a doctor wrote still holds as new results arrive.
"""
import copy

import risk
from mi_features import TROP_URL

CHANGE = 0.20   # a 20% change separates new heart injury from long-standing
MATTERS = 0.05  # only speak up if being wrong would move the risk by 5 points or more


def cutoff(record):
    return TROP_URL[record["sex"]]


def troponins(record):
    """[(hours, value)] in time order."""
    return sorted(((l["hours"] or 0, l["value"]) for l in record.get("labs") or [] if l["test"] == "troponin"), key=lambda t: t[0])


def _num(v):
    return f"{v:,.0f}" if v >= 10 else f"{v:g}"


def _change_text(old, new):
    if old <= 0:  # an undetectable first troponin (0) has no percentage change; dividing by it crashed every screen showing the case
        return f"up from {_num(old)}" if new > old else f"unchanged from {_num(old)}"
    pct = round((new - old) / old * 100)
    return f"up {pct}% from {_num(old)}" if pct > 0 else f"down {-pct}% from {_num(old)}" if pct < 0 else f"unchanged from {_num(old)}"


def _changing(values):
    return max(values) / max(min(values), 1e-9) - 1 >= CHANGE


def ecg_signs(record):
    e = record.get("ecg") or {}
    found = []
    if e.get("st_segment") in ("Elevation", "Depression"):
        found.append(f"ST {e['st_segment'].lower()}")
    if e.get("t_wave") == "Inverted":
        found.append("inverted T waves")
    if e.get("q_wave") == "Pathological":
        found.append("pathological Q waves")
    return found


def _symptoms(record):
    f, r = record.get("flags") or {}, record.get("admission_reasons") or []
    chest = f.get("chest_text") or "Chest discomfort" in r
    other = [n for n, hit in (("breathlessness", f.get("sob_text") or "Shortness of breath" in r),
                              ("sweating", f.get("sweat_text") or "Sweating" in r)) if hit]
    return chest, other


def injury_or_attack(record):
    t, limit = troponins(record), cutoff(record)
    values = [v for _, v in t]
    raised = "unknown" if not t else "yes" if max(values) > limit else "no"
    changing = "unknown" if len(t) < 2 else "yes" if _changing(values) else "no"
    ecg, (chest, other) = ecg_signs(record), _symptoms(record)
    flow = "yes" if ecg or chest else "possible" if other else "no" if record.get("ecg") else "unknown"
    signs = (["chest pain"] if chest else []) + other + ecg

    if raised == "unknown":
        stage, summary = "no_troponin", "No troponin yet, so heart injury can't be assessed."
    elif raised == "no":
        stage, summary = "no_injury", "Troponin is within the normal limit so far."
    elif changing == "unknown":
        stage, summary = "injury_unclear", "Heart injury. One sample can't show whether it's new, so a repeat is needed."
    elif changing == "no":
        stage, summary = "injury_stable", "Heart injury that isn't changing, which fits a long-standing cause."
    elif flow in ("yes", "possible"):
        stage, summary = "fits_attack", "New heart injury with signs of poor blood flow. This fits the definition of a heart attack."
    else:
        stage, summary = "injury_new", "New heart injury, with no sign of poor blood flow recorded."
    reached = [True, raised == "yes", raised == "yes" and changing == "yes"]  # how far down the decision tree this patient gets
    checks = _checks(values, limit, raised, changing, flow, signs)
    return {"stage": stage, "summary": summary, "checks": [{**c, "reached": r} for c, r in zip(checks, reached)]}


def _checks(values, limit, raised, changing, flow, signs):
    return [
            {"question": "Is troponin above the limit?", "answer": raised,
             "detail": f"Highest {_num(max(values))} ng/L; limit {limit:.0f}" if values else "Not measured"},
            {"question": "Is it changing?", "answer": changing,
             "detail": f"{_num(values[-1])} ng/L, {_change_text(values[0], values[-1])}" if len(values) > 1 else "Needs a second sample"},
            {"question": "Are there signs of poor blood flow to the heart?", "answer": flow,
             "detail": ", ".join(signs).capitalize() if signs else "None recorded"}]


def troponin_chart(record):
    """Points and the limit line, ready to plot."""
    return {"unit": "ng/L", "limit": cutoff(record), "points": [{"hours": h, "value": v} for h, v in troponins(record)]}


# ---- watching what the doctor wrote ----
def _with_troponin(record, value):
    r, t = copy.deepcopy(record), troponins(record)
    r["labs"] = (r.get("labs") or []) + [{"test": "troponin", "value": value, "hours": (t[-1][0] if t else 0) + 3}]
    return r


def what_is_at_stake(record, check):
    """The model's risk if the doctor turns out right, and if they turn out wrong."""
    t, limit = troponins(record), cutoff(record)
    if check == "cannot_check":
        return None
    if check == "ecg_not_ischemic":
        wrong = copy.deepcopy(record)
        wrong["ecg"] = {**(record.get("ecg") or {}), "st_segment": "Depression", "t_wave": "Inverted"}
        right = record
    else:
        last = t[-1][1] if t else limit / 4
        right, wrong = _with_troponin(record, last), _with_troponin(record, max(last * 2, limit * 2))
    a, b = risk.probability(right), risk.probability(wrong)
    return {"risk_if_right": round(a, 4), "risk_if_wrong": round(b, 4), "matters": b - a >= MATTERS}


def check_watch(w, record, now):
    """-> (status, fact). Status: waiting, holds, broken, overdue or not_checkable."""
    t, limit, kind = troponins(record), cutoff(record), w["check"]
    before = [x for x in t if x[0] <= w["hours"]]
    after = [x for x in t if x[0] > w["hours"]]
    if kind == "cannot_check":
        return "not_checkable", ""
    if kind == "ecg_not_ischemic":
        signs = ecg_signs(record)
        return ("broken", "ECG shows " + ", ".join(signs)) if signs else ("holds" if record.get("ecg") else "waiting", "")
    if kind == "troponin_repeated":
        if after:
            return "holds", ""
        due = w["hours"] + w["due_hours"]
        if w["due_hours"] and now > due:
            return "overdue", f"Repeat troponin was due at {due:g} h. None by {now:g} h"
        return "waiting", ""
    if not after:
        return "waiting", ""
    at, new = after[-1]
    if kind == "troponin_stays_normal":
        return ("broken", f"Troponin {_num(new)} ng/L at {at:g} h, above the limit of {limit:.0f}") if new > limit else ("holds", "")
    if not before:  # nothing to compare the new sample with
        return "waiting", ""
    fact = f"Troponin {_num(new)} ng/L at {at:g} h, {_change_text(before[-1][1], new)}"
    moved = _changing([before[-1][1], new]) and max(before[-1][1], new) > limit
    if kind == "troponin_stays_flat":
        return ("broken", fact) if moved else ("holds", "")
    if kind == "heart_attack_unlikely":
        if injury_or_attack(record)["stage"] == "fits_attack":
            return "broken", fact
        return ("waiting" if moved else "holds"), ""
    return "not_checkable", ""
