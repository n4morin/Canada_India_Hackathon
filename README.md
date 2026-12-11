# Canada_India_Hackathon

## Start the project

One command runs the frontend and backend together. Commands are for PowerShell, from the repository root.

First time only (needs [uv](https://docs.astral.sh/uv/)):

```powershell
cd Building
uv venv --python 3.12 .venv
uv pip install --python .venv\Scripts\python.exe -r requirements.txt
```

For note reading, create `backend\.env` with `CO_API_KEY=your-key` and restart the app. Never commit it. Without a key, use **Load example patient** or enter values by hand.

Every time:

```powershell
cd Building      # skip if you are already in it
.venv\Scripts\python.exe server.py
```

Open http://127.0.0.1:8001 (API docs at http://127.0.0.1:8001/docs). Stop with `Ctrl+C`.

Use synthetic patient notes only. Patients are held in memory and reset on restart.

## Run the frontend

Start the Python server using the steps above and open http://127.0.0.1:8001. The server serves the built frontend and API on the same port. Node is only needed for frontend development.

For live frontend updates, leave the Python server running and open a second PowerShell terminal at the repository root:

```powershell
cd Building\web
npm.cmd ci
npm.cmd run dev
```

Open the local URL that Vite prints. Vite forwards API requests to the Python server on port 8001.

## Change the frontend

Node is needed to rebuild the frontend. The Python server serves the built UI from `Building/static/`.

```powershell
cd Building\web
npm install        # first time only
npm run build      # writes to Building/static; reload the browser afterward
```

| Path | Purpose |
| --- | --- |
| `Building/server.py` | Serves the UI and adds the board, upload, confirmation, override, and guideline endpoints to the backend |
| `Building/documents.py` | Reads PDF, DOCX, TXT, and Markdown files. The `read_photo` function is the photo integration point |
| `Building/explain.py` | Computes per-factor contributions and their spread across the eight sub-models |
| `Building/web/` | React and shadcn/ui source |
| `Building/static/` | Generated frontend served by the Python app |
| `Building/guidelines/` | Cited passages. The UI shows only checked passages |

## Intake portal

The Flask intake portal has a separate entry point. See the [intake portal README](Building/README.md) for setup and launch instructions.

## To do

- integrate backend with file reader
- create patient info page
  - integrate cohere
    - reference guidelines
    - only make logically supported conclusions
    - summarize key patient data
  - add graphics
