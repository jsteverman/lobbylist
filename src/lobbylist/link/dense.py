"""Dense-embedding ranker — grid row 5.

Local open-weight model behind a pluggable interface; the model name is
recorded with every embedding run. Our use is retrieval-shaped (activity
as query, FR document as passage), so model-specific query prefixes are
applied on the query side. Ranking is cosine over L2-normalised vectors,
mirroring the lexical module.
"""

import numpy as np

DENSE_VERSION = "dense-0.2.0"  # 0.2.0: chunked embeddings (passage retrieval)
DEFAULT_MODEL = "BAAI/bge-small-en-v1.5"

# ~200 words ≈ 260 model tokens, comfortably inside the 512-token window
CHUNK_WORDS = 200
CHUNK_OVERLAP = 40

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


def chunk_text(
    text: str | None, max_words: int = CHUNK_WORDS, overlap: int = CHUNK_OVERLAP
) -> list[str]:
    """Overlapping word-window chunks; short texts are a single chunk.
    Classic passage retrieval: a long document becomes several windows so
    no part is lost to the model's input limit or averaged into topic soup."""
    words = (text or "").split()
    if len(words) <= max_words:
        return [" ".join(words)]
    step = max_words - overlap
    return [" ".join(words[i : i + max_words]) for i in range(0, len(words) - overlap, step)]


def chunk_corpus(
    texts: list[str], max_words: int = CHUNK_WORDS, overlap: int = CHUNK_OVERLAP
) -> tuple[list[str], np.ndarray]:
    """All chunks in corpus order plus an owners array (chunk -> text index)."""
    chunks: list[str] = []
    owners: list[int] = []
    for index, text in enumerate(texts):
        pieces = chunk_text(text, max_words, overlap)
        chunks.extend(pieces)
        owners.extend([index] * len(pieces))
    return chunks, np.array(owners)


def chunked_cosine_scores(
    query_vectors: np.ndarray, doc_chunk_vectors: np.ndarray, doc_starts: np.ndarray
) -> np.ndarray:
    """(n_query_rows × n_docs): cosine against every document chunk, each
    document scored by its best chunk. doc_starts marks where each
    document's chunk rows begin (chunks contiguous per document).
    Query-side max-pooling (for chunked queries) is the caller's reduce."""
    scores = _normalized(query_vectors) @ _normalized(doc_chunk_vectors).T
    return np.maximum.reduceat(scores, doc_starts, axis=1)


def cosine_scores(queries: np.ndarray, documents: np.ndarray) -> np.ndarray:
    return _normalized(queries) @ _normalized(documents).T


def _normalized(matrix: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(matrix, axis=1, keepdims=True)
    return matrix / np.maximum(norms, 1e-12)
