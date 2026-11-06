"""Assemble the links table: citation joins + temporally-windowed BM25
suggestions.

Usage: uv run python scripts/assemble_links.py [db_path]

Citation joins are congress-scoped (bills) and exact (RINs). Suggestions
are top-10 bm25-fulltext per activity, real unmasked text, bounded per
docs/design-notes.md: FR candidates within the activity's filing-quarter
window (-2y..+1y); CREC candidates within the activity's Congress.
Rebuilds the links table from scratch each run.
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link import lexical
from lobbylist.link.assemble import (
    LINKER_VERSION,
    activity_bill_rows,
    bill_granule_rows,
    cited_rin_links,
    fr_window,
    suggestion_rows,
)
from lobbylist.link.bills import congress_for_year

ROOT = Path(__file__).resolve().parent.parent
CHUNK = 512
DEPTH = 10

db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "db" / "2021-2024.sqlite"
con = db.connect(db_path)
for table in ("links", "activity_bills", "bill_granules"):
    con.execute(f"DELETE FROM {table}")
con.commit()

ab_rows = activity_bill_rows(con)
db.insert_tables(con, {"activity_bills": ab_rows})
bg_rows = bill_granule_rows(con)
db.insert_tables(con, {"bill_granules": bg_rows})
rin_links = cited_rin_links(con)
db.insert_tables(con, {"links": rin_links})
con.commit()
print(f"cited: {len(ab_rows):,} activity-bill rows, {len(bg_rows):,} bill-granule rows,"
      f" {len(rin_links):,} RIN links", flush=True)

activity_rows = con.execute(
    "SELECT a.activity_id, a.description, f.filing_year, f.filing_period"
    " FROM activities a JOIN filings f USING (filing_uuid)"
    " WHERE a.description IS NOT NULL AND trim(a.description) != '' ORDER BY 1"
).fetchall()
fr_rows = con.execute(
    "SELECT d.document_number, d.publication_date, coalesce(t.full_text, d.title)"
    " FROM documents d LEFT JOIN document_texts t USING (document_number) ORDER BY 1"
).fetchall()
crec_rows = con.execute(
    "SELECT g.granule_id, g.congress, coalesce(g.title, '') || ' ' || coalesce(t.full_text, '')"
    " FROM crec_granules g LEFT JOIN crec_texts t USING (granule_id) ORDER BY 1"
).fetchall()

print("tokenizing...", flush=True)
activity_tokens = [lexical.tokenize(r[1]) for r in activity_rows]
fr_tokens = [lexical.tokenize(r[2]) for r in fr_rows]
crec_tokens = [lexical.tokenize(r[2]) for r in crec_rows]

print("building matrices...", flush=True)
vocabulary = lexical.build_vocabulary([activity_tokens, fr_tokens, crec_tokens])
queries = lexical.count_matrix(activity_tokens, vocabulary)
fr_counts = lexical.count_matrix(fr_tokens, vocabulary)
crec_counts = lexical.count_matrix(crec_tokens, vocabulary)
df_fr = lexical.document_frequency(fr_counts, queries)
df_crec = lexical.document_frequency(crec_counts, queries)
n_fr = fr_counts.shape[0] + queries.shape[0]
n_crec = crec_counts.shape[0] + queries.shape[0]
print(f"vocabulary: {len(vocabulary):,}", flush=True)

fr_ids = np.array([r[0] for r in fr_rows])
fr_dates = np.array([r[1] for r in fr_rows])
crec_ids = np.array([r[0] for r in crec_rows])
crec_congresses = np.array([r[1] or 0 for r in crec_rows])

cohorts: dict[tuple[int, str], list[int]] = {}
for i, (_, _, year, period) in enumerate(activity_rows):
    cohorts.setdefault((year, period), []).append(i)

for (year, period), indices in sorted(cohorts.items()):
    start, end = fr_window(year, period)
    fr_cand = np.where((fr_dates >= start) & (fr_dates <= end))[0]
    crec_cand = np.where(crec_congresses == congress_for_year(year))[0]
    targets = {
        "fr_doc": (fr_ids[fr_cand], lexical.bm25_weights(fr_counts[fr_cand], df_fr, n_fr)),
        "crec_granule": (crec_ids[crec_cand], lexical.bm25_weights(crec_counts[crec_cand], df_crec, n_crec)),
    }
    total = 0
    for target_type, (target_ids, target_weights) in targets.items():
        for chunk_start in range(0, len(indices), CHUNK):
            rows_idx = indices[chunk_start : chunk_start + CHUNK]
            query_side = lexical.bm25_query_side(queries[rows_idx])
            scores = np.asarray((query_side @ target_weights.T).todense())
            suggestions = suggestion_rows(
                [activity_rows[i][0] for i in rows_idx], list(target_ids), scores,
                target_type, "bm25-fulltext", DEPTH,
            )
            db.insert_tables(con, {"links": suggestions})
            total += len(suggestions)
    con.commit()
    print(f"{year} {period}: {len(indices):,} activities, {len(fr_cand):,} FR / {len(crec_cand):,} CREC"
          f" candidates, {total:,} suggestions", flush=True)

db.record_run(con, "links", LINKER_VERSION, 0, datetime.now(timezone.utc).isoformat())
con.commit()
print(f"links total: {con.execute('SELECT count(*) FROM links').fetchone()[0]:,}", flush=True)
