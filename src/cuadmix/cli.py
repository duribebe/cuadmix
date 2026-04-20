"""Command-line entry point: ``cuadmix input.bed K [--supervised] ...``"""

from __future__ import annotations

import argparse
import logging
import sys
import time
from pathlib import Path

import numpy as np

from . import __version__
from .io import read_bed, read_pop
from .model import Admix, AdmixConfig


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="cuadmix",
        description=("GPU-accelerated classical ADMIXTURE "
                     f"(v{__version__}) — drop-in for `admixture <input> K`"),
    )
    p.add_argument("bed", help="Input PLINK .bed (or prefix)")
    p.add_argument("K", type=int, help="Number of ancestral populations")
    p.add_argument("--supervised", action="store_true",
                   help="Use <prefix>.pop file; `-` = unknown row")
    p.add_argument("--max-iter", type=int, default=200)
    p.add_argument("--tol", type=float, default=1e-4)
    p.add_argument("-s", "--seed", type=int, default=43)
    p.add_argument("--device", default="auto",
                   choices=["auto", "cuda", "mps", "cpu"])
    p.add_argument("--dtype", default="float32", choices=["float32", "float16", "bfloat16"])
    p.add_argument("-q", "--quiet", action="store_true")
    return p


def main(argv: list[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    level = logging.WARNING if args.quiet else logging.INFO
    logging.basicConfig(level=level, format="%(message)s")
    log = logging.getLogger("cuadmix")

    import torch
    dtype_map = {"float32": torch.float32, "float16": torch.float16, "bfloat16": torch.bfloat16}

    prefix = args.bed[:-4] if args.bed.endswith(".bed") else args.bed
    prefix = str(Path(prefix).expanduser().resolve())

    t0 = time.time()
    log.info("Reading .bed %s...", prefix)
    G, sample_ids, snp_ids = read_bed(prefix)
    N, M = G.shape
    log.info("  N=%d samples  M=%d SNPs  missing=%.2f%%",
             N, M, 100 * (G == 255).mean())

    labels, label_names = None, []
    if args.supervised:
        labels, label_names = read_pop(prefix, sample_ids)
        log.info("  .pop: %d labeled samples  %d unknown  %d labels",
                 int((labels >= 0).sum()), int((labels < 0).sum()), len(label_names))
        if len(label_names) > args.K:
            log.error(".pop has %d labels but K=%d — increase K",
                      len(label_names), args.K)
            return 2

    cfg = AdmixConfig(
        K=args.K,
        max_iter=args.max_iter,
        tol=args.tol,
        seed=args.seed,
        dtype=dtype_map[args.dtype],
        device=args.device,
        verbose=not args.quiet,
        labels=labels,
        label_names=label_names,
    )
    solver = Admix(cfg).fit(G)
    elapsed = time.time() - t0

    # Write outputs in ADMIXTURE's conventions so downstream tools (your
    # Somos pipeline) can read them with no changes.
    Q = solver.Q.detach().cpu().numpy()
    P = solver.P.detach().cpu().numpy()
    base = Path(prefix).name
    q_out = Path.cwd() / f"{base}.{args.K}.Q"
    p_out = Path.cwd() / f"{base}.{args.K}.P"
    np.savetxt(q_out, Q, fmt="%.6f", delimiter=" ")
    np.savetxt(p_out, P.T, fmt="%.6f", delimiter=" ")  # ADMIXTURE writes P as M×K

    log.info("")
    log.info("Wrote %s  (%d × %d)", q_out, N, args.K)
    log.info("Wrote %s  (%d × %d)", p_out, M, args.K)
    log.info("Total elapsed: %.1fs (%s)", elapsed, cfg.resolved_device())
    return 0


if __name__ == "__main__":
    sys.exit(main())
