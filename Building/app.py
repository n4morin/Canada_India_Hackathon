"""Patients intake portal.

A locally hosted Flask website. The home page lets staff run a patient
intake: upload a Hospital Admission Note (photo or PDF), parse it into a
Markdown file with the Cohere Parse API, and store it in a SQLite database
together with the submission time and Patient ID.
"""

import io
import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, abort, jsonify, render_template, request, send_file, url_for
from werkzeug.utils import secure_filename

from cohere_parser import IMAGE_EXTENSIONS, PDF_SUFFIX, CohereParseError, parse_files_to_markdown

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "instance" / "patients.db"
MAX_UPLOAD_MB = 40
ALLOWED_EXTENSIONS = IMAGE_EXTENSIONS | {PDF_SUFFIX}
FILE_ID_PATTERN = re.compile(r"[0-9a-f]{8}")


def load_env_file(path: Path) -> None:
    """Load KEY=VALUE pairs from a .env file without overriding existing env vars."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'").strip('"'))


load_env_file(BASE_DIR.parent / "backend" / ".env")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = MAX_UPLOAD_MB * 1024 * 1024
app.config["SEND_FILE_MAX_AGE_DEFAULT"] = 0  # always serve fresh styles.css etc.


def get_db() -> sqlite3.Connection:
    """Open a new SQLite connection with dict-like row access.

    Callers are responsible for closing the connection (init_db, new_file_id
    and the routes below each close it in a finally block).
    """
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create the intake_records table (and the instance folder) if missing.

    Runs once at import time, before the first request is served.
    """
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = get_db()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS intake_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_id INTEGER NOT NULL,
                file_id TEXT NOT NULL UNIQUE,
                original_filenames TEXT NOT NULL,
                markdown_text TEXT NOT NULL,
                submitted_at TEXT NOT NULL
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def new_file_id() -> str:
    """Return a unique 8-character hex string not already used in the database."""
    conn = get_db()
    try:
        while True:
            file_id = secrets.token_hex(4)  # exactly 8 hex characters
            row = conn.execute(
                "SELECT 1 FROM intake_records WHERE file_id = ?", (file_id,)
            ).fetchone()
            if row is None:
                return file_id
    finally:
        conn.close()


@app.route("/")
def index():
    """Render the home page: the 'Patients' title, intake button and modal."""
    return render_template("index.html")


@app.route("/intake", methods=["POST"])
def intake():
    """Handle an intake submission.

    Validates that Patient ID (numeric) and at least one admission-note file
    are present, parses the uploaded photo(s)/PDF into one Markdown string
    with the Cohere Parse API, then stores that Markdown in the SQLite
    database together with the submission time, Patient ID and a unique
    8-character file id. Returns the file name and download URL as JSON, or
    a JSON error with status 400 (bad input) / 502 (parse failure).
    """
    patient_id_raw = (request.form.get("patient_id") or "").strip()
    if not patient_id_raw.isdigit():
        return jsonify(error="Patient ID is required and must be a number."), 400

    documents = []
    for upload in request.files.getlist("admission_note"):
        if not upload or not upload.filename:
            continue
        filename = secure_filename(upload.filename)
        ext = Path(filename).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            return jsonify(
                error=f"Unsupported file type '{ext or filename}'. "
                "Upload a photo (.jpg, .png, .webp, ...) or a PDF document."
            ), 400
        documents.append((filename, upload.read()))

    if not documents:
        return jsonify(error="A Hospital Admission Note file is required."), 400

    try:
        markdown_text = parse_files_to_markdown(documents)
    except CohereParseError as exc:
        return jsonify(error=str(exc)), 502

    file_id = new_file_id()
    submitted_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    conn = get_db()
    try:
        conn.execute(
            """
            INSERT INTO intake_records
                (patient_id, file_id, original_filenames, markdown_text, submitted_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                int(patient_id_raw),
                file_id,
                ", ".join(name for name, _ in documents),
                markdown_text,
                submitted_at,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return jsonify(
        patient_id=int(patient_id_raw),
        file_id=file_id,
        filename=f"{file_id}.md",
        download_url=url_for("download_markdown", file_id=file_id),
        submitted_at=submitted_at,
    )


@app.route("/download/<file_id>")
def download_markdown(file_id):
    """Serve one stored Markdown file as a download, by its 8-char file id.

    Looks the record up in the database and streams the stored Markdown back
    as an attachment named '<file_id>.md'. Aborts with 404 for ids that are
    malformed or not in the database.
    """
    if not FILE_ID_PATTERN.fullmatch(file_id):
        abort(404)
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT markdown_text FROM intake_records WHERE file_id = ?", (file_id,)
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        abort(404)
    buffer = io.BytesIO(row["markdown_text"].encode("utf-8"))
    return send_file(
        buffer,
        as_attachment=True,
        download_name=f"{file_id}.md",
        mimetype="text/markdown",
    )


init_db()

if __name__ == "__main__":
    if not (os.environ.get("CO_API_KEY") or os.environ.get("COHERE_API_KEY")):
        app.logger.warning(
            "COHERE_API_KEY is not set - intake submissions will fail until it is configured."
        )
    app.run(debug=True)
