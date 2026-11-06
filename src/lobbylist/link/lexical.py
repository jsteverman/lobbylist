"""All-pairs lexical rankers: pluggable term weighting × scoring.

Rows 1–3 of the evaluation grid in docs/design-notes.md. Conventions:
matrices are scipy CSR with rows = documents and columns = vocabulary
terms; document frequency is computed over the union of both collections;
weighting (tf*idf vs BM25-saturated) and scoring (symmetric cosine vs
asymmetric Okapi sum) are independent choices.
"""

import re

import numpy as np
from scipy import sparse

RANKER_VERSION = "lexical-0.1.0"

TOKEN = re.compile(r"[a-z0-9]+")


def tokenize(text: str | None) -> list[str]:
    return TOKEN.findall((text or "").lower())


def build_vocabulary(corpora: list[list[list[str]]]) -> dict[str, int]:
    vocabulary: dict[str, int] = {}
    for corpus in corpora:
        for tokens in corpus:
            for token in tokens:
                vocabulary.setdefault(token, len(vocabulary))
    return vocabulary


def count_matrix(token_lists: list[list[str]], vocabulary: dict[str, int]) -> sparse.csr_matrix:
    rows: list[int] = []
    cols: list[int] = []
    data: list[int] = []
    for row, tokens in enumerate(token_lists):
        counts = _term_counts(tokens, vocabulary)
        rows.extend([row] * len(counts))
        cols.extend(counts)
        data.extend(counts.values())
    shape = (len(token_lists), len(vocabulary))
    return sparse.csr_matrix((data, (rows, cols)), shape=shape, dtype=np.float64)


def _term_counts(tokens: list[str], vocabulary: dict[str, int]) -> dict[int, int]:
    counts: dict[int, int] = {}
    for token in tokens:
        column = vocabulary.get(token)
        if column is not None:
            counts[column] = counts.get(column, 0) + 1
    return counts


def document_frequency(*matrices: sparse.csr_matrix) -> np.ndarray:
    stacked = sparse.vstack(matrices)
    return np.asarray((stacked > 0).sum(axis=0)).ravel()


def tfidf_weights(counts: sparse.csr_matrix, df: np.ndarray, n_docs: int) -> sparse.csr_matrix:
    """The 2009 weighting: raw tf × ln(N/df)."""
    idf = np.log(n_docs / np.maximum(df, 1))
    return counts.multiply(idf).tocsr()


def bm25_weights(
    counts: sparse.csr_matrix, df: np.ndarray, n_docs: int, k1: float = 1.2, b: float = 0.75
) -> sparse.csr_matrix:
    """BM25 idf × length-normalised saturated tf, as document-vector weights."""
    idf = np.log((n_docs - df + 0.5) / (df + 0.5) + 1)
    return _saturated_tf(counts, k1, b).multiply(idf).tocsr()


def _saturated_tf(counts: sparse.csr_matrix, k1: float, b: float) -> sparse.csr_matrix:
    lengths = np.asarray(counts.sum(axis=1)).ravel()
    average = lengths.mean() if lengths.any() else 1.0
    coo = counts.tocoo()
    normalizer = 1 - b + b * (lengths[coo.row] / average)
    data = coo.data * (k1 + 1) / (coo.data + k1 * normalizer)
    return sparse.csr_matrix((data, (coo.row, coo.col)), shape=counts.shape)


def cosine_scores(queries: sparse.csr_matrix, documents: sparse.csr_matrix) -> np.ndarray:
    """Dense (n_queries × n_documents) cosine similarity matrix."""
    product = _l2_normalized(queries) @ _l2_normalized(documents).T
    return np.asarray(product.todense())


def _l2_normalized(matrix: sparse.csr_matrix) -> sparse.csr_matrix:
    norms = np.sqrt(np.asarray(matrix.multiply(matrix).sum(axis=1)).ravel())
    inverse = np.divide(1.0, norms, out=np.zeros_like(norms), where=norms > 0)
    return sparse.diags(inverse) @ matrix


def bm25_scores(
    query_counts: sparse.csr_matrix,
    doc_counts: sparse.csr_matrix,
    df: np.ndarray,
    n_docs: int,
    k1: float = 1.2,
    b: float = 0.75,
    k3: float = 8.0,
) -> np.ndarray:
    """BM25 proper (Okapi BM25): the asymmetric query→document scoring
    sum, with k3 saturation on query-side tf (meant for long queries).
    Distinct from bm25_weights-under-cosine, which transplants only the
    weighting formula into the vector-space model."""
    documents = bm25_weights(doc_counts, df, n_docs, k1, b)
    return np.asarray((bm25_query_side(query_counts, k3) @ documents.T).todense())


def bm25_query_side(query_counts: sparse.csr_matrix, k3: float = 8.0) -> sparse.csr_matrix:
    """Okapi query-side tf saturation; pairs with bm25_weights on the
    document side when the document weighting is precomputed."""
    coo = query_counts.tocoo()
    data = coo.data * (k3 + 1) / (k3 + coo.data)
    return sparse.csr_matrix((data, (coo.row, coo.col)), shape=query_counts.shape)
