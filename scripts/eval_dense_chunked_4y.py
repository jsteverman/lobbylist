"""Score chunked dense embeddings (passage retrieval) on the 4-year bill
gold — same sample, seed, and congress scoping as eval_crec_grid_4y.py,
so the row is directly comparable to the flat-dense row there.

Both sides chunk: granules into ~200-word windows (no more 512-token
truncation), queries likewise (long disclosures stop averaging into topic
soup). A document is scored by its best (query chunk, doc chunk) pair.
"""

import json
import random
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link.bills import BILL_PATTERN, congress_for_year
from lobbylist.link.dense import (
    DEFAULT_MODEL,
    DENSE_VERSION,
    SentenceTransformerEmbedder,
    chunk_corpus,
    chunked_cosine_scores,
)
from lobbylist.link.eval import score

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

embedder = SentenceTransformerEmbedder()

emb_dir = ROOT / "data" / "embeddings" / "2021-2024"
chunk_cache = emb_dir / f"crec-chunks-{SLUG}.npy"
owners_cache = emb_dir / f"crec-chunks-{SLUG}.owners.npy"
if chunk_cache.exists():
    doc_vectors = np.load(chunk_cache)
    doc_owners = np.load(owners_cache)
else:
    doc_chunks, doc_owners = chunk_corpus([r[2] for r in granule_rows])
    print(f"{len(doc_chunks):,} doc chunks from {len(granule_rows):,} granules", flush=True)
    doc_vectors = embedder.embed(doc_chunks, kind="document")
    np.save(chunk_cache, doc_vectors)
    np.save(owners_cache, doc_owners)

masked_texts = [BILL_PATTERN.sub(" ", meta[a][0]) for a in sampled]
query_chunks, query_owners = chunk_corpus(masked_texts)
print(f"{len(query_chunks):,} query chunks from {SAMPLE:,} activities", flush=True)
query_vectors = embedder.embed(query_chunks, kind="query")
query_congresses = np.array([congress_for_year(meta[a][1]) for a in sampled])

query_rows_by_owner = [np.where(query_owners == i)[0] for i in range(SAMPLE)]

rankings: dict[str, list[str]] = {}
for congress in (117, 118):
    cand = np.where(granule_congresses == congress)[0]
    cand_ids = granule_ids[cand]
    chunk_mask = np.isin(doc_owners, cand)
    cand_chunk_vectors = doc_vectors[chunk_mask]
    # chunks are contiguous per granule: starts from the owner sequence
    cand_owners = doc_owners[chunk_mask]
    doc_starts = np.concatenate(([0], np.where(np.diff(cand_owners) != 0)[0] + 1))
    queries = np.where(query_congresses == congress)[0]
    for batch_start in range(0, len(queries), QUERY_BATCH):
        batch = queries[batch_start : batch_start + QUERY_BATCH]
        row_blocks = [query_rows_by_owner[q] for q in batch]
        rows = np.concatenate(row_blocks)
        per_doc = chunked_cosine_scores(query_vectors[rows], cand_chunk_vectors, doc_starts)
        offset = 0
        for q, block in zip(batch, row_blocks):
            best = per_doc[offset : offset + len(block)].max(axis=0)
            offset += len(block)
            top = np.argpartition(-best, DEPTH)[:DEPTH]
            top = top[np.argsort(-best[top])]
            rankings[sampled[q]] = [cand_ids[j] for j in top]
    print(f"congress {congress}: {len(queries):,} queries ranked over {len(cand):,} granules"
          f" ({len(cand_owners):,} chunks)", flush=True)

result = score(gold_by_activity, rankings.get)
result["ranker"] = f"dense-chunked-{SLUG} maskedbill ({DENSE_VERSION})"
print(json.dumps({k: round(v, 3) for k, v in result.items() if isinstance(v, float)}, indent=1))

path = ROOT / "data" / "eval" / "crec-grid-2021-2024.json"
results = json.loads(path.read_text())
results["dense-chunked-maskedbill"] = result
path.write_text(json.dumps(results, indent=2) + "\n")
print(f"appended to {path}", flush=True)
