"""Bill-citation parsing and the legislative gold set.

Disclosure activities and CREC granules both cite bills explicitly
(H.R. 788, S. 2620, H.J. Res. 98 ...). A shared citation is a gold link,
validated — like the RIN gold — by the join itself. Bill numbers reset
every Congress and a bill cannot outlive its Congress, so the join key is
(congress, bill): congress from filing_year on the disclosure side and
from the MODS package on the CREC side. Canonical bill form: lowercase
type + number ("hr788", "sjres42").
"""

import re
import sqlite3

GOLD_VERSION = "gold-bill-0.2.0"  # 0.2.0: congress-scoped join keys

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


def congress_for_year(year: int) -> int:
    """Congress n sits in years 2n+1787 and 2n+1788 (118th = 2023-24)."""
    return (year - 1787) // 2


def activity_bill_map(con: sqlite3.Connection) -> dict[str, set[tuple[int, str]]]:
    """activity_id -> {(congress, bill)}, congress from the filing year."""
    rows = con.execute(
        "SELECT a.activity_id, f.filing_year, a.description"
        " FROM activities a JOIN filings f USING (filing_uuid)"
        " WHERE a.description IS NOT NULL"
    )
    return _citation_map((key, congress_for_year(year), text) for key, year, text in rows)


def granule_bill_map(con: sqlite3.Connection) -> dict[str, set[tuple[int, str]]]:
    """granule_id -> {(congress, bill)}, congress from the CREC package."""
    rows = con.execute(
        "SELECT g.granule_id, g.congress,"
        "       coalesce(g.title, '') || ' ' || coalesce(t.full_text, '')"
        " FROM crec_granules g LEFT JOIN crec_texts t USING (granule_id)"
    )
    return _citation_map(rows)


def _citation_map(rows) -> dict[str, set[tuple[int, str]]]:
    mapping: dict[str, set[tuple[int, str]]] = {}
    for key, congress, text in rows:
        bills = cited_bills(text)
        if bills and congress is not None:
            mapping[key] = {(congress, bill) for bill in bills}
    return mapping
