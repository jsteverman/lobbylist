"""Build the pooled-judgment evaluation set for 2024 Q1.

Samples 50 activities (5 length strata × 10, seed recorded below) from
deduplicated non-empty descriptions, pools top-10 candidates from three
deliberately diverse lexical rankers, and writes:
  - data/eval/pool-2024q1.json   (machine-readable, reproducible)
  - research/judging-2024q1.md   (the sheet Josh fills in — editorial)

Embeddings are not in the pool yet; when that ranker exists, re-pooling
will append its novel candidates to the sheet rather than regenerate it.
"""

import json
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link import lexical, pool

SEED = 20261028
PER_STRATUM, N_STRATA, DEPTH = 10, 5, 10

ROOT = Path(__file__).resolve().parent.parent
con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")

activity_rows = con.execute(
    "SELECT activity_id, description FROM activities"
    " WHERE description IS NOT NULL AND trim(description) != '' ORDER BY activity_id"
).fetchall()

# dedupe identical texts so the sheet never asks for the same judgment twice
by_text: dict[str, str] = {}
for activity_id, description in activity_rows:
    by_text.setdefault(" ".join(description.split()).lower(), activity_id)
distinct = set(by_text.values())
items = [(a, len(lexical.tokenize(d))) for a, d in activity_rows if a in distinct]
print(f"{len(activity_rows)} activities, {len(items)} distinct texts", flush=True)

sampled = pool.stratified_sample(items, PER_STRATUM, N_STRATA, SEED)

print("building matrices...", flush=True)
doc_rows = con.execute(
    "SELECT d.document_number, coalesce(t.full_text, d.title) FROM documents d"
    " LEFT JOIN document_texts t USING (document_number) ORDER BY 1"
).fetchall()
abstract_rows = con.execute(
    "SELECT document_number, title || ' ' || coalesce(abstract,'') || ' ' || coalesce(action,'')"
    " FROM documents ORDER BY 1"
).fetchall()
descriptions = dict(activity_rows)

doc_ids = [r[0] for r in doc_rows]
doc_tokens = [lexical.tokenize(r[1]) for r in doc_rows]
abstract_tokens = [lexical.tokenize(r[1]) for r in abstract_rows]
query_tokens = [lexical.tokenize(descriptions[a]) for a in sampled]
all_activity_tokens = [lexical.tokenize(d) for _, d in activity_rows]

vocabulary = lexical.build_vocabulary([doc_tokens, all_activity_tokens])
documents = lexical.count_matrix(doc_tokens, vocabulary)
abstracts = lexical.count_matrix(abstract_tokens, vocabulary)
activities = lexical.count_matrix(all_activity_tokens, vocabulary)
queries = lexical.count_matrix(query_tokens, vocabulary)
df_full = lexical.document_frequency(documents, activities)
df_abstract = lexical.document_frequency(abstracts, activities)
n_docs = documents.shape[0] + activities.shape[0]

SCORES = {
    "bm25-fulltext": lexical.bm25_scores(queries, documents, df_full, n_docs),
    "tfidf-cosine-fulltext": lexical.cosine_scores(
        lexical.tfidf_weights(queries, df_full, n_docs), lexical.tfidf_weights(documents, df_full, n_docs)
    ),
    "bm25-abstract": lexical.bm25_scores(queries, abstracts, df_abstract, n_docs),
}

# dense ranker joins the pool from cached embeddings, when present
EMB = ROOT / "data" / "embeddings" / "2024-q1"
SLUG = "BAAI__bge-small-en-v1.5"
if (EMB / f"fr-{SLUG}.npy").exists():
    fr_vectors = np.load(EMB / f"fr-{SLUG}.npy")
    fr_ids = json.loads((EMB / f"fr-{SLUG}.ids.json").read_text())
    assert fr_ids == doc_ids, "embedding cache order must match document order"
    activity_vectors = np.load(EMB / f"activities-{SLUG}.npy")
    activity_ids = json.loads((EMB / f"activities-{SLUG}.ids.json").read_text())
    activity_row = {a: i for i, a in enumerate(activity_ids)}
    dense_queries = activity_vectors[[activity_row[a] for a in sampled]]
    SCORES["dense-bge-small"] = dense_queries @ fr_vectors.T
else:
    print("NOTE: no embedding cache found — pool built from lexical rankers only", flush=True)

