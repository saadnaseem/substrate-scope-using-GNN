#!/usr/bin/env python
"""Step 11 -- growth / no-growth models for one organism from precomputed descriptors.

Reads ``out/organisms/<ID>/labels.csv`` (step 10), joins the precomputed feature blocks on
InChIKey and evaluates, on identical folds:

    majority      predicts the training prevalence for everything (the floor)
    lr            L2 logistic regression, C chosen by an inner grouped 5-fold CV
    rf            random forest, 500 trees, balanced class weights, no tuning
    lr_permuted   the same LR on label-shuffled data (--permutations times) -- what a model
                  with no structure-activity signal scores on this exact dataset
    ag            AutoGluon with the manuscript's 20-model portfolio (only with --automl)

for each feature block: ``morfeus`` (3D/xTB, 39 columns), ``rdkit2d`` (200) and ``combined``.

Rules carried over from the manuscript analysis:
* One nutrient role at a time (``--category``, default Carbon). A compound that grows as a
  carbon source and not as a nitrogen source is two different observations.
* One row per structure. Wells of the same structure with conflicting calls are dropped and listed.
* Folds are grouped on the stereo-blind InChIKey skeleton, so stereoisomers (D/L pairs,
  anomers) never sit on both sides of a split. Stratified, repeated (default 5 x 5).
* Imputation, scaling and tuning are fitted inside the training fold only.
* Reported: ROC-AUC, PR-AUC, MCC and balanced accuracy, mean and SD over folds -- beside the
  majority floor and the permuted-label null. Never accuracy alone.
* Reducing sugars are described in their cyclic form by default; ``--sugar-form open`` swaps in
  the open-chain descriptors for those compounds only, on the same folds (step 07).

Outputs under out/organisms/<ID>/model_<category>/:
    dataset.csv       the modelled rows (compound, y, group)      dropped.csv  what was left out and why
    metrics.csv       one row per model x feature block           folds.csv    the fold assignment
    oof.csv           out-of-fold probability per compound, per repeat
    predictions.csv   every in-scope compound of the category: measured y, mean OOF probability
                      if labelled, final-model probability if not
    report.md         the numbers in words

Usage:
    python template_biolog/scripts/11_model.py --organism ECOLI
    python template_biolog/scripts/11_model.py --organism ECOLI --category Nitrogen "Nitrogen (peptide)"
    python template_biolog/scripts/11_model.py --organism ECOLI --automl --automl-repeats 1
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _lib import (COMPOUNDS, ENC, MORFEUS, MORFEUS_OPEN, OUT, VENDOR, RDKIT2D, RDKIT2D_OPEN,  # noqa: E402
                  SUGAR_FORMS, load_script, safe_path, trace)

N_C = 20            # logistic-regression C grid size, as in the manuscript ladder


# ---------------------------------------------------------------- features

def feature_blocks(sugar_form: str = "cyclic") -> dict:
    """{'morfeus': df, 'rdkit2d': df, 'combined': df}, each indexed by the compound's InChIKey.

    ``sugar_form="open"`` swaps in the open-chain descriptors (step 07) for the reducing sugars.
    The rows keep the compound's own (cyclic) InChIKey as their index, so the dataset, the
    groups and the folds are identical between the two settings -- only those feature rows
    differ, which is what makes the two runs a clean sensitivity comparison.
    """
    sys.path.insert(0, str(VENDOR))
    from _features import morfeus_features      # the manuscript's whitelist of physical columns
    m3 = morfeus_features(pd.read_csv(MORFEUS, encoding=ENC))
    rd = pd.read_csv(RDKIT2D, encoding=ENC).drop(columns="descriptastorus_ok").set_index("inchikey")
    if sugar_form == "open":
        forms = pd.read_csv(SUGAR_FORMS, encoding=ENC)
        m3o = morfeus_features(pd.read_csv(MORFEUS_OPEN, encoding=ENC))
        rdo = pd.read_csv(RDKIT2D_OPEN, encoding=ENC).drop(columns="descriptastorus_ok").set_index("inchikey")
        missing = sorted(set(forms.open_chain_inchikey) - (set(m3o.index) & set(rdo.index)))
        if missing:
            raise SystemExit(f"open-chain descriptors missing for {len(missing)} sugars (run step 07): {missing[:3]}")
        for cyc, opn in zip(forms.cyclic_inchikey, forms.open_chain_inchikey):
            m3.loc[cyc] = m3o.loc[opn].to_numpy()
            rd.loc[cyc] = rdo.loc[opn].to_numpy()
    elif sugar_form != "cyclic":
        raise ValueError(sugar_form)
    return {"morfeus": m3, "rdkit2d": rd, "combined": rd.join(m3, how="inner")}


# ---------------------------------------------------------------- dataset

def build_dataset(organism: str, categories: list):
    lab = pd.read_csv(OUT / "organisms" / organism / "labels.csv", encoding=ENC)
    comp = pd.read_csv(COMPOUNDS, encoding=ENC).set_index("compound_id")
    known = sorted(lab.assay_category.dropna().unique())
    unknown = [c for c in categories if c not in known]
    if unknown:
        raise SystemExit(f"unknown category {unknown}; choose from {known}")
    sel = lab[(lab.in_model_scope == "yes") & lab.assay_category.isin(categories)].copy()
    dropped = []

    def drop(mask, reason):
        nonlocal sel
        for r in sel[mask].itertuples():
            dropped.append(dict(plate_id=r.plate_id, well=r.well, compound=r.compound,
                                compound_id=r.compound_id, y=r.y,
                                reason=reason(r) if callable(reason) else reason))
        sel = sel[~mask]

    panel = sel.copy()                                    # every in-scope well of the category
    drop(sel.y.isna(), "no call (blank or weak)")
    drop(sel.descriptor_eligible != "yes", lambda r: f"no descriptors: {r.structure_class}")
    nun = sel.groupby("compound_id").y.transform("nunique")
    drop(nun > 1, "conflicting calls for the same structure within the category")
    ds = (sel.groupby("compound_id", as_index=False)
             .agg(inchikey=("inchikey", "first"), compound=("compound", "first"),
                  wells=("well", lambda s: ";".join(f"{p}:{w}" for p, w in zip(sel.loc[s.index, "plate_id"], s))),
                  y=("y", "first")))
    ds["y"] = ds.y.astype(int)
    ds["group"] = ds.inchikey.str.split("-").str[0]       # stereo-blind skeleton
    ds["model_smiles"] = ds.compound_id.map(comp.model_smiles)
    return ds, pd.DataFrame(dropped), panel


# ---------------------------------------------------------------- models

def _inner(y, g, seed):
    from sklearn.model_selection import StratifiedGroupKFold
    k = int(min(5, pd.Series(g)[np.asarray(y) == 1].nunique(), pd.Series(g)[np.asarray(y) == 0].nunique()))
    if k < 2:
        return None
    return list(StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=seed).split(np.zeros(len(y)), y, g))


def make_lr(Xtr, ytr, gtr, seed):
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GridSearchCV
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    pipe = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(),
                         LogisticRegression(penalty="l2", max_iter=5000))
    cv = _inner(ytr, gtr, seed)
    if cv is None:                                        # too few groups to tune: fixed C = 1
        return pipe.fit(Xtr, ytr)
    gs = GridSearchCV(pipe, {"logisticregression__C": np.logspace(-4, 2, N_C)}, scoring="roc_auc", cv=cv, n_jobs=1)
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        gs.fit(Xtr, ytr)
    return gs.best_estimator_


def make_rf(Xtr, ytr, gtr, seed):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.pipeline import make_pipeline
    return make_pipeline(SimpleImputer(strategy="median"),
                         RandomForestClassifier(n_estimators=500, class_weight="balanced", n_jobs=-1,
                                                random_state=seed)).fit(Xtr, ytr)


def proba(model, X):
    return model.predict_proba(X)[:, 1]


def fold_metrics(y, p) -> dict:
    from sklearn.metrics import (average_precision_score, balanced_accuracy_score, matthews_corrcoef,
                                 roc_auc_score)
    y = np.asarray(y)
    hard = (np.asarray(p) >= 0.5).astype(int)
    two = len(np.unique(y)) == 2
    return dict(roc_auc=roc_auc_score(y, p) if two else np.nan,
                pr_auc=average_precision_score(y, p) if two else np.nan,
                mcc=matthews_corrcoef(y, hard) if two else np.nan,
                balanced_accuracy=balanced_accuracy_score(y, hard) if two else np.nan)


def make_folds(y, groups, n_folds: int, repeats: int, seed: int) -> pd.DataFrame:
    """(repeat, fold) per row; stratified, grouped. Fold count shrinks to what the data allows."""
    from sklearn.model_selection import StratifiedGroupKFold
    g = pd.Series(groups)
    k = int(min(n_folds, g[y == 1].nunique(), g[y == 0].nunique()))
    if k < 2:
        raise SystemExit("Not enough data to cross-validate: need at least 2 structurally distinct "
                         "compounds in each class (grow and no-grow).")
    rows = []
    for r in range(repeats):
        skf = StratifiedGroupKFold(n_splits=k, shuffle=True, random_state=seed + r)
        for f, (_, te) in enumerate(skf.split(np.zeros(len(y)), y, groups)):
            rows += [(r, f, i) for i in te]
    out = pd.DataFrame(rows, columns=["repeat", "fold", "row"])
    assert (out.groupby("repeat").row.nunique() == len(y)).all()
    return out


def evaluate(X: pd.DataFrame, y: np.ndarray, groups: np.ndarray, folds: pd.DataFrame, fit, seed: int):
    """-> (per-fold metric rows, OOF probability matrix [repeat x row])."""
    reps = sorted(folds.repeat.unique())
    oof = np.full((len(reps), len(y)), np.nan)
    rows = []
    for r in reps:
        fr = folds[folds.repeat == r]
        for f in sorted(fr.fold.unique()):
            te = fr[fr.fold == f].row.to_numpy()
            tr = np.setdiff1d(np.arange(len(y)), te)
            assert not set(groups[tr]) & set(groups[te]), "a structure group straddles a fold"
            p = fit(X.iloc[tr], y[tr], groups[tr], X.iloc[te], seed + 1000 * r + f)
            oof[r, te] = p
            rows.append(dict(repeat=r, fold=f, n_test=len(te), **fold_metrics(y[te], p)))
    return rows, oof


def run(args) -> int:
    cats = args.category
    ds, dropped, panel = build_dataset(args.organism, cats)
    blocks = feature_blocks(args.sugar_form)
    have = set(blocks["combined"].index)
    no_feat = ds[~ds.inchikey.isin(have)]
    if len(no_feat):
        dropped = pd.concat([dropped, no_feat.assign(reason="descriptors not available (failed or not yet computed)")
                             [["compound", "compound_id", "y", "reason"]]], ignore_index=True)
        ds = ds[ds.inchikey.isin(have)].reset_index(drop=True)
    tag = "+".join(c.replace(" ", "").replace("(", "").replace(")", "") for c in cats)
    if args.sugar_form == "open":
        tag += "_opensugars"
    out_dir = OUT / "organisms" / args.organism / f"model_{tag}"
    n1, n0 = int((ds.y == 1).sum()), int((ds.y == 0).sum())
    print(f"{args.organism} / {', '.join(cats)}: {len(ds)} compounds modelled ({n1} grow / {n0} no-grow), "
          f"{ds.group.nunique()} structure groups, {len(dropped)} wells left out")
    if min(n1, n0) < 5:
        print("WARNING: fewer than 5 compounds in the smaller class; the estimates below are very noisy.")
    y, groups = ds.y.to_numpy(), ds.group.to_numpy()
    n_sugar = int(ds.inchikey.isin(pd.read_csv(SUGAR_FORMS, encoding=ENC).cyclic_inchikey).sum()) if SUGAR_FORMS.exists() else 0
    folds = make_folds(y, groups, args.folds, args.repeats, args.seed)

    def fit_majority(Xtr, ytr, gtr, Xte, seed):
        return np.full(len(Xte), ytr.mean())

    def fit_lr(Xtr, ytr, gtr, Xte, seed):
        return proba(make_lr(Xtr, ytr, gtr, seed), Xte)

    def fit_rf(Xtr, ytr, gtr, Xte, seed):
        return proba(make_rf(Xtr, ytr, gtr, seed), Xte)

    metric_rows, oof_frames, fold_rows = [], [], []
    X0 = blocks["combined"].loc[ds.inchikey]
    r_, _ = evaluate(X0, y, groups, folds, fit_majority, args.seed)
    fold_rows += [dict(model="majority", features="-", **r) for r in r_]
    rng = np.random.default_rng(args.seed)
    perms = [rng.permutation(y) for _ in range(args.permutations)]
    for name, F in blocks.items():
        X = F.loc[ds.inchikey].reset_index(drop=True)
        for model, fit in (("lr", fit_lr), ("rf", fit_rf)):
            r_, oof = evaluate(X, y, groups, folds, fit, args.seed)
            fold_rows += [dict(model=model, features=name, **r) for r in r_]
            oof_frames.append(pd.DataFrame(oof.T, columns=[f"{model}_{name}_r{i}" for i in range(oof.shape[0])]))
            print(f"  {model:4s} {name:9s} ROC-AUC {np.nanmean([r['roc_auc'] for r in r_]):.3f}", flush=True)
        null = []
        one_rep = folds[folds.repeat == 0]
        for yp in perms:                    # y-permutation null: same folds, same model, shuffled labels
            r_, _ = evaluate(X, yp, groups, one_rep, fit_lr, args.seed)
            null.append(np.nanmean([r["roc_auc"] for r in r_]))
        if null:
            metric_rows.append(dict(model="lr_permuted", features=name, n_folds=len(null),
                                    roc_auc_mean=float(np.nanmean(null)), roc_auc_sd=float(np.nanstd(null)),
                                    note=f"{len(null)} label permutations; 95th percentile "
                                         f"{float(np.nanpercentile(null, 95)):.3f}"))
    if args.automl:
        A = load_script(VENDOR / "automl_portfolio.py", "tb_automl")
        scratch = Path(tempfile.mkdtemp(prefix="tb_ag_"))
        ag_folds = folds[folds.repeat < args.automl_repeats]
        for name in args.automl_features:
            X = blocks[name].loc[ds.inchikey].reset_index(drop=True)
            k = [0]

            def fit_ag(Xtr, ytr, gtr, Xte, seed, _name=name, _k=k):
                _k[0] += 1
                path = scratch / f"{_name}_{_k[0]}"
                p, _ = A.fit_ag(Xtr, ytr, Xte, path)      # not seeded: see vendor/automl_portfolio.py
                shutil.rmtree(path, ignore_errors=True)
                return p
            r_, oof = evaluate(X, y, groups, ag_folds, fit_ag, args.seed)
            fold_rows += [dict(model="ag", features=name, **r) for r in r_]
            oof_frames.append(pd.DataFrame(oof.T, columns=[f"ag_{name}_r{i}" for i in range(oof.shape[0])]))
            print(f"  ag   {name:9s} ROC-AUC {np.nanmean([r['roc_auc'] for r in r_]):.3f}", flush=True)
        shutil.rmtree(scratch, ignore_errors=True)

    fm = pd.DataFrame(fold_rows)
    for (model, feats), g in fm.groupby(["model", "features"], sort=False):
        row = dict(model=model, features=feats, n_folds=len(g))
        for m in ("roc_auc", "pr_auc", "mcc", "balanced_accuracy"):
            row[f"{m}_mean"], row[f"{m}_sd"] = float(g[m].mean()), float(g[m].std(ddof=1))
        metric_rows.append(row)
    metrics = pd.DataFrame(metric_rows)
    order = {"majority": 0, "lr_permuted": 1, "lr": 2, "rf": 3, "ag": 4}
    metrics = metrics.sort_values(["features", "model"], key=lambda s: s.map(order) if s.name == "model" else s)

    # ---- predictions for the whole panel of the category --------------------------------
    comp = pd.read_csv(COMPOUNDS, encoding=ENC)
    pan_ids = panel.compound_id.dropna().unique()
    pred = comp[comp.compound_id.isin(pan_ids) & (comp.descriptor_eligible == "yes")
                & comp.inchikey.isin(have)][["compound_id", "inchikey", "name", "model_smiles"]].copy()
    pred = pred.merge(ds[["compound_id", "y"]], on="compound_id", how="left").rename(columns={"y": "measured_y"})
    oof_all = pd.concat(oof_frames, axis=1)
    oof_all.insert(0, "compound_id", ds.compound_id.to_numpy())
    labelled = pred.measured_y.notna()
    for name, F in blocks.items():
        X = F.loc[ds.inchikey].reset_index(drop=True)
        for model, maker in (("lr", make_lr), ("rf", make_rf)):
            col = f"p_grow_{model}_{name}"
            cols = [c for c in oof_all.columns if c.startswith(f"{model}_{name}_r")]
            mean_oof = dict(zip(oof_all.compound_id, oof_all[cols].mean(axis=1)))
            pred[col] = pred.compound_id.map(mean_oof)
            if (~labelled).any():
                final = maker(X, y, groups, args.seed)
                pred.loc[~labelled, col] = proba(final, F.loc[pred.loc[~labelled, "inchikey"]])
    pred.insert(4, "source", np.where(labelled, "out-of-fold (measured compound)", "final model (not measured)"))

    ds.to_csv(safe_path(out_dir / "dataset.csv"), index=False, encoding=ENC)
    dropped.to_csv(safe_path(out_dir / "dropped.csv"), index=False, encoding=ENC)
    folds.assign(compound_id=ds.compound_id.to_numpy()[folds.row]).drop(columns="row").to_csv(
        safe_path(out_dir / "folds.csv"), index=False, encoding=ENC)
    metrics.to_csv(safe_path(out_dir / "metrics.csv"), index=False, encoding=ENC)
    fm.to_csv(safe_path(out_dir / "metrics_per_fold.csv"), index=False, encoding=ENC)
    oof_all.to_csv(safe_path(out_dir / "oof.csv"), index=False, encoding=ENC)
    pred.to_csv(safe_path(out_dir / "predictions.csv"), index=False, encoding=ENC)

    k = int(folds.fold.max()) + 1
    lines = [f"# {args.organism} — {', '.join(cats)}", "",
             f"- Compounds modelled: **{len(ds)}** ({n1} grow / {n0} no-grow; prevalence {n1 / len(ds):.2f}), "
             f"in {ds.group.nunique()} stereo-blind structure groups.",
             f"- Wells left out: {len(dropped)} (see `dropped.csv` for each one and why).",
             f"- Validation: {args.repeats} x {k}-fold, stratified, grouped on the InChIKey skeleton; seed {args.seed}.",
             f"- Reducing sugars are described in their **{'open-chain' if args.sugar_form == 'open' else 'cyclic'}** form "
             f"({n_sugar} of the modelled compounds); the folds are the same under either setting.",
             f"- Predictions for {int((~labelled).sum())} unmeasured compounds of this category are in `predictions.csv`.",
             "", "| model | features | ROC-AUC | PR-AUC | MCC | balanced acc. |", "|---|---|---|---|---|---|"]
    for r in metrics.itertuples():
        if r.model == "lr_permuted":
            lines.append(f"| lr, labels shuffled | {r.features} | {r.roc_auc_mean:.3f} ± {r.roc_auc_sd:.3f} | | | |")
        else:
            lines.append(f"| {r.model} | {r.features} | {r.roc_auc_mean:.3f} ± {r.roc_auc_sd:.3f} | "
                         f"{r.pr_auc_mean:.3f} ± {r.pr_auc_sd:.3f} | {r.mcc_mean:.3f} ± {r.mcc_sd:.3f} | "
                         f"{r.balanced_accuracy_mean:.3f} ± {r.balanced_accuracy_sd:.3f} |")
    lines += ["", "Values are mean ± SD over outer folds (for the shuffled-label row: over permutations).",
              "A model is only informative where it clears both the majority row (ROC-AUC 0.5) and the "
              "shuffled-label row. The SD across folds is not a confidence interval.", ""]
    safe_path(out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    manifest = dict(organism=args.organism, categories=cats, n=len(ds), grow=n1, no_grow=n0,
                    folds=k, repeats=args.repeats, seed=args.seed, permutations=args.permutations,
                    automl=bool(args.automl), sugar_form=args.sugar_form, n_reducing_sugars=n_sugar)
    safe_path(out_dir / "manifest.json").write_text(json.dumps(manifest, indent=1) + "\n")
    print(metrics[["model", "features", "roc_auc_mean", "roc_auc_sd", "pr_auc_mean", "mcc_mean"]]
          .round(3).to_string(index=False))
    trace(f"Models for {args.organism} / {tag} (step 11)", "grouped-CV baselines on precomputed descriptors",
          [OUT / "organisms" / args.organism / "labels.csv", MORFEUS, RDKIT2D],
          "python template_biolog/scripts/11_model.py " + " ".join(sys.argv[1:]),
          [out_dir / "metrics.csv", out_dir / "oof.csv", out_dir / "predictions.csv", out_dir / "report.md"],
          f"{len(ds)} compounds ({n1}/{n0}); {args.repeats}x{k} grouped folds; seed {args.seed}; "
          f"{args.permutations} label permutations" + ("; AutoGluon portfolio run" if args.automl else ""))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--organism", required=True)
    ap.add_argument("--category", nargs="+", default=["Carbon"],
                    help='assay categories to model together, e.g. Carbon | Nitrogen "Nitrogen (peptide)" | Phosphorus | Sulfur')
    ap.add_argument("--folds", type=int, default=5)
    ap.add_argument("--repeats", type=int, default=5)
    ap.add_argument("--seed", type=int, default=20261125)
    ap.add_argument("--permutations", type=int, default=20)
    ap.add_argument("--sugar-form", choices=["cyclic", "open"], default="cyclic",
                    help="structure used for reducing sugars: cyclic (default, the form in water) or open "
                         "(open-chain, as in the P. putida manuscript set); results go to model_<category>_opensugars")
    ap.add_argument("--automl", action="store_true", help="also run the manuscript's AutoGluon portfolio")
    ap.add_argument("--automl-repeats", type=int, default=1)
    ap.add_argument("--automl-features", nargs="+", default=["combined"],
                    choices=["morfeus", "rdkit2d", "combined"])
    return run(ap.parse_args())


if __name__ == "__main__":
    raise SystemExit(main())
