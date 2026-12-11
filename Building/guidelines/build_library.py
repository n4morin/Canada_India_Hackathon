"""Turn whole guideline documents into passages the guideline check can search and cite.

    cd Building
    .venv\\Scripts\\python.exe guidelines\\build_library.py

Put the documents in guidelines/pdfs/, as PDFs or as text already extracted from them (.txt), and add
each one's details to guidelines/pdfs/sources.json:
    {"ccs-acs-2020.pdf": {"org": "CCS", "year": 2020, "title": "...", "url": "..."}}

WHY this exists: hand-copied quotes (passages.json) only cover what someone thought to copy. Loading the
whole guideline lets the check find passages nobody picked out in advance.

How: PDFs are read page by page by Cohere Parse (parse-v5.0); text files are used as they are. The text
is split at sentence ends into passages of about 150 words, each tagged with the guideline section it
sits under. Contents pages and reference lists are dropped. The result is saved to
guidelines/pdf_passages.json. The passage text is exactly the document's own words, so each one is
marked verified. Parsed PDF pages are saved next to the PDF, so a re-run only parses new PDFs.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))  # Building/, for the Parse client
sys.path.insert(0, str(HERE.parent.parent / "backend"))  # loads backend/.env (the Cohere key)
import llm  # noqa: E402,F401  (imported for its .env loading)

PASSAGE_WORDS = 150  # long enough to hold a whole recommendation, short enough to cite precisely
MIN_WORDS = 25       # shorter leftovers are headers, footers or captions

# A numbered section heading on its own line, such as "6.2.2. Anticoagulation in patients with NSTE-ACS".
# The number must have a dot ("6." or "6.2"), so numbered table rows like "3 In patients..." don't count.
_HEADING = re.compile(r"^\s*(\d{1,2}\.(?:\d{1,2}\.?){0,3})\s+([A-Z][^.]{3,110})$")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")


def parse_pdf(pdf):
    """-> list of page texts, read by Cohere Parse. Uses the saved copy if this PDF was parsed before."""
    from cohere_parser import parse_image_bytes, pdf_pages_as_pngs  # only needed for PDFs
    saved = pdf.with_suffix(".pages.json")
    if saved.exists():
        return json.loads(saved.read_text(encoding="utf-8"))
    pages = []
    for number, png in enumerate(pdf_pages_as_pngs(pdf.read_bytes()), start=1):
        print(f"  parsing page {number}", flush=True)
        pages.append(parse_image_bytes(png, "image/png"))
    saved.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf-8")
    return pages


def _is_noise(text):
    """Contents pages, reference lists and copyright lines are no use as evidence."""
    if text.count("....") >= 2:
        return True  # contents page dot leaders
    if len(re.findall(r"\bet al\b", text)) >= 2 or len(re.findall(r"\bdoi\b|https?://", text, re.I)) >= 2:
        return True  # reference list
    if len(re.findall(r", (MD|PhD|PharmD|MSc|MBBCh)\b", text)) >= 3:
        return True  # author list
    return False


def split_text(text, start_section):
    """-> [(section, passage)]. Lines are joined back into sentences, and sentences are packed into
    passages of about PASSAGE_WORDS words, never cutting a sentence in half. A new section heading
    always starts a new passage, so each passage sits under exactly one section."""
    section, sentences, passages = start_section, [], []

    def flush():
        words = 0
        current = []
        for sentence in sentences:
            if current and words + len(sentence.split()) > PASSAGE_WORDS:
                passages.append((section, " ".join(current)))
                current, words = [], 0
            current.append(sentence)
            words += len(sentence.split())
        if current:
            passages.append((section, " ".join(current)))
        sentences.clear()

    buffer = []
    for line in text.splitlines():
        heading = _HEADING.match(line)
        if heading and "...." not in line:
            buffer_text = " ".join(buffer)
            sentences.extend(s for s in _SENTENCE_END.split(" ".join(buffer_text.split())) if s)
            buffer = []
            flush()
            section = f"{heading.group(1).rstrip('.')} {heading.group(2).strip()}"
            continue
        buffer.append(line.strip())
    sentences.extend(s for s in _SENTENCE_END.split(" ".join(" ".join(buffer).split())) if s)
    flush()
    return [(s, p) for s, p in passages if len(p.split()) >= MIN_WORDS and not _is_noise(p)]


def _passages_of(document):
    """-> [(section, passage)] for one PDF or text file."""
    if document.suffix.lower() == ".pdf":
        found = []
        for page_number, text in enumerate(parse_pdf(document), start=1):
            found.extend(split_text(text, f"page {page_number}"))
        return found
    return split_text(document.read_text(encoding="utf-8", errors="replace"), "")


def build(folder):
    sources_file = folder / "sources.json"
    sources = json.loads(sources_file.read_text(encoding="utf-8")) if sources_file.exists() else {}
    library = []
    documents = sorted(list(folder.glob("*.pdf")) + list(folder.glob("*.txt")))
    for document in documents:
        info = sources.get(document.name, {})
        if not info:
            print(f"warning: {document.name} has no entry in sources.json, so it will be cited by file name")
        found = _passages_of(document)
        print(f"{document.name}: {len(found)} passages", flush=True)
        for n, (section, passage) in enumerate(found, start=1):
            library.append({
                "id": f"{document.stem}-{n}",
                "org": info.get("org", "Unknown"),
                "title": info.get("title", document.stem),
                "year": info.get("year", ""),
                "url": info.get("url", ""),
                "section": section,
                "quote": passage,
                "summary": "",
                "verified": True,  # the document's own words
            })
    return library


if __name__ == "__main__":
    folder = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "pdfs"
    out = Path(sys.argv[2]) if len(sys.argv) > 2 else HERE / "pdf_passages.json"
    if not folder.exists():
        sys.exit(f"No folder {folder}. Put guideline PDFs there first.")
    passages = build(folder)
    out.write_text(json.dumps(passages, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(passages)} passages written to {out}")