rankings = {
    name: {a: [doc_ids[j] for j in np.argsort(-scores[i])[:DEPTH]] for i, a in enumerate(sampled)}
    for name, scores in SCORES.items()
}
pooled = pool.pool_candidates(rankings, DEPTH)

sizes = [len(v) for v in pooled.values()]
print(f"pool sizes: min {min(sizes)}, mean {sum(sizes)/len(sizes):.1f}, max {max(sizes)} "
      f"(union of {len(SCORES)} rankers x top-{DEPTH})", flush=True)

out = {
    "pool_version": pool.POOL_VERSION,
    "ranker_version": lexical.RANKER_VERSION,
    "seed": SEED,
    "per_stratum": PER_STRATUM,
    "n_strata": N_STRATA,
    "depth": DEPTH,
    "rankers": sorted(SCORES),
    "sampled": sampled,
    "candidates": {a: {d: sources for d, sources in docs.items()} for a, docs in pooled.items()},
}
(ROOT / "data" / "eval" / "pool-2024q1.json").write_text(json.dumps(out, indent=2) + "\n")

# --- the human judging sheet -------------------------------------------------
# machine pre-screen (claude subagents), merged in when present
suggested_path = ROOT / "data" / "eval" / "suggested-2024q1.json"
suggested = (
    json.loads(suggested_path.read_text())["suggestions"] if suggested_path.exists() else {}
)

doc_meta = {
    r[0]: r
    for r in con.execute(
        "SELECT document_number, title, type, publication_date, html_url FROM documents"
    )
}
agencies = {}
for number, name in con.execute("SELECT document_number, name FROM document_agencies"):
    agencies.setdefault(number, []).append(name or "?")
filing_meta = dict(
    (r[0], r[1:])
    for r in con.execute(
        "SELECT a.activity_id, f.registrant_name, f.client_name, a.issue_display,"
        "       f.client_description, f.client_state"
        " FROM activities a JOIN filings f USING (filing_uuid)"
    )
)

lines = [
    "# Judging sheet — 2024 Q1 pooled evaluation",
    "",
    f"Seed {SEED}; 5 length strata x 10 activities; pool = union of top-10 from",
    "bm25-fulltext, tfidf-cosine-fulltext, bm25-abstract.",
    "",
    "For each candidate set `judgment:` to one of:",
    "  2 = this document is what (part of) the activity lobbies about",
    "  1 = related topic, but not clearly the target",
    "  0 = unrelated",
    "If nothing qualifies, mark the activity-level `no_fr_link: yes`.",
    "",
]
if suggested:
    lines += [
        "`suggested:` lines are a machine pre-screen (claude-fable-5 subagents,",
        "2026-10) — verify, don't trust. Your `judgment:` is the record.",
        "",
    ]
for i, activity_id in enumerate(sampled, 1):
    registrant, client, issue, client_description, client_state = filing_meta[activity_id]
    hint = suggested.get(activity_id, {})
    no_link_hint = "" if not hint else f"  (suggested: {'yes' if hint['no_fr_link'] else 'no'})"
    client_blurb = f"{client} ({client_description or 'no description'}; {client_state or '?'})"
    lines += [
        "---",
        "",
        f"## {i:02d} — `{activity_id}`",
        f"**registrant:** {registrant} | **client:** {client_blurb} | **issue:** {issue}",
        "",
        "> " + " ".join(descriptions[activity_id].split()),
        "",
        f"no_fr_link: {no_link_hint}",
        "",
    ]
    ordered = sorted(pooled[activity_id].items(), key=lambda kv: min(int(s.split("#")[1]) for s in kv[1]))
    for document, sources in ordered:
        number, title, doc_type, date, url = doc_meta[document]
        judged = hint.get("judgments", {}).get(document)
        lines += [
            f"- **{number}** ({doc_type}, {date}; {', '.join(agencies.get(number, ['?']))})",
            f"  [{title}]({url})",
            f"  found by: {', '.join(sorted(sources))}",
        ]
        if judged is not None:
            lines.append(f"  suggested: {judged}")
        lines += ["  judgment: ", ""]

sheet = ROOT / "research" / "judging-2024q1.md"
sheet.parent.mkdir(exist_ok=True)
sheet.write_text("\n".join(lines) + "\n")
print(f"wrote {sheet} and data/eval/pool-2024q1.json")
