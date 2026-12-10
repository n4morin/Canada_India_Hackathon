"""Turn the LLM's extraction into a patient record for the model.

The LLM copies lab and vital values exactly as written; all unit conversion happens
here, so no arithmetic is left to the LLM. Returns (payload, problems): any problem
should go back to the LLM or the user instead of being silently dropped.
"""
# multiply by this to get the model's unit
FACTOR = {
    "troponin": {"ng/L": 1, "pg/mL": 1, "ng/mL": 1000},
    "creatinine": {"umol/L": 1, "mg/dL": 88.4},
    "glucose": {"mmol/L": 1, "mg/dL": 1 / 18.016},
    "urea": {"mmol/L": 1, "mg/dL": 0.1665, "mg/dL BUN": 0.357},
    "haemoglobin": {"g/L": 1, "g/dL": 10},
    "potassium": {"mmol/L": 1, "mEq/L": 1},
    "sodium": {"mmol/L": 1, "mEq/L": 1},
    "wbc": {"10^9/L": 1, "10^3/uL": 1, "/uL": 0.001},
    "hr": {"beats/min": 1}, "sbp": {"mmHg": 1}, "dbp": {"mmHg": 1}, "respiratory_rate": {"breaths/min": 1}, "temperature": {"C": 1},
}
# generous plausibility limits in the model's unit; outside them is almost certainly a misread number or unit
PLAUSIBLE = {"troponin": (0, 100000), "creatinine": (10, 2500), "glucose": (0.5, 80), "urea": (0.5, 100), "haemoglobin": (20, 250),
             "potassium": (1, 10), "sodium": (90, 190), "wbc": (0.05, 500), "hr": (20, 250), "sbp": (40, 300), "dbp": (15, 200),
             "respiratory_rate": (4, 70), "temperature": (25, 45)}


def _convert(name, value, unit):
    if name == "temperature" and unit == "F":
        return (value - 32) * 5 / 9
    f = FACTOR[name].get(unit)
    return None if f is None else value * f


UNIT = {name: next(iter(units)) for name, units in FACTOR.items()}  # the model's own unit for each measurement


def clean(items, key):
    """Convert units and drop anything impossible. key is "test" for labs, "type" for vitals."""
    out, problems = [], []
    for it in items:
        name, unit = it[key], it.get("unit") or UNIT[it[key]]
        v = _convert(name, it["value"], unit)
        lo, hi = PLAUSIBLE[name]
        if v is None:
            problems.append(f"{name}: unit '{unit}' does not fit (value {it['value']})")
        elif not lo <= v <= hi:
            problems.append(f"{name}: {it['value']} {unit} is implausible")
        else:
            out.append({key: name, "value": round(v, 4), "hours": it["hours"]})
    return out, problems


def to_api_payload(extraction):
    p = extraction["patient"]
    labs, bad_labs = clean(p["labs"], "test")
    vitals, bad_vitals = clean(p["vitals"], "type")
    problems = bad_labs + bad_vitals
    if len(p["admission_reasons"]) > 2:
        problems.append("more than 2 admission reasons: the model only ever saw 1 or 2, so keep the main ones")
    if not 18 <= p["age"] <= 120:
        problems.append(f"age {p['age']} is outside 18-120")
    ecg = p["ecg"]
    payload = {
        "age": p["age"], "sex": p["sex"], "comorbidities": sorted(set(p["comorbidities"])),
        "admission_reasons": list(dict.fromkeys(p["admission_reasons"]))[:2],
        "complaint_text": None,  # never send real notes here: its keyword rules ignore negation
        "flags": p["flags"], "labs": labs, "vitals": vitals,
        "ecg": {k: (None if v == "Not stated" else v) for k, v in ecg.items() if k != "done"} if ecg["done"] else None,
    }
    return payload, problems
