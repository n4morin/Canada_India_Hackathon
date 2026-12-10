"""Walk Mr. Shah's afternoon through a running server.

    uvicorn main:app --port 8001      (in one terminal)
    python demo.py                    (in another)
"""
import sys
import time
from pathlib import Path

import httpx

EX = Path(__file__).resolve().parent / "examples"
api = httpx.Client(base_url=sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8001", timeout=120)


def call(method, path, **kw):
    t = time.time()
    r = api.request(method, path, **kw)
    if r.is_error:
        sys.exit(f"{method} {path} -> {r.status_code}: {r.text}")
    return r.json(), time.time() - t


def show(case):
    print(f"   risk {case['risk']['probability']:.0%} ({case['risk']['tier']}) | {case['injury_or_attack']['summary']}")


print("1. He arrives. The LLM reads the note.")
case, secs = call("POST", "/cases", json={"label": "Mr. Shah", "note": (EX / "mr_shah_arrival.md").read_text(encoding="utf-8")})
print(f"   took {secs:.1f}s | problems: {case['problems'] or 'none'}")
print(f"   main reasons: {case['record']['admission_reasons']} | conditions: {case['record']['comorbidities']}")
print(f"   true flags: {[k for k, v in case['record']['flags'].items() if v]} | ECG: {[v for v in case['record']['ecg'].values() if v]}")
show(case)

print("\n2. The doctor writes their assessment, as usual.")
out, secs = call("POST", f"/cases/{case['id']}/doctor_notes", json={"author": "Dr. Lee", "hours": 1, "text": (EX / "doctor_assessment.txt").read_text(encoding="utf-8")})
print(f"   took {secs:.1f}s | alert shown: {out['alert']}")
for w in out["case"]["watches"]:
    s = w["at_stake"]
    print(f"   watching: \"{w['quote']}\" [{w['check']}]" + (f" risk {s['risk_if_right']:.0%} if right, {s['risk_if_wrong']:.0%} if wrong" if s else ""))

for value, what in ((342, "3. The repeat troponin comes back at 342."),):
    print("\n" + what)
    out, secs = call("POST", f"/cases/{case['id']}/results", json={"hours": 3, "labs": [{"test": "troponin", "value": value}]})
    print(f"   took {secs:.1f}s")
    if out["alert"]:
        print("   ALERT:", "; ".join(out["alert"]["facts"]))
        for s in out["alert"]["sentences"]:
            print(f"     {s['author']} wrote at {s['written_at']:g} h: \"{s['quote']}\"")
    show(out["case"])

print("\n4. Meanwhile, the details the model can't use have loaded.")
for _ in range(60):
    case, _secs = call("GET", f"/cases/{case['id']}")
    if case["findings"] is not None:
        break
    time.sleep(1)
for f in case["findings"] or []:
    print(f"   {f['category']:14s} {f['quote']}")
