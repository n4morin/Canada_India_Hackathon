# CARE — Coronary Attack Risk Evaluator

**Decision support for suspected heart attacks in the emergency department.** CARE reads a patient's admission note, estimates their heart-attack risk with a calibrated machine-learning model, keeps checking the doctor's own reasoning as new troponin and ECG results arrive, and suggests medicines, each backed by a guideline sentence it can cite word for word.

> ⚠️ **Hackathon prototype.** Not a medical device and not clinical advice. Use **synthetic patient notes only**. Every suggestion is labelled `DRAFT – requires clinician approval`.

![Assess: what drives Mr. Shah's 56% heart-attack risk. Switch any group of evidence off to see the risk without it](docs/screenshots/assess.png)
*Assess: each group of evidence adds to the risk. Thicker lines matter more, and switching one off shows the risk without it.*

![Treat: medicine changes with the guideline sentence behind each one](docs/screenshots/treat.png)
*Treat: medicines coming in, going out or changing, each with the patient facts behind it and a cited guideline sentence.*

---

## Why

Heart attacks without ST elevation (NSTEMI) are hard to spot. Symptoms are often atypical (Mr. Shah, our demo patient, has breathlessness and sweating but *no chest pain*), troponin can be raised by kidney disease or heart failure, and the answer usually comes from a **repeat** troponin hours later. By then the doctor has already written a working diagnosis, and new results can quietly contradict it.

CARE is built around three ideas:

1. **The number comes from a model, not a chatbot.** Risk comes from our own trained, calibrated ML model. The language model never writes or sees a probability.
2. **Language models read and write. Code checks the facts.** Cohere extracts facts from notes, drafts text and argues the case. Python code then rejects anything that isn't a word-for-word quote, any invented number, and any dose.
3. **Every claim is cited or left out.** Suggestions and next tests are shown only when a guideline sentence supports them, and code confirms that sentence word for word.

## What it does

The doctor follows each patient through five steps:

| Step | What happens |
|---|---|
| **1. Record** | Drop in PDFs, photos or scans of the note, paste text, or let a hospital system write into `Building/inbox/`. Scans go through **Cohere Parse**. Misspelled medicines are flagged against a medicine list and RxNorm. **Cohere Command** copies the facts into a structured record, and the doctor confirms them on a *"Did we read this right?"* screen with each fact highlighted in the note. |
| **2. Assess** | The ML model gives a risk tier (**clear / observe / act**) with the factors behind it, a step-by-step build-up of the risk, and an *injury vs. attack* decision tree. Cohere drafts the doctor's note in their own clipped style. Any sentence with an unsupported number or a dose is removed. |
| **3. Repeat troponin** | New results update the risk at once, with no LLM call. CARE watches the assumptions in the doctor's note, and when a result breaks one (for example, a troponin that nearly doubles under a "heart failure" diagnosis), it highlights the sentence that no longer holds. **"What doesn't fit?"** lists findings the doctor's diagnosis doesn't explain. |
| **4. Decide** | The doctor chooses the plan. If they disagree with the model, they give a reason, which goes into an override log. A **learning report** summarizes the patterns in those overrides. |
| **5. Treat** | Medicine suggestions (**Give / Continue / Pause / Avoid / Hold off / Cannot assess**) based on the patient's kidneys, bleeding risk (ARC-HBR), diabetes, heart-failure signs and home medicines. No doses. Each one cites a guideline. |

When results contradict the working diagnosis, the backend can also run a **Diagnostic Timeout**: three Cohere agents (Advocate, Challenger, Judge) argue the case and name the single test that would settle it.

## How it works

```mermaid
flowchart LR
    A[Note: PDF / photo / text] -->|Cohere Parse| B[Text]
    B --> C[Spelling check<br/>medicines.txt + RxNorm]
    B -->|Cohere Command<br/>JSON schema| D[Structured record]
    D -->|code: quotes must match<br/>word for word| E[Doctor confirms]
    E --> F[ML risk model<br/>mi_model.joblib]
    F --> G[Risk tier + factors]
    E --> H[Doctor's note → watched assumptions]
    I[New troponin / ECG] --> F
    I --> H
    H --> J[Alert: sentence no longer holds]
    E --> K[Medicine rules in Python]
    K --> L[Guideline check<br/>North · Embed · Rerank · Exa]
    L -->|cited only| M[Suggestions]
```

### The risk model

A blend of a logistic regression and an Explainable Boosting Machine (`interpret`), trained on **12,000 admissions (637 heart attacks)** using 83 features: troponin values and how fast they rise, ECG changes, symptoms, comorbidities, labs and vitals.

| Metric (held-out validation, n = 3,000) | Blend |
|---|---|
| AUROC | **0.882** |
| AUPRC | 0.422 (event rate 5.3%) |
| Brier score | 0.039 |
| Calibration slope / intercept | 0.999 / 0.034 |

Thresholds turn the probability into three tiers:

- **Clear** (17% of patients): negative predictive value **99.8%**. Thresholds were set so that at most 1% of heart attacks land here.
- **Act** (4% of patients): positive predictive value **50%**.
- **Observe**: everyone else, who need a repeat troponin.

`Building/explain.py` explains each score from the model's own sub-models, so no language model is involved in the explanation. Live metrics: `GET /model/info`.

### How Cohere is used

| Model | Job |
|---|---|
| **Parse** (`parse-v5.0`) | Scanned notes and guideline PDFs → Markdown |
| **Command** (`command-a-03-2025` in the app, Command A+ in the standalone backend) | Extracting the record, drafting notes, finding the doctor's assumptions, the medicine plan, Diagnostic Timeout agents |
| **North** | Turning claims into general guideline questions, and judging them SUPPORTED / CONTRADICTED / NOT ADDRESSED |
| **Embed** + **Rerank** | Finding the guideline passages that answer each question |
| *(optional)* **Exa** | Web search limited to guideline publishers (CCS, ESC, AHA/ACC, NICE, WHO, PMC) |

All calls run at temperature 0 and are cached on disk (`backend/artifacts/llm_cache/`), so a rehearsed demo also works offline. Calls that hit the rate limit are retried after 1, 2 and 4 seconds. Full details: [Building/COHERE.md](Building/COHERE.md).

### Guardrails (enforced in code, not in prompts)

- **No invented quotes.** Every extracted fact and every piece of evidence must appear word for word in the note or results. Denials ("no history of diabetes") are detected.
- **No risk numbers from the LLM.** Agent text that states a probability is dropped.
- **No doses.** Any sentence with a dose is removed from every Cohere answer.
- **No uncited suggestions.** A verdict counts only if its deciding sentence is found word for word in a retrieved guideline passage.
- **Patient details stay in the app.** Only general, de-identified questions are sent to the guideline check.
- **Failures don't block the app.** If Cohere is down, the doctor sees a plain error and can type the note in by hand, or a check stage is skipped. The model and the rules keep working.

---

## Quick start

Windows PowerShell, from the repository root. Needs Python 3.12 and [uv](https://docs.astral.sh/uv/) (or plain `pip`).

**First time only:**

```powershell
cd Building
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

Create `backend\.env` (it is gitignored, so never commit it):

```env
CO_API_KEY=your-cohere-key        # https://dashboard.cohere.com/api-keys
EXA_API_KEY=your-exa-key          # optional: web search in the guideline check
```

Without a key, the app still runs: use **Load example patient** or enter values by hand.

**Every time:**

```powershell
cd Building
.venv\Scripts\python.exe server.py
```

- App: <http://127.0.0.1:8001>
- API docs: <http://127.0.0.1:8001/docs>
- The server also prints a network URL and opens a QR code (`Building/QRcode.png`) so you can open the app on a phone on the same Wi-Fi. It listens on all network interfaces, so run it only on networks you trust.

Patients are held in memory and are cleared when the server restarts. Stop it with `Ctrl+C`.

### Demo in two minutes

1. On the home screen, choose **Load example patient** (Mr. Shah, 64, breathless and sweating, no chest pain, kidney disease, diabetes).
2. **Record**: confirm the extracted facts against the highlighted note.
3. **Assess**: see the risk tier and what drives it, then save the doctor's note, which says *heart failure*.
4. **Repeat troponin**: enter a 3-hour troponin of **342**. The sentence in the doctor's note that no longer holds lights up.
5. **Decide → Treat**: see cited medicine suggestions (for example, continue metformin at eGFR 34 and pause empagliflozin while acutely unwell).

More sample notes: `Building/samples/` (multi-page PDFs and photos with deliberate medicine typos) and `Building/examples/`.

### Frontend development

The Python server serves the built UI from `Building/static/`. You only need Node to change the UI.

```powershell
cd Building\web
npm ci
npm run dev      # live reload; Vite forwards API calls to :8001
npm run build    # writes to Building/static
```

Stack: React 19, Vite, Tailwind CSS 4, shadcn/ui (Radix), Recharts, Motion.

### Tests

```powershell
cd backend
..\Building\.venv\Scripts\python.exe -m pytest -q
```

The tests run offline (Cohere is replaced at its lowest level). `tests/test_models_used.py` checks that each Cohere model is called for its intended job. Set `RUN_LIVE_MODELS=1` to make one real call to each model with your keys.

### Configuration

| Variable | Default | Purpose |
|---|---|---|
| `CO_API_KEY` | — | Cohere key (also read as `COHERE_API_KEY`) |
| `EXA_API_KEY` | — | Turns on guideline web search |
| `COHERE_CHAT_MODEL` | `command-a-plus-05-2026` | Chat model for the standalone backend |
| `COHERE_THINKING_BUDGET` | `2048` | Limits Command A+ thinking (uncapped took about 112 s per note, capped takes about 11 s) |
| `COHERE_PARSE_MODEL` | `parse-v5.0` | Document parser |
| `GUIDELINE_CHECK` | `1` | `0` turns off the guideline check |
| `AUTO_TIMEOUT` | `1` | `0` stops the Diagnostic Timeout from running on alerts |
| `MI_MODEL_PATH` | `backend/artifacts/mi_model.joblib` | Risk model file |

### Guideline library

The guideline check searches about 1,350 passages from the 2023 ESC and 2025 ACC/AHA ACS guidelines, the 2023 CCS/CAIC antiplatelet update, drug monographs, and the CAR/ESUR contrast guidance. Publishers' copyright keeps the PDFs and their extracted text **out of git**, so each machine builds its own copy:

```powershell
# put PDFs in Building/guidelines/pdfs/ and list them in pdfs/sources.json
cd Building
.venv\Scripts\python.exe guidelines\build_library.py
```

---

## Repository layout

| Path | What's in it |
|---|---|
| [`Building/`](Building/) | **The app.** `server.py` serves the UI and adds upload, review, inbox, medicines, override and learning-report endpoints on top of the backend |
| [`Building/web/`](Building/web/) | React source for the five-step UI |
| [`backend/`](backend/) | Core engine: note reading (`reading.py`, `llm.py`), risk model (`risk.py`, `mi_features.py`), clinical logic (`clinical.py`, `fit.py`), Diagnostic Timeout, guideline check, medicine suggestions, tests. Can also run alone; see [backend/README.md](backend/README.md) |
| [`Research/`](Research/) | Exploratory analysis plots of the training cohort (demographics, troponin, ECG, labs) |
| [`research_notes/`](research_notes/), [`reports/`](reports/) | Research behind the medicine-safety rules: guideline pharmacotherapy, home-medicine safety, risk scores, CDS design |
| [`law/`](law/) | Regulatory and privacy notes: Health Canada SaMD classification, PHIPA, data-use agreement, guideline copyright |
| [`ECG/`](ECG/) | CAD (SolidWorks/STEP) for a companion handheld ECG prototype: ESP32, AD8232 heart-monitor front end, OLED screen, Li-ion battery |
| [`webtest/`](webtest/) | Small Shiny app used to try out Cohere streaming |

## Privacy and regulation

- **Training data never left its secure workspace.** Only synthetic notes are sent to Cohere.
- Under Health Canada's SaMD guidance, a heart-attack early-warning tool like this would likely be **Class III** if it were sold. CARE is a research demo, so it suggests and never orders, and it never sets doses.
- Guideline text is quoted briefly with links rather than redistributed.

See [law/laws-and-regulations.md](law/laws-and-regulations.md) for details.

## Disclaimer

CARE is a hackathon research prototype. It has not been clinically validated, approved or licensed, and must not be used to make decisions about real patients.
