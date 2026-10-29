"""Score the BM25 baseline against RIN-citation gold pairs (2024 Q1).

The ranker: each gold activity's verbatim description, as an OR-of-terms
BM25 query over FR titles+abstracts+actions. This is the 2009 LobbyList
approach, modernized only in plumbing.
"""

import json
from pathlib import Path

from lobbylist.extract import db
from lobbylist.index import fts
from lobbylist.link import gold
from lobbylist.link.eval import score

ROOT = Path(__file__).resolve().parent.parent
con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")

fts.build(con)
print("fts index built", flush=True)

pairs = gold.mine_rin_pairs(con)
gold_by_activity: dict[str, set[str]] = {}
for activity_id, rin, document_number in pairs:
    gold_by_activity.setdefault(activity_id, set()).add(document_number)
print(f"{len(pairs)} gold pairs across {len(gold_by_activity)} activities", flush=True)

descriptions = dict(con.execute("SELECT activity_id, description FROM activities"))


def rank(activity_id: str) -> list[str]:
    hits = fts.search_documents(con, descriptions[activity_id], limit=100)
    return [document_number for document_number, _ in hits]


result = score(gold_by_activity, rank)
result["gold_pairs"] = len(pairs)
result["ranker"] = f"bm25 title+abstract+action ({fts.INDEX_VERSION}, {gold.GOLD_VERSION})"
print(json.dumps(result, indent=2))

out_dir = ROOT / "data" / "eval"
out_dir.mkdir(parents=True, exist_ok=True)
(out_dir / "bm25-baseline.json").write_text(json.dumps(result, indent=2) + "\n")
