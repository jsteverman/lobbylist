"""(Re)build the FTS5 indexes that power the search UI.

Usage: uv run python scripts/build_fts.py [db_path]
"""

import sys
from pathlib import Path

from lobbylist.extract import db
from lobbylist.index import fts

ROOT = Path(__file__).resolve().parent.parent
db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "db" / "2021-2024.sqlite"

con = db.connect(db_path)
fts.build(con)
for table in ("fr_fts", "activity_fts", "crec_fts"):
    print(table, con.execute(f"SELECT count(*) FROM {table}").fetchone()[0], flush=True)
