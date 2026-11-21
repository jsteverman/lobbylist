"""Assemble the links table: citation joins + temporally-windowed fused
suggestions.

Usage: uv run python scripts/assemble_links.py [db_path]

Citations: congress-scoped bipartite bill tables + exact RIN links.
Suggestions: top-10 per activity by RRF fusion of bm25-fulltext and
chunked-dense cosine (the two best rankers per docs/design-notes.md),
real unmasked text, bounded to the filing-quarter FR window (-2y..+1y)
and the activity's Congress for CREC. Requires the chunk-embedding
caches from scripts/embed_chunked_4y.py and eval_dense_chunked_4y.py.
Rebuilds links/activity_bills/bill_granules from scratch each run.
"""

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link import lexical
from lobbylist.link.assemble import (
    activity_bill_rows,
    bill_granule_rows,
    cited_rin_links,
    fr_window,
)
from lobbylist.link.bills import congress_for_year
from lobbylist.link.dense import DEFAULT_MODEL
from lobbylist.link.fuse import rrf_top

LINKER_VERSION = "linker-0.3.0"  # 0.3.0: RRF(bm25, chunked-dense) suggestions
METHOD = "suggested:rrf-bm25-densechunk"
SLUG = DEFAULT_MODEL.replace("/", "__")
DEPTH = 10
QUERY_BATCH = 128

ROOT = Path(__file__).resolve().parent.parent
db_path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "data" / "db" / "2021-2024.sqlite"
EMB = ROOT / "data" / "embeddings" / "2021-2024"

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
print(f"cited: {len(ab_rows):,} activity-bill, {len(bg_rows):,} bill-granule,"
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


def load_chunks(name: str, expected: int):
    vectors = np.load(EMB / f"{name}-chunks-{SLUG}.npy")
    owners = np.load(EMB / f"{name}-chunks-{SLUG}.owners.npy")
    assert owners.max() + 1 == expected, f"{name} chunk cache does not match corpus"
    return vectors, owners


activity_vectors, activity_owners = load_chunks("activities", len(activity_rows))
fr_vectors, fr_owners = load_chunks("fr", len(fr_rows))
crec_vectors, crec_owners = load_chunks("crec", len(crec_rows))
ids_path = EMB / f"activities-chunks-{SLUG}.ids.json"
assert json.loads(ids_path.read_text()) == [r[0] for r in activity_rows], "activity order drift"
query_rows_by_owner = [np.where(activity_owners == i)[0] for i in range(len(activity_rows))]

print("tokenizing for bm25...", flush=True)
activity_tokens = [lexical.tokenize(r[1]) for r in activity_rows]
fr_tokens = [lexical.tokenize(r[2]) for r in fr_rows]
crec_tokens = [lexical.tokenize(r[2]) for r in crec_rows]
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


def candidate_chunks(cand: np.ndarray, vectors: np.ndarray, owners: np.ndarray):
    mask = np.isin(owners, cand)
    cand_owners = owners[mask]
    starts = np.concatenate(([0], np.where(np.diff(cand_owners) != 0)[0] + 1))
    return vectors[mask], starts


def suggest(cohort_indices, target_counts, dfreq, n_docs, target_chunk_vectors, target_starts,
            target_ids, target_type):
    target_weights = lexical.bm25_weights(target_counts, dfreq, n_docs)
    rows_out = []
    for batch_start in range(0, len(cohort_indices), QUERY_BATCH):
        batch = cohort_indices[batch_start : batch_start + QUERY_BATCH]
        bm25 = np.asarray((lexical.bm25_query_side(queries[batch]) @ target_weights.T).todense())
        blocks = [query_rows_by_owner[i] for i in batch]
        chunk_rows = np.concatenate(blocks)
        per_chunk = activity_vectors[chunk_rows] @ target_chunk_vectors.T
        per_doc = np.maximum.reduceat(per_chunk, target_starts, axis=1)
        dense = np.empty((len(batch), per_doc.shape[1]), dtype=np.float32)
        offset = 0
        for row, block in enumerate(blocks):
            dense[row] = per_doc[offset : offset + len(block)].max(axis=0)
            offset += len(block)
        tops, fused = rrf_top([bm25, dense], depth=DEPTH)
        for row, i in enumerate(batch):
            rows_out.extend(
                {
                    "activity_id": activity_rows[i][0],
                    "target_type": target_type,
                    "target_id": target_ids[j],
                    "method": METHOD,
                    "score": float(s),
                    "rank": rank,
                }
                for rank, (j, s) in enumerate(zip(tops[row], fused[row]), start=1)
            )
    return rows_out


for (year, period), indices in sorted(cohorts.items()):
    start, end = fr_window(year, period)
    fr_cand = np.where((fr_dates >= start) & (fr_dates <= end))[0]
    crec_cand = np.where(crec_congresses == congress_for_year(year))[0]
    fr_chunk_vectors, fr_starts = candidate_chunks(fr_cand, fr_vectors, fr_owners)
    crec_chunk_vectors, crec_starts = candidate_chunks(crec_cand, crec_vectors, crec_owners)
    total = 0
    for target_type, args in (
        ("fr_doc", (fr_counts[fr_cand], df_fr, n_fr, fr_chunk_vectors, fr_starts, fr_ids[fr_cand])),
        ("crec_granule", (crec_counts[crec_cand], df_crec, n_crec, crec_chunk_vectors, crec_starts,
                          crec_ids[crec_cand])),
    ):
        suggestions = suggest(indices, *args, target_type)
        db.insert_tables(con, {"links": suggestions})
        total += len(suggestions)
    con.commit()
    print(f"{year} {period}: {len(indices):,} activities, {total:,} fused suggestions", flush=True)

db.record_run(con, "links", LINKER_VERSION, 0, datetime.now(timezone.utc).isoformat())
con.commit()
print(f"links total: {con.execute('SELECT count(*) FROM links').fetchone()[0]:,}", flush=True)
