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

LINKER_VERSION = "linker-0.2.0"  # 0.2.0: congress-scoped bill joins, FR date windows

# Temporal bounds (docs/design-notes.md): disclosures rarely concern an FR
# document more than ~2 years prior or ~1 year ahead of the filing quarter.
PERIOD_MONTHS = {
    "first_quarter": (1, "03-31"),
    "second_quarter": (4, "06-30"),
    "third_quarter": (7, "09-30"),
    "fourth_quarter": (10, "12-31"),
}
FR_YEARS_BACK, FR_YEARS_FORWARD = 2, 1


def fr_window(filing_year: int, filing_period: str) -> tuple[str, str]:
    start_month, end = PERIOD_MONTHS[filing_period]
    return (
        f"{filing_year - FR_YEARS_BACK}-{start_month:02d}-01",
        f"{filing_year + FR_YEARS_FORWARD}-{end}",
    )


def activity_bill_rows(con: sqlite3.Connection) -> list[dict]:
    """One row per (activity, congress, bill) citation. Bill links are
    stored as the two sides of the bipartite join (this + bill_granule_rows)
    — never as the materialized cross product, which explodes on
    mega-bills (an omnibus: ~10k citing activities x hundreds of granules)."""
    return [
        {"activity_id": activity_id, "congress": congress, "bill": bill}
        for activity_id, bills in activity_bill_map(con).items()
        for congress, bill in sorted(bills)
    ]


def bill_granule_rows(con: sqlite3.Connection) -> list[dict]:
    return [
        {"congress": congress, "bill": bill, "granule_id": granule_id}
        for granule_id, bills in granule_bill_map(con).items()
        for congress, bill in sorted(bills)
    ]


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
