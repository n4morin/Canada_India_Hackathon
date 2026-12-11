# How Cohere is used in CARE

CARE (Coronary Attack Risk Evaluator) reads a patient's admission note, checks it, extracts the
facts, and helps the doctor decide. Cohere is the language layer of the app; the risk number
always comes from the team's own machine-learning model, never from Cohere.

One module, [`backend/llm.py`](../backend/llm.py), wraps every Cohere call the app makes:

| Helper | Cohere API | Used for |
| --- | --- | --- |
| `ask_json()` | Chat (with a JSON response schema) | copying facts, names and decisions out of text |
| `ask_with_documents()` | Chat with documents + citations | judging statements against guideline passages |
| `embed()` | Embed | finding guideline passages by meaning |
| `rerank()` | Rerank | picking the one passage that answers a question |

Models in play:

- **Command** (`command-a-plus-05-2026` by default, `command-a-03-2025` in the CARE server —
  faster and steadier on these tasks) does the reading and the writing. Command A+ thinks before
  answering; the thinking budget is capped at 2048 tokens, which measured ~11 s on a full note
  instead of ~2 minutes uncapped.
- **North** (`north-internal-experimental`, the fast model) runs the guideline check, which makes
  many small calls per case.
- **Embed** and **Rerank** (`embed-v4.0` / `rerank-v4.0-fast` in the medicines plan,
  `embed-v5.0-pro` / `rerank-v5.0-pro` in the guideline check) find evidence.

Everything runs with temperature 0. Identical questions are answered from the on-disk cache in
`backend/artifacts/llm_cache/`, so a rehearsed demo still works if the network or the shared
hackathon rate limit lets us down (busy moments are also retried at 1 s, 2 s, 4 s). The key is
`CO_API_KEY` in `backend/.env` (gitignored).

## Stage by stage

### 1. Upload — turning files into text

Files arrive three ways: dropped on the screen, pasted as text, or saved into
`Building/inbox/` (a hospital system could write there). [`documents.py`](documents.py) reads them:

- PDFs with a text layer are read with pypdf, no Cohere needed.
- **Photos and scanned PDFs go to the Cohere Parse API** (`parse-v5.0`,
  `https://api.cohere.com/v2/parse`): the image is sent as a base64 data URI and comes back as
  Markdown. Tables and lists that the parser inlines as HTML are converted to Markdown so the
  screens render them properly.
- If parsing fails, the doctor sees the error and can type the note in. Nothing is lost.

The guideline library itself is built the same way:
[`guidelines/build_library.py`](guidelines/build_library.py) reads guideline PDFs page by page
with Cohere Parse and saves the passages the guideline check later searches.

### 2. Check the spelling — medication names against RxNorm

Before anything is extracted, [`typos.py`](typos.py) runs on the parsed text — a typo in the
text would otherwise become a typo in the record:

1. **Cohere (Chat) copies out every medication name, exactly as written** — the prompt demands
   verbatim copying, misspellings preserved ("asprin" stays "asprin").
2. Code checks each name against **RxNorm** (the NLM's RxNav REST API — not Cohere). Only a
   correction RxNorm itself vouches for is offered; unknown names are never flagged.
3. The doctor accepts or dismisses each suggested fix, and extraction runs once, on the
   corrected text.

If Cohere is unreachable, no names are known, so nothing is flagged — the stage degrades
silently instead of guessing. (If the LLM quietly corrects a misspelling while copying, a small
fuzzy-match fallback in code still finds the near-miss word it must have come from.)

### 3. Read the note — extraction into a patient record

[`reading.py`](../backend/reading.py) is the heart of the pipeline. **Cohere (Chat) copies the
note's facts into JSON** — age, sex, reason for admission, existing conditions (each as a quote
from the note), symptom flags, labs, vitals and the ECG. The prompt forbids interpreting,
diagnosing, calculating or converting.

Code then verifies the answer: every condition quote must appear in the note **word for word**,
denials are detected ("does not have diabetes" must not become diabetes), and any problem sends
the note back to Cohere **once**, with the exact list of what was wrong. The extracted record
feeds the ML model, not the doctor, through a fixed translation ([`to_api.py`](../backend/to_api.py)).

Two more reads happen on Cohere in the background:

- [`read_findings()`](../backend/reading.py) picks out the phrases the model *can't* use but a
  doctor would want (medications, allergies, exam findings, denied symptoms) — these become the
  grey highlights and the review panel's evidence.
