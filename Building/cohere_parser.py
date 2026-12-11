"""Cohere Parse API client: turns uploaded admission notes into Markdown.

Uses the COHERE_PARSE_MODEL environment variable (default: parse-v5.0) against
Cohere's v2/parse endpoint. The endpoint currently accepts images (as base64
data URIs), so PDF uploads are first rendered page-by-page into PNG images
with PyMuPDF and each page is parsed separately.
"""

import base64
import mimetypes
import os
from pathlib import Path

import pymupdf
import requests

PARSE_ENDPOINT = "https://api.cohere.com/v2/parse"
DEFAULT_PARSE_MODEL = "parse-v5.0"
REQUEST_TIMEOUT_SECONDS = 180
PDF_SUFFIX = ".pdf"

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".tif"}


class CohereParseError(Exception):
    """Raised when a document cannot be parsed."""


def parse_model() -> str:
    """Return the parse model to use, from COHERE_PARSE_MODEL or the default."""
    return os.environ.get("COHERE_PARSE_MODEL", DEFAULT_PARSE_MODEL)


def _api_key() -> str:
    """Return the configured Cohere API key.

    Reads the Cohere key from the environment (app.py loads backend/.env into
    the environment at startup). Raises a CohereParseError with setup advice if
    no key is configured, so intake submissions fail with a clear message
    instead of a confusing API error.
    """
    key = (os.environ.get("CO_API_KEY") or os.environ.get("COHERE_API_KEY") or "").strip()
    if not key:
        raise CohereParseError(
            "The Cohere key is not configured. Set CO_API_KEY in backend/.env "
            "and restart the app."
        )
    return key


def pdf_pages_as_pngs(pdf_bytes: bytes):
    """Yield each page of a PDF as PNG image bytes (2x zoom for legibility)."""
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as doc:
        if doc.page_count == 0:
            return
        for page in doc:
            pix = page.get_pixmap(matrix=pymupdf.Matrix(2, 2), alpha=False)
            yield pix.tobytes("png")


def parse_image_bytes(image_bytes: bytes, mime_type: str) -> str:
    """Send one image to the Cohere Parse API and return its Markdown text."""
    data_uri = f"data:{mime_type};base64," + base64.b64encode(image_bytes).decode("ascii")
    payload = {
        "model": parse_model(),
        "document": {"type": "image_url", "image_url": data_uri},
        "output_format": "markdown",
    }
    try:
        response = requests.post(
            PARSE_ENDPOINT,
            headers={
                "Authorization": f"Bearer {_api_key()}",
                "Content-Type": "application/json",
                "X-Client-Name": "patients-intake",
            },
            json=payload,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
    except requests.RequestException as exc:
        raise CohereParseError(f"Could not reach the Cohere Parse API: {exc}") from exc

    if response.status_code != 200:
        try:
            message = response.json().get("message") or response.text
        except ValueError:
            message = response.text
        message = str(message)[:300]
        raise CohereParseError(
            f"Cohere Parse API error (HTTP {response.status_code}): {message}"
        )

    pages = response.json().get("pages") or []
    parts = []
    for page in pages:
        markdown = page.get("markdown") or {}
        content = (markdown.get("content") or "").strip()
        if content:
            parts.append(content)
    return "\n\n".join(parts)


def parse_files_to_markdown(documents) -> str:
    """Parse uploaded files (photos or PDF documents) into one Markdown string.

    ``documents`` is a list of ``(filename, bytes)`` tuples. Multiple files are
    combined with horizontal-rule separators in the returned Markdown.
    """
    sections = []
    for filename, data in documents:
        ext = Path(filename).suffix.lower()
        if ext == PDF_SUFFIX:
            pages = [parse_image_bytes(png, "image/png") for png in pdf_pages_as_pngs(data)]
            content = "\n\n".join(p for p in pages if p)
        elif ext in IMAGE_EXTENSIONS:
            mime = mimetypes.guess_type(filename)[0] or "image/png"
            content = parse_image_bytes(data, mime)
        else:
            raise CohereParseError(
                f"Unsupported file type for '{filename}'. Upload a photo or a PDF document."
            )
        if not content:
            raise CohereParseError(f"'{filename}' produced no parseable content.")
        sections.append(content)
    return "\n\n---\n\n".join(sections)
