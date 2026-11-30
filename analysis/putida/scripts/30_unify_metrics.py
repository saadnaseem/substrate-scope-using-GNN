#!/usr/bin/env python
"""One results table: every Phase P model on the identical committed folds.

Serves: sdd/specs/032-putida-model-comparison TG-02 (FR-001 … FR-006, FR-018; NFR-001, NFR-002).

* **Fold verification (FR-001, NFR-001).** Every OOF row's (variant, split type, repeat,
  compound) -> fold must equal the committed fold file, whose hash is itself verified against
  the manifest. Any mismatch aborts.
* **Annotation (FR-002, NFR-002).** Every row carries model, family, feature set and
  dimensionality, split type, seeds, fold count, tuning budget and variant; a schema check
  aborts on any missing value.
* **Comparators as rows (FR-004).** The three-level evidence-source prior, the any-Biolog
  prior and majority-class sit in the table, not in footnotes.
* **Flags (FR-006).** ``confounded``: the structural model's AUROC point estimate lies inside
  the 3-level prior's 95% CI for the same variant and split. ``no_signal``: the AUROC CI
  contains 0.5.
* **Primary vs secondary (FR-018).** Exactly the pre-registered pair on combined/random is
  marked ``primary_comparison_member``; everything else is secondary.

Outputs: out/metrics_all_models.csv, out/oof_all_models.csv.gz
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import GZIP, OUT_DIR, PRIMARY_SPLIT, fold_columns, load_splits, write_dataframe, write_manifest  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _metrics import BOOT_SEED, N_BOOT, OOF_COLUMNS, auroc  # noqa: E402

SOURCES = {
    "similarity floor (029)": ("metrics_baselines.csv", "oof_baselines.csv"),
    "descriptors (030)": ("metrics_descriptors.csv", "oof_descriptors.csv"),
    "D-MPNN (031)": ("metrics_dmpnn.csv", "oof_dmpnn.csv"),
}
#: Pre-registered (032 plan.md §1, ADR-022): best D-MPNN arm vs best Tanimoto baseline.
PRIMARY_PAIR = ("dmpnn_rdkit", "knn_nested_best")
PRIMARY_VARIANT = "combined"
REQUIRED = ["model", "family", "feature_set", "feature_dim", "variant", "split_type", "seeds", "n_folds",
            "tuning_budget", "auroc", "auroc_ci_low", "auroc_ci_high", "auprc", "prevalence"]


def verify_folds(oof: pd.DataFrame) -> None:
    for (v, st), g in oof.groupby(["variant", "split_type"]):
        sp = load_splits(v, st).set_index("inchikey")  # hash-verified against the manifest
        for r, col in enumerate(fold_columns()):
            gr = g[g.repeat == r]
            if gr.empty:
                continue
            expect = sp.loc[gr.inchikey, col].to_numpy()
            bad = (expect != gr.fold.to_numpy())
            if bad.any():
                models = gr.loc[bad, "model"].unique()
                raise SystemExit(f"FR-001 ABORT: {bad.sum()} OOF rows on {v}/{st}/r{r} disagree with the committed folds ({models})")


def per_fold_auroc(oof: pd.DataFrame) -> pd.DataFrame:
    """Mean of the per-fold AUROCs, with a CI over folds, for every model cell.

    The headline ``auroc`` column pools out-of-fold predictions across folds before scoring.
    Pooling depresses a score that is constant, or nearly constant, within a fold -- the
    Biolog-only evidence-source prior scores 0.484 pooled on the primary ``random`` split and
    0.316 on ``class_holdout``, against a per-fold value of exactly 0.500 on both (Forman &
    Scholz 2010, doi:10.1145/1882471.1882479). Scoring each fold separately and averaging does not have
    that bias, so the two columns bracket the pooling question instead of leaving a reader
    to wonder which direction it moves.

    The interval is a percentile bootstrap over the fold-level AUROCs, which treats the
    folds as the resampling unit; it is **not** comparable to the compound-level BCa
    intervals on ``auroc`` and is wider by construction at 25 folds.
    """
    rows = []
    for (m, v, st), g in oof.groupby(["model", "variant", "split_type"], sort=False):
        vals = []
        for _, cell in g.groupby(["repeat", "fold"], sort=False):
            y, sc = cell.y_true.to_numpy(), cell.y_score.to_numpy()
            if len(set(y)) == 2:
                vals.append(auroc(y, sc))
        if not vals:
            continue
        vals = np.asarray(vals, dtype=float)
        rng = np.random.default_rng(BOOT_SEED)
        boot = vals[rng.integers(0, len(vals), size=(N_BOOT, len(vals)))].mean(axis=1)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        rows.append(dict(model=m, variant=v, split_type=st,
                         auroc_fold_mean=round(float(vals.mean()), 4),
                         auroc_fold_mean_sd=round(float(vals.std(ddof=1)), 4) if len(vals) > 1 else np.nan,
                         auroc_fold_mean_ci_low=round(float(lo), 4),
                         auroc_fold_mean_ci_high=round(float(hi), 4),
                         n_scored_folds=len(vals)))
    return pd.DataFrame(rows)


def main() -> int:
    mets, oofs = [], []
    for source, (mf, of) in SOURCES.items():
        if not (out_path(mf)).is_file():
            print(f"missing {mf}; skipping {source}")
            continue
        m = pd.read_csv(out_path(mf))
        m["source_spec"] = source
        mets.append(m)
        o = pd.read_csv(out_path(of))[OOF_COLUMNS]
        oofs.append(o)
    met = pd.concat(mets, ignore_index=True)
    # comparators appear in several source tables; keep one copy (from 029)
    met = met.drop_duplicates(subset=["model", "variant", "split_type"], keep="first")
    oof = pd.concat(oofs, ignore_index=True).drop_duplicates(
        subset=["model", "variant", "split_type", "repeat", "inchikey"], keep="first")
    verify_folds(oof)
    print("FR-001: every OOF row matches the committed folds (hash-verified) — PASS")

    # Per-fold-mean AUROC, the pooling-free companion to the pooled `auroc` column.
    met = met.merge(per_fold_auroc(oof), on=["model", "variant", "split_type"], how="left")
    met["auroc_pooling_gap"] = (met.auroc - met.auroc_fold_mean).round(4)

    pri = met[met.model == "source_prior_3level"].set_index(["variant", "split_type"])
    structural = ~met.family.isin(["confound", "trivial"])
    met["confounded"] = [
        bool(pri.loc[(v, s), "auroc_ci_low"] <= a <= pri.loc[(v, s), "auroc_ci_high"]) if st and (v, s) in pri.index else np.nan
        for v, s, a, st in zip(met.variant, met.split_type, met.auroc, structural)]
    met["no_signal"] = (met.auroc_ci_low <= 0.5) & (met.auroc_ci_high >= 0.5)
    met["source_prior_auroc_same_split"] = [pri.loc[(v, s), "auroc"] if (v, s) in pri.index else np.nan
                                            for v, s in zip(met.variant, met.split_type)]
    met["primary_comparison_member"] = (met.model.isin(PRIMARY_PAIR) & (met.variant == PRIMARY_VARIANT)
                                        & (met.split_type == PRIMARY_SPLIT))
    met["comparison_role"] = np.where(met.primary_comparison_member, "PRIMARY (pre-registered)", "secondary")
    met["split_scope_note"] = np.where(met.model.str.startswith("ag_"), "AutoGluon: primary split only (ADR-025)",
                              np.where(met.model.str.startswith("dmpnn_graph"), "graph-only arm: primary split only (ADR-024)", ""))
    missing = met[REQUIRED].isna().sum()
    if missing.any():
        raise SystemExit(f"NFR-002 ABORT: missing annotations {missing[missing > 0].to_dict()}")
    print("NFR-002: 0 rows missing split/seed/fold/feature-budget/tuning annotation — PASS")
    order = ["source_spec", "comparison_role"] + REQUIRED
    met = met[order + [c for c in met.columns if c not in order]]
    met = met.sort_values(["variant", "split_type", "auroc"], ascending=[True, True, False])
    paths = {"metrics_all_models": write_dataframe(met, out_path("metrics_all_models.csv")),
             # 23 MB uncompressed, one row per (model, repeat, fold, compound). pandas reads the
             # .gz transparently, so every consumer is unchanged.
             "oof_all_models": write_dataframe(oof, out_path("oof_all_models.csv.gz"),
                                              compression=GZIP)}
    write_manifest("30_unify_metrics", inputs={f: out_path(f) for p in SOURCES.values() for f in p if (out_path(f)).is_file()},
                   outputs=paths, params=dict(primary_pair=PRIMARY_PAIR, primary_variant=PRIMARY_VARIANT))
    show = met[met.split_type == PRIMARY_SPLIT][["variant", "model", "family", "auroc", "auroc_ci_low", "auroc_ci_high",
                                                 "auprc", "prevalence", "mcc", "confounded", "no_signal", "comparison_role"]]
    print(show.to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
