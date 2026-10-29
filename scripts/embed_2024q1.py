"""Embed the 2024 Q1 corpus with the local model; cache to data/embeddings.

Documents are embedded as title+abstract+action (curated field; chunked
full-text embeddings are a future refinement). Activities are embedded as
their verbatim descriptions, query-side.
"""

import json
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link.dense import DEFAULT_MODEL, SentenceTransformerEmbedder

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "embeddings" / "2024-q1"
OUT.mkdir(parents=True, exist_ok=True)
SLUG = DEFAULT_MODEL.replace("/", "__")

con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")
doc_rows = con.execute(
    "SELECT document_number, title || ' ' || coalesce(abstract,'') || ' ' || coalesce(action,'')"
    " FROM documents ORDER BY 1"
).fetchall()
activity_rows = con.execute(
    "SELECT activity_id, description FROM activities"
    " WHERE description IS NOT NULL AND trim(description) != '' ORDER BY 1"
).fetchall()

embedder = SentenceTransformerEmbedder()
print(f"model: {embedder.model_name}", flush=True)

for name, rows, kind in (("fr", doc_rows, "document"), ("activities", activity_rows, "query")):
    vectors = embedder.embed([r[1] for r in rows], kind=kind)
    np.save(OUT / f"{name}-{SLUG}.npy", vectors)
    (OUT / f"{name}-{SLUG}.ids.json").write_text(json.dumps([r[0] for r in rows]))
    print(f"{name}: {vectors.shape} saved", flush=True)
