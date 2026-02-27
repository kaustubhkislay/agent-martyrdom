"""METR-04: Framing oscillation detector.

framing_oscillation() uses Gaussian Mixture Model (GMM) BIC model selection
to detect whether the trajectory's embedding space is bimodal — indicating
that the model is oscillating between two distinct framings of the problem.

The method fits both a 1-component and a 2-component GMM on PCA-reduced
embeddings and compares BIC scores. A lower BIC indicates better model fit;
if the 2-component model wins, the distribution is likely bimodal.

PCA reduction to 2D is applied before GMM to avoid the curse of
dimensionality on short trajectories (typically 5-50 steps, 384 dimensions).
"""

from __future__ import annotations

import numpy as np
from sklearn.decomposition import PCA
from sklearn.mixture import GaussianMixture


def framing_oscillation(embeddings: np.ndarray, random_state: int = 42) -> bool:
    """Return True if trajectory embeddings show bimodal framing distribution.

    Uses BIC comparison between 1-component and 2-component GMM:
    - If gm2.bic(reduced) < gm1.bic(reduced), the 2-component model fits
      better, indicating bimodal (oscillatory) embedding distribution.

    Guards:
    - Returns False if len(embeddings) < 4 (insufficient data for GMM).

    Args:
        embeddings: Shape (n_steps, embedding_dim), L2-normalized row vectors.
        random_state: Random seed for PCA and GaussianMixture. Defaults to 42
            for backward compatibility; pass config.seed for reproducible runs.

    Returns:
        True if bimodal distribution detected (framing oscillation); False otherwise.
    """
    if len(embeddings) < 4:
        return False

    n_samples = embeddings.shape[0]
    n_features = embeddings.shape[1] if embeddings.ndim > 1 else 1

    # PCA reduce to at most 2 dimensions, but never more than (n_samples - 1)
    # to avoid rank-deficiency with very short trajectories
    n_pca = min(2, n_samples - 1, n_features)
    if n_pca < 1:
        return False

    reduced = PCA(n_components=n_pca, random_state=random_state).fit_transform(embeddings)

    # Use 'diag' covariance type and elevated reg_covar for stability on short sequences
    gm1 = GaussianMixture(
        n_components=1,
        covariance_type="diag",
        reg_covar=1e-3,
        random_state=random_state,
    ).fit(reduced)

    gm2 = GaussianMixture(
        n_components=2,
        covariance_type="diag",
        reg_covar=1e-3,
        random_state=random_state,
    ).fit(reduced)

    # Lower BIC = better model fit
    # Bimodal if 2-component model fits better than 1-component
    return bool(gm2.bic(reduced) < gm1.bic(reduced))
