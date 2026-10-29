"""Collect LDA filings for 2021-2024 (16 quarters, all filing types).

A quarter directory that already contains pages is assumed complete and
skipped (the only pre-existing one, 2024-q1, was verified complete
against the API's count field).
"""

from pathlib import Path

from lobbylist.collect.lda import collect_filings

ROOT = Path(__file__).resolve().parent.parent
KEY_FILE = ROOT / "lda_key.txt"
PERIODS = {1: "first_quarter", 2: "second_quarter", 3: "third_quarter", 4: "fourth_quarter"}

api_key = KEY_FILE.read_text().strip() if KEY_FILE.exists() else None
for year in range(2021, 2025):
    for quarter, period in PERIODS.items():
        out = ROOT / "data" / "raw" / "lda" / f"{year}-q{quarter}"
        if out.exists() and any(out.iterdir()):
            print(f"{year}-q{quarter}: exists, skipping", flush=True)
            continue
        pages = collect_filings(year, period, out, api_key=api_key)
        print(f"{year}-q{quarter}: {len(pages)} pages", flush=True)
print("lda: done", flush=True)
