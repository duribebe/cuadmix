# cuadmix — GPU-Accelerated Classical ADMIXTURE

A from-scratch reimplementation of **ADMIXTURE 1.3** (Alexander, Novembre,
Lange 2009 + Alexander–Lange 2011 quasi-Newton acceleration) in **PyTorch
with CUDA/cuBLAS**.

Goals, in priority order:

1. **Numerical parity** with ADMIXTURE 1.3.0 on the same input (Q matrix
   columns match within 1% after permutation alignment).
2. **Supervised mode** identical to `admixture --supervised` (uses a `.pop`
   file, fixes Q for labeled samples, solves only unknown rows).
3. **10×+ speedup** on K=24 × 782 samples × 91k SNPs vs. the stock binary
   (8 CPU threads → 1 NVIDIA A100 / H100 → aims for 3-5 minutes vs. 138 min).
4. **Portable** — PyTorch backend auto-detects CUDA / ROCm / Apple MPS /
   CPU. Same code path, different device.

## Not goals

- **Not** a reimplementation of `neural-admixture` (autoencoder-based).
  That's a different algorithm with different semantics; its results don't
  reproduce classical ADMIXTURE.
- **Not** a full CV (`--cv`) / bootstrap (`-B`) / penalization (`-l/-e`) port
  for v0.1. Those come after numerical parity is proven.

## Architecture

```
cuadmix/
├── src/cuadmix/
│   ├── __init__.py
│   ├── cli.py          # `cuadmix input.bed K [--supervised] [--device cuda]`
│   ├── io.py           # PLINK .bed/.bim/.fam + .pop reader (vendored from
│   │                   # neural-admixture/src/snp_reader.py, simplified)
│   ├── model.py        # core solver: block relaxation + QN acceleration
│   ├── init.py         # Q/P initialization (random, PCA-based, from-file)
│   └── kernels.py      # GPU-side loss, M-step inner loops
├── tests/              # numerical parity + synthetic data
├── scripts/
│   ├── validate_vs_binary.sh  # run 1.3.0 + cuadmix, diff the .Q files
│   └── benchmark.sh
└── benchmarks/         # results table per device
```

## Mathematical contract

Given genotype matrix **G** (N×M, entries in {0, 1, 2, missing}) and K populations:

- Find **Q** (N×K, rows on simplex Δ_K) and **P** (K×M, entries in [0,1])
- Maximize log-likelihood
  $\ell(Q,P) = \sum_{i,j} g_{ij} \log(2 q_i^T p_j) + (2-g_{ij}) \log(2(1-q_i^T p_j))$
- Block relaxation:
  - **Q-step**: for each row i, solve constrained QP on simplex
    using MM majorization (Alexander 2009 §2.2, eq. 10)
  - **P-step**: for each column j, solve constrained QP on [0,1]^K
  - **Quasi-Newton acceleration** over the relaxed iterate (Alexander-Lange 2011)

GPU layout:

- **G** stored as uint8 (N×M) on device, ~3.5 GB per 1M SNPs × 10k samples
- **Q** float32 (N×K) — typically <10 MB
- **P** float32 (K×M) — scales with M
- Hot path: `G_hat = 2 * Q @ P` is a single cuBLAS sgemm call

## Validation target

Numerical parity with the ADMIXTURE 1.3 binary on the same `.bed/.pop` input:
- Reference input shape: 782 samples × 91,259 SNPs × K=24 supervised
- ADMIXTURE 1.3 (8-thread CPU, quasi-Newton): ~138 minutes wall-clock
- **Goal: produce a Q matrix where each column matches 1.3's Q column
  (modulo permutation) within 1e-3 L∞ norm**

Run `scripts/validate_vs_binary.py` against your own `.bed` + golden `.Q` to
verify on your data. cuadmix intentionally does not ship any reference panel;
bring your own.

## Status

- [x] Design + math contract (this doc)
- [ ] .bed reader (v0.1 — vendored from neural-admixture)
- [ ] Supervised block-relaxation solver (v0.1)
- [ ] Quasi-Newton acceleration (v0.2)
- [ ] Numerical parity test vs ADMIXTURE 1.3 on small dataset (v0.2)
- [ ] Full parity test on Daniel's 782×91k×K=24 (v0.3)
- [ ] Package + publish to PyPI as `cuadmix` (v1.0)

## Install

```bash
# From source
git clone https://github.com/duribebe/cuadmix
cd cuadmix
python3 -m venv .venv && . .venv/bin/activate
pip install -e .              # installs torch from pypi

# Or install PyTorch for your GPU first:
# pip install torch --index-url https://download.pytorch.org/whl/cu128  # NVIDIA CUDA 12.8
# pip install torch                                                      # CPU or Apple MPS

# Run
cuadmix input.bed 24 --supervised --device cuda   # or: --device mps / cpu
```

## References

- Alexander, Novembre, Lange (2009) — *Fast model-based estimation of
  ancestry in unrelated individuals.* Genome Research 19(9):1655-1664.
- Alexander, Lange (2011) — *Enhancements to the ADMIXTURE algorithm for
  individual ancestry estimation.* BMC Bioinformatics 12:246.
- Shringarpure et al. (2016) — *Efficient analysis of large datasets and
  sex bias with ADMIXTURE.* BMC Bioinformatics 17:218.
