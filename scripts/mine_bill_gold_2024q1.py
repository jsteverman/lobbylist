"""Mine the bill-citation gold set: activities ↔ CREC granules sharing an
explicit bill citation (2024 Q1 — both sides are the 118th Congress, so
bill numbers are unambiguous within the slice).

Saves maps, not pairs: activity→bills, bill→granules. Pairs reconstruct
as the join.
"""

import json
from pathlib import Path

from lobbylist.extract import db
from lobbylist.link.bills import GOLD_VERSION, activity_bill_map, granule_bill_map

ROOT = Path(__file__).resolve().parent.parent
con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")

activities = activity_bill_map(con)
granules = granule_bill_map(con)
shared = set().union(*activities.values()) & set().union(*granules.values())

bill_granules: dict[str, list[str]] = {}
for granule_id, bills in granules.items():
    for bill in bills & shared:
        bill_granules.setdefault(bill, []).append(granule_id)

out = {
    "gold_version": GOLD_VERSION,
    "activity_bills": {a: sorted(b & shared) for a, b in activities.items() if b & shared},
    "bill_granules": {b: sorted(g) for b, g in bill_granules.items()},
}
path = ROOT / "data" / "eval" / "bill-gold-2024q1.json"
path.write_text(json.dumps(out, indent=1) + "\n")

pairs = sum(len(bill_granules[b]) for bills in out["activity_bills"].values() for b in bills)
print(f"{len(out['activity_bills']):,} gold activities, {len(shared):,} shared bills, "
      f"{pairs:,} (activity, granule) pairs -> {path}")
