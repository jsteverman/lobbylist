"""SQLite store for normalized records — the single store downstream
stages read. Inserts are idempotent (natural-key upserts)."""

import sqlite3
from pathlib import Path

TABLES = (
    "filings",
    "activities",
    "activity_lobbyists",
    "activity_entities",
    "documents",
    "document_agencies",
    "document_dockets",
    "document_rins",
    "document_texts",
    "crec_granules",
    "crec_texts",
    "links",
    "activity_bills",
    "bill_granules",
)

SCHEMA = """
CREATE TABLE IF NOT EXISTS filings (
    filing_uuid TEXT PRIMARY KEY,
    filing_type TEXT,
    filing_type_display TEXT,
    filing_year INTEGER,
    filing_period TEXT,
    dt_posted TEXT,
    income TEXT,
    expenses TEXT,
    registrant_id INTEGER,
    registrant_name TEXT,
    client_id INTEGER,
    client_name TEXT,
    client_description TEXT,
    client_state TEXT
);
CREATE TABLE IF NOT EXISTS activities (
    activity_id TEXT PRIMARY KEY,
    filing_uuid TEXT,
    ordinal INTEGER,
    issue_code TEXT,
    issue_display TEXT,
    description TEXT
);
CREATE TABLE IF NOT EXISTS activity_lobbyists (
    activity_id TEXT,
    lobbyist_id INTEGER,
    first_name TEXT,
    last_name TEXT,
    covered_position TEXT,
    is_new INTEGER,
    UNIQUE (activity_id, lobbyist_id)
);
CREATE TABLE IF NOT EXISTS activity_entities (
    activity_id TEXT,
    entity_id INTEGER,
    entity_name TEXT,
    UNIQUE (activity_id, entity_id)
);
CREATE TABLE IF NOT EXISTS documents (
    document_number TEXT PRIMARY KEY,
    type TEXT,
    title TEXT,
    abstract TEXT,
    publication_date TEXT,
    action TEXT,
    comments_close_on TEXT,
    effective_on TEXT,
    significant INTEGER,
    raw_text_url TEXT,
    html_url TEXT
);
CREATE TABLE IF NOT EXISTS document_agencies (
    document_number TEXT,
    agency_id INTEGER,
    name TEXT,
    raw_name TEXT,
    slug TEXT,
    parent_id INTEGER,
    UNIQUE (document_number, raw_name)
);
CREATE TABLE IF NOT EXISTS document_dockets (
    document_number TEXT,
    docket_id TEXT,
    UNIQUE (document_number, docket_id)
);
CREATE TABLE IF NOT EXISTS document_rins (
    document_number TEXT,
    rin TEXT,
    UNIQUE (document_number, rin)
);
CREATE TABLE IF NOT EXISTS document_texts (
    document_number TEXT PRIMARY KEY,
    full_text TEXT
);
CREATE TABLE IF NOT EXISTS crec_granules (
    granule_id TEXT PRIMARY KEY,
    package_id TEXT,
    congress INTEGER,
    granule_date TEXT,
    granule_class TEXT,
    sub_class TEXT,
    title TEXT,
    citation TEXT,
    html_url TEXT
);
CREATE TABLE IF NOT EXISTS crec_texts (
    granule_id TEXT PRIMARY KEY,
    full_text TEXT
);
CREATE TABLE IF NOT EXISTS links (
    activity_id TEXT,
    target_type TEXT,
    target_id TEXT,
    method TEXT,
    score REAL,
    rank INTEGER,
    UNIQUE (activity_id, target_type, target_id, method)
);
CREATE INDEX IF NOT EXISTS idx_links_target ON links (target_type, target_id);
CREATE TABLE IF NOT EXISTS activity_bills (
    activity_id TEXT,
    congress INTEGER,
    bill TEXT,
    UNIQUE (activity_id, congress, bill)
);
CREATE INDEX IF NOT EXISTS idx_activity_bills_bill ON activity_bills (congress, bill);
CREATE TABLE IF NOT EXISTS bill_granules (
    congress INTEGER,
    bill TEXT,
    granule_id TEXT,
    UNIQUE (congress, bill, granule_id)
);
CREATE INDEX IF NOT EXISTS idx_bill_granules_granule ON bill_granules (granule_id);
CREATE TABLE IF NOT EXISTS extract_runs (
    source TEXT,
    extractor_version TEXT,
    pages INTEGER,
    run_at TEXT
);
"""


def connect(db_path: Path) -> sqlite3.Connection:
    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(db_path)
    con.executescript(SCHEMA)
    return con


def insert_tables(con: sqlite3.Connection, tables: dict[str, list[dict]]) -> None:
    for name, rows in tables.items():
        _insert_rows(con, name, rows)


def _insert_rows(con: sqlite3.Connection, table: str, rows: list[dict]) -> None:
    if table not in TABLES:
        raise ValueError(f"unknown table: {table}")
    if not rows:
        return
    columns = list(rows[0])
    placeholders = ", ".join(f":{c}" for c in columns)
    sql = f"INSERT OR REPLACE INTO {table} ({', '.join(columns)}) VALUES ({placeholders})"
    con.executemany(sql, rows)


def record_run(con: sqlite3.Connection, source: str, version: str, pages: int, run_at: str) -> None:
    con.execute(
        "INSERT INTO extract_runs (source, extractor_version, pages, run_at) VALUES (?, ?, ?, ?)",
        (source, version, pages, run_at),
    )
