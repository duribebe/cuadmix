#!/usr/bin/env python3
"""Compare cuadmix output to the ADMIXTURE 1.3.0 binary's .Q on the same input.

Example:

    # Run ADMIXTURE 1.3 once to produce the golden .Q
    admixture -j 8 --supervised my_data.bed 24   # → my_data.24.Q

    # Then validate cuadmix against it
    python scripts/validate_vs_binary.py \\
        --bed my_data \\
        --k 24 --supervised \\
        --golden-q my_data.24.Q \\
        --device cuda --max-iter 300
"""
from __future__ import annotations

import argparse
import sys
import time
from itertools import permutations
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))
from cuadmix import Admix, AdmixConfig, read_bed, read_pop


def best_permutation_l1(A, B):
    """Find column permutation of A that minimizes mean |A[:,perm] - B|.

    For K<=8 tries exhaustive permutations. For larger K, uses the Hungarian
    algorithm on a cost matrix of column-wise L1 distances.
    """
    K = A.shape[1]
    if K <= 8:
        best_err = np.inf
        best_perm = tuple(range(K))
        for perm in permutations(range(K)):
            err = np.abs(A[:, list(perm)] - B).mean()
            if err < best_err:
                best_err, best_perm = err, perm
        return best_perm, best_err

    # Hungarian — O(K^3), fine up to K~100.
    try:
        from scipy.optimize import linear_sum_assignment
    except ImportError:
        # Fallback: greedy column matching. O(K^2).
        cost = np.zeros((K, K), dtype=np.float64)
        for i in range(K):
            for j in range(K):
                cost[i, j] = np.abs(A[:, i] - B[:, j]).mean()
        row_ind, col_ind = greedy_assign(cost)
    else:
        cost = np.abs(A[:, :, None] - B[:, None, :]).mean(axis=0)
        row_ind, col_ind = linear_sum_assignment(cost)
    perm = [0] * K
    for r, c in zip(row_ind, col_ind):
        perm[c] = r
    err = np.abs(A[:, perm] - B).mean()
    return tuple(perm), err


def greedy_assign(cost):
    K = cost.shape[0]
    rows_used, cols_used = set(), set()
    row_ind, col_ind = [], []
    for _ in range(K):
        best = None
        for r in range(K):
            if r in rows_used:
                continue
            for c in range(K):
                if c in cols_used:
                    continue
                if best is None or cost[r, c] < cost[best[0], best[1]]:
                    best = (r, c)
        row_ind.append(best[0])
        col_ind.append(best[1])
        rows_used.add(best[0])
        cols_used.add(best[1])
    return np.array(row_ind), np.array(col_ind)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bed", required=True, help="PLINK prefix (no extension)")
    ap.add_argument("--k", type=int, required=True)
    ap.add_argument("--supervised", action="store_true")
    ap.add_argument("--golden-q", required=True, help="Path to ADMIXTURE 1.3's .Q file")
    ap.add_argument("--device", default="auto")
    ap.add_argument("--max-iter", type=int, default=500)
    ap.add_argument("--tol", type=float, default=1e-5)
    ap.add_argument("--seed", type=int, default=43)
    args = ap.parse_args()

    prefix = args.bed[:-4] if args.bed.endswith(".bed") else args.bed
    print(f"▶ Reading {prefix}.bed ...")
    G, sample_ids, snp_ids = read_bed(prefix)
    N, M = G.shape
    print(f"  N={N}  M={M}  missing={100*(G==255).mean():.2f}%")

    labels, label_names = None, []
    if args.supervised:
        labels, label_names = read_pop(prefix, sample_ids)
        print(f"  .pop: {(labels >= 0).sum()} labeled  "
              f"{(labels < 0).sum()} unknown  {len(label_names)} labels")

    cfg = AdmixConfig(
        K=args.k,
        max_iter=args.max_iter,
        tol=args.tol,
        seed=args.seed,
        device=args.device,
        labels=labels,
        label_names=label_names,
        verbose=True,
    )
    print(f"▶ Fitting cuadmix on device={cfg.resolved_device()} ...")
    t0 = time.time()
    solver = Admix(cfg).fit(G)
    elapsed = time.time() - t0
    print(f"  elapsed: {elapsed:.1f}s")
    Q_est = solver.Q.detach().cpu().numpy()

    print(f"▶ Loading golden Q from {args.golden_q}")
    Q_gold = np.loadtxt(args.golden_q)
    assert Q_gold.shape == Q_est.shape, (
        f"shape mismatch: cuadmix {Q_est.shape} vs golden {Q_gold.shape}"
    )

    print("▶ Aligning columns (best permutation by mean L1) ...")
    perm, err = best_permutation_l1(Q_est, Q_gold)
    print(f"  best permutation: {perm}")
    print(f"  mean |ΔQ| (after permutation): {err:.4f}")
    Q_aligned = Q_est[:, list(perm)]
    per_pop_err = np.abs(Q_aligned - Q_gold).mean(axis=0)
    print("  per-population mean |ΔQ|:")
    for k, e in enumerate(per_pop_err):
        marker = "✓" if e < 0.02 else ("~" if e < 0.05 else "✗")
        print(f"    col {k:2d}  {marker} {e:.4f}")

    # Verdict
    print()
    if err < 0.02:
        print(f"\033[32m✓ EXCELLENT parity (mean Δ < 2%)\033[0m")
        return 0
    if err < 0.05:
        print(f"\033[33m✓ Acceptable parity (mean Δ < 5%)\033[0m")
        return 0
    print(f"\033[31m✗ Significant divergence (mean Δ = {err:.3f})\033[0m")
    return 1


if __name__ == "__main__":
    sys.exit(main())
