"""Grid row 5: score the dense ranker on the RIN gold smoke test.

Uses the cached corpus embeddings; gold queries are re-embedded with
RIN-shaped tokens masked, matching the lexical grid's leak control.
"""

import json
from pathlib import Path

import numpy as np

from lobbylist.extract import db
from lobbylist.link import gold
from lobbylist.link.dense import DEFAULT_MODEL, DENSE_VERSION, SentenceTransformerEmbedder
from lobbylist.link.eval import score

ROOT = Path(__file__).resolve().parent.parent
EMB = ROOT / "data" / "embeddings" / "2024-q1"
SLUG = DEFAULT_MODEL.replace("/", "__")

con = db.connect(ROOT / "data" / "db" / "2024-q1.sqlite")
pairs = gold.mine_rin_pairs(con)
gold_by_activity: dict[str, set[str]] = {}
for activity_id, _, document_number in pairs:
    gold_by_activity.setdefault(activity_id, set()).add(document_number)

fr_vectors = np.load(EMB / f"fr-{SLUG}.npy")
fr_ids = json.loads((EMB / f"fr-{SLUG}.ids.json").read_text())

descriptions = dict(con.execute("SELECT activity_id, description FROM activities"))
gold_ids = sorted(gold_by_activity)
masked = [gold.RIN_PATTERN.sub(" ", descriptions[a]) for a in gold_ids]

embedder = SentenceTransformerEmbedder()
queries = embedder.embed(masked, kind="query")
scores = queries @ fr_vectors.T  # both sides already L2-normalised

rankings = {
    activity: [fr_ids[j] for j in np.argsort(-scores[i])[:100]]
    for i, activity in enumerate(gold_ids)
}
result = score(gold_by_activity, rankings.get)
result["ranker"] = f"dense-{SLUG} abstract-field maskedrin ({DENSE_VERSION})"
print(json.dumps(result, indent=2))

out = ROOT / "data" / "eval" / "dense-gold.json"
out.write_text(json.dumps(result, indent=2) + "\n")
