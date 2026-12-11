# Backend

Reads a hospital note, estimates heart attack risk, and silently watches whether what the doctor wrote still holds as results arrive.

## Run it

Needs Python 3.10 to 3.13.

1. `pip install -r requirements.txt`
2. Put your key in a `.env` file: `CO_API_KEY=...` (or `COHERE_API_KEY`).
3. `uvicorn main:app --port 8001`

If `uvicorn` isn't found, use `python -m uvicorn main:app --port 8001`.

Then open <http://localhost:8001/docs> to try every endpoint. `python demo.py` plays Mr. Shah's case, and `python -m pytest -q` runs the tests.

## Endpoints

| Endpoint | What it does |
|---|---|
| `POST /cases` | Start a patient from `{label, note}`. The LLM reads the note (about 10 seconds). |
| `POST /cases/{id}/doctor_notes` | `{text, author, hours}`. The doctor's own words, which we start watching. |
| `POST /cases/{id}/results` | `{hours, labs, vitals, ecg}`. Returns `alert`: null, or the sentences that stopped being true. |
| `POST /cases/{id}/watches/{id}/decision` | `{decision: "stand_by" or "revise", reason}` |
| `GET /cases`, `GET /cases/{id}` | The ward list, and one patient. |
| `POST /cases/{id}/diagnostic_timeout` | Run a Diagnostic Timeout on demand (see below). About 25 seconds the first time. |
| `POST /predict`, `POST /what_if` | Just the risk model, no LLM. |
| `GET /health`, `GET /model/info` | Status, and the model's metrics. |

To show the alert: create a case from `examples/mr_shah_arrival.md`, send `examples/doctor_assessment.txt` as the doctor's note with `hours: 1`, then send `{"hours": 3, "labs": [{"test": "troponin", "value": 342}]}`.

## Diagnostic Timeout

When an alert fires, three Cohere agents pause to argue the case. It's attached to the alert as `alert.diagnostic_timeout` and kept in the case's `timeouts` list.

| Part | What it does |
|---|---|
| `for_heart_attack` | Up to 5 points arguing it's a heart attack |
| `alternatives` | Up to 3 other explanations (heart failure, PE, kidney-related troponin…), each with findings `supporting` it, findings `against` it, and a `distinguishing_test` |
| `verdict` | `leaning`, `agreements`, `disagreements`, the `deciding_test`, and `missing_data` |
| `model` | The risk, copied from the model by code. The agents never see or write a risk number. |
| `dropped` | Anything the code refused, and why |

Checked in code: every piece of evidence must be a word-for-word quote from the note, the doctor's notes or the results (with its `source`), or one of the model's risk factors. Text that states a probability or a dose is dropped. Only tests are suggested, never treatment. Everything is labelled `DRAFT – requires clinician approval`.

The agents take about 25 seconds the first time, and are instant once cached. If Cohere fails, the alert still arrives with an `error` in place of the timeout. Set `AUTO_TIMEOUT=0` to turn it off on alerts. The code is in `diagnostic_timeout.py`.

Cohere calls are retried after 1, 2 and 4 seconds if the shared rate limit is hit.

## Data for charts

All of it comes with `GET /cases/{id}`:

| Chart | Field |
|---|---|
| How the risk built up, step by step | `build_up`: `step`, `detail`, `probability`, `change` |
| Risk as results arrive | `risk_history` |
| Troponin trend with its limit | `troponin`: `points`, `limit` |
| What drives the risk | `risk.top_factors`: `label`, `points` |
| Injury or attack decision tree | `injury_or_attack.checks`: `question`, `answer`, and `reached` for lighting up the path |
| Highlights in the doctor's note | `watches`: `note` (which note), `start`, `end`, `status` |

## Who does what

| File | Job |
|---|---|
| `reading.py`, `llm.py` | Cohere reads text. It never judges, and every quote is checked against the note. |
| `risk.py`, `mi_features.py` | The trained model. Don't edit `mi_features.py`: the model needs it as is. |
| `clinical.py` | The logic: injury or attack, and whether what the doctor wrote still holds. |
| `diagnostic_timeout.py` | The three agents, and the code that checks what they say. |
| `main.py` | The API. Cases live in memory, so restarting clears them. |

Cohere's replies are saved in `artifacts/llm_cache`, so a rehearsed demo works offline. Delete that folder to start fresh.
