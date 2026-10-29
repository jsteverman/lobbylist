"""Collect FR document listings + full texts for 2021-2024, by quarter.

Listing pages skip when the quarter directory is non-empty; full texts
resume natively (per-file skip in collect_texts).
"""

import json
from pathlib import Path

from lobbylist.collect.fr import collect_documents
from lobbylist.collect.texts import collect_texts

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
STARTS = ["01-01", "04-01", "07-01", "10-01"]
ENDS = ["03-31", "06-30", "09-30", "12-31"]

for year in range(2021, 2025):
    for quarter in range(1, 5):
        slice_name = f"{year}-q{quarter}"
        pages_dir = RAW / "fr" / slice_name
        if not (pages_dir.exists() and any(pages_dir.iterdir())):
            pages = collect_documents(f"{year}-{STARTS[quarter - 1]}", f"{year}-{ENDS[quarter - 1]}", pages_dir)
            print(f"fr {slice_name}: {len(pages)} pages", flush=True)
        targets = []
        for page_path in sorted(pages_dir.glob("page-*.json")):
            for doc in json.loads(page_path.read_text())["results"]:
                if doc.get("raw_text_url"):
                    targets.append((doc["document_number"], doc["raw_text_url"]))
        written, errors = collect_texts(targets, RAW / "fr-text" / slice_name)
        print(f"fr-text {slice_name}: {len(written)} new of {len(targets)}, {len(errors)} errors", flush=True)
print("fr: done", flush=True)
