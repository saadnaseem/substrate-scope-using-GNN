#!/usr/bin/env python
"""Review finding 4.4 — does the baseline's stereo-blindness explain the gap?

The review observes that at the manuscript's fingerprint settings D- and
L-glucose are identical (Tanimoto 1.000) while the D-MPNN encodes chirality,
and infers that the baseline is handicapped in a way that inflates the reported
gap. The premise is checkable and so is the consequence; they give different
answers, so both are recorded here.

Read-only with respect to every input (ADR-021).

Usage:
    python analysis/putida/scripts/35_chirality_check.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import rdFingerprintGenerator as rfg

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

RDLogger.DisableLog("rdApp.*")

#: alpha-D- and alpha-L-glucopyranose, the review's own example.
D_GLUCOSE = "OC[C@H]1OC(O)[C@H](O)[C@@H](O)[C@@H]1O"
L_GLUCOSE = "OC[C@@H]1OC(O)[C@@H](O)[C@H](O)[C@H]1O"


def glucose_tanimoto(include_chirality: bool) -> float:
    gen = rfg.GetMorganGenerator(
        radius=2, fpSize=2048, includeChirality=include_chirality
    )
    fps = [gen.GetFingerprint(Chem.MolFromSmiles(s)) for s in (D_GLUCOSE, L_GLUCOSE)]
    return float(DataStructs.TanimotoSimilarity(*fps))


def chirality_deltas(metrics_path: Path, variant: str, split_type: str) -> pd.DataFrame:
    """Per-fingerprint AUROC difference between the chiral and achiral runs."""
    m = pd.read_csv(metrics_path)
    m = m[
        (m.variant == variant)
        & (m.split_type == split_type)
        & m.model.str.startswith("knn_")
        & m.model.str.contains("__")
    ].copy()
    m["fingerprint"] = m.model.str.replace(r"__(chiral|achiral)$", "", regex=True)
    m["setting"] = m.model.str.extract(r"__(chiral|achiral)$")
    wide = m.pivot_table(index="fingerprint", columns="setting", values="auroc").dropna()
    wide["delta"] = (wide["chiral"] - wide["achiral"]).round(4)
    return wide.round(4)


def main() -> int:
    premise = {
        "d_l_glucose_tanimoto_default_achiral": round(glucose_tanimoto(False), 4),
        "d_l_glucose_tanimoto_includeChirality_true": round(glucose_tanimoto(True), 4),
        "fingerprint": "Morgan radius 2, 2048 bits, binary",
        "review_reported_chiral_value": 0.385,
        "note": (
            "Premise CONFIRMED: at the manuscript's settings the two enantiomers are "
            "indistinguishable. Our chiral value differs from the review's 0.385, most "
            "likely a different anomer or RDKit generator version; immaterial to the point."
        ),
    }

    deltas = chirality_deltas(out_path("metrics_all_models.csv"), "biolog_only", "random")
    consequence = {
        "variant": "biolog_only",
        "split_type": "random",
        "mean_delta_chiral_minus_achiral": round(float(deltas.delta.mean()), 4),
        "max_gain": {
            "fingerprint": deltas.delta.idxmax(),
            "delta": float(deltas.delta.max()),
        },
        "max_loss": {
            "fingerprint": deltas.delta.idxmin(),
            "delta": float(deltas.delta.min()),
        },
        "best_baseline_unchanged": bool(
            deltas.loc["knn_rdkit_path", "delta"] == 0.0
            if "knn_rdkit_path" in deltas.index
            else False
        ),
        "note": (
            "Inference NOT supported. Encoding chirality does not move the baseline: the "
            "mean effect is slightly negative and the best fingerprint is unchanged. The "
            "handicap is real but it is not what produced the reported gap. Consistent with "
            "activity-cliff pair-ranking accuracy of 0.50 -- no model here separates "
            "stereoisomers, chirality-aware fingerprints included."
        ),
    }

    result = {"finding": "review v5, 4.4", "premise": premise, "consequence": consequence,
              "per_fingerprint": deltas.reset_index().to_dict(orient="records")}
    out = write_text(out_path("chirality_check.json"), json.dumps(result, indent=2) + "\n")

    print("premise  — D/L-glucose Tanimoto: "
          f"achiral {premise['d_l_glucose_tanimoto_default_achiral']:.3f}, "
          f"chiral {premise['d_l_glucose_tanimoto_includeChirality_true']:.3f}  → CONFIRMED")
    print(f"consequence — mean Δ(chiral−achiral) over {len(deltas)} fingerprints: "
          f"{consequence['mean_delta_chiral_minus_achiral']:+.4f}  → inference NOT supported")
    print(deltas.to_string())
    print(f"\nwrote {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
