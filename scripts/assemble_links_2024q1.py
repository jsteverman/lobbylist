"""Assemble the 2024 Q1 links table: citation joins + BM25 suggestions.

Suggestions: top-10 bm25-fulltext per activity against each corpus (the
grid winner on both), real unmasked text. Rebuilds the links table from
scratch each run.
"""

import json
from datetime import datetime, timezone
from pathlib import Path

from lobbylist.extract import db
from lobbylist.link import lexical
from lobbylist.link.assemble import (
    LINKER_VERSION,
    cited_bill_links,
    cited_rin_links,
    suggestion_rows,
)

ROOT = Path(__file__).resolve().parent.parent
CHUNK = 2048
DEPTH = 10

con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")
con.execute("DELETE FROM links")

bill_links = cited_bill_links(con)
rin_links = cited_rin_links(con)
db.insert_tables(con, {"links": bill_links})
db.insert_tables(con, {"links": rin_links})
con.commit()
print(f"cited: {len(bill_links):,} bill links, {len(rin_links):,} RIN links", flush=True)

activity_rows = con.execute(
    "SELECT activity_id, description FROM activities"
    " WHERE description IS NOT NULL AND trim(description) != '' ORDER BY 1"
).fetchall()
corpora = {
    "fr_doc": con.execute(
        "SELECT d.document_number, coalesce(t.full_text, d.title) FROM documents d"
        " LEFT JOIN document_texts t USING (document_number) ORDER BY 1"
    ).fetchall(),
    "crec_granule": con.execute(
        "SELECT g.granule_id, coalesce(g.title, '') || ' ' || coalesce(t.full_text, '')"
        " FROM crec_granules g LEFT JOIN crec_texts t USING (granule_id) ORDER BY 1"
    ).fetchall(),
}

print("tokenizing...", flush=True)
activity_ids = [r[0] for r in activity_rows]
activity_tokens = [lexical.tokenize(r[1]) for r in activity_rows]
corpus_tokens = {name: [lexical.tokenize(r[1]) for r in rows] for name, rows in corpora.items()}

vocabulary = lexical.build_vocabulary([activity_tokens, *corpus_tokens.values()])
queries = lexical.count_matrix(activity_tokens, vocabulary)

for target_type, rows in corpora.items():
    target_ids = [r[0] for r in rows]
    targets = lexical.count_matrix(corpus_tokens[target_type], vocabulary)
    df = lexical.document_frequency(targets, queries)
    n_docs = targets.shape[0] + queries.shape[0]
    total = 0
    for start in range(0, len(activity_ids), CHUNK):
        scores = lexical.bm25_scores(queries[start : start + CHUNK], targets, df, n_docs)
        suggestions = suggestion_rows(
            activity_ids[start : start + CHUNK], target_ids, scores, target_type, "bm25-fulltext", DEPTH
        )
        db.insert_tables(con, {"links": suggestions})
        total += len(suggestions)
    con.commit()
    print(f"suggested ({target_type}): {total:,} links", flush=True)

db.record_run(con, "links", LINKER_VERSION, 0, datetime.now(timezone.utc).isoformat())
con.commit()
counts = dict(con.execute("SELECT substr(method, 1, instr(method || ':', ':') - 1), count(*) FROM links GROUP BY 1"))
print(json.dumps(counts, indent=1))
