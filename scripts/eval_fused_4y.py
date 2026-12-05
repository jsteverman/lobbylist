"""Score the production fusion — RRF(bm25, chunked dense) — on the 4-year
masked bill gold. Same sample, seed, and congress scoping as
eval_crec_grid_4y.py and eval_dense_chunked_4y.py, so the row completes
that scoreboard directly.
"""

import json
import random
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link import lexical
from lobbylist.link.bills import BILL_PATTERN, congress_for_year
from lobbylist.link.dense import DEFAULT_MODEL, SentenceTransformerEmbedder, chunk_corpus
from lobbylist.link.eval import score
from lobbylist.link.fuse import FUSE_VERSION, rrf_top

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261106
SAMPLE = 20_000
DEPTH = 100
QUERY_BATCH = 128
SLUG = DEFAULT_MODEL.replace("/", "__")

con = db.connect(ROOT / "data" / "db" / "2021-2024.sqlite")
gold_data = json.loads((ROOT / "data" / "eval" / "bill-gold-2021-2024.json").read_text())
rng = random.Random(SEED)
sampled = rng.sample(sorted(gold_data["activity_bills"]), SAMPLE)
gold_by_activity = {
    a: set().union(*(gold_data["bill_granules"][b] for b in gold_data["activity_bills"][a]))
    for a in sampled
}

meta = dict(
    (r[0], (r[1], r[2]))
    for r in con.execute(
        "SELECT a.activity_id, a.description, f.filing_year"
        " FROM activities a JOIN filings f USING (filing_uuid) WHERE a.description IS NOT NULL"
    )
)
granule_rows = con.execute(
    "SELECT g.granule_id, g.congress, coalesce(g.title, '') || ' ' || coalesce(t.full_text, '')"
    " FROM crec_granules g LEFT JOIN crec_texts t USING (granule_id) ORDER BY 1"
).fetchall()
granule_ids = np.array([r[0] for r in granule_rows])
granule_congresses = np.array([r[1] or 0 for r in granule_rows])

masked_texts = [BILL_PATTERN.sub(" ", meta[a][0]) for a in sampled]
query_congresses = np.array([congress_for_year(meta[a][1]) for a in sampled])

print("bm25 side: tokenizing...", flush=True)
granule_tokens = [lexical.tokenize(r[2]) for r in granule_rows]
all_activity_tokens = [lexical.tokenize(d) for d, _ in meta.values()]
vocabulary = lexical.build_vocabulary([granule_tokens, all_activity_tokens])
granules = lexical.count_matrix(granule_tokens, vocabulary)
all_activities = lexical.count_matrix(all_activity_tokens, vocabulary)
df = lexical.document_frequency(granules, all_activities)
n_docs = granules.shape[0] + all_activities.shape[0]
masked_q = lexical.count_matrix([lexical.tokenize(t) for t in masked_texts], vocabulary)

print("dense side: embedding masked queries...", flush=True)
doc_vectors = np.load(ROOT / "data" / "embeddings" / "2021-2024" / f"crec-chunks-{SLUG}.npy")
doc_owners = np.load(ROOT / "data" / "embeddings" / "2021-2024" / f"crec-chunks-{SLUG}.owners.npy")
query_chunks, query_owners = chunk_corpus(masked_texts)
query_vectors = SentenceTransformerEmbedder().embed(query_chunks, kind="query")
query_rows_by_owner = [np.where(query_owners == i)[0] for i in range(SAMPLE)]

rankings: dict[str, list[str]] = {}
for congress in (117, 118):
    cand = np.where(granule_congresses == congress)[0]
    cand_ids = granule_ids[cand]
    target_weights = lexical.bm25_weights(granules[cand], df, n_docs)
    chunk_mask = np.isin(doc_owners, cand)
    cand_chunk_vectors = doc_vectors[chunk_mask]
    cand_owners = doc_owners[chunk_mask]
    doc_starts = np.concatenate(([0], np.where(np.diff(cand_owners) != 0)[0] + 1))
    rows = np.where(query_congresses == congress)[0]
    for batch_start in range(0, len(rows), QUERY_BATCH):
        batch = rows[batch_start : batch_start + QUERY_BATCH]
        bm25 = np.asarray((lexical.bm25_query_side(masked_q[batch]) @ target_weights.T).todense())
        blocks = [query_rows_by_owner[q] for q in batch]
        chunk_rows = np.concatenate(blocks)
        per_chunk = query_vectors[chunk_rows] @ cand_chunk_vectors.T
        per_doc = np.maximum.reduceat(per_chunk, doc_starts, axis=1)
        dense = np.empty((len(batch), per_doc.shape[1]), dtype=np.float32)
        offset = 0
        for row, block in enumerate(blocks):
            dense[row] = per_doc[offset : offset + len(block)].max(axis=0)
            offset += len(block)
        tops, _ = rrf_top([bm25, dense], depth=DEPTH)
        for row, q in enumerate(batch):
            rankings[sampled[q]] = [cand_ids[j] for j in tops[row]]
    print(f"congress {congress}: {len(rows):,} queries fused", flush=True)

result = score(gold_by_activity, rankings.get)
result["ranker"] = f"rrf(bm25, dense-chunked) maskedbill ({FUSE_VERSION})"
print(json.dumps({k: round(v, 3) for k, v in result.items() if isinstance(v, float)}, indent=1))

path = ROOT / "data" / "eval" / "crec-grid-2021-2024.json"
results = json.loads(path.read_text())
results["rrf-maskedbill"] = result
path.write_text(json.dumps(results, indent=2) + "\n")
print(f"appended to {path}", flush=True)
