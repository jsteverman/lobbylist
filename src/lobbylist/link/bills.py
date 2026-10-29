"""Bill-citation parsing and the legislative gold set.

Disclosure activities and CREC granules both cite bills explicitly
(H.R. 788, S. 2620, H.J. Res. 98 ...). A shared citation is a gold link,
validated — like the RIN gold — by the join itself: both sides must name
the same bill, and within one quarter both sides are the same Congress.
Canonical form: lowercase type + number ("hr788", "sjres42").
"""

import re
import sqlite3

GOLD_VERSION = "gold-bill-0.1.0"

# resolution forms before plain H.R./S. so the alternation prefers them;
# double lookbehind rejects "U.S. 50" / "U. S. 287" highway references
BILL_PATTERN = re.compile(
    r"\b(?<!U\.)(?<!U\.\s)"
    r"(H\.?\s?J\.?\s?RES\.?|S\.?\s?J\.?\s?RES\.?|H\.?\s?CON\.?\s?RES\.?|"
    r"S\.?\s?CON\.?\s?RES\.?|H\.?\s?RES\.?|S\.?\s?RES\.?|H\.?\s?R\.?|S\.?)"
    r"\s?(\d{1,5})\b",
    re.IGNORECASE,
)


def cited_bills(text: str | None) -> set[str]:
    return {
        _normalize(bill_type) + number
        for bill_type, number in BILL_PATTERN.findall(text or "")
    }


def _normalize(bill_type: str) -> str:
    return re.sub(r"[.\s]", "", bill_type).lower()


def activity_bill_map(con: sqlite3.Connection) -> dict[str, set[str]]:
    return _citation_map(
        con.execute("SELECT activity_id, description FROM activities WHERE description IS NOT NULL")
    )


def granule_bill_map(con: sqlite3.Connection) -> dict[str, set[str]]:
    return _citation_map(
        con.execute(
            "SELECT g.granule_id, coalesce(g.title, '') || ' ' || coalesce(t.full_text, '')"
            " FROM crec_granules g LEFT JOIN crec_texts t USING (granule_id)"
        )
    )


def _citation_map(rows) -> dict[str, set[str]]:
    mapping: dict[str, set[str]] = {}
    for key, text in rows:
        bills = cited_bills(text)
        if bills:
            mapping[key] = bills
    return mapping
