"""Embed the chunked 4-year corpus for the fused suggestions tier.

Produces per-source chunk caches under data/embeddings/2021-2024/:
vectors (.npy), chunk owners (.owners.npy), and owner ids (.ids.json).
Activities embed verbatim (unmasked — production queries), query-side.
CREC chunks are already cached by eval_dense_chunked_4y.py; this fills
activities and FR. Skips any cache that exists, so it resumes cheaply.
"""

import json
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link.dense import DEFAULT_MODEL, SentenceTransformerEmbedder, chunk_corpus

ROOT = Path(__file__).resolve().parent.parent
SLUG = DEFAULT_MODEL.replace("/", "__")
EMB = ROOT / "data" / "embeddings" / "2021-2024"
EMB.mkdir(parents=True, exist_ok=True)

con = db.connect(ROOT / "data" / "db" / "2021-2024.sqlite")
SOURCES = {
    "activities": (
        "SELECT activity_id, description FROM activities"
        " WHERE description IS NOT NULL AND trim(description) != '' ORDER BY 1",
        "query",
    ),
    "fr": (
        "SELECT d.document_number, coalesce(t.full_text, d.title) FROM documents d"
        " LEFT JOIN document_texts t USING (document_number) ORDER BY 1",
        "document",
    ),
}

embedder = SentenceTransformerEmbedder()
for name, (sql, kind) in SOURCES.items():
    vec_path = EMB / f"{name}-chunks-{SLUG}.npy"
    if vec_path.exists():
        print(f"{name}: cached, skipping", flush=True)
        continue
    rows = con.execute(sql).fetchall()
    chunks, owners = chunk_corpus([r[1] for r in rows])
    print(f"{name}: {len(chunks):,} chunks from {len(rows):,} texts", flush=True)
    vectors = embedder.embed(chunks, kind=kind)
    np.save(vec_path, vectors)
    np.save(EMB / f"{name}-chunks-{SLUG}.owners.npy", owners)
    (EMB / f"{name}-chunks-{SLUG}.ids.json").write_text(json.dumps([r[0] for r in rows]))
    print(f"{name}: {vectors.shape} saved", flush=True)
