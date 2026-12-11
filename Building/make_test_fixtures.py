"""Generate sample 'Hospital Admission Note' fixtures used for testing.

Creates tests/sample_admission_note.pdf and tests/sample_admission_note.png.
Run:  python make_test_fixtures.py
"""

from pathlib import Path

import pymupdf
from PIL import Image, ImageDraw, ImageFont

TESTS_DIR = Path(__file__).resolve().parent / "tests"
LINES = [
    "TORONTO GENERAL HOSPITAL",
    "HOSPITAL ADMISSION NOTE",
    "",
    "Patient: John Doe            MRN: 10023",
    "DOB: 04/12/1958              Sex: M",
    "Admission Date: 2026-12-09   Ward: 4B",
    "Attending Physician: Dr. A. Sharma",
    "",
    "Chief Complaint:",
    "Chest pain on exertion for the past two days.",
    "",
    "Assessment:",
    "Acute coronary syndrome, rule out myocardial infarction.",
    "Patient admitted for observation, troponin series ordered.",
]


def make_pdf(path: Path) -> None:
    """Write a one-page PDF admission note with the sample LINES as text."""
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72.0
    for line in LINES:
        size = 16 if line.isupper() and line else 11
        page.insert_text((72, y), line, fontsize=size, fontname="helv")
        y += size + 8
    doc.save(path)
    doc.close()


def make_png(path: Path) -> None:
    """Write a PNG 'photo' of the same admission note (white card, black text)."""
    img = Image.new("RGB", (900, 500), "white")
    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 22)
    except OSError:
        font = ImageFont.load_default()
    y = 24
    for line in LINES:
        draw.text((36, y), line, fill="black", font=font)
        y += 30
    img.save(path)


if __name__ == "__main__":
    TESTS_DIR.mkdir(exist_ok=True)
    pdf = TESTS_DIR / "sample_admission_note.pdf"
    png = TESTS_DIR / "sample_admission_note.png"
    make_pdf(pdf)
    make_png(png)
    print(f"Created {pdf} ({pdf.stat().st_size} bytes)")
    print(f"Created {png} ({png.stat().st_size} bytes)")
