"""Reciprocal-rank fusion of ranker score matrices.

RRF (Cormack et al.): fused(d) = Σ_rankers 1/(k + rank_r(d)) over the
rankers that place d in their top `pool`. Rank-based, so incomparable
score scales (BM25 sums vs cosines) fuse without normalization or tuned
weights; agreement between rankers dominates single-ranker enthusiasm.
"""

import numpy as np

FUSE_VERSION = "rrf-0.1.0"
RRF_K = 60


def rrf_top(
    score_matrices: list[np.ndarray], depth: int, pool: int = 50, k: int = RRF_K
) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Row-wise RRF over aligned score matrices.

    Returns (top_indices, fused_scores) per row: the top-`depth` column
    indices by fused score, and those scores. Only columns appearing in
    at least one ranker's top-`pool` are eligible.
    """
    n_rows, n_cols = score_matrices[0].shape
    tops: list[np.ndarray] = []
    fused_rows: list[np.ndarray] = []
    for row in range(n_rows):
        fused = np.zeros(n_cols)
        seen = np.zeros(n_cols, dtype=bool)
        for scores in score_matrices:
            order = _top_order(scores[row], pool)
            fused[order] += 1.0 / (k + np.arange(1, len(order) + 1))
            seen[order] = True
        fused[~seen] = -np.inf
        top = _top_order(fused, min(depth, int(seen.sum())))
        tops.append(top)
        fused_rows.append(fused[top])
    return tops, fused_rows


def _top_order(row: np.ndarray, limit: int) -> np.ndarray:
    limit = min(limit, len(row))
    if limit == len(row):
        return np.argsort(-row)
    top = np.argpartition(-row, limit)[:limit]
    return top[np.argsort(-row[top])]
