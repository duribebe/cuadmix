"""PLINK .bed/.bim/.fam + .pop reader.

Pure NumPy. Fast enough for <100k SNP × <10k sample datasets. Adapted from
AI-sandbox/neural-admixture's SNPReader (MIT License) but without the Cython
dependency — a plain-python unpacker is ~3× slower to load, but loading only
happens once at startup, not in the hot loop.
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple

import numpy as np

# PLINK 1.9 .bed SNP-major layout: each byte packs 4 samples × 2 bits per SNP.
# The 2-bit codes map to genotypes:
#   00 = homozygous ref (2 ref alleles)      →  dose 2
#   01 = missing                              →  dose 255 (sentinel)
#   10 = heterozygous                         →  dose 1
#   11 = homozygous alt (2 alt alleles)       →  dose 0
_BED_LUT = np.zeros((256, 4), dtype=np.uint8)
for b in range(256):
    for i in range(4):
        code = (b >> (2 * i)) & 0b11
        _BED_LUT[b, i] = {0b00: 2, 0b01: 255, 0b10: 1, 0b11: 0}[code]


def read_bed(prefix: str) -> Tuple[np.ndarray, list[str], list[str]]:
    """Load a PLINK 1.9 binary fileset.

    Args:
        prefix: path WITHOUT extension. Reads ``<prefix>.bed``, ``.bim``, ``.fam``.

    Returns:
        G       — uint8 array (N samples × M SNPs), entries in {0,1,2} or 255 for missing
        sample_ids — list of N sample IDs (FID_IID)
        snp_ids    — list of M SNP IDs
    """
    # Use string concat, not with_suffix — prefixes often contain dots
    # (e.g. "sample.v1_MRG") which pathlib mis-parses as extensions.
    bed = Path(f"{prefix}.bed")
    bim = Path(f"{prefix}.bim")
    fam = Path(f"{prefix}.fam")
    for f in (bed, bim, fam):
        if not f.exists():
            raise FileNotFoundError(f"{f} missing")

    sample_ids = [f"{l.split()[0]}_{l.split()[1]}" for l in fam.read_text().splitlines() if l.strip()]
    snp_ids    = [l.split()[1] for l in bim.read_text().splitlines() if l.strip()]
    N, M = len(sample_ids), len(snp_ids)

    with open(bed, "rb") as f:
        magic = f.read(3)
        if magic[:2] != b"\x6c\x1b":
            raise ValueError(f"{bed} has bad magic {magic!r} — not PLINK 1.9 .bed")
        if magic[2] != 0x01:
            raise ValueError(f"{bed} is sample-major; need SNP-major (PLINK 1.9 default)")
        buf = np.frombuffer(f.read(), dtype=np.uint8)

    bytes_per_snp = (N + 3) // 4
    assert buf.size == bytes_per_snp * M, (
        f"unexpected .bed size: got {buf.size}B, want {bytes_per_snp*M}B "
        f"({bytes_per_snp} bpSNP × {M} SNPs)"
    )
    buf = buf.reshape(M, bytes_per_snp)

    # Unpack to (M, N) via LUT, then transpose so rows=samples.
    G_mn = _BED_LUT[buf].reshape(M, bytes_per_snp * 4)[:, :N]   # (M, N)
    G = np.ascontiguousarray(G_mn.T)                            # (N, M)
    return G, sample_ids, snp_ids


def read_pop(prefix: str, sample_ids: list[str]) -> tuple[np.ndarray, list[str]]:
    """Load a supervised .pop file matching sample order of ``<prefix>.fam``.

    Lines equal to ``-`` denote unknown samples whose Q row should be solved.

    Args:
        prefix: path without extension.
        sample_ids: list of N IDs from read_bed().

    Returns:
        labels — int32 array (N,), labels in [0, K_known), -1 for unknown
        label_names — K_known canonical population names, in label order
    """
    pop = Path(f"{prefix}.pop")
    if not pop.exists():
        raise FileNotFoundError(f"{pop} missing")
    lines = [l.strip() for l in pop.read_text().splitlines() if l.strip() != ""]
    if len(lines) != len(sample_ids):
        raise ValueError(f".pop has {len(lines)} lines, .fam has {len(sample_ids)} — mismatch")

    name_to_id: dict[str, int] = {}
    labels = np.full(len(sample_ids), -1, dtype=np.int32)
    for i, lab in enumerate(lines):
        if lab == "-":
            continue
        if lab not in name_to_id:
            name_to_id[lab] = len(name_to_id)
        labels[i] = name_to_id[lab]
    label_names = sorted(name_to_id, key=name_to_id.get)  # type: ignore[arg-type]
    return labels, label_names
