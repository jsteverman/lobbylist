"""Build the CREC 2024 Q1 slice end to end.

Corpus call recorded here: every CREC granule (all classes, including
DAILYDIGEST) for all session days 2024-01-01..2024-03-31.

Phases: (1) per-day MODS metadata, (2) extract granule records into the
store, (3) fetch every granule body (resumable), (4) unwrap GPO text into
crec_texts. Reruns skip already-fetched files.
"""

import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from lobbylist.collect.crec import collect_mods
from lobbylist.collect.texts import collect_texts
from lobbylist.extract import crec, db
from lobbylist.extract.fr_text import unwrap_gpo_text

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
MODS_DIR = RAW / "crec-mods" / "2024-q1"
TEXT_DIR = RAW / "crec-text" / "2024-q1"

dates = [str(date(2024, 1, 1) + timedelta(days=d)) for d in range(91)]
written, skipped = collect_mods(dates, MODS_DIR)
print(f"mods: {len(written)} new, {len(skipped)} non-session days skipped", flush=True)

con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")
granules = []
for path in sorted(MODS_DIR.glob("CREC-*.xml")):
    granules.extend(crec.extract_granules(path.read_text()))
db.insert_tables(con, {"crec_granules": granules})
db.record_run(con, "crec-mods", crec.EXTRACTOR_VERSION, len(list(MODS_DIR.glob("CREC-*.xml"))),
              datetime.now(timezone.utc).isoformat())
con.commit()
print(f"granules extracted: {len(granules)}", flush=True)

targets = con.execute("SELECT granule_id, html_url FROM crec_granules ORDER BY granule_id").fetchall()
texts_written, errors = collect_texts(targets, TEXT_DIR)
print(f"granule texts: {len(texts_written)} new, {len(errors)} errors", flush=True)
for granule_id, status in errors[:20]:
    print(f"  {status} {granule_id}", flush=True)

rows = [{"granule_id": p.stem, "full_text": unwrap_gpo_text(p.read_text())}
        for p in sorted(TEXT_DIR.glob("*.txt"))]
db.insert_tables(con, {"crec_texts": rows})
db.record_run(con, "crec-text", "fr-text-extract-0.1.0", len(rows), datetime.now(timezone.utc).isoformat())
con.commit()
print(f"crec_texts: {len(rows)} rows", flush=True)
