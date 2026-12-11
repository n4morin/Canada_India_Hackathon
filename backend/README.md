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
| `POST /cases/{id}/diagnostic_timeout` | Run a Diagnostic Timeout on demand (see below). About 20 seconds the first time. |
| `POST /cases/{id}/medications` | Medication suggestions shaped by the patient's risk factors, each with a guideline citation (see below). About 25 seconds the first time. |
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

The agents take about 20 seconds the first time, and are instant once cached. If Cohere fails, the alert still arrives with an `error` in place of the timeout. Set `AUTO_TIMEOUT=0` to turn it off on alerts. The code is in `diagnostic_timeout.py`.

Cohere calls are retried after 1, 2 and 4 seconds if the shared rate limit is hit.

### Guideline check

Every timeout ends with `guideline_check`: each claim and each suggested test is checked against clinical guidelines. The code is in `guideline_check.py`.

1. **Rewrite.** North turns each statement into a general guideline question. Only this question leaves the app, never patient details.
2. **Gather.** Embed 5 finds the nearest passages in the guideline library (`Building/guidelines/`). Exa searches trusted guideline publishers on the web (`web_search.py`), if `EXA_API_KEY` is set.
3. **Rerank.** Rerank 5 keeps the best 3 passages. If none is relevant, the answer is `no_guideline`, and no model is asked to guess.
4. **Judge.** North, the fast model, reads only those 3 passages. It answers SUPPORTED, CONTRADICTED or NOT ADDRESSED and copies the sentence that decided it.
5. **Enforce in code.** A verdict counts only if its copied sentence is found word for word in one of the 3 passages. That passage becomes the citation. Only supported tests become `next_steps`.

It takes about 10 seconds per case, and about 3 seconds once cached. The first run on a new laptop also embeds the whole library once, which takes about a minute.

| Field | What it holds |
|---|---|
| `items[].verdict` | `supported`, `contradicted` or `no_guideline` |
| `items[].evidence` | The guideline sentence that decided it, checked word for word |
| `items[].sources` | The cited passages, with `origin` (`library` or `web`), `url` and rerank `relevance` |
| `next_steps` | Tests backed by a guideline, with their citations |
| `web_search` | `on`, `off (no EXA_API_KEY)`, or why it failed |

Web search follows Exa's own build-with-exa guidance (the plain search request with highlights, an `objective`, and an official-source preference), and is limited in code to guideline publishers such as CCS, the Canadian Journal of Cardiology, ESC, AHA, ACC, NICE, WHO and PubMed Central. To use it, add `EXA_API_KEY=...` to `.env`, from a free Exa account. Set `GUIDELINE_CHECK=0` to turn the check off.

The library holds the 2023 ESC and 2025 ACC/AHA ACS guidelines, the 2023 CCS/CAIC antiplatelet update, the Jardiance monograph, the 2024 GLP-1 periprocedural guidance, and the CAR and ESUR contrast guidance, about 1,350 passages in all. To add documents, put PDFs or extracted text in `Building/guidelines/pdfs/`, list them in `pdfs/sources.json`, and run `python guidelines/build_library.py` from `Building`. Cohere Parse reads PDF pages. The documents and their text stay out of git, so each laptop needs its own copy.

## Cohere model

The chat model is the hackathon's flagship, `command-a-plus-05-2026`, set by `COHERE_CHAT_MODEL` in `.env`. It always thinks before answering and won't let thinking be switched off, so `llm.py` caps thinking at 2048 tokens (`COHERE_THINKING_BUDGET`). Timed on Mr. Shah's note:

| Setting | Reading the note |
|---|---|
| Command A+, thinking uncapped | about 112 s |
| Command A+, thinking capped at 2048 | about 11 s, same values as before |
| Command A+, thinking capped at 512 | about 5 s, but missed a lab result |
| Old `command-a-03-2025` | about 14 to 24 s |

Changing the model or the cap changes the cache key, so the first run after a change calls Cohere again.

## Medication suggestions

