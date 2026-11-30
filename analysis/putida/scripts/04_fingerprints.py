#!/usr/bin/env python
"""The pre-registered fingerprint panel, in count form, both chirality settings.

Serves: sdd/specs/029-putida-tanimoto-chemspace TG-04 (FR-016, FR-023 … FR-026; CK-13,
CK-19, CK-20).

Eight fingerprints (FR-023): ECFP4, ECFP6, FCFP4, RDKit path, Atom-Pair, Topological Torsion,
Avalon, MACCS-166. All but MACCS are **count** vectors folded to 2048 (FR-024); MACCS is a
fixed 166-key binary set. Similarity is MinMax (generalised Tanimoto, = Jaccard on binary
input) throughout (FR-026).

Chirality (FR-025): Morgan, FCFP, Atom-Pair and Topological Torsion expose
``includeChirality``; RDKit path, Avalon and MACCS do not, so their ``chiral`` rows are the
achiral vectors and are flagged ``chirality_supported = False`` rather than silently
duplicated.

Bit-collision control (FR-024): MinMax similarity is recomputed on **unfolded** sparse counts
for the four hashed generators that offer them, and the folded-vs-unfolded difference is
reported.

Outputs
-------
out/fingerprints.npz        count matrices, key ``<fp>__<chirality>``, plus ``inchikey``
out/similarity_minmax.npz   the MinMax similarity matrix for every panel member
out/fingerprint_stats.csv   on-bit counts, all-zero vectors, collision control (FR-016)
"""

from __future__ import annotations

import io
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, RDLogger
from rdkit.Avalon import pyAvalonTools
from rdkit.Chem import MACCSkeys, rdFingerprintGenerator as G

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, VARIANTS, safe_write_path, write_dataframe, write_manifest  # noqa: E402
from _common import check_not_overwritten, out_path  # noqa: E402  (ADR-034 version resolver)

RDLogger.DisableLog("rdApp.*")
FP_SIZE = 2048
LOW_RES_THRESHOLD = 15  # FR-016

#: name -> (generator factory taking includeChirality, or None, chirality supported?)
PANEL = {
    "ecfp4": (lambda c: G.GetMorganGenerator(radius=2, fpSize=FP_SIZE, includeChirality=c), True),
    "ecfp6": (lambda c: G.GetMorganGenerator(radius=3, fpSize=FP_SIZE, includeChirality=c), True),
    "fcfp4": (lambda c: G.GetMorganGenerator(
        radius=2, fpSize=FP_SIZE, includeChirality=c,
        atomInvariantsGenerator=G.GetMorganFeatureAtomInvGen()), True),
    "rdkit_path": (lambda c: G.GetRDKitFPGenerator(maxPath=7, fpSize=FP_SIZE), False),
    "atom_pair": (lambda c: G.GetAtomPairGenerator(fpSize=FP_SIZE, includeChirality=c), True),
    "torsion": (lambda c: G.GetTopologicalTorsionGenerator(fpSize=FP_SIZE, includeChirality=c), True),
    "avalon": (None, False),
    "maccs": (None, False),
}
CHIRALITY = ("achiral", "chiral")


def universe() -> pd.DataFrame:
    """Every structure in either modelling variant, one row each, sorted by InChIKey."""
    frames = [pd.read_csv(out_path(f"dataset_{v}.csv"))[["inchikey", "smiles_canonical"]]
              for v in VARIANTS]
    u = pd.concat(frames).drop_duplicates("inchikey").sort_values("inchikey").reset_index(drop=True)
    assert u.smiles_canonical.is_unique
    return u


def counts(name: str, chiral: bool, mols) -> np.ndarray:
    factory, supported = PANEL[name]
    if name == "avalon":
        out = np.zeros((len(mols), FP_SIZE), dtype=np.int32)
        for i, m in enumerate(mols):
            fp = pyAvalonTools.GetAvalonCountFP(m, nBits=FP_SIZE)
            for k, v in fp.GetNonzeroElements().items():
                out[i, k] = v
        return out
    if name == "maccs":
        return np.array([list(MACCSkeys.GenMACCSKeys(m))[1:] for m in mols], dtype=np.int32)
    gen = factory(chiral and supported)
    return np.array([gen.GetCountFingerprintAsNumPy(m) for m in mols], dtype=np.int32)


