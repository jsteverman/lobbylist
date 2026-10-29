"""(Re)build the FTS5 indexes that power the search UI."""

from pathlib import Path

from lobbylist.extract import db
from lobbylist.index import fts

ROOT = Path(__file__).resolve().parent.parent
con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")
fts.build(con)
for table in ("fr_fts", "activity_fts", "crec_fts"):
    print(table, con.execute(f"SELECT count(*) FROM {table}").fetchone()[0])
