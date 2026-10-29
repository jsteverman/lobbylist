"""Collect CREC mods + granule bodies for 2021-2024, by quarter.

Both phases resume natively (per-file skip).
"""

from datetime import date, timedelta
from pathlib import Path

from lobbylist.collect.crec import collect_mods
from lobbylist.collect.texts import collect_texts
from lobbylist.extract.crec import extract_granules

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"


def quarter_dates(year: int, quarter: int) -> list[str]:
    start = date(year, 3 * quarter - 2, 1)
    end = date(year + 1, 1, 1) if quarter == 4 else date(year, 3 * quarter + 1, 1)
    return [str(start + timedelta(days=d)) for d in range((end - start).days)]


for year in range(2021, 2025):
    for quarter in range(1, 5):
        slice_name = f"{year}-q{quarter}"
        mods_dir = RAW / "crec-mods" / slice_name
        written, skipped = collect_mods(quarter_dates(year, quarter), mods_dir)
        targets = []
        for mods_path in sorted(mods_dir.glob("CREC-*.xml")):
            for granule in extract_granules(mods_path.read_text()):
                targets.append((granule["granule_id"], granule["html_url"]))
        texts, errors = collect_texts(targets, RAW / "crec-text" / slice_name)
        print(f"crec {slice_name}: {len(written)} new mods, {len(texts)} new texts of {len(targets)},"
              f" {len(errors)} errors", flush=True)
print("crec: done", flush=True)
