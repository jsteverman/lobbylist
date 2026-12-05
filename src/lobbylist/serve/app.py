"""Read-only search UI over the normalized store — the serve stage.

The original LobbyList, rebuilt: search lobbyists, clients, and
disclosures; tie them to Federal Register documents and Congressional
Record debates via the links table. Cited links are facts (explicit
citations); suggested links are scored leads.
"""

import os
import sqlite3
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.templating import Jinja2Templates

from lobbylist.index import fts

DEFAULT_DB = Path(__file__).resolve().parents[3] / "data" / "db" / "2021-2024.sqlite"
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def create_app(db_path: Path | None = None) -> FastAPI:
    if db_path is None:
        db_path = Path(os.environ.get("LOBBYLIST_DB", DEFAULT_DB))
    app = FastAPI(title="LobbyList")

    def connect() -> sqlite3.Connection:
        con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        con.row_factory = sqlite3.Row
        return con

    def page(request: Request, name: str, **context):
        return templates.TemplateResponse(request, name, context)

    @app.get("/")
    def home(request: Request):
        with connect() as con:
            stats = {
                label: con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
                for label, table in (
                    ("filings", "filings"), ("activities", "activities"),
                    ("FR documents", "documents"), ("CREC granules", "crec_granules"),
                    ("links", "links"),
                )
            }
        return page(request, "index.html", stats=stats)

    @app.get("/search")
    def search(request: Request, q: str = ""):
        with connect() as con:
            results = _search_all(con, q) if q.strip() else {}
        return page(request, "search.html", q=q, **results)

    @app.get("/activity/{activity_id}")
    def activity(request: Request, activity_id: str):
        with connect() as con:
            meta = con.execute(ACTIVITY_SQL, (activity_id,)).fetchone()
            lobbyists = con.execute(
                "SELECT * FROM activity_lobbyists WHERE activity_id = ? ORDER BY last_name", (activity_id,)
            ).fetchall()
            links = _activity_links(con, activity_id)
        return page(request, "activity.html", a=meta, lobbyists=lobbyists, **links)

    @app.get("/document/{document_number}")
    def document(request: Request, document_number: str):
        with connect() as con:
            doc = con.execute("SELECT * FROM documents WHERE document_number = ?", (document_number,)).fetchone()
            agencies = [r[0] for r in con.execute(
                "SELECT name FROM document_agencies WHERE document_number = ?", (document_number,))]
            cited, suggested = _reverse_links(con, "fr_doc", document_number)
        return page(request, "document.html", d=doc, agencies=agencies, cited=cited, suggested=suggested)

    @app.get("/granule/{granule_id}")
    def granule(request: Request, granule_id: str):
        with connect() as con:
            g = con.execute("SELECT * FROM crec_granules WHERE granule_id = ?", (granule_id,)).fetchone()
            _, suggested = _reverse_links(con, "crec_granule", granule_id)
            cited, cited_total = _granule_cited(con, granule_id)
        return page(request, "granule.html", g=g, cited=cited, cited_total=cited_total,
                    suggested=suggested)

    @app.get("/lobbyist/{lobbyist_id}")
    def lobbyist(request: Request, lobbyist_id: int):
        with connect() as con:
            rows = con.execute(LOBBYIST_SQL, (lobbyist_id,)).fetchall()
        return page(request, "lobbyist.html", rows=rows, lobbyist_id=lobbyist_id)

    @app.get("/client/{client_id}")
    def client(request: Request, client_id: int):
        with connect() as con:
            rows = con.execute(CLIENT_SQL, (client_id,)).fetchall()
        return page(request, "client.html", rows=rows, client_id=client_id)

    return app


ACTIVITY_SQL = """
    SELECT a.*, f.registrant_name, f.client_id, f.client_name, f.client_description,
           f.client_state, f.filing_type_display, f.filing_year, f.filing_period
    FROM activities a JOIN filings f USING (filing_uuid) WHERE a.activity_id = ?
"""

LOBBYIST_SQL = """
    SELECT al.first_name, al.last_name, al.covered_position,
           a.activity_id, a.issue_display, a.description, f.registrant_name, f.client_name
    FROM activity_lobbyists al
    JOIN activities a USING (activity_id) JOIN filings f USING (filing_uuid)
    WHERE al.lobbyist_id = ? ORDER BY a.activity_id
"""

CLIENT_SQL = """
    SELECT f.client_name, f.client_description, f.client_state, f.registrant_name,
           a.activity_id, a.issue_display, a.description
    FROM filings f JOIN activities a USING (filing_uuid)
    WHERE f.client_id = ? ORDER BY a.activity_id
"""


