"""Dense-embedding ranker — grid row 5.

Local open-weight model behind a pluggable interface; the model name is
recorded with every embedding run. Our use is retrieval-shaped (activity
as query, FR document as passage), so model-specific query prefixes are
applied on the query side. Ranking is cosine over L2-normalised vectors,
mirroring the lexical module.
"""

import numpy as np

DENSE_VERSION = "dense-0.1.0"
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"

QUERY_PREFIXES = {
    "BAAI/bge-small-en-v1.5": "Represent this sentence for searching relevant passages: ",
}


def prefixed(texts: list[str], kind: str, model_name: str) -> list[str]:
    prefix = QUERY_PREFIXES.get(model_name, "") if kind == "query" else ""
    return [prefix + text for text in texts]


class SentenceTransformerEmbedder:
    def __init__(self, model_name: str = DEFAULT_MODEL):
        from sentence_transformers import SentenceTransformer  # heavy; keep lazy

        self.model_name = model_name
        self._model = SentenceTransformer(model_name)

    def embed(self, texts: list[str], kind: str = "document") -> np.ndarray:
        vectors = self._model.encode(
            prefixed(texts, kind, self.model_name),
            batch_size=64,
            normalize_embeddings=True,
            show_progress_bar=True,
        )
        return np.asarray(vectors, dtype=np.float32)


def cosine_scores(queries: np.ndarray, documents: np.ndarray) -> np.ndarray:
    return _normalized(queries) @ _normalized(documents).T


def _normalized(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.maximum(norms, 1e-12)
