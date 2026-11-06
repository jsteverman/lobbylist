"""Score the ranker grid on the 4-year congress-scoped bill gold.

Sampled eval: 20,000 gold activities (seeded uniform draw from 199,670 —
proportions by Congress preserved in expectation). Candidates are scoped
to the activity's Congress, matching the production linker. Queries are
masked (bill-shaped citations removed); one unmasked bm25 row quantifies
the citation leak. Metrics: success@k is the headline (gold sets here are
huge — mega-bills give some activities thousands of gold granules).
"""

import json
import random
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link import lexical
from lobbylist.link.bills import BILL_PATTERN, congress_for_year
from lobbylist.link.dense import DEFAULT_MODEL, SentenceTransformerEmbedder
from lobbylist.link.eval import score

ROOT = Path(__file__).resolve().parent.parent
SEED = 20261106
SAMPLE = 20_000
DEPTH = 100
CHUNK = 512
SLUG = DEFAULT_MODEL.replace("/", "__")

con = db.connect(ROOT / "data" / "db" / "2021-2024.sqlite")
gold_data = json.loads((ROOT / "data" / "eval" / "bill-gold-2021-2024.json").read_text())
bill_granules = {b: g for b, g in gold_data["bill_granules"].items()}

rng = random.Random(SEED)
sampled = rng.sample(sorted(gold_data["activity_bills"]), SAMPLE)
gold_by_activity = {
    a: set().union(*(bill_granules[b] for b in gold_data["activity_bills"][a]))
    for a in sampled
}
sizes = sorted(len(g) for g in gold_by_activity.values())
print(f"sampled {SAMPLE:,} gold activities; gold granules/activity median "
      f"{sizes[len(sizes)//2]}, p95 {sizes[int(.95*len(sizes))]}", flush=True)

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

print("tokenizing...", flush=True)
granule_ids = np.array([r[0] for r in granule_rows])
granule_congresses = np.array([r[1] or 0 for r in granule_rows])
granule_tokens = [lexical.tokenize(r[2]) for r in granule_rows]
all_activity_tokens = [lexical.tokenize(d) for d, _ in meta.values()]
masked_texts = [BILL_PATTERN.sub(" ", meta[a][0]) for a in sampled]
unmasked_texts = [meta[a][0] for a in sampled]
query_congresses = np.array([congress_for_year(meta[a][1]) for a in sampled])

print("building matrices...", flush=True)
vocabulary = lexical.build_vocabulary([granule_tokens, all_activity_tokens])
granules = lexical.count_matrix(granule_tokens, vocabulary)
all_activities = lexical.count_matrix(all_activity_tokens, vocabulary)
df = lexical.document_frequency(granules, all_activities)
n_docs = granules.shape[0] + all_activities.shape[0]
masked_q = lexical.count_matrix([lexical.tokenize(t) for t in masked_texts], vocabulary)
unmasked_q = lexical.count_matrix([lexical.tokenize(t) for t in unmasked_texts], vocabulary)
print(f"vocabulary: {len(vocabulary):,}", flush=True)


def rank_lexical(weigh_queries, weigh_targets, queries_counts) -> dict[str, list[str]]:
    rankings: dict[str, list[str]] = {}
    for congress in (117, 118):
        cand = np.where(granule_congresses == congress)[0]
        cand_ids = granule_ids[cand]
        targets = weigh_targets(granules[cand])
        rows = np.where(query_congresses == congress)[0]
        for start in range(0, len(rows), CHUNK):
            idx = rows[start : start + CHUNK]
            scores = np.asarray((weigh_queries(queries_counts[idx]) @ targets.T).todense())
            for i, row in enumerate(scores):
                top = np.argpartition(-row, DEPTH)[:DEPTH]
                top = top[np.argsort(-row[top])]
                rankings[sampled[idx[i]]] = [cand_ids[j] for j in top]
    return rankings


RANKERS = {
    "tfidf-cosine-maskedbill": lambda: rank_lexical(
        lambda q: lexical._l2_normalized(lexical.tfidf_weights(q, df, n_docs)),
        lambda t: lexical._l2_normalized(lexical.tfidf_weights(t, df, n_docs)),
        masked_q,
    ),
    "bm25-weighted-cosine-maskedbill": lambda: rank_lexical(
        lambda q: lexical._l2_normalized(lexical.bm25_weights(q, df, n_docs)),
        lambda t: lexical._l2_normalized(lexical.bm25_weights(t, df, n_docs)),
        masked_q,
    ),
    "bm25-maskedbill": lambda: rank_lexical(
        lexical.bm25_query_side, lambda t: lexical.bm25_weights(t, df, n_docs), masked_q
    ),
    "bm25-unmasked-leakref": lambda: rank_lexical(
        lexical.bm25_query_side, lambda t: lexical.bm25_weights(t, df, n_docs), unmasked_q
    ),
}

results = {}
for name, build in RANKERS.items():
    result = score(gold_by_activity, build().get)
    result["ranker"] = name
    results[name] = result
    print(name, json.dumps({k: round(v, 3) for k, v in result.items() if isinstance(v, float)}), flush=True)

# dense row
emb_dir = ROOT / "data" / "embeddings" / "2021-2024"
emb_dir.mkdir(parents=True, exist_ok=True)
cache = emb_dir / f"crec-{SLUG}.npy"
embedder = SentenceTransformerEmbedder()
if cache.exists():
    granule_vectors = np.load(cache)
else:
    granule_vectors = embedder.embed([r[2] for r in granule_rows], kind="document")
    np.save(cache, granule_vectors)
query_vectors = embedder.embed(masked_texts, kind="query")

rankings: dict[str, list[str]] = {}
for congress in (117, 118):
    cand = np.where(granule_congresses == congress)[0]
    cand_ids = granule_ids[cand]
    target_vectors = granule_vectors[cand]
    rows = np.where(query_congresses == congress)[0]
    for start in range(0, len(rows), 4096):
        idx = rows[start : start + 4096]
        scores = query_vectors[idx] @ target_vectors.T
        for i, row in enumerate(scores):
            top = np.argpartition(-row, DEPTH)[:DEPTH]
            top = top[np.argsort(-row[top])]
            rankings[sampled[idx[i]]] = [cand_ids[j] for j in top]
result = score(gold_by_activity, rankings.get)
result["ranker"] = f"dense-{SLUG} maskedbill"
results["dense-maskedbill"] = result
print("dense-maskedbill", json.dumps({k: round(v, 3) for k, v in result.items() if isinstance(v, float)}), flush=True)

results["_meta"] = {"seed": SEED, "sample": SAMPLE, "gold": gold_data["gold_version"],
                    "ranker_version": lexical.RANKER_VERSION, "congress_scoped_candidates": True}
out = ROOT / "data" / "eval" / "crec-grid-2021-2024.json"
out.write_text(json.dumps(results, indent=2) + "\n")
print(f"saved {out}", flush=True)
