"""
A Shiny for Python app that streams Cohere Chat API responses, token by token.

- Type a prompt, press "Ask", and the model's answer streams in live.
- Requires the CO_API_KEY environment variable
  (https://dashboard.cohere.com/api-keys). If it's missing, the app still
  runs and explains what to do when you press "Ask".

Run:  .venv\\Scripts\\shiny run app.py --reload   ->   http://localhost:8000
"""

from __future__ import annotations

import os

# Optional: load CO_API_KEY from a .env file if python-dotenv is installed.
# (python-dotenv is in requirements.txt, so normally this works.)
try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # pragma: no cover - fall back to plain env vars
    pass

import cohere
from shiny import App, reactive, ui

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

# Override with the COHERE_MODEL environment variable, if desired.
MODEL = os.environ.get("COHERE_MODEL", "command-a-plus-05-2026")

# System prompt: sets the assistant's behavior. Edit freely.
SYSTEM_PROMPT = "You are a helpful assistant. Keep answers concise."

# The client is created lazily so a missing CO_API_KEY never crashes startup.
_client: cohere.AsyncClientV2 | None = None


def get_client() -> cohere.AsyncClientV2 | None:
    """Return the Cohere client, or None if CO_API_KEY isn't set."""
    global _client
    if _client is None:
        if not os.environ.get("CO_API_KEY"):
            return None
        _client = cohere.AsyncClientV2()  # reads CO_API_KEY automatically
    return _client


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

app_ui = ui.page_sidebar(
    ui.sidebar(
        ui.input_text(
            "prompt",
            "Your prompt",
            placeholder="Ask me anything...",
            width="100%",
        ),
        ui.input_action_button("go", "Ask", class_="btn-primary"),
        title="Shiny + Cohere",
        width=320,
    ),
    ui.card(
        ui.card_header("Response"),
        ui.output_markdown_stream(
            "answer",
            content=(
                "Type a prompt and press **Ask** — the model's response "
                "will stream in here."
            ),
        ),
    ),
    title="Shiny + Cohere",
    fillable=True,
)


# ---------------------------------------------------------------------------
# Server
# ---------------------------------------------------------------------------


def server(input, output, session):
    # Binds to the ui.output_markdown_stream("answer") element in the UI above.
    stream = ui.MarkdownStream(id="answer")

    @reactive.effect
    @reactive.event(input.go)  # only run when the Ask button is clicked
    async def respond():
        prompt = (input.prompt() or "").strip()
        if not prompt:
            ui.notification_show("Type a prompt first.", type="warning")
            return

        client = get_client()
        if client is None:
            ui.notification_show(
                "No CO_API_KEY set. Grab one at "
                "https://dashboard.cohere.com/api-keys, set it as the "
                "CO_API_KEY environment variable (see README.md), and "
                "restart the app.",
                type="error",
                duration=None,  # stay visible until dismissed
            )
            return

        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ]

        async def chunks():
            """Yield the text from Cohere's v2 streaming events."""
            async for event in client.chat_stream(model=MODEL, messages=messages):
                if event.type != "content-delta":
                    continue
                # The delta may carry "text" or "thinking" content; only
                # stream actual text to the page.
                delta = event.delta
                if delta and delta.message and delta.message.content:
                    text = delta.message.content.text
                    if text:
                        yield text

        # stream.stream() runs the generator as a non-blocking Shiny extended
        # task: the app stays responsive and the stream can be cancelled.
        await stream.stream(chunks())


app = App(app_ui, server)
