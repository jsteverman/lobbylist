"""Assemble the links layer — the product output.

Two tiers, both carrying provenance in `method`:
- cited:  explicit citation joins (bill → CREC granule, RIN → FR doc);
          precise by construction.
- suggested: top-k ranker output per activity, with score and rank.
Suggestions use real (unmasked) disclosure text — in production the
citation "leak" is signal.
"""

import sqlite3

import numpy as np

from lobbylist.link import gold
from lobbylist.link.bills import activity_bill_map, granule_bill_map

LINKER_VERSION = "linker-0.1.0"


def cited_bill_links(con: sqlite3.Connection) -> list[dict]:
    granules_by_bill: dict[str, list[str]] = {}
    for granule_id, bills in granule_bill_map(con).items():
        for bill in bills:
            granules_by_bill.setdefault(bill, []).append(granule_id)
    links = []
    for activity_id, bills in activity_bill_map(con).items():
        for bill in sorted(bills):
            for granule_id in sorted(granules_by_bill.get(bill, ())):
                links.append(_cited(activity_id, "crec_granule", granule_id, f"cited-bill:{bill}"))
    return links


def cited_rin_links(con: sqlite3.Connection) -> list[dict]:
    return [
        _cited(activity_id, "fr_doc", document_number, f"cited-rin:{rin}")
        for activity_id, rin, document_number in gold.mine_rin_pairs(con)
    ]


def _cited(activity_id: str, target_type: str, target_id: str, method: str) -> dict:
    return {
        "activity_id": activity_id,
        "target_type": target_type,
        "target_id": target_id,
        "method": method,
        "score": None,
        "rank": None,
    }


def suggestion_rows(
    activity_ids: list[str],
    target_ids: list[str],
    scores: np.ndarray,
    target_type: str,
    ranker: str,
    depth: int = 10,
) -> list[dict]:
    rows = []
    for i, activity_id in enumerate(activity_ids):
        top = np.argpartition(-scores[i], min(depth, len(target_ids) - 1))[:depth]
        top = top[np.argsort(-scores[i][top])]
        for rank, j in enumerate(top, start=1):
            rows.append(
                {
                    "activity_id": activity_id,
                    "target_type": target_type,
                    "target_id": target_ids[j],
                    "method": f"suggested:{ranker}",
                    "score": float(scores[i][j]),
                    "rank": rank,
                }
            )
    return rows
