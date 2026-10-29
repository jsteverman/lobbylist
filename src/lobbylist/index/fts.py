"""FTS5/BM25 lexical index over the normalized store.

The honored 2009 baseline: sparse lexical ranking. Free text becomes an
OR-of-terms query, so scoring is classic weighted term overlap.
"""

import re
import sqlite3

INDEX_VERSION = "fts-0.2.0"  # 0.2.0: + crec_fts
MAX_QUERY_TERMS = 100

DDL = """
DROP TABLE IF EXISTS fr_fts;
CREATE VIRTUAL TABLE fr_fts USING fts5(document_number UNINDEXED, title, abstract, action);
INSERT INTO fr_fts (document_number, title, abstract, action)
    SELECT document_number, title, coalesce(abstract, ''), coalesce(action, '') FROM documents;

DROP TABLE IF EXISTS activity_fts;
CREATE VIRTUAL TABLE activity_fts USING fts5(activity_id UNINDEXED, description);
INSERT INTO activity_fts (activity_id, description)
    SELECT activity_id, coalesce(description, '') FROM activities;

DROP TABLE IF EXISTS crec_fts;
CREATE VIRTUAL TABLE crec_fts USING fts5(granule_id UNINDEXED, title, body);
INSERT INTO crec_fts (granule_id, title, body)
    SELECT g.granule_id, coalesce(g.title, ''), coalesce(t.full_text, '')
    FROM crec_granules g LEFT JOIN crec_texts t USING (granule_id);
"""


def build(con: sqlite3.Connection) -> None:
    con.executescript(DDL)
    con.commit()


def search_documents(con: sqlite3.Connection, text: str, limit: int = 10) -> list[tuple[str, float]]:
    return _search(con, "fr_fts", "document_number", text, limit)


def search_activities(con: sqlite3.Connection, text: str, limit: int = 10) -> list[tuple[str, float]]:
    return _search(con, "activity_fts", "activity_id", text, limit)


def search_granules(con: sqlite3.Connection, text: str, limit: int = 10) -> list[tuple[str, float]]:
    return _search(con, "crec_fts", "granule_id", text, limit)


def _search(con, table: str, id_column: str, text: str, limit: int) -> list[tuple[str, float]]:
    query = any_term_query(text)
    if not query:
        return []
    sql = (
        f"SELECT {id_column}, bm25({table}) FROM {table}"
        f" WHERE {table} MATCH ? ORDER BY bm25({table}) LIMIT ?"
    )
    return con.execute(sql, (query, limit)).fetchall()


def any_term_query(text: str) -> str:
    """Quoted OR-of-unique-terms, immune to FTS5 query syntax."""
    terms: list[str] = []
    for token in re.findall(r"[A-Za-z0-9]+", text or ""):
        lowered = token.lower()
        if lowered not in terms:
            terms.append(lowered)
        if len(terms) >= MAX_QUERY_TERMS:
            break
    return " OR ".join(f'"{term}"' for term in terms)
