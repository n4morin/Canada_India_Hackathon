# Stream responses from Cohere into a Shiny app

A minimal [Shiny for Python](https://shiny.posit.co/py/) app that streams
responses from the [Cohere Chat API](https://docs.cohere.com/reference/chat)
token by token, using Shiny's `MarkdownStream` component.

Type a prompt, press **Ask**, and watch the answer stream in.

## Project layout

| File | Purpose |
|---|---|
| `app.py` | The whole app (UI + server logic) |
| `requirements.txt` | Dependencies (`shiny`, `cohere`) |
| `.env.example` | Template for your API key (copy to `.env`) |

## Setup

> Use **Python 3.12**. On 3.14, some dependencies may not ship compatible
> binary wheels yet (we saw `orjson` pull a broken cp312 wheel into a 3.14
> environment on this machine).

1. Create a virtual environment and install dependencies:

   ```powershell
   py -3.12 -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```

2. Get a Cohere API key from <https://dashboard.cohere.com/api-keys>.

3. Make the key available as the `CO_API_KEY` environment variable:

   - **PowerShell (current session):** `$env:CO_API_KEY = "your-key"`
   - **CMD:** `set CO_API_KEY=your-key`
   - **macOS / Linux:** `export CO_API_KEY="your-key"`
   - **or a `.env` file** (optional, needs `pip install python-dotenv`):
     copy `.env.example` to `.env` and fill in your key — `app.py` loads it
     automatically. If you use this, keep `.env` out of version control
     (see `.gitignore`).

   If no key is set, the app still runs: pressing **Ask** just shows a
   notification explaining how to fix it.

## Run

```powershell
.venv\Scripts\shiny run app.py --reload
```

Then open <http://localhost:8000>.

## How it works

- **UI** (`app.py`, top): a sidebar with a text input and an **Ask** button,
  plus a `ui.output_markdown_stream()` area for the response.
- **Server** (`app.py`, bottom):
  - `@reactive.effect` + `@reactive.event(input.go)` means Cohere is called
    only on button click — not on every keystroke.
  - An async generator iterates `cohere.AsyncClientV2().chat_stream(...)` and
    yields the text from each `content-delta` streaming event.
  - `stream.stream(chunks())` renders tokens live as a non-blocking Shiny
    extended task, so the app stays responsive and cancellable.
- **Customize:**
  - Model: set the `COHERE_MODEL` environment variable (default:
    `command-a-plus-05-2026`).
  - System prompt: edit `SYSTEM_PROMPT` in `app.py`.

## Deploying

Because the app holds a secret API key, it **must run as a server** so the
key stays server-side. Any ASGI host works:

```powershell
.venv\Scripts\python -m uvicorn app:app --host 0.0.0.0 --port 8000
```

- **Docker**: any standard Python image; install `requirements.txt`, set
  `CO_API_KEY` via environment/secrets, and run `uvicorn app:app --host 0.0.0.0`.
- **Hugging Face Spaces**: Shiny is a supported Space SDK; add your key as a
  Space secret.

> **Do not use Shinylive/static export for this app.** Shinylive runs the Python
> code in each visitor's browser, which would expose `CO_API_KEY` to everyone.
