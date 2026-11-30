#!/usr/bin/env python
"""The similarity floor: kNN across the fingerprint panel, trivial baselines, source prior.

Serves: sdd/specs/029-putida-tanimoto-chemspace TG-05 (FR-015, FR-027 … FR-030, FR-039,
FR-039a, FR-040, FR-044, NFR-005; CK-19, CK-21 … CK-23, CK-30, CK-31, CK-35).

Models (every one on the identical committed folds, both variants, all four split types):

knn_<fp>__<chirality>   16 panel members; k in {1,3,5,7} tuned on inner folds (FR-023, FR-027)
knn_nested_best         fingerprint, chirality AND k chosen on inner folds per outer fold.
                        This is "the Tanimoto baseline" of spec 032's pre-registered
                        comparison (plan.md §7): selected without reference to any other
                        spec's results.
one_nn_label_copy       ECFP4 (achiral) nearest neighbour's label (FR-029)
majority_class          training-fold prevalence, constant (FR-029)
source_prior_3level     training-fold prevalence of the compound's evidence group
                        {biolog, fitness_browser, both} -- the mandatory confound comparator
                        (ADR-014, ADR-016, ADR-023). No molecular input.
source_prior_anybiolog  the same with a two-level {any Biolog, Fitness Browser only} grouping

Outputs
-------
out/oof_baselines.csv            OOF predictions, ``_metrics.OOF_COLUMNS`` (FR-030)
out/metrics_baselines.csv        metrics + bootstrap CIs + split/seed/fold annotation (FR-040, FR-044)
out/knn_selection.csv            inner-fold selection per outer fold (CK-21)
out/class_performance_baselines.csv   class-wise and ring/acyclic performance (FR-039, FR-039a)
out/activity_cliff_performance_baselines.csv   (FR-015)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    N_FOLDS, N_REPEATS, OUT_DIR, PRIMARY_SPLIT, SPLIT_TYPES, VARIANTS,
    fold_columns, load_splits, write_dataframe, write_manifest,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _knn import K_GRID, N_INNER, nested_knn_fold, one_nn_label_copy  # noqa: E402
from _metrics import OOF_COLUMNS, auroc, summarise  # noqa: E402

PANEL_ORDER = ["ecfp4", "ecfp6", "fcfp4", "rdkit_path", "atom_pair", "torsion", "avalon", "maccs"]
CANDIDATES = [f"{fp}__{c}" for fp in PANEL_ORDER for c in ("achiral", "chiral")]
INNER_SEED = 7001  # inner-fold seed offset; inner seed = INNER_SEED + 100*repeat + fold
TUNING_BUDGET = f"{len(CANDIDATES)} fingerprint configs x {len(K_GRID)} k = {len(CANDIDATES) * len(K_GRID)} candidates, {N_INNER}-fold inner CV"


def load_sims():
    z = np.load(out_path("similarity_minmax.npz"), allow_pickle=True)
    keys = list(z["inchikey"])
    return {c: z[c] for c in CANDIDATES}, {k: i for i, k in enumerate(keys)}


def main() -> int:
    sims_u, uidx = load_sims()
    oof_rows, sel_rows = [], []
    for variant in VARIANTS:
        ds = pd.read_csv(out_path(f"dataset_{variant}.csv"))
        for split_type in SPLIT_TYPES:
            sp = load_splits(variant, split_type)  # hash-verified (CK-18)
            assert list(sp.inchikey) == list(ds.inchikey)
            idx = np.array([uidx[k] for k in sp.inchikey])
            sims = {c: S[np.ix_(idx, idx)] for c, S in sims_u.items()}
            y = sp.activity.to_numpy()
            groups = sp.structure_key_flat.to_numpy()
            eg = ds.evidence_group.to_numpy()
            eg2 = np.where(eg == "fitness_browser", "fitness_browser", "any_biolog")
            for r, col in enumerate(fold_columns()):
                folds = sp[col].to_numpy()
                scores = {m: np.empty(len(y)) for m in
                          [f"knn_{c}" for c in CANDIDATES] +
                          ["knn_nested_best", "one_nn_label_copy", "majority_class",
                           "source_prior_3level", "source_prior_anybiolog"]}
                for k in range(N_FOLDS):
                    te = np.where(folds == k)[0]
                    tr = np.where(folds != k)[0]
                    per, best, best_k, sel = nested_knn_fold(
                        sims, tr, te, y, groups, INNER_SEED + 100 * r + k, CANDIDATES)
                    for c, (s, kk) in per.items():
                        scores[f"knn_{c}"][te] = s
                    scores["knn_nested_best"][te] = per[best][0] if per[best][1] == best_k else np.nan
                    scores["one_nn_label_copy"][te] = one_nn_label_copy(sims["ecfp4__achiral"][np.ix_(te, tr)], y[tr])
                    prev = y[tr].mean()
                    scores["majority_class"][te] = prev
                    for name, grp in (("source_prior_3level", eg), ("source_prior_anybiolog", eg2)):
                        gp = pd.Series(y[tr]).groupby(grp[tr]).mean()
                        scores[name][te] = [gp.get(g, prev) for g in grp[te]]
                    sel_rows.append(dict(
                        variant=variant, split_type=split_type, repeat=r, fold=k,
                        selected_config=best, selected_k=best_k,
                        selected_inner_auroc=round(sel[best][1], 4),
                        **{f"k__{c}": sel[c][0] for c in CANDIDATES},
                        **{f"inner_auroc__{c}": round(sel[c][1], 4) for c in CANDIDATES}))
                    fold_of = folds
                for m, s in scores.items():
                    if np.isnan(s).any():
                        raise SystemExit(f"incomplete OOF for {m}")
                    oof_rows.append(pd.DataFrame(dict(
                        model=m, family=_family(m), feature_set=_feature(m), variant=variant,
                        split_type=split_type, repeat=r, fold=fold_of, inchikey=sp.inchikey,
                        y_true=y, y_score=s)))
            print(f"  {variant}/{split_type}: done", flush=True)
    oof = pd.concat(oof_rows, ignore_index=True)[OOF_COLUMNS]
    sel = pd.DataFrame(sel_rows)

    # ---- metrics ---------------------------------------------------------
    manifest = json.loads((out_path("splits_manifest.json")).read_text())
    rows = []
    for (m, v, st), g in oof.groupby(["model", "variant", "split_type"], sort=False):
        piv = g.pivot_table(index="inchikey", columns="repeat", values="y_score")
        yv = g.groupby("inchikey").y_true.first().reindex(piv.index).to_numpy()
        res = summarise(yv, piv.to_numpy())
        rows.append(dict(model=m, family=_family(m), feature_set=_feature(m), feature_dim=_dim(m),
                         variant=v, split_type=st, primary_split=st == PRIMARY_SPLIT,
                         seeds=";".join(map(str, manifest["files"][f"splits_{v}_{st}.csv"]["seeds"])),
                         n_folds=N_FOLDS,
                         tuning_budget=TUNING_BUDGET if m.startswith("knn_") else
                         ("k fixed at 1" if m == "one_nn_label_copy" else "none"),
                         **res))
    metrics = pd.DataFrame(rows)
    # confound flag (tech-stack §7.14, spec 032 FR-006): point estimate inside the 3-level prior CI
    pri = metrics[metrics.model == "source_prior_3level"].set_index(["variant", "split_type"])
    metrics["confounded"] = [
        bool(pri.loc[(v, s), "auroc_ci_low"] <= a <= pri.loc[(v, s), "auroc_ci_high"])
        if fam == "similarity" else np.nan
        for v, s, a, fam in zip(metrics.variant, metrics.split_type, metrics.auroc, metrics.family)]

    # ---- class-wise / subgroup performance (FR-039, FR-039a) -------------
    ann = pd.read_csv(out_path("annotations_putida.csv"))
    cls_rows = []
    focus = oof[(oof.split_type == PRIMARY_SPLIT) & oof.model.isin(["knn_nested_best", "source_prior_3level"])]
    for v in VARIANTS:
        a = ann[ann.variant == v].set_index("inchikey")
        for m, g in focus[focus.variant == v].groupby("model"):
            for grouping in ("chem_class", "subgroup_ring"):
                lab = g.inchikey.map(a[grouping])
                for grp, gg in g.groupby(lab):
                    per_rep = [auroc(x.y_true.to_numpy(), x.y_score.to_numpy()) for _, x in gg.groupby("repeat")]
                    cls_rows.append(dict(model=m, variant=v, split_type=PRIMARY_SPLIT, grouping=grouping,
                                         group=grp, n=gg.inchikey.nunique(),
                                         prevalence=round(gg.groupby("inchikey").y_true.first().mean(), 4),
                                         auroc=round(float(np.nanmean(per_rep)), 4) if not np.all(np.isnan(per_rep)) else np.nan,
                                         note="" if not np.all(np.isnan(per_rep)) else "single-class group: AUROC undefined"))
    cls = pd.DataFrame(cls_rows)

    # ---- activity-cliff subset (FR-015) ----------------------------------
    cliffs = pd.read_csv(out_path("activity_cliffs.csv"))
    lab = pd.read_csv(out_path("labels_putida.csv"))
    smi2ik = dict(zip(lab.smiles_canonical, lab.inchikey))
    cl_rows = []
    for v in VARIANTS:
        c = cliffs[cliffs.variant == v]
        iks = set(c.smiles_positive.map(smi2ik)) | set(c.smiles_negative.map(smi2ik))
        g = oof[(oof.variant == v) & oof.inchikey.isin(iks)]
        for (m, st), gg in g.groupby(["model", "split_type"]):
            per_rep = [auroc(x.y_true.to_numpy(), x.y_score.to_numpy()) for _, x in gg.groupby("repeat")]
            cl_rows.append(dict(model=m, variant=v, split_type=st, n_cliff_compounds=len(iks),
                                n_cliff_pairs=len(c), auroc_on_cliff_subset=round(float(np.nanmean(per_rep)), 4)))
    cl = pd.DataFrame(cl_rows)

    paths = {
        "oof_baselines": write_dataframe(oof, out_path("oof_baselines.csv")),
        "metrics_baselines": write_dataframe(metrics, out_path("metrics_baselines.csv")),
        "knn_selection": write_dataframe(sel, out_path("knn_selection.csv")),
        "class_performance": write_dataframe(cls, out_path("class_performance_baselines.csv")),
        "activity_cliff_performance": write_dataframe(cl, out_path("activity_cliff_performance_baselines.csv")),
    }
    write_manifest("05_baselines",
                   inputs={"similarity": out_path("similarity_minmax.npz"),
                           "splits_manifest": out_path("splits_manifest.json")},
                   outputs=paths,
                   params={"k_grid": list(K_GRID), "n_inner": N_INNER, "inner_seed": INNER_SEED,
                           "candidates": CANDIDATES, "threshold": 0.5})

    show = metrics[metrics.split_type == PRIMARY_SPLIT].sort_values(["variant", "auroc"], ascending=[True, False])
    cols = ["variant", "model", "auroc", "auroc_ci_low", "auroc_ci_high", "auroc_repeat_sd", "auprc", "prevalence", "mcc", "confounded"]
    print(show[cols].to_string(index=False))
    print("\nby split (nested best vs 3-level prior):")
    print(metrics[metrics.model.isin(["knn_nested_best", "source_prior_3level"])][["variant", "split_type", "model", "auroc", "auroc_ci_low", "auroc_ci_high"]].to_string(index=False))
    print("\nselected configs (primary split):")
    print(sel[sel.split_type == PRIMARY_SPLIT].groupby("variant").selected_config.value_counts().to_string())
    return 0


def _family(m: str) -> str:
    if m.startswith("knn_") or m == "one_nn_label_copy":
        return "similarity"
    return "confound" if m.startswith("source_prior") else "trivial"


def _feature(m: str) -> str:
    if m.startswith("knn_") and m != "knn_nested_best":
        return m[4:]
    return {"knn_nested_best": "panel (inner-selected)", "one_nn_label_copy": "ecfp4__achiral",
            "majority_class": "none", "source_prior_3level": "evidence_group (3 levels)",
            "source_prior_anybiolog": "evidence_group (2 levels)"}[m]


def _dim(m: str):
    f = _feature(m)
    if f.startswith("maccs"):
        return 166
    if "__" in f:
        return 2048
    return {"panel (inner-selected)": 2048, "none": 0, "evidence_group (3 levels)": 3,
            "evidence_group (2 levels)": 2}.get(f, np.nan)


if __name__ == "__main__":
    raise SystemExit(main())
