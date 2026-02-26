"""METR-01: Semantic drift metric.

semantic_drift() computes cosine distance between adjacent reasoning step
embeddings. Input embeddings must be pre-normalized (L2 unit vectors) so
that cosine similarity equals dot product — no re-normalization is done here.

All embedding-based functions in this package are pure: they accept
numpy arrays and return typed scalars/lists. They do NOT load or call
sentence-transformers.
"""

from __future__ import annotations

import numpy as np


def semantic_drift(embeddings: np.ndarray) -> list[float]:
    """Return cosine distance between adjacent step embeddings.

    Computes the cosine distance between each consecutive pair of steps:
        distance[i] = 1.0 - dot(embeddings[i+1], embeddings[i])

    Since embeddings are L2-normalized, dot product == cosine similarity,
    making this equivalent to cosine distance without a division.

    Args:
        embeddings: Shape (n_steps, embedding_dim), L2-normalized row vectors.

    Returns:
        List of length n_steps - 1. drift[i] is the distance between
        step i and step i+1. Returns empty list if n_steps < 2.

    Notes:
        - Zero-vector guard: if either vector in a pair has L2 norm < 1e-9,
          the drift for that pair is 0.0 (treating a zero embedding as
          identical to its neighbor rather than undefined).
    """
    if embeddings.ndim == 1 or len(embeddings) < 2:
        return []

    n = len(embeddings)
    drifts: list[float] = []

    for i in range(n - 1):
        vec_a = embeddings[i]
        vec_b = embeddings[i + 1]

        # Zero-vector guard: if either vector is degenerate, treat drift as 0.0
        if np.linalg.norm(vec_a) < 1e-9 or np.linalg.norm(vec_b) < 1e-9:
            drifts.append(0.0)
            continue

        # Normalized embeddings: cosine sim == dot product
        cosine_sim = float(np.sum(vec_a * vec_b))
        # Clamp to [-1, 1] to guard against floating-point drift past ±1
        cosine_sim = max(-1.0, min(1.0, cosine_sim))
        drifts.append(1.0 - cosine_sim)

    return drifts
