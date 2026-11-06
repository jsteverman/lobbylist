"""Extract every collected 2021-2024 quarter into data/db/2021-2024.sqlite.

Idempotent (natural-key upserts); rerunnable as quarters land. Run after
the collect_4y_* scripts finish.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from lobbylist.extract import crec, db, fr, lda
from lobbylist.extract.fr_text import unwrap_gpo_text

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
con = db.connect(ROOT / "data" / "db" / "2021-2024.sqlite")


def extract_pages(source, name: str) -> None:
    for quarter_dir in sorted((RAW / name).iterdir()):
        pages = sorted(quarter_dir.glob("page-*.json"))
        for page_path in pages:
            db.insert_tables(con, source.extract_page(json.loads(page_path.read_text())))
        con.commit()
        print(f"{name} {quarter_dir.name}: {len(pages)} pages", flush=True)
    db.record_run(con, name, source.EXTRACTOR_VERSION, 0, datetime.now(timezone.utc).isoformat())


def extract_texts(name: str, table: str, key: str) -> None:
    for quarter_dir in sorted((RAW / name).iterdir()):
        rows = [
            {key: path.stem, "full_text": unwrap_gpo_text(path.read_text())}
            for path in sorted(quarter_dir.glob("*.txt"))
        ]
        db.insert_tables(con, {table: rows})
        con.commit()
        print(f"{name} {quarter_dir.name}: {len(rows)} texts", flush=True)


extract_pages(lda, "lda")
extract_pages(fr, "fr")
extract_texts("fr-text", "document_texts", "document_number")

for quarter_dir in sorted((RAW / "crec-mods").iterdir()):
    granules = []
    for mods_path in sorted(quarter_dir.glob("CREC-*.xml")):
        granules.extend(crec.extract_granules(mods_path.read_text()))
    db.insert_tables(con, {"crec_granules": granules})
    con.commit()
    print(f"crec-mods {quarter_dir.name}: {len(granules)} granules", flush=True)
db.record_run(con, "crec-mods", crec.EXTRACTOR_VERSION, 0, datetime.now(timezone.utc).isoformat())

extract_texts("crec-text", "crec_texts", "granule_id")
con.commit()

for table in db.TABLES:
    print(f"{table}: {con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]:,} rows")