`POST /cases/{id}/medications` suggests medicines for a suspected NSTEMI, shaped by this patient's kidneys, bleeding risk, diabetes, heart-failure signs and home medicines. The design comes from `reports/Medication safety flags for MI app.md`; the code is in `med_suggestions.py`.

Each suggestion names the medicine (his own home drug when he takes one, e.g. Bisoprolol) and one action: **Give, Continue, Pause, Avoid, Hold off** or **Cannot assess**. The top-level `plan` list is the one-glance version: medicine, action, cited. No doses or orders - the doctor sets those.

1. **Facts, in Python.** eGFR (CKD-EPI 2021), creatinine clearance (Cockcroft-Gault, weight read from the note), ARC-HBR bleeding risk, heart-failure signs and the home medicines by class. Nothing is asked of the doctor. Angiography within 24 h is assumed from the guidelines for a confirmed NSTEMI, and says so.
2. **Rules, one plain function each.** Thirteen of them, such as aspirin loading, P2Y12 timing, metformin and empagliflozin around contrast, beta-blocker with heart-failure signs, glucose and statin. A rule that is missing what it needs says "cannot assess" and what would tell.
3. **Citations.** Each rule's guideline statement goes through the guideline check. A suggestion is shown only if a guideline sentence, found word for word, supports it. The rest are listed in `uncited` with the reason, including when a guideline contradicts it.

| Field | What it holds |
|---|---|
| `cards` | Up to 4 cards (antithrombotic, before angiography, heart failure, metabolic), 3 items shown each, the rest in `more` |
| `cards[].items[]` | `suggestion`, `triggers` (the patient facts behind it), `evidence` (the guideline sentence) and `sources` |
| `guideline_scores` | ARC-HBR criteria met, not met and unknown, eGFR and creatinine clearance. Never a probability |
| `uncited` | Suggestions not shown, with the guideline check's verdict and reason |

No doses, no orders, and everything is labelled `DRAFT – requires clinician approval`.

### Example: Mr. Shah (synthetic demo case)

What the endpoint returns for him today. All rows are cited except the last, which says what is missing.

| Action | Medicine | Why (his risk factors) |
|---|---|---|
| Give | Aspirin loading dose | Heart-attack troponin pattern. Give it even though he takes daily aspirin |
| Hold off until PCI | Ticagrelor or prasugrel (not clopidogrel) | No pretreatment before angiography; high bleeding risk. Rule out prior stroke/TIA before prasugrel |
| Continue | Pantoprazole | High bleeding risk: plan a shorter dual antiplatelet course, radial access |
| Give | Unfractionated heparin | Early angiography expected. Creatinine clearance about 47 if enoxaparin or fondaparinux is used instead |
| Continue | Metformin | eGFR 34 is above the hold threshold of 30. Pause if acute kidney injury develops |
| Pause | Empagliflozin | Acute illness and fasting: check ketones even if glucose is normal |
| Continue | Semaglutide | Tell the sedation team: food may still be in his stomach |
| Continue | Perindopril and indapamide | Stopping them does not protect the kidneys. Cautious IV fluids because of heart-failure signs |
| Hold off | Bisoprolol | Do not increase. Pause if blood pressure falls or heart failure worsens |
| Continue | Insulin | Glucose 12.4: correction insulin, watch for low glucose while fasting |
| Continue | Atorvastatin | His current dose already counts as high intensity |
| Continue | Perindopril | ACE inhibitor recommended with his diabetes and kidney disease |
| Cannot assess | Spironolactone or eplerenone | Needs LVEF from an echocardiogram |

## Tests

`python -m pytest -q` runs everything offline. `tests/test_models_used.py` runs a whole case with Cohere replaced at its lowest level and checks that each model is really called for its job: Command A+ for reading and the debate, North for the guideline questions and judge, Embed, Rerank, Exa, and Parse in the library builder. With `RUN_LIVE_MODELS=1`, `tests/test_live_models.py` makes one real call to each of them on your keys.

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
