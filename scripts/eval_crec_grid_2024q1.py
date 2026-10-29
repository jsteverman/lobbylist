"""Score the ranker grid on the CREC bill-citation gold (2024 Q1).

Queries are the 10,544 gold activities with bill-shaped citations masked
(the honest semantic benchmark); one unmasked bm25 row quantifies the
citation leak, which the linker otherwise gets for free as a structured
prior. Granule text = title + unwrapped body. Per-activity recall@k and
MRR, per docs/design-notes.md.
"""

import json
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link import lexical
from lobbylist.link.bills import BILL_PATTERN, GOLD_VERSION
from lobbylist.link.dense import DEFAULT_MODEL, SentenceTransformerEmbedder
from lobbylist.link.eval import score

ROOT = Path(__file__).resolve().parent.parent
CHUNK = 2048
DEPTH = 100

con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")
gold_data = json.loads((ROOT / "data" / "eval" / "bill-gold-2024q1.json").read_text())
bill_granules = {b: set(g) for b, g in gold_data["bill_granules"].items()}
gold_by_activity = {
    a: set().union(*(bill_granules[b] for b in bills))
    for a, bills in gold_data["activity_bills"].items()
}

granule_rows = con.execute(
    "SELECT g.granule_id, g.title || ' ' || coalesce(t.full_text, '')"
    " FROM crec_granules g LEFT JOIN crec_texts t USING (granule_id) ORDER BY 1"
).fetchall()
descriptions = dict(
    con.execute("SELECT activity_id, description FROM activities WHERE description IS NOT NULL")
)
gold_ids = sorted(gold_by_activity)
masked_texts = [BILL_PATTERN.sub(" ", descriptions[a]) for a in gold_ids]
unmasked_texts = [descriptions[a] for a in gold_ids]
print(f"{len(gold_ids):,} gold activities vs {len(granule_rows):,} granules", flush=True)

print("tokenizing / building matrices...", flush=True)
granule_ids = [r[0] for r in granule_rows]
granule_tokens = [lexical.tokenize(r[1]) for r in granule_rows]
all_activity_tokens = [lexical.tokenize(d) for d in descriptions.values()]
vocabulary = lexical.build_vocabulary([granule_tokens, all_activity_tokens])
granules = lexical.count_matrix(granule_tokens, vocabulary)
all_activities = lexical.count_matrix(all_activity_tokens, vocabulary)
df = lexical.document_frequency(granules, all_activities)
n_docs = granules.shape[0] + all_activities.shape[0]
masked_q = lexical.count_matrix([lexical.tokenize(t) for t in masked_texts], vocabulary)
unmasked_q = lexical.count_matrix([lexical.tokenize(t) for t in unmasked_texts], vocabulary)
print(f"vocabulary: {len(vocabulary):,}", flush=True)


def rank_all(score_chunk) -> dict[str, list[str]]:
    rankings: dict[str, list[str]] = {}
    for start in range(0, len(gold_ids), CHUNK):
        for i, row in enumerate(np.asarray(score_chunk(start, start + CHUNK))):
            top = np.argpartition(-row, DEPTH)[:DEPTH]
            top = top[np.argsort(-row[top])]
            rankings[gold_ids[start + i]] = [granule_ids[j] for j in top]
    return rankings


granules_tfidf = lexical.tfidf_weights(granules, df, n_docs)
granules_bm25w = lexical.bm25_weights(granules, df, n_docs)

RANKERS = {
    "tfidf-cosine-maskedbill": lambda s, e: lexical.cosine_scores(
        lexical.tfidf_weights(masked_q[s:e], df, n_docs), granules_tfidf
    ),
    "bm25-weighted-cosine-maskedbill": lambda s, e: lexical.cosine_scores(
        lexical.bm25_weights(masked_q[s:e], df, n_docs), granules_bm25w
    ),
    "bm25-maskedbill": lambda s, e: lexical.bm25_scores(masked_q[s:e], granules, df, n_docs),
    "bm25-unmasked-leakref": lambda s, e: lexical.bm25_scores(unmasked_q[s:e], granules, df, n_docs),
}

results = {}
for name, chunk_fn in RANKERS.items():
    result = score(gold_by_activity, rank_all(chunk_fn).get)
    result["ranker"] = f"{name} ({lexical.RANKER_VERSION}, {GOLD_VERSION})"
    results[name] = result
    print(name, json.dumps({k: round(v, 3) for k, v in result.items() if isinstance(v, float)}), flush=True)

# dense row — granule embeddings cached, masked queries embedded per run
SLUG = DEFAULT_MODEL.replace("/", "__")
emb_dir = ROOT / "data" / "embeddings" / "2024-q1"
cache = emb_dir / f"crec-{SLUG}.npy"
embedder = SentenceTransformerEmbedder()
if cache.exists():
    granule_vectors = np.load(cache)
else:
    granule_vectors = embedder.embed([r[1] for r in granule_rows], kind="document")
    np.save(cache, granule_vectors)
    (emb_dir / f"crec-{SLUG}.ids.json").write_text(json.dumps(granule_ids))
query_vectors = embedder.embed(masked_texts, kind="query")
result = score(gold_by_activity, rank_all(lambda s, e: query_vectors[s:e] @ granule_vectors.T).get)
result["ranker"] = f"dense-{SLUG} maskedbill"
results["dense-maskedbill"] = result
print("dense-maskedbill", json.dumps({k: round(v, 3) for k, v in result.items() if isinstance(v, float)}), flush=True)

out = ROOT / "data" / "eval" / "crec-grid-2024q1.json"
out.write_text(json.dumps(results, indent=2) + "\n")
print(f"saved {out}")