def _search_all(con: sqlite3.Connection, q: str) -> dict:
    doc_ids = [h[0] for h in fts.search_documents(con, q)]
    granule_ids = [h[0] for h in fts.search_granules(con, q)]
    return {
        "activities": _activity_hits(con, q),
        "documents": _by_ids(con, "documents", "document_number", doc_ids),
        "granules": _by_ids(con, "crec_granules", "granule_id", granule_ids),
        "lobbyists": _rows(con, "SELECT DISTINCT lobbyist_id, first_name, last_name FROM activity_lobbyists"
                          " WHERE first_name || ' ' || last_name LIKE ? LIMIT 10", (f"%{q}%",)),
        "clients": _rows(con, "SELECT DISTINCT client_id, client_name, client_description FROM filings"
                        " WHERE client_name LIKE ? LIMIT 10", (f"%{q}%",)),
    }


def _activity_hits(con: sqlite3.Connection, q: str) -> list[sqlite3.Row]:
    ids = [h[0] for h in fts.search_activities(con, q, limit=20)]
    if not ids:
        return []
    marks = ",".join("?" * len(ids))
    return _rows(con, "SELECT a.activity_id, a.issue_display, a.description, f.registrant_name,"
                 " f.client_name FROM activities a JOIN filings f USING (filing_uuid)"
                 f" WHERE a.activity_id IN ({marks})", ids)


def _by_ids(con: sqlite3.Connection, table: str, key: str, ids: list[str]) -> list[sqlite3.Row]:
    if not ids:
        return []
    marks = ",".join("?" * len(ids))
    return _rows(con, f"SELECT * FROM {table} WHERE {key} IN ({marks})", ids)


def _rows(con: sqlite3.Connection, sql: str, params=()) -> list[sqlite3.Row]:
    return con.execute(sql, params).fetchall()


def _activity_links(con: sqlite3.Connection, activity_id: str) -> dict:
    # bills join through the bipartite tables; at most 5 granules shown per bill
    cited_bills = _rows(con, """
        SELECT * FROM (
            SELECT ab.congress, ab.bill, g.granule_id, g.title, g.granule_class, g.granule_date,
                   ROW_NUMBER() OVER (PARTITION BY ab.congress, ab.bill ORDER BY g.granule_date) AS rn,
                   COUNT(g.granule_id) OVER (PARTITION BY ab.congress, ab.bill) AS granule_count
            FROM activity_bills ab
            LEFT JOIN bill_granules bg USING (congress, bill)
            LEFT JOIN crec_granules g USING (granule_id)
            WHERE ab.activity_id = ?
        ) WHERE rn <= 5 OR granule_id IS NULL
        ORDER BY congress, bill, rn""", (activity_id,))
    cited_docs = _rows(con, """
        SELECT l.method, d.* FROM links l JOIN documents d ON d.document_number = l.target_id
        WHERE l.activity_id = ? AND l.target_type = 'fr_doc' AND l.method LIKE 'cited-%'
        ORDER BY l.method""", (activity_id,))
    suggested_docs = _rows(con, """
        SELECT l.score, l.rank, d.* FROM links l JOIN documents d ON d.document_number = l.target_id
        WHERE l.activity_id = ? AND l.target_type = 'fr_doc' AND l.method LIKE 'suggested:%'
        ORDER BY l.rank""", (activity_id,))
    suggested_granules = _rows(con, """
        SELECT l.score, l.rank, g.* FROM links l JOIN crec_granules g ON g.granule_id = l.target_id
        WHERE l.activity_id = ? AND l.target_type = 'crec_granule' AND l.method LIKE 'suggested:%'
        ORDER BY l.rank""", (activity_id,))
    return {"cited_bills": cited_bills, "cited_docs": cited_docs,
            "suggested_docs": suggested_docs, "suggested_granules": suggested_granules}


def _granule_cited(con: sqlite3.Connection, granule_id: str):
    """Activities lobbying on this granule's bills — mega-bills can have
    thousands, so return a capped sample plus the true total."""
    base = """
        FROM bill_granules bg JOIN activity_bills ab USING (congress, bill)
        JOIN activities a ON a.activity_id = ab.activity_id
        JOIN filings f USING (filing_uuid)
        WHERE bg.granule_id = ?
    """
    total = con.execute(f"SELECT count(DISTINCT ab.activity_id) {base}", (granule_id,)).fetchone()[0]
    sample = _rows(con, f"""
        SELECT DISTINCT ab.congress, ab.bill, a.activity_id, a.issue_display, a.description,
               f.registrant_name, f.client_id, f.client_name
        {base} ORDER BY ab.bill, f.client_name LIMIT 50""", (granule_id,))
    return sample, total


def _reverse_links(con: sqlite3.Connection, target_type: str, target_id: str):
    base = """
        SELECT l.method, l.score, a.activity_id, a.issue_display, a.description,
               f.registrant_name, f.client_id, f.client_name
        FROM links l JOIN activities a ON a.activity_id = l.activity_id
        JOIN filings f USING (filing_uuid)
        WHERE l.target_type = ? AND l.target_id = ? AND l.method LIKE ?
    """
    cited = _rows(con, base + " ORDER BY f.client_name", (target_type, target_id, "cited-%"))
    suggested = _rows(con, base + " ORDER BY l.score DESC LIMIT 50", (target_type, target_id, "suggested:%"))
    return cited, suggested
