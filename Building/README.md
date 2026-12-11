# Patient intake portal

A locally hosted Flask website. Staff run a patient intake: upload a Hospital
Admission Note (photo or PDF), Cohere's Parse model (`parse-v5.0`, configurable
via `COHERE_PARSE_MODEL`) converts it into a Markdown file named with a unique
8-character string, and the file is stored in a SQLite database together with
the submission time and Patient ID. After submitting, the note can be
downloaded as `<file id>.md`.

## Run it

Follow the Python environment setup in the [project README](../README.md#start-the-project). Then run this from `Building` in PowerShell:

```powershell
.venv\Scripts\python.exe app.py
```

Then open http://127.0.0.1:5000

## Configuration

Set the key in `backend/.env`. Use synthetic notes only.

```
CO_API_KEY=your-cohere-api-key
```

Get a free key at https://dashboard.cohere.com/api-keys. Optionally set
`COHERE_PARSE_MODEL` (default: `parse-v5.0`).

## Layout

- `app.py` handles Flask routes and the SQLite database (`instance/patients.db`).
- `cohere_parser.py` calls the Cohere Parse API for images. PDFs are
  rendered page-by-page to PNG with PyMuPDF first, since the v2/parse endpoint
  takes images.
- `templates/index.html` contains the home page, intake pop-up and client-side validation.
- `static/styles.css` contains the intake portal styles.
- `make_test_fixtures.py` generates `tests/sample_admission_note.pdf` and
  `tests/sample_admission_note.png` for testing.