- Lab reports (short "lab report" documents) are read with a schema that only copies numbers,
  and code rejects any number that doesn't literally appear in the report; the report is then
  matched to its patient by name.

The worked example (Mr. Shah) keeps a saved deterministic reading, so the demo runs end to end
with no network at all.

### 4. Review — no Cohere here

The "Did we read this right?" screen, its clickable points and their green/grey highlights are
pure code ([`review.py`](review.py) + `Record.jsx`): spans come from the evidence quotes and
regex synonyms, so what the doctor verifies is exactly what was extracted.

### 5. Assess — the risk number, the doctor's note, the medicines

- **The risk figure is not Cohere's.** It comes from the team's own model
  (`mi_model.joblib`), and [`explain.py`](explain.py) explains it by re-reading the model's own
  sub-models. No language model touches this number.
- **The doctor's note draft** ([`careplan.draft_note`](../backend/careplan.py)): Cohere, in the
  doctor's clipped style, drafts the note from the record and results so far. Code then drops
  any sentence containing a number that isn't in the record, and any sentence with a dose.
- **The medicines plan** ([`careplan.medicines`](../backend/careplan.py)) is a six-step pipeline:
  1. Facts are worked out in code from the record (kidney function, heart-failure signs, what
     they take at home).
  2. Sources are gathered: hand-copied sentences from the AHA/ACC and Canadian guidelines
     (`careplan_sources.json`), plus official drug labels looked up live from openFDA.
  3. **Cohere Embed** finds the nearest guideline passages and **Cohere Rerank** keeps only the
     one that really is about this medicine. A source is never invented: it is one of these, or
     none. FDA-label sentences and (as a last resort) guideline papers from Europe PMC are
     picked the same way.
  4. **Cohere Command** decides what to do with *every* medicine they take and what to start —
     short JSON, split into parallel calls because long lists are slow.
  5. Fixed safety rules in code overrule any answer where getting it wrong would be dangerous
     (metformin before contrast dye, SGLT2s while acutely unwell, NSAIDs, ...). The doctor is
     told when a rule agreed with or overruled Cohere.
  6. Doses are never shown: code strips any sentence that contains one.

### 6. Decide, watch, and where doctors disagreed

- When the doctor writes their own reasoning, **Cohere extracts the assumptions the diagnosis
  rests on** ([`find_assumptions`](../backend/reading.py)), each as a verbatim quote, and code
  drops anything not word for word in the text. Each assumption becomes a "watch" that later
  results can confirm or break.
- The overrides page feeds the override log to **Cohere once**, which summarizes the patterns
  and proposes changes ([`server.py`](server.py), the `/learning-report` endpoint).
- The **Diagnostic Timeout** (the team backend the screens draw on) is three Cohere agents
  arguing one case: an Advocate for "it is a heart attack", a Challenger for the strongest
  alternatives, and a Judge naming the single test that would settle it. Every piece of evidence
  must be a word-for-word quote from the case or an exact risk-factor name; anything else is
  dropped, and no agent may state a probability or a dose.

### 7. Guideline check — every claim gets a real citation

Before any claim or suggested test is shown as a "next step",
[`guideline_check.py`](../backend/guideline_check.py) checks it against published guidelines:

1. **North** rewrites the statements into general questions — only these questions ever leave
   the app, with no patient details.
2. **Cohere Embed** finds the nearest library passages and Exa searches trusted guideline
   publishers.
3. **Cohere Rerank** keeps the best 3 (below a relevance floor it stops at "no guideline
   found" — no language model is asked to guess).
4. **North** judges each statement SUPPORTED, CONTRADICTED or NOT ADDRESSED against only those
   3 passages.
5. Code enforces the verdict: the deciding sentence must be found word for word in the passage,
   and that passage becomes the citation. Only verdicts that survive this become next steps.

## What Cohere is never allowed to do

The app leans on Cohere for reading and writing, and on code for truth:

- **No invented sources.** A citation is a passage from the guideline library, an FDA label or
  a found paper — verified by Rerank and, in the guideline check, by a word-for-word match in code.
- **No doses.** Sentences containing doses are stripped from every Cohere answer.
- **No risk numbers.** The probability comes from the ML model by code; agent text stating a
  percentage is dropped.
- **No unverified claims.** Facts and quotes must appear in the note word for word; anything
  else is discarded before it reaches a screen.
- **Failure degrades, never blocks.** A Cohere outage surfaces as a plain error message, a
  skipped check stage, or the saved example reading — the rest of the app keeps working.
