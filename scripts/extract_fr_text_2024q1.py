"""Unwrap the fetched GPO full texts into document_texts."""

from datetime import datetime, timezone
from pathlib import Path

from lobbylist.extract import db
from lobbylist.extract.fr_text import EXTRACTOR_VERSION, unwrap_gpo_text

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw" / "fr-text" / "2024-q1"

con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")
files = sorted(RAW.glob("*.txt"))
rows = [
    {"document_number": path.stem, "full_text": unwrap_gpo_text(path.read_text())}
    for path in files
]
db.insert_tables(con, {"document_texts": rows})
db.record_run(con, "fr-text", EXTRACTOR_VERSION, len(files), datetime.now(timezone.utc).isoformat())
con.commit()
print(f"{len(rows)} full texts extracted")
print(con.execute("SELECT count(*), sum(length(full_text)) FROM document_texts").fetchone())
