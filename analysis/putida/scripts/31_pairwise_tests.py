#!/usr/bin/env python
"""Paired model comparisons on shared out-of-fold predictions.

Serves: sdd/specs/032-putida-model-comparison TG-03 … TG-05 (FR-010 … FR-016; NFR-003).

For every comparison A vs B on the same variant and split type:

* **Primary statistic (FR-010):** paired, class-stratified bootstrap over compounds of the
  difference in repeat-averaged AUROC, B = 2,000, seed recorded, **BCa** interval (bias from the
  bootstrap distribution, acceleration from the leave-one-compound-out jackknife).
* **Nadeau–Bengio corrected resampled t-test (FR-011)** over the 25 (repeat, fold) test-fold
  AUROC differences: variance x (1/J + n_test/n_train), J - 1 df. The naive paired t-test across
  folds is not computed. At 5x5 the correction inflates the SE by sqrt(1 + J n_test/n_train)
  ~= 2.7 (~3.7 at 10x5), so **few comparisons are expected to reach significance at this n**
  (FR-012).
* **DeLong (FR-013)** on repeat 0's pooled OOF only -- a single fixed split -- labelled
  "sensitivity check". Never per fold, never averaged.
* **McNemar (FR-014)** on repeat 0 at the 0.5 threshold, exact binomial -- labelled descriptive.
* **Benjamini–Hochberg (FR-015)** across the whole comparison grid, applied separately to the
  bootstrap and Nadeau–Bengio p-values; corrected and uncorrected values reported together.

The pre-registered primary comparison (plan.md §1, ADR-022) is marked; its decision rule is
applied mechanically in ``out/primary_verdict.json``:
upheld   -- the 95% BCa CI of AUROC(D-MPNN) - AUROC(kNN) excludes 0 in the D-MPNN's favour;
weakened -- the CI contains 0 but the point estimate favours the D-MPNN;
withdrawn-- the baseline's point estimate equals or exceeds the D-MPNN's.

Outputs: out/pairwise_tests.csv, out/primary_verdict.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, PRIMARY_SPLIT, SPLIT_TYPES, VARIANTS, write_dataframe, write_manifest, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _metrics import BOOT_SEED, N_BOOT, auroc, stratified_bootstrap_indices  # noqa: E402

PRIMARY = ("dmpnn_rdkit", "knn_nested_best", "combined", PRIMARY_SPLIT)
#: The AutoML arm of plan.md §1 ("D-MPNN vs AutoML"): nested, rung chosen per outer fold on
#: AutoGluon's inner score (defined in 13_automl_ladder.NESTED_ARM).
NESTED_ARM = "ag_nested_best"


def matrices(oof: pd.DataFrame, a: str, b: str, v: str, st: str):
    ga = oof[(oof.model == a) & (oof.variant == v) & (oof.split_type == st)]
    gb = oof[(oof.model == b) & (oof.variant == v) & (oof.split_type == st)]
    if ga.empty or gb.empty:
        return None
    pa = ga.pivot_table(index="inchikey", columns="repeat", values="y_score")
    pb = gb.pivot_table(index="inchikey", columns="repeat", values="y_score")
    common = pa.index.intersection(pb.index)
    reps = sorted(set(pa.columns) & set(pb.columns))
    if len(reps) < 5 or pa.loc[common, reps].isna().any().any() or pb.loc[common, reps].isna().any().any():
        return None
    y = ga.groupby("inchikey").y_true.first().reindex(common).to_numpy()
    return common, y, pa.loc[common, reps].to_numpy(), pb.loc[common, reps].to_numpy(), ga, gb


def ravg(y, S):
    return float(np.mean([auroc(y, S[:, r]) for r in range(S.shape[1])]))


def bca(y, A, B):
    point = ravg(y, A) - ravg(y, B)
    boots = np.array([ravg(y[i], A[i]) - ravg(y[i], B[i]) for i in stratified_bootstrap_indices(y, N_BOOT, BOOT_SEED)])
    prop = np.clip((boots < point).mean(), 1e-6, 1 - 1e-6)
    z0 = stats.norm.ppf(prop)
    n = len(y)
    jack = np.array([ravg(np.delete(y, i), np.delete(A, i, 0)) - ravg(np.delete(y, i), np.delete(B, i, 0)) for i in range(n)])
    jm = jack.mean()
    acc = ((jm - jack) ** 3).sum() / (6 * (((jm - jack) ** 2).sum()) ** 1.5 + 1e-300)
    lo_hi = []
    for alpha in (0.025, 0.975):
        z = stats.norm.ppf(alpha)
        q = stats.norm.cdf(z0 + (z0 + z) / (1 - acc * (z0 + z)))
        lo_hi.append(float(np.percentile(boots, 100 * q)))
    # (k + 1) / (B + 1), not k / B: with B resamples the procedure cannot resolve a p-value
    # below 1/(B+1), and storing an exact 0.0 both overstates the resolution and feeds a
    # false zero into the Benjamini-Hochberg adjustment (Davison & Hinkley 1997 §4.2).
    one_sided = min(((boots <= 0).sum() + 1) / (len(boots) + 1),
                    ((boots >= 0).sum() + 1) / (len(boots) + 1))
    p = float(min(1.0, 2 * one_sided))
    return point, lo_hi[0], lo_hi[1], p, float(z0), float(acc), boots


def nadeau_bengio(ga, gb):
    rows = []
    for (r, k), xa in ga.groupby(["repeat", "fold"]):
        xb = gb[(gb.repeat == r) & (gb.fold == k)].set_index("inchikey").reindex(xa.inchikey)
        if xb.y_score.isna().any() or len(set(xa.y_true)) < 2:
            continue
        n_te = len(xa)
        n_tr = ga[ga.repeat == r].inchikey.nunique() - n_te
        rows.append((auroc(xa.y_true.to_numpy(), xa.y_score.to_numpy()) - auroc(xa.y_true.to_numpy(), xb.y_score.to_numpy()),
                     n_te, n_tr))
    if len(rows) < 3:
        return dict(nb_t=np.nan, nb_p=np.nan, nb_mean_fold_diff=np.nan, nb_J=len(rows), nb_se_inflation=np.nan)
    d = np.array([x[0] for x in rows])
    J = len(d)
    ratio = np.mean([x[1] / x[2] for x in rows])
    var = (1 / J + ratio) * d.var(ddof=1)
    t = d.mean() / np.sqrt(var) if var > 0 else np.nan
    p = 2 * stats.t.sf(abs(t), J - 1) if np.isfinite(t) else np.nan
    return dict(nb_t=round(float(t), 4), nb_p=float(p), nb_mean_fold_diff=round(float(d.mean()), 4), nb_J=J,
                nb_se_inflation=round(float(np.sqrt(1 + J * ratio)), 3))


def delong(y, a, b):
    """Paired DeLong test for two correlated AUROCs (single fixed split)."""
    pos, neg = y == 1, y == 0

    def v(s):
        sp, sn = s[pos], s[neg]
        cmp = (sp[:, None] > sn[None, :]) + 0.5 * (sp[:, None] == sn[None, :])
        return cmp.mean(axis=1), cmp.mean(axis=0), cmp.mean()
    v10a, v01a, A = v(a)
    v10b, v01b, Bv = v(b)
    s10 = np.cov(np.vstack([v10a, v10b]))
    s01 = np.cov(np.vstack([v01a, v01b]))
    S = s10 / pos.sum() + s01 / neg.sum()
    var = S[0, 0] + S[1, 1] - 2 * S[0, 1]
    z = (A - Bv) / np.sqrt(var) if var > 0 else np.nan
    return float(A - Bv), float(2 * stats.norm.sf(abs(z))) if np.isfinite(z) else np.nan


def mcnemar(y, a, b, thr=0.5):
    ca, cb = (a >= thr) == y, (b >= thr) == y
    n01, n10 = int((ca & ~cb).sum()), int((~ca & cb).sum())
    p = stats.binomtest(n01, n01 + n10, 0.5).pvalue if n01 + n10 else 1.0
    return n01, n10, float(p)


def bh(p):
    p = np.asarray(p, dtype=float)
    out = np.full_like(p, np.nan)
    ok = np.isfinite(p)
    q = p[ok]
    order = np.argsort(q)
    m = len(q)
    adj = q[order] * m / np.arange(1, m + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    res = np.empty(m)
    res[order] = np.minimum(adj, 1)
    out[ok] = res
    return out


class UnclassifiedComparison(RuntimeError):
    """A comparison in the grid has no recorded pre-registration status."""


#: `plan.md` §1 pre-registers one primary comparison and names its secondaries: "D-MPNN vs
#: AutoML; AutoML vs Tanimoto; every model vs the evidence-source prior; subgroup and
#: similarity-bin differences (FR-009a/b)". This maps each grid pair to that record.
#:
#: Keyed on the **model pair**, not on the question text. An earlier version keyed on the free
#: text and one key was reworded, so the lookup missed and the comparison silently inherited
#: the default "pre-registered secondary" -- the artefact then claimed a pre-registration that
#: never happened. The default is gone too: an unlisted pair raises.
#:
#: `lr_rdkit2d` and `gbm_ecfp4` are **not** "AutoML". They are a feature-matched logistic rung
#: and a fixed-configuration LightGBM, neither named in §1, so their comparisons are post hoc
#: even though they are useful. Reading "AutoML" to cover them would be the kind of after-the-
#: fact widening the pre-registration exists to prevent.
PREREG_SECONDARY = {
    ("dmpnn_rdkit", "knn_nested_best"),        # the primary pair; secondary off the primary cell
    ("dmpnn_rdkit", "__best_desc__"),          # "D-MPNN vs AutoML"
    ("__best_desc__", "knn_nested_best"),      # "AutoML vs Tanimoto"
    ("dmpnn_rdkit", "source_prior_3level"),    # "every model vs the evidence-source prior"
    ("knn_nested_best", "source_prior_3level"),
    ("__best_desc__", "source_prior_3level"),
}
POST_HOC = {
    ("dmpnn_rdkit", "lr_rdkit2d"): "feature-matched logistic rung is not named in plan.md §1",
    ("dmpnn_rdkit", "dmpnn_graph"): "ablation of the D-MPNN's own features, run after the result",
    ("ag_combined", "ag_rdkit2d"): "what 3D adds; not named in plan.md §1",
    ("ag_morfeus3d", "ag_morfeus3d_neutral"): "protonation ablation; not named in plan.md §1",
    ("ag_morfeus3d", "ag_morfeus3d_minconf"): "conformer ablation; not named in plan.md §1",
    ("gbm_ecfp4", "knn_nested_best"): "LightGBM-ECFP4 is not AutoML; not named in plan.md §1",
}


def prereg_status(a: str, b: str, best_desc: str, is_primary: bool) -> str:
    """Pre-registration status of one comparison, for the machine-readable table.

    Raises rather than guessing: a comparison whose status nobody recorded must stop the run,
    because the alternative is an artefact that asserts a pre-registration on a default.
    """
    if is_primary:
        return "PRIMARY (pre-registered)"
    key = tuple("__best_desc__" if m == best_desc else m for m in (a, b))
    if key in PREREG_SECONDARY:
        return "pre-registered secondary"
    if (a, b) in POST_HOC:
        return "post hoc"
    raise UnclassifiedComparison(
        f"comparison {a} vs {b} has no pre-registration status. Add it to PREREG_SECONDARY "
        "(citing the clause of plan.md §1 that covers it) or to POST_HOC with the reason.")


def unused_post_hoc_keys(models: set[str], best_desc: str) -> list[tuple]:
    """POST_HOC entries that match no pair the grid can emit (a dead key is a silent bug)."""
    emitted = {(a, b) for a, b, _ in comparison_grid(models, best_desc)}
    return sorted(k for k in POST_HOC if k not in emitted)


def comparison_grid(models: set[str], best_desc: str) -> list[tuple]:
    pairs = [("dmpnn_rdkit", "knn_nested_best", "D-MPNN vs similarity floor"),
             ("dmpnn_rdkit", best_desc, "D-MPNN vs AutoML (nested arm)"),
             (best_desc, "knn_nested_best", "AutoML (nested arm) vs similarity floor"),
             ("dmpnn_rdkit", "lr_rdkit2d", "D-MPNN vs feature-matched logistic baseline"),
             ("dmpnn_rdkit", "dmpnn_graph", "RDKit features' contribution to the D-MPNN"),
             ("dmpnn_rdkit", "source_prior_3level", "D-MPNN vs no-molecule comparator"),
             ("knn_nested_best", "source_prior_3level", "similarity floor vs no-molecule comparator"),
             (best_desc, "source_prior_3level", "AutoML (nested arm) vs no-molecule comparator"),
             ("ag_combined", "ag_rdkit2d", "what 3D adds over a matched 2D budget"),
             ("ag_morfeus3d", "ag_morfeus3d_neutral", "protonation correction (pH 7 vs neutral)"),
             ("ag_morfeus3d", "ag_morfeus3d_minconf", "Boltzmann ensemble vs lowest conformer"),
             ("gbm_ecfp4", "knn_nested_best", "learned fingerprint model vs similarity floor")]
    return [(a, b, why) for a, b, why in pairs if a in models and b in models and a != b]


class PrimaryComparisonMissing(RuntimeError):
    """The pre-registered primary comparison could not be computed.

    ``comparison_grid`` drops any pair whose model is absent, which is right for secondary
    comparisons and fatal for the primary: on 2026-10-12 the unified table was built before the
    D-MPNN harness finished, the primary was dropped silently, and ``primary_verdict.json`` was
    written as ``{}``. A pre-registered test that did not run must fail loudly, never quietly.
    """


def require_primary_models(models: set[str]) -> None:
    missing = [m for m in PRIMARY[:2] if m not in models]
    if missing:
        raise PrimaryComparisonMissing(
            f"pre-registered primary model(s) {missing} absent from oof_all_models.csv.gz. "
            "The unified table is stale: re-run 30_unify_metrics.py after specs 030 and 031 finish.")


def decide_primary(res: pd.DataFrame, best_desc: str, met: pd.DataFrame) -> dict:
    """Apply the pre-registered decision rule (plan.md §1, ADR-022) to the primary row.

    ``met`` carries the no-molecule evidence-source prior for the same cell. It is written
    into the verdict because the primary runs on the ``combined`` table, where a comparator
    that sees no molecule is itself strong (ADR-023): a reader who opens only this file would
    otherwise take the headline AUROC at face value.
    """
    prim = res[res.role.str.startswith("PRIMARY")]
    if len(prim) != 1:
        raise PrimaryComparisonMissing(
            f"expected exactly one pre-registered primary row, found {len(prim)}: {PRIMARY}")
    r = prim.iloc[0]
    if r.delta_ci_low_bca > 0:
        word = "upheld"
    elif r.delta_auroc > 0:
        word = "weakened"
    else:
        word = "withdrawn"
    return dict(verdict=word, comparison="AUROC(dmpnn_rdkit) - AUROC(knn_nested_best)", variant="combined",
                split_type=PRIMARY_SPLIT, n=int(r.n), prevalence=float(r.prevalence),
                auroc_dmpnn=float(r.auroc_a), auroc_knn=float(r.auroc_b), delta=float(r.delta_auroc),
                ci95_bca=[float(r.delta_ci_low_bca), float(r.delta_ci_high_bca)], bootstrap_p=float(r.bootstrap_p),
                nadeau_bengio_p=float(r.nb_p), nadeau_bengio_t=float(r.nb_t),
                decision_rule="upheld if BCa CI excludes 0 in D-MPNN favour; weakened if CI contains 0 but point favours D-MPNN; withdrawn if baseline >= D-MPNN",
                pre_registered="sdd/specs/032-putida-model-comparison/plan.md §1 (ADR-022)",
                best_descriptor_rung=best_desc, **_confound_fields(met))


class ConfoundComparatorMissing(RuntimeError):
    """Raised when the primary cell has no no-molecule comparator to report beside it."""


def _confound_fields(met: pd.DataFrame | None) -> dict:
    """The evidence-source prior for the primary cell, and whether the D-MPNN clears it.

    Aborts rather than returning ``{}`` when a row is missing. Dropping the field silently is
    the same defect as the empty ``primary_verdict.json`` this spec was reopened to fix: the
    verdict would still look complete while quietly losing the one field that says the
    headline number is confounded.
    """
    if met is None:
        raise ConfoundComparatorMissing(
            "decide_primary was called without the metrics table, so the no-molecule "
            "comparator cannot be recorded beside the verdict (ADR-023).")
    sel = met[(met.variant == "combined") & (met.split_type == PRIMARY_SPLIT)].set_index("model")
    missing = [m for m in ("dmpnn_rdkit", "source_prior_3level") if m not in sel.index]
    if missing:
        raise ConfoundComparatorMissing(
            f"{missing} absent from metrics_all_models.csv for combined/{PRIMARY_SPLIT}; the "
            "verdict cannot state whether the primary table is confounded. Re-run "
            "30_unify_metrics.py after specs 030 and 031 finish.")
    dm, pr = sel.loc["dmpnn_rdkit"], sel.loc["source_prior_3level"]
    return dict(
        confounded=bool(dm.confounded),
        source_prior_auroc=float(pr.auroc),
        source_prior_ci95=[float(pr.auroc_ci_low), float(pr.auroc_ci_high)],
        confound_note=("the primary table is `combined`, where a comparator with no molecular input "
                       "(evidence source only) reaches the AUROC above; the D-MPNN point estimate "
                       + ("lies inside" if bool(dm.confounded) else "lies outside")
                       + f" its 95% CI. The Biolog-only rows in {out_path('pairwise_tests.csv').name} are the "
                         "de-confounded reading (ADR-016, ADR-023)."),
    )


def main() -> int:
    oof = pd.read_csv(out_path("oof_all_models.csv.gz"))
    require_primary_models(set(oof.model))
    met = pd.read_csv(out_path("metrics_all_models.csv"))
    # The AutoML arm is fixed in advance as the nested arm (13_automl_ladder.NESTED_ARM), whose
    # rung is chosen per outer fold on inner scores. Nothing here reads outer AUROC to pick it.
    best_desc = NESTED_ARM if NESTED_ARM in set(oof.model) else "none"
    rows = []
    for a, b, why in comparison_grid(set(oof.model), best_desc):
        for v in VARIANTS:
            for st in SPLIT_TYPES:
                mats = matrices(oof, a, b, v, st)
                if mats is None:
                    continue
                ids, y, A, B, ga, gb = mats
                point, lo, hi, p, z0, acc, _ = bca(y, A, B)
                nb = nadeau_bengio(ga, gb)
                dd, dp = delong(y, A[:, 0], B[:, 0])
                n01, n10, mp = mcnemar(y, A[:, 0], B[:, 0])
                rows.append(dict(
                    model_a=a, model_b=b, question=why, variant=v, split_type=st, n=len(y),
                    prevalence=round(float(y.mean()), 4),
                    role="PRIMARY (pre-registered)" if (a, b, v, st) == PRIMARY else "secondary",
                    prereg_status=prereg_status(a, b, best_desc, (a, b, v, st) == PRIMARY),
                    # Empty: the AutoML arm is nested (rung chosen on inner scores), so no
                    # row carries an outer-fold selection. 34_write_reports flags any row
                    # whose note is non-empty as optimistic.
                    selection_note="",
                    auroc_a=round(ravg(y, A), 4), auroc_b=round(ravg(y, B), 4),
                    delta_auroc=round(point, 4), delta_ci_low_bca=round(lo, 4), delta_ci_high_bca=round(hi, 4),
                    bootstrap_p=p, bca_z0=round(z0, 4), bca_acceleration=round(acc, 5), n_boot=N_BOOT, boot_seed=BOOT_SEED,
                    **nb,
                    delong_delta_r0=round(dd, 4), delong_p_r0=dp, delong_label="sensitivity check: single fixed split (repeat 0)",
                    mcnemar_a_right_b_wrong=n01, mcnemar_b_right_a_wrong=n10, mcnemar_p_r0=mp,
                    mcnemar_label="descriptive: repeat 0, threshold 0.5"))
    res = pd.DataFrame(rows)
    res["bootstrap_p_bh"] = bh(res.bootstrap_p)
    res["nb_p_bh"] = bh(res.nb_p)
    res["n_comparisons_in_grid"] = len(res)

    verdict = decide_primary(res, best_desc, met)
    paths = {"pairwise": write_dataframe(res, out_path("pairwise_tests.csv")),
             "verdict": write_text(out_path("primary_verdict.json"), json.dumps(verdict, indent=2) + "\n")}
    write_manifest("31_pairwise_tests",
                   # metrics_all_models is read for the confound fields of primary_verdict.json,
                   # so it is an input of this step and must be hashed as one.
                   inputs={"oof_all": out_path("oof_all_models.csv.gz"),
                           "metrics_all": out_path("metrics_all_models.csv")}, outputs=paths,
                   params=dict(n_boot=N_BOOT, seed=BOOT_SEED, primary=PRIMARY))
    cols = ["model_a", "model_b", "variant", "split_type", "role", "prereg_status",
            "selection_note", "auroc_a", "auroc_b", "delta_auroc",
            "delta_ci_low_bca", "delta_ci_high_bca", "bootstrap_p", "bootstrap_p_bh", "nb_p", "nb_p_bh"]
    print(res[res.split_type == PRIMARY_SPLIT][cols].to_string(index=False))
    print(json.dumps(verdict, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
