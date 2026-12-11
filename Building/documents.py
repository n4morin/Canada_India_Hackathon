"""Text from PDF, DOCX and TXT. Everything stays in memory."""
import io
from concurrent.futures import ThreadPoolExecutor

import base64
import mimetypes
import os
import re
from html.parser import HTMLParser
from pathlib import Path

import pymupdf
import requests

from docx import Document as Docx
from pypdf import PdfReader

MAX_BYTES = 10 * 1024 * 1024

PARSE_ENDPOINT = "https://api.cohere.com/v2/parse"
DEFAULT_PARSE_MODEL = "parse-v5.0"
REQUEST_TIMEOUT_SECONDS = 180
PDF_SUFFIX = ".pdf"
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp", ".tiff", ".tif"}

# start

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


# ---- Cohere inlines tables and lists as HTML; the screen renders Markdown ----
_BLOCK = re.compile(r"<(table|ul|ol)\b[^>]*>.*?</\1>", re.I | re.S)


class _TableParser(HTMLParser):
    """Collects the rows of one HTML table, ignoring anything else in it."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self._row, self._cell = [], None, None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []

    def handle_data(self, data):
        if self._cell is not None:
            self._cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("td", "th") and self._cell is not None:
            self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if self._row:
                self.rows.append(self._row)
            self._row = None


class _ListParser(HTMLParser):
    """Collects the items of one HTML list."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items, self._item = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "li":
            self._item = []

    def handle_data(self, data):
        if self._item is not None:
            self._item.append(data)

    def handle_endtag(self, tag):
        if tag == "li" and self._item is not None:
            text = " ".join("".join(self._item).split())
            if text:
                self.items.append(text)
            self._item = None


def _table_to_markdown(html: str) -> str:
    """One HTML table -> a GitHub-flavoured Markdown table (| cells | ...)."""
    parser = _TableParser()
    parser.feed(html)
    parser.close()
    if not parser.rows:
        return ""
    width = max(len(row) for row in parser.rows)
    rows = [row + [""] * (width - len(row)) for row in parser.rows]

    def cells(row):
        return "| " + " | ".join(c.replace("|", "\\|") for c in row) + " |"

    rule = "| " + " | ".join("-" for _ in rows[0]) + " |"
    return "\n".join([cells(rows[0]), rule] + [cells(row) for row in rows[1:]])


def _list_to_markdown(html: str, ordered: bool) -> str:
    """One HTML list -> Markdown bullet points (or a numbered list)."""
    parser = _ListParser()
    parser.feed(html)
    parser.close()
    if ordered:
        return "\n".join(f"{i}. {text}" for i, text in enumerate(parser.items, 1))
    return "\n".join(f"- {text}" for text in parser.items)


def html_to_markdown(text: str) -> str:
    """Convert the HTML blocks Cohere's parser inlines (tables, lists) to Markdown,
    so the screen shows tables as tables and lists as lists, not as HTML text."""
    def swap(match):
        block, tag = match.group(0), match.group(1).lower()
        if tag == "table":
            return _table_to_markdown(block)
        return _list_to_markdown(block, ordered=tag == "ol")
    return _BLOCK.sub(swap, text)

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
    return html_to_markdown("\n\n".join(parts))


def _sniff_image_mime(data: bytes) -> str:
    """Guess an image's MIME type from its magic bytes.

    The parsers in this module get raw file bytes with no filename, so the
    type has to come from the file content itself.
    """
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if data.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if data.startswith(b"RIFF") and data[8:12] == b"WEBP":
        return "image/webp"
    if data.startswith((b"GIF87a", b"GIF89a")):
        return "image/gif"
    if data.startswith(b"BM"):
        return "image/bmp"
    if data.startswith((b"II*\x00", b"MM\x00*")):
        return "image/tiff"
    return "image/png"  # unknown type: best guess, the API reads the real bytes


def pdf_to_photo_to_text(data: bytes) -> str:
    """PDF file bytes -> text, using the Cohere Parse API.

    Same input and output as the other parsers in this module (_pdf, _docx,
    _txt): raw file bytes in, text out. Each page is rendered to a PNG image
    and sent to the API, so scanned PDFs work too. Raises CohereParseError on
    failure, like the rest of the functions in this section.
    """
    with ThreadPoolExecutor(max_workers=4) as pool:  # all pages at once
        pages = list(pool.map(lambda png: parse_image_bytes(png, "image/png"), pdf_pages_as_pngs(data)))
    return "\n\n".join(page for page in pages if page)



# end


def _pdf(data: bytes) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(data)).pages)


def _docx(data: bytes) -> str:
    doc = Docx(io.BytesIO(data))
    lines = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        lines += [" ".join(cell.text for cell in row.cells) for row in table.rows]
    return "\n".join(lines)


def _txt(data: bytes) -> str:
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252")


_PARSERS = {"pdf": _pdf, "docx": _docx, "txt": _txt, "md": _txt}


def read_photo(data: bytes) -> str:
    """Photo file bytes -> text, using the Cohere Parse API.
    
        Same input and output as the other parsers in this module: raw file
        bytes in, text out. Raises CohereParseError on failure.
        """
    return parse_image_bytes(data, _sniff_image_mime(data))


_PARSERS.update({ext: read_photo for ext in ("png", "jpg", "jpeg", "webp")})


def parse(name: str, data: bytes) -> dict:
    """Never raises: a bad file comes back with status "error" and a message."""
    def failed(message: str) -> dict:
        return {"name": name, "status": "error", "error": message, "text": ""}

    ext = name.rsplit(".", 1)[-1].lower()
    parser = _PARSERS.get(ext)
    if parser is None:
        return failed("Unsupported file type. Use PDF, a photo, DOCX or TXT.")
    if len(data) > MAX_BYTES:
        return failed("File is larger than 10 MB.")
    try:
        text = parser(data)
    except NotImplementedError:
        return failed("Photo reading is not connected yet. Paste the text instead.")
    except CohereParseError as exc:
        return failed(str(exc))  # e.g. missing key or API error: safe to show
    except Exception:
        return failed("Could not read file. It may be damaged or password protected.")
    if not text.strip() and ext == "pdf":
        # pypdf found no text (probably a scan): try the Cohere parser before giving up.
        try:
            text = pdf_to_photo_to_text(data)
        except Exception as exc:
            return failed(f"Could not read the PDF with the Cohere parser: {exc}")
    if not text.strip():
        return failed("No text found. A scanned image needs OCR, which is not supported.")
    return {"name": name, "status": "ok", "error": None, "text": text}
