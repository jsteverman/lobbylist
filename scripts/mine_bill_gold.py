"""Mine the bill-citation gold set: activities ↔ CREC granules sharing an
explicit (congress, bill) citation.

Usage: uv run python scripts/mine_bill_gold.py [db_path]
Saves maps, not pairs: activity → scoped bills, scoped bill → granules.
"""

import json
import sys
from pathlib import Path

from lobbylist.extract import db
from lobbylist.link.bills import GOLD_VERSION, activity_bill_map, granule_bill_map

ROOT = Path(__file__).resolve().parent.parent
db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "db" / "2021-2024.sqlite"
con = db.connect(db_path)

activities = activity_bill_map(con)
granules = granule_bill_map(con)
shared = set().union(*activities.values()) & set().union(*granules.values())


def scoped(key: tuple[int, str]) -> str:
    return f"{key[0]}:{key[1]}"


bill_granules: dict[str, list[str]] = {}
for granule_id, bills in granules.items():
    for bill in bills & shared:
        bill_granules.setdefault(scoped(bill), []).append(granule_id)

out = {
    "gold_version": GOLD_VERSION,
    "activity_bills": {a: sorted(scoped(x) for x in b & shared) for a, b in activities.items() if b & shared},
    "bill_granules": {b: sorted(g) for b, g in bill_granules.items()},
}
path = ROOT / "data" / "eval" / f"bill-gold-{db_path.stem}.json"
path.write_text(json.dumps(out, indent=1) + "\n")

pairs = sum(len(bill_granules[b]) for bills in out["activity_bills"].values() for b in bills)
print(f"{len(out['activity_bills']):,} gold activities, {len(shared):,} shared (congress, bill) keys, "
      f"{pairs:,} pairs -> {path}", flush=True)
