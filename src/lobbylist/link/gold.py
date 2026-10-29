"""Mine gold activity ↔ document pairs from explicit RIN citations.

A lobbying activity that names a RIN, joined to an in-slice Federal
Register document bearing that RIN, is a free high-precision relevance
label. The regex alone can false-positive on RIN-shaped strings; the join
against document_rins is what validates a citation.
"""

import re
import sqlite3

GOLD_VERSION = "gold-rin-0.1.0"

RIN_PATTERN = re.compile(r"\b(\d{4}-[A-Z]{2}\d{2})\b")


def cited_rins(text: str | None) -> set[str]:
    return set(RIN_PATTERN.findall(text or ""))


def mine_rin_pairs(con: sqlite3.Connection) -> list[tuple[str, str, str]]:
    """Every (activity_id, rin, document_number) citation found in-slice."""
    rin_documents = _rin_documents(con)
    pairs = []
    rows = con.execute("SELECT activity_id, description FROM activities WHERE description IS NOT NULL")
    for activity_id, description in rows:
        for rin in sorted(cited_rins(description)):
            for document_number in rin_documents.get(rin, ()):
                pairs.append((activity_id, rin, document_number))
    return pairs


def _rin_documents(con: sqlite3.Connection) -> dict[str, list[str]]:
    mapping: dict[str, list[str]] = {}
    for rin, document_number in con.execute("SELECT rin, document_number FROM document_rins"):
        mapping.setdefault(rin, []).append(document_number)
    return mapping
