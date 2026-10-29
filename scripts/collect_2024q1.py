"""Collect the 2024 Q1 slice.

Corpus call recorded here: all Senate LDA filings for filing_year=2024 /
filing_period=first_quarter (every filing type — extract filters later),
and all Federal Register documents published 2024-01-01..2024-03-31.

At fetch time (2026-10-26): 24,797 LDA filings (~992 pages), 6,835 FR
documents (7 pages). Anonymous LDA rate limit makes this a ~70-minute run.
"""

from pathlib import Path

from lobbylist.collect.fr import collect_documents
from lobbylist.collect.lda import collect_filings

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
KEY_FILE = ROOT / "lda_key.txt"  # gitignored; registered key -> 120 req/min

fr_dir = RAW / "fr" / "2024-q1"
if not fr_dir.exists():
    fr_pages = collect_documents("2024-01-01", "2024-03-31", fr_dir)
    print(f"fr: {len(fr_pages)} pages written", flush=True)
else:
    print("fr: already collected, skipping", flush=True)

api_key = KEY_FILE.read_text().strip() if KEY_FILE.exists() else None
lda_pages = collect_filings(2024, "first_quarter", RAW / "lda" / "2024-q1", api_key=api_key)
print(f"lda: {len(lda_pages)} pages written", flush=True)
