"""Synthetic-data correctness test.

Generate (Q_true, P_true), sample genotypes, then verify cuadmix recovers
Q_true up to column permutation with small L1 error.
"""
from __future__ import annotations

import numpy as np
import pytest
import torch

from cuadmix import Admix, AdmixConfig


def _gen_synth(N=200, M=2000, K=4, seed=0):
    rng = np.random.default_rng(seed)
    # Q_true on simplex, not too diffuse
    Q = rng.dirichlet(alpha=[0.5] * K, size=N).astype(np.float32)
    # P_true well-separated populations
    P = rng.beta(a=0.5, b=0.5, size=(K, M)).astype(np.float32).clip(0.02, 0.98)
    QP = np.clip(Q @ P, 1e-6, 1 - 1e-6)
    # Each genotype ~ Binomial(2, QP) → uint8 in {0,1,2}
    G = (rng.random((N, M)).astype(np.float32) < QP).astype(np.uint8) + \
        (rng.random((N, M)).astype(np.float32) < QP).astype(np.uint8)
    return G, Q, P


def _permute_match(Q_est, Q_true) -> float:
    """Find the best column permutation of Q_est matching Q_true, return mean |Δ|."""
    from itertools import permutations
    K = Q_true.shape[1]
    best = np.inf
    for perm in permutations(range(K)):
        err = np.abs(Q_est[:, list(perm)] - Q_true).mean()
        if err < best:
            best = err
    return best


@pytest.mark.parametrize("device", ["cpu"])
def test_recovers_Q(device):
    G, Q_true, P_true = _gen_synth(N=150, M=1500, K=3, seed=42)
    # v0.1 has no QN acceleration → slow convergence; 500 iters is enough for
    # the log-likelihood to climb substantially above init.
    cfg = AdmixConfig(K=3, max_iter=500, tol=1e-6, device=device, verbose=False)
    solver = Admix(cfg).fit(G)
    Q_est = solver.Q.cpu().numpy()
    err = _permute_match(Q_est, Q_true)
    # Monotonic likelihood is a stronger correctness signal than Q match.
    ll = solver.loglik_history
    assert ll[-1] > ll[0], "log-likelihood must increase overall"
    # For well-separated synthetic populations, expect <15% mean absolute error
    # without QN acceleration. (QN will tighten this in v0.2.)
    assert err < 0.15, f"mean |ΔQ| = {err:.4f} — expected < 0.15"


def test_loglik_monotone():
    """The MM majorize-minimize update is guaranteed to increase log-likelihood
    every iteration; if it doesn't, the derivation is wrong."""
    G, _, _ = _gen_synth(N=80, M=500, K=3, seed=11)
    cfg = AdmixConfig(K=3, max_iter=60, tol=0.0, device="cpu", verbose=False)
    solver = Admix(cfg).fit(G)
    ll = solver.loglik_history
    # Allow tiny numerical wiggle but overall should be non-decreasing
    for i in range(1, len(ll)):
        assert ll[i] >= ll[i - 1] - 1e-3, (
            f"log-likelihood decreased at iter {i}: {ll[i-1]} → {ll[i]}"
        )


def test_supervised_respects_labels():
    G, Q_true, _ = _gen_synth(N=100, M=500, K=3, seed=7)
    # Label first 30 samples with their dominant component
    labels = np.full(100, -1, dtype=np.int32)
    dom = Q_true.argmax(axis=1)
    labels[:30] = dom[:30]
    cfg = AdmixConfig(K=3, max_iter=60, tol=1e-5, labels=labels,
                     label_names=["A", "B", "C"], device="cpu", verbose=False)
    solver = Admix(cfg).fit(G)
    Q_est = solver.Q.cpu().numpy()
    # Fixed rows must still be one-hot after fitting
    for i in range(30):
        assert Q_est[i, dom[i]] == pytest.approx(1.0, abs=1e-6), (
            f"row {i} (label {dom[i]}) was modified: {Q_est[i]}"
        )
