# Patients — intake portal

A locally hosted Flask website. Staff run a patient intake: upload a Hospital
Admission Note (photo or PDF), Cohere's Parse model (`parse-v5.0`, configurable
via `COHERE_PARSE_MODEL`) converts it into a Markdown file named with a unique
8-character string, and the file is stored in a SQLite database together with
the submission time and Patient ID. After submitting, the note can be
downloaded as `<file id>.md`.

## Run it

```powershell
cd Building
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000

## Configuration

Create a `.env` file in this folder (already gitignored) containing:

```
COHERE_API_KEY=your-cohere-api-key
```

Get a free key at https://dashboard.cohere.com/api-keys. Optionally set
`COHERE_PARSE_MODEL` (default: `parse-v5.0`).

## Layout

- `app.py` — Flask app: routes, SQLite database (`instance/patients.db`)
- `cohere_parser.py` — Cohere Parse API client (images directly; PDFs are
  rendered page-by-page to PNG with PyMuPDF first, since the v2/parse endpoint
  takes images)
- `templates/index.html` — home page, intake pop-up and client-side validation
- `static/styles.css` — all site styles
- `make_test_fixtures.py` — generates `tests/sample_admission_note.pdf` and
  `.png` fixtures used for testing
