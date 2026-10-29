"""Score the lexical evaluation grid (design-notes rows 1-3) on the RIN
gold set, over full FR text. Row 4 (FTS5 abstract-only) already lives in
data/eval/bm25-baseline.json.
"""

import json
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link import gold, lexical
from lobbylist.link.eval import score

ROOT = Path(__file__).resolve().parent.parent
con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")

pairs = gold.mine_rin_pairs(con)
gold_by_activity: dict[str, set[str]] = {}
for activity_id, _, document_number in pairs:
    gold_by_activity.setdefault(activity_id, set()).add(document_number)
print(f"{len(pairs)} gold pairs / {len(gold_by_activity)} activities", flush=True)

doc_rows = con.execute(
    "SELECT d.document_number,"
    "       coalesce(t.full_text, d.title || ' ' || coalesce(d.abstract, ''))"
    " FROM documents d LEFT JOIN document_texts t USING (document_number)"
    " ORDER BY d.document_number"
).fetchall()
activity_rows = con.execute(
    "SELECT activity_id, description FROM activities"
    " WHERE description IS NOT NULL ORDER BY activity_id"
).fetchall()

print("tokenizing...", flush=True)
doc_ids = [r[0] for r in doc_rows]
doc_tokens = [lexical.tokenize(r[1]) for r in doc_rows]
activity_index = {r[0]: i for i, r in enumerate(activity_rows)}
activity_tokens = [lexical.tokenize(r[1]) for r in activity_rows]

print("building matrices...", flush=True)
vocabulary = lexical.build_vocabulary([doc_tokens, activity_tokens])
documents = lexical.count_matrix(doc_tokens, vocabulary)
activities = lexical.count_matrix(activity_tokens, vocabulary)
df = lexical.document_frequency(documents, activities)
n_docs = documents.shape[0] + activities.shape[0]
print(f"vocabulary: {len(vocabulary)} terms", flush=True)

gold_ids = sorted(gold_by_activity)
queries = activities[[activity_index[a] for a in gold_ids]]

# Leak control: the gold pairs were mined from RIN citations, and FR full
# texts contain their own RINs — rare tokens with huge idf. Masked queries
# drop RIN-shaped tokens so rankers can't score by the citation itself.
descriptions = dict(activity_rows)
masked_texts = [gold.RIN_PATTERN.sub(" ", descriptions[a]) for a in gold_ids]
masked_queries = lexical.count_matrix([lexical.tokenize(t) for t in masked_texts], vocabulary)

# Field-isolation corpus: the same documents represented by their curated
# title + abstract + action only, to separate field choice from engine.
abstract_rows = con.execute(
    "SELECT document_number, title || ' ' || coalesce(abstract, '') || ' ' || coalesce(action, '')"
    " FROM documents ORDER BY document_number"
).fetchall()
documents_abstract = lexical.count_matrix([lexical.tokenize(r[1]) for r in abstract_rows], vocabulary)
df_abstract = lexical.document_frequency(documents_abstract, activities)


def _rankers(q, docs, dfreq, field):
    return {
        f"tfidf-cosine-{field}": lambda: lexical.cosine_scores(
            lexical.tfidf_weights(q, dfreq, n_docs), lexical.tfidf_weights(docs, dfreq, n_docs)
        ),
        f"bm25-weighted-cosine-{field}": lambda: lexical.cosine_scores(
            lexical.bm25_weights(q, dfreq, n_docs), lexical.bm25_weights(docs, dfreq, n_docs)
        ),
        f"bm25-{field}": lambda: lexical.bm25_scores(q, docs, dfreq, n_docs),
    }


RANKERS = (
    _rankers(queries, documents, df, "fulltext")
    | {f"{n}-maskedrin": f for n, f in _rankers(masked_queries, documents, df, "fulltext").items()}
    | {f"{n}-maskedrin": f for n, f in _rankers(masked_queries, documents_abstract, df_abstract, "abstract").items()}
)

results = {}
for name, scorer in RANKERS.items():
    scores = scorer()
    rankings = {
        activity: [doc_ids[j] for j in np.argsort(-scores[i])[:100]]
        for i, activity in enumerate(gold_ids)
    }
    result = score(gold_by_activity, rankings.get)
    result["ranker"] = f"{name} ({lexical.RANKER_VERSION}, {gold.GOLD_VERSION})"
    results[name] = result
    print(name, json.dumps({k: round(v, 3) for k, v in result.items() if isinstance(v, float)}), flush=True)

out = ROOT / "data" / "eval" / "lexical-grid.json"
out.write_text(json.dumps(results, indent=2) + "\n")
print(f"saved {out}")
