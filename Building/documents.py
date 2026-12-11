"""Text from PDF, DOCX and TXT. Everything stays in memory."""
import io

from docx import Document as Docx
from pypdf import PdfReader

MAX_BYTES = 10 * 1024 * 1024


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
    """PLUG-IN POINT for the photo reader (a teammate is writing it).

    Take the image bytes and return the text on the page. Once this returns text,
    photos work in the screen with no other change.
    """
    raise NotImplementedError


_PARSERS.update({ext: read_photo for ext in ("png", "jpg", "jpeg", "webp")})


def parse(name: str, data: bytes) -> dict:
    """Never raises: a bad file comes back with status "error" and a message."""
    def failed(message: str) -> dict:
        return {"name": name, "status": "error", "error": message, "text": ""}

    parser = _PARSERS.get(name.rsplit(".", 1)[-1].lower())
    if parser is None:
        return failed("Unsupported file type. Use PDF, a photo, DOCX or TXT.")
    if len(data) > MAX_BYTES:
        return failed("File is larger than 10 MB.")
    try:
        text = parser(data)
    except NotImplementedError:
        return failed("Photo reading is not connected yet. Paste the text instead.")
    except Exception:
        return failed("Could not read file. It may be damaged or password protected.")
    if not text.strip():
        return failed("No text found. A scanned image needs OCR, which is not supported.")
    return {"name": name, "status": "ok", "error": None, "text": text}
