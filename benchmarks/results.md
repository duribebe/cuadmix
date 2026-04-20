# cuadmix v0.1 benchmarks

**Test dataset shape**: 782 samples × 91,259 SNPs, K=24 supervised
(781 labeled reference samples + 1 unknown).

> The specific reference panel used to produce these numbers is a proprietary
> 24-population dataset not included in this repo. Results are therefore not
> exactly reproducible without access to an equivalent panel; use
> `scripts/validate_vs_binary.py` with your own `.bed` + golden `.Q`.

**Algorithm**: Classical ADMIXTURE block relaxation (Alexander, Novembre,
Lange 2009) with MM updates for both Q and P. **No quasi-Newton acceleration
yet** — that's v0.2.

## Results

| Backend | Hardware | Iterations | Solver wall-clock | Throughput (iter/s) | Parity vs. ADMIXTURE 1.3 |
|---|---|---:|---:|---:|---:|
| **ADMIXTURE 1.3 binary** (`-j 8 --supervised -a qn3`) | GCE c2-standard-8 (Intel Skylake, 8 threads) | ~450 (with QN) | **8,314 s (138 min 34 s)** | 0.054 | **(reference)** |
| **cuadmix** `--device cpu` | Intel Skylake, 1 thread | 50 | 59 s | 0.85 | EXCELLENT (Δ 0.01%) |
| **cuadmix** `--device mps` | Apple M-series (consumer laptop) | 300 | **5.5 s** | 54.5 | EXCELLENT (Δ 0.01%) |
| **cuadmix** `--device cuda` | NVIDIA A100-SXM4-40GB | 300 | **1.2 s** | **250** | EXCELLENT (Δ 0.01%) |

Per-population deltas on A100 (worst case over all 24 pops):

- 20 cols at ≤ 0.0001 absolute
- 2 cols at 0.0002-0.0003 absolute
- **max per-pop mean |ΔQ| = 0.03%** — well below clinical-grade noise

## Speedup summary

| vs. | A100 (cuda) | MPS (Apple) |
|---|---:|---:|
| ADMIXTURE 1.3 binary (8-thread CPU, ~450 iter QN) | **≈ 6,928×** | **≈ 1,513×** |
| cuadmix cpu (same iter count extrapolated) | ≈ 49× | ≈ 11× |

Caveats:
- Supervised mode with nearly all labeled rows converges extremely fast — most
  of the work is a single update of the unknown row and the corresponding P
  columns. On less-constrained inputs (e.g. unsupervised, fewer labels) the
  gap will shrink until QN acceleration lands in v0.2.
- cuadmix v0.1 has no QN; the binary's 8,314 s includes many QN-accelerated
  iterations. A fairer comparison will come with v0.2.

## Reproduce

```bash
# Apple MPS
python scripts/validate_vs_binary.py \
  --bed /path/to/your_data \
  --k 24 --supervised \
  --golden-q /path/to/admixture_1.3_output.24.Q \
  --device mps --max-iter 300

# NVIDIA CUDA
python scripts/validate_vs_binary.py \
  --bed /path/to/your_data \
  --k 24 --supervised \
  --golden-q /path/to/admixture_1.3_output.24.Q \
  --device cuda --max-iter 300
```

## Numerical stability notes (v0.1 → v0.2 carry-forward)

- On CUDA, TF32 matmul rounds the mantissa of Q @ P so 1 − QP can collapse to
  zero → NaN in log(1 − QP). Mitigated in v0.1 by **disabling TF32 in the solver
  init** (`torch.backends.cuda.matmul.allow_tf32 = False`). v0.2 should expose a
  `--fast` flag that re-enables TF32 for users who want the extra throughput.
- `EPS = 1e-6` (was 1e-8) — FP32-safe clamp for both `QP` and `1 − QP`.
- MPS does not have a TF32 mode so it was unaffected.

## Next up (v0.2)

1. **Quasi-Newton acceleration** (Alexander-Lange 2011, secant pairs).
2. **Unsupervised parity** on a public dataset (e.g. HapMap3) — the Alexander
   2009 validation corpus.
3. **BED bulk-load optimization** — current pure-NumPy unpacker is I/O bound
   for very large datasets (>1 M SNPs).
