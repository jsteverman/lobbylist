"""TREC-style pooled-judgment evaluation set construction.

A stratified random sample of activities (stratified by description
length, the dominant skew between RIN-citers and the population) is
paired with a candidate pool: the union of each ranker's top-k, with
per-ranker provenance. Humans judge the pool; judgments may conclude
"no FR link exists".
"""

import random

POOL_VERSION = "pool-0.1.0"


def stratified_sample(
    items: list[tuple[str, int]], per_stratum: int, n_strata: int, seed: int
) -> list[str]:
    """items: (activity_id, token_count). Returns sampled activity_ids."""
    ordered = [activity_id for activity_id, _ in sorted(items, key=lambda item: (item[1], item[0]))]
    rng = random.Random(seed)
    sampled: list[str] = []
    for stratum in _strata(ordered, n_strata):
        sampled.extend(rng.sample(stratum, min(per_stratum, len(stratum))))
    return sampled


def _strata(ordered: list[str], n_strata: int) -> list[list[str]]:
    size = len(ordered) / n_strata
    return [ordered[round(i * size) : round((i + 1) * size)] for i in range(n_strata)]


def pool_candidates(
    rankings: dict[str, dict[str, list[str]]], depth: int
) -> dict[str, dict[str, list[str]]]:
    """Union of top-`depth` per ranker: activity -> doc -> [ranker#rank]."""
    pool: dict[str, dict[str, list[str]]] = {}
    for ranker, per_activity in rankings.items():
        for activity_id, documents in per_activity.items():
            for rank, document in enumerate(documents[:depth], start=1):
                pool.setdefault(activity_id, {}).setdefault(document, []).append(f"{ranker}#{rank}")
    return pool
