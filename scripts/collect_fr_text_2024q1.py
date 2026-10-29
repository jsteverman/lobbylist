"""Fetch full texts for every 2024 Q1 FR document with a raw_text_url.

Resumable: already-fetched documents are skipped on rerun.
"""

from pathlib import Path

from lobbylist.collect.texts import collect_texts
from lobbylist.extract import db

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "raw" / "fr-text" / "2024-q1"

con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")
targets = con.execute(
    "SELECT document_number, raw_text_url FROM documents"
    " WHERE raw_text_url IS NOT NULL ORDER BY document_number"
).fetchall()
print(f"{len(targets)} documents to fetch", flush=True)

written, errors = collect_texts(targets, OUT)
print(f"written: {len(written)}, errors: {len(errors)}", flush=True)
for document_number, status in errors:
    print(f"  {status} {document_number}", flush=True)
