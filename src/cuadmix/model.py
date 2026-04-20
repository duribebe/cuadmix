"""Classical ADMIXTURE block-relaxation solver in PyTorch.

Implements Alexander, Novembre, Lange (2009) model:

  g_{ij} ~ Binomial(2, q_i^T p_j)
  log L(Q,P) = Σ g_{ij} log(q_i^T p_j) + (2 - g_{ij}) log(1 - q_i^T p_j)

subject to:
  - rows of Q on the simplex Δ_K (q_ik ≥ 0, Σ_k q_ik = 1)
  - entries of P in (0, 1)

Block relaxation alternates:
  - Q-step: hold P fixed, update Q row-by-row via MM (Eq. 10 in the paper)
  - P-step: hold Q fixed, update P column-by-column symmetrically

The MM updates are closed-form and vectorize cleanly into two GEMMs per step
on the GPU.

v0.1 limitations (will be lifted incrementally):
  - No quasi-Newton acceleration yet (convergence is slower than `admixture -qn 3`
    but the fixed points match).
  - Missing genotypes (code 255) are treated as MCAR via a sample mask applied
    to the likelihood; `admixture --exclude-snp-missing-threshold` semantics
    aren't yet replicated exactly.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Optional

import numpy as np
import torch
from torch import Tensor

log = logging.getLogger("cuadmix.model")

EPS = 1e-6        # floor for P and q^Tp products (fp32-safe on CUDA + MPS)
Q_FLOOR = 1e-6    # minimum mass per simplex entry (stability)


@dataclass
class AdmixConfig:
    K: int
    max_iter: int = 200
    tol: float = 1e-4                      # log-likelihood delta convergence
    seed: int = 43                         # matches ADMIXTURE 1.3 default
    dtype: torch.dtype = torch.float32
    device: str = "auto"                   # auto | cuda | mps | cpu
    verbose: bool = True
    # supervised-mode labels: (N,) int array, -1 = unknown, 0..K-1 = fixed
    labels: Optional[np.ndarray] = None
    label_names: list[str] = field(default_factory=list)

    def resolved_device(self) -> torch.device:
        if self.device != "auto":
            return torch.device(self.device)
        if torch.cuda.is_available():
            return torch.device("cuda")
        if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            return torch.device("mps")
        return torch.device("cpu")


class Admix:
    """Block-relaxation ADMIXTURE solver with GPU support.

    Example
    -------
    >>> import cuadmix
    >>> G, sids, snps = cuadmix.read_bed("my_data")
    >>> labels, names = cuadmix.read_pop("my_data", sids)
    >>> cfg = cuadmix.AdmixConfig(K=24, labels=labels, label_names=names)
    >>> solver = cuadmix.Admix(cfg).fit(G)
    >>> Q = solver.Q.cpu().numpy()      # (N, K) ancestry fractions
    >>> P = solver.P.cpu().numpy()      # (K, M) allele frequencies
    """

    def __init__(self, cfg: AdmixConfig):
        self.cfg = cfg
        self.device = cfg.resolved_device()
        log.info("cuadmix: device=%s dtype=%s K=%d", self.device, cfg.dtype, cfg.K)

        torch.manual_seed(cfg.seed)
        if self.device.type == "cuda":
            torch.cuda.manual_seed_all(cfg.seed)
            # tf32 rounds mantissa to 10 bits, which makes (1 - QP) collapse
            # to 0 when QP is close to 1. Use full fp32 for numerical stability.
            # Users who want speed can flip these back via AdmixConfig in v0.2.
            torch.backends.cuda.matmul.allow_tf32 = False
            torch.backends.cudnn.allow_tf32 = False

        self.Q: Tensor | None = None
        self.P: Tensor | None = None
        self.loglik_history: list[float] = []

    # ------------------------------------------------------------------
    def fit(self, G: np.ndarray) -> "Admix":
        """Estimate Q and P from genotype array ``G`` (N, M) uint8.

        Missing genotypes encoded as 255 are masked out of the likelihood.
        """
        if G.dtype != np.uint8:
            raise TypeError(f"G must be uint8, got {G.dtype}")

        cfg, dev = self.cfg, self.device
        N, M = G.shape
        K = cfg.K

        # Move G to device as a float dose tensor + a mask for missingness.
        # uint8 upcast to cfg.dtype (fp32/fp16) once; lives in device memory
        # for the duration of the fit.
        G_t = torch.as_tensor(G, device=dev)                  # (N, M) uint8
        missing = G_t == 255
        G_f = torch.where(missing, torch.zeros_like(G_t), G_t).to(cfg.dtype)
        mask = (~missing).to(cfg.dtype)                       # 1.0 if observed
        del G_t

        # ---- Init Q + P -------------------------------------------------
        Q, P = self._init_QP(N, M, K, G_f, mask)

        # Apply supervised constraints (fixed rows of Q)
        fixed_mask = None
        if cfg.labels is not None:
            Q, fixed_mask = self._apply_supervised_init(Q, cfg.labels)

        # ---- Iteration loop ---------------------------------------------
        prev_ll = -math.inf
        best_ll = -math.inf
        best_Q = Q.clone()
        best_P = P.clone()
        for it in range(cfg.max_iter):
            # P-step then Q-step (order matches ADMIXTURE 1.3)
            P = self._update_P(G_f, mask, Q, P)
            Q = self._update_Q(G_f, mask, Q, P, fixed_mask)

            ll = self._loglik(G_f, mask, Q, P).item()
            if not math.isfinite(ll):
                log.warning(
                    "non-finite log-likelihood at iter %d (%s) — "
                    "reverting to last good iterate", it + 1, ll
                )
                Q, P = best_Q, best_P
                break
            self.loglik_history.append(ll)
            delta = ll - prev_ll
            if ll > best_ll:
                best_ll = ll
                best_Q = Q.clone()
                best_P = P.clone()
            if cfg.verbose and (it < 10 or it % 10 == 0):
                log.info("  iter %4d  loglik=%.4e  Δ=%.4e", it + 1, ll, delta)
            if abs(delta) < cfg.tol and it > 5:
                log.info("converged after %d iters (Δ=%.3e < tol=%.0e)", it + 1, delta, cfg.tol)
                break
            prev_ll = ll

        self.Q = Q
        self.P = P
        return self

    # ------------------------------------------------------------------
    def _init_QP(
        self, N: int, M: int, K: int, G_f: Tensor, mask: Tensor
    ) -> tuple[Tensor, Tensor]:
        """Random Q-init + empirical-frequency P-init.

        Q: rows drawn from Dirichlet(α=1) (uniform over simplex).
        P: every column initialized to the overall allele frequency,
           plus a tiny random perturbation so columns aren't identical.
        """
        dev, dtype = self.device, self.cfg.dtype
        gen = torch.Generator(device=dev).manual_seed(self.cfg.seed)

        # Dirichlet(1,...,1) = normalized Gamma(1) = normalized Exponential(1).
        # torch API varies by version; draw from uniform and use -log trick.
        U = torch.rand(N, K, device=dev, dtype=dtype, generator=gen).clamp_min(1e-12)
        Q = -torch.log(U)                # Exponential(1)
        Q = Q / Q.sum(dim=1, keepdim=True)  # normalize rows → Dirichlet(1,...,1)

        # Empirical allele frequency per SNP (handling missingness).
        total = (G_f * mask).sum(dim=0)                 # (M,)
        denom = 2.0 * mask.sum(dim=0).clamp_min(1.0)    # (M,)
        freq = (total / denom).clamp(EPS, 1 - EPS)      # (M,)

        P = freq.unsqueeze(0).expand(K, -1).contiguous()
        noise = torch.empty_like(P)
        noise.uniform_(-0.02, 0.02, generator=gen)
        P = (P + noise).clamp(EPS, 1 - EPS)
        return Q, P

    # ------------------------------------------------------------------
    def _apply_supervised_init(
        self, Q: Tensor, labels: np.ndarray
    ) -> tuple[Tensor, Tensor]:
        """Set Q rows for labeled samples to one-hot on their population label.

        Returns the updated Q and a boolean ``fixed_mask`` (N,) marking which
        rows must never change.
        """
        dev, dtype = self.device, self.cfg.dtype
        K = self.cfg.K
        labels_t = torch.as_tensor(labels, device=dev, dtype=torch.long)
        fixed = labels_t >= 0
        # One-hot for fixed rows (indexes 0..K-1; if label ≥ K, error)
        lab_clamped = labels_t.clamp_min(0)
        if (lab_clamped[fixed] >= K).any():
            raise ValueError("label index >= K — increase K or check .pop")
        onehot = torch.zeros_like(Q)
        onehot[torch.arange(Q.shape[0], device=dev), lab_clamped] = 1.0
        Q = torch.where(fixed.unsqueeze(1), onehot, Q).to(dtype)
        return Q, fixed

    # ------------------------------------------------------------------
    def _loglik(self, G_f: Tensor, mask: Tensor, Q: Tensor, P: Tensor) -> Tensor:
        """Masked binomial log-likelihood.

        L = Σ_{observed} [ g log(qp) + (2 - g) log(1 - qp) ]
        """
        QP = (Q @ P).clamp(EPS, 1 - EPS)                  # (N, M)
        term = G_f * torch.log(QP) + (2.0 - G_f) * torch.log1p(-QP)
        return (term * mask).sum()

    # ------------------------------------------------------------------
    def _update_Q(
        self,
        G_f: Tensor,
        mask: Tensor,
        Q: Tensor,
        P: Tensor,
        fixed_mask: Optional[Tensor],
    ) -> Tensor:
        """MM update for Q (Alexander 2009 Eq. 10, vectorized).

        Per-row closed form on the simplex:

            q_ik ← q_ik * Σ_j [ g_ij * p_kj / (q_i^T p_j)
                               + (2 - g_ij) * (1 - p_kj) / (1 - q_i^T p_j) ] / 2

        then project rows back to simplex. Rows with ``fixed_mask=True`` are
        untouched (supervised samples).
        """
        QP = (Q @ P).clamp(EPS, 1 - EPS)                  # (N, M)
        # Missing genotypes contribute nothing (mask * ... = 0).
        A = mask * (G_f / QP)                             # (N, M)
        B = mask * ((2.0 - G_f) / (1.0 - QP))             # (N, M)

        # Two contributions to the MM multiplier:
        #   Σ_j A_ij p_kj           = A @ P^T
        #   Σ_j B_ij (1 - p_kj)     = B @ (1 - P)^T
        one_minus_P_T = (1.0 - P).T                       # (M, K)
        num = A @ P.T + B @ one_minus_P_T                 # (N, K)
        Q_new = Q * num                                   # un-normalized MM update
        # Row-normalize to simplex. Any positive scaling cancels out under
        # the Lagrange multiplier for the Σq = 1 constraint.
        row_sum = Q_new.sum(dim=1, keepdim=True).clamp_min(EPS)
        Q_new = (Q_new / row_sum).clamp_min(Q_FLOOR)
        # Re-normalize after the floor to stay on the simplex.
        Q_new = Q_new / Q_new.sum(dim=1, keepdim=True)

        if fixed_mask is not None:
            Q_new = torch.where(fixed_mask.unsqueeze(1), Q, Q_new)
        return Q_new

    # ------------------------------------------------------------------
    def _update_P(self, G_f: Tensor, mask: Tensor, Q: Tensor, P: Tensor) -> Tensor:
        """MM update for P (Alexander 2009, symmetric to the Q update).

        Using Jensen's inequality on both log terms:

            log(QP_ij)     ≥ Σ_k (q_ik p_kj^(t) / QP^(t)_ij)   log(...) + c
            log(1 - QP_ij) ≥ Σ_k (q_ik (1 - p_kj^(t)) / (1 - QP^(t)_ij)) log(...) + c

        Setting the gradient of the majorizer to zero per (k, j) yields a
        closed-form ratio update:

            p_kj ← p_kj · α_kj / (p_kj · α_kj + (1 - p_kj) · β_kj)

        where
            α_kj = Σ_i q_ik · g_ij     / QP^(t)_ij    = (Q^T  A)[k, j]
            β_kj = Σ_i q_ik · (2-g_ij) / (1 - QP^(t)_ij) = (Q^T  B)[k, j]

        This guarantees log-likelihood monotonicity (MM property).
        """
        QP = (Q @ P).clamp(EPS, 1 - EPS)                  # (N, M)
        A = mask * (G_f / QP)                             # (N, M)
        B = mask * ((2.0 - G_f) / (1.0 - QP))             # (N, M)

        alpha = Q.T @ A                                   # (K, M)
        beta  = Q.T @ B                                   # (K, M)
        num = P * alpha
        P_new = num / (num + (1.0 - P) * beta + EPS)
        return P_new.clamp(EPS, 1 - EPS)