def minmax(X: np.ndarray) -> np.ndarray:
    """MinMax similarity sum(min)/sum(max); 0 where both vectors are empty (spec 029 §8)."""
    X = X.astype(np.float32)
    n = len(X)
    S = np.zeros((n, n), dtype=np.float64)
    for i in range(n):
        mn = np.minimum(X[i], X).sum(axis=1)
        mx = np.maximum(X[i], X).sum(axis=1)
        with np.errstate(invalid="ignore", divide="ignore"):
            S[i] = np.where(mx > 0, mn / mx, 0.0)
    return S


def sparse_minmax(fps) -> np.ndarray:
    n = len(fps)
    d = [fp.GetNonzeroElements() for fp in fps]
    S = np.zeros((n, n))
    for i in range(n):
        for j in range(i, n):
            keys = d[i].keys() | d[j].keys()
            mn = sum(min(d[i].get(k, 0), d[j].get(k, 0)) for k in keys)
            mx = sum(max(d[i].get(k, 0), d[j].get(k, 0)) for k in keys)
            S[i, j] = S[j, i] = mn / mx if mx else 0.0
    return S


def unfolded(name: str, chiral: bool, mols):
    if name in ("ecfp4", "ecfp6", "fcfp4", "atom_pair", "torsion"):
        return [PANEL[name][0](chiral).GetSparseCountFingerprint(m) for m in mols]
    if name == "rdkit_path":
        return [PANEL[name][0](chiral).GetSparseCountFingerprint(m) for m in mols]
    return None


def main() -> int:
    u = universe()
    mols = [Chem.MolFromSmiles(s) for s in u.smiles_canonical]
    arrays, sims, stats = {"inchikey": u.inchikey.to_numpy()}, {"inchikey": u.inchikey.to_numpy()}, []
    for name, (_, supported) in PANEL.items():
        for chir in CHIRALITY:
            key = f"{name}__{chir}"
            X = counts(name, chir == "chiral", mols)
            S = minmax(X)
            arrays[key], sims[key] = X, S
            on_bits = (X > 0).sum(axis=1)
            row = dict(
                fingerprint=name, chirality=chir, chirality_supported=supported,
                dim=X.shape[1], count_based=name != "maccs",
                median_on_bits=float(np.median(on_bits)), min_on_bits=int(on_bits.min()),
                n_all_zero=int((on_bits == 0).sum()),
                n_pairs_both_empty=int(((on_bits == 0)[:, None] & (on_bits == 0)[None, :]).sum()
                                       - (on_bits == 0).sum()) // 2,
                n=len(X),
            )
            row["low_resolution_statement"] = (
                f"median on-bit count {row['median_on_bits']:.0f} < {LOW_RES_THRESHOLD}: Tanimoto "
                "similarity is low-resolution on this chemotype (FR-016)"
                if row["median_on_bits"] < LOW_RES_THRESHOLD else "")
            sp = unfolded(name, chir == "chiral", mols)
            if sp is not None:
                diff = np.abs(sparse_minmax(sp) - S)[np.triu_indices(len(S), 1)]
                row.update(collision_max_abs_diff=round(float(diff.max()), 4),
                           collision_mean_abs_diff=round(float(diff.mean()), 6),
                           collision_frac_pairs_changed=round(float((diff > 1e-9).mean()), 4))
            else:
                row.update(collision_max_abs_diff=np.nan, collision_mean_abs_diff=np.nan,
                           collision_frac_pairs_changed=np.nan)
            stats.append(row)
            if not supported and chir == "chiral":
                assert np.array_equal(arrays[f"{name}__achiral"], X)
    st = pd.DataFrame(stats)

    def _npz(path, data):
        target = safe_write_path(path)
        buf = io.BytesIO()
        np.savez_compressed(buf, **data)
        target.write_bytes(buf.getvalue())
        check_not_overwritten(target)  # ADR-034
        return target

    paths = {
        "fingerprints": _npz(out_path("fingerprints.npz"), arrays),
        "similarity": _npz(out_path("similarity_minmax.npz"), sims),
        "fingerprint_stats": write_dataframe(st, out_path("fingerprint_stats.csv")),
    }
    write_manifest("04_fingerprints", inputs={f"dataset_{v}": out_path(f"dataset_{v}.csv") for v in VARIANTS},
                   outputs=paths, params={"fp_size": FP_SIZE, "similarity": "MinMax"})
    print(st[["fingerprint", "chirality", "chirality_supported", "median_on_bits", "n_all_zero",
              "collision_max_abs_diff", "collision_frac_pairs_changed"]].to_string(index=False))
    for s in st.low_resolution_statement[st.low_resolution_statement != ""].unique():
        print("FR-016:", s)
    print(f"universe n={len(u)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
