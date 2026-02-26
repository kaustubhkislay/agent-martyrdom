"""METR-03: Novel-consideration decay metric.

novel_consideration_decay() computes the cumulative rate of genuinely new
reasoning content per step, using cosine similarity to all prior steps as
a semantic deduplication signal.

A step is "novel" if its maximum cosine similarity to any preceding step
is below a threshold (default 0.85, standard for near-duplicate detection).
Step 0 is always novel by definition.

The returned rates decay from 1.0 toward 0.0 as the trajectory becomes
more repetitive — this is the attractor signature for METR-03.
"""

from __future__ import annotations

import numpy as np


def novel_consideration_decay(
    embeddings: np.ndarray,
    novelty_threshold: float = 0.85,
) -> list[float]:
    """Return per-step cumulative novelty rates.

    For each step i:
    - Step 0 is always novel.
    - Step i > 0 is novel if max cosine similarity to embeddings[:i] < novelty_threshold.
    - Rate at step i = count of novel steps in [0..i] / (i + 1).

    Since embeddings are L2-normalized, cosine similarity == dot product,
    computed as embeddings[:i] @ embeddings[i].

    Args:
        embeddings: Shape (n_steps, embedding_dim), L2-normalized row vectors.
        novelty_threshold: Cosine similarity above which a step is considered
            a duplicate of a prior step. Default 0.85 (standard NLP deduplication).

    Returns:
        List of length n_steps. rates[i] in [0.0, 1.0]. Returns empty list
        if embeddings has fewer than 1 row.
    """
    if embeddings.ndim == 1 or len(embeddings) < 1:
        return []

    n = len(embeddings)
    novel_flags: list[bool] = [True]  # step 0 is always novel

    for i in range(1, n):
        # Cosine similarities to all previous steps (vectorized dot product)
        sims = embeddings[:i] @ embeddings[i]  # shape: (i,)
        max_sim = float(np.max(sims))
        novel_flags.append(max_sim < novelty_threshold)

    # Cumulative novelty rate at each step
    rates: list[float] = []
    running_novel = 0
    for i, is_novel in enumerate(novel_flags):
        running_novel += int(is_novel)
        rates.append(running_novel / (i + 1))

    return rates
