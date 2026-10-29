"""Extract the 2024 Q1 raw pages into the normalized SQLite store."""

import json
from datetime import datetime, timezone
from pathlib import Path

from lobbylist.extract import db, fr, lda

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
DB_PATH = ROOT / "data" / "db" / "2024-q1.sqlite"

con = db.connect(DB_PATH)
for source, name in ((lda, "lda"), (fr, "fr")):
    pages = sorted((RAW / name / "2024-q1").glob("page-*.json"))
    for page_path in pages:
        db.insert_tables(con, source.extract_page(json.loads(page_path.read_text())))
    run_at = datetime.now(timezone.utc).isoformat()
    db.record_run(con, name, source.EXTRACTOR_VERSION, len(pages), run_at)
    con.commit()
    print(f"{name}: {len(pages)} pages extracted", flush=True)

for table in db.TABLES:
    print(f"{table}: {con.execute(f'SELECT count(*) FROM {table}').fetchone()[0]} rows")
