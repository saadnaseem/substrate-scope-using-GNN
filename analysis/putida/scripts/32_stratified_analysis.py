#!/usr/bin/env python
"""Where does any advantage live? Similarity bins, chemical subgroups, activity cliffs, ceiling.

Serves: sdd/specs/032-putida-model-comparison TG-06 (FR-007 … FR-009c).

* **Similarity to training (FR-007)** -- held-out compounds binned by max ECFP4-count MinMax
  similarity to *their own* training fold (spec 029 ``ad_report.csv``; the bin can differ per
  repeat). AUROC within bin, repeat-averaged, with a class-stratified compound bootstrap CI.
* **Subgroups (FR-009a)** -- ring-containing vs acyclic (spec 029 FR-039a); the finer SMARTS
  classes are too small for a CI and are reported without one.
* **Paired deltas (FR-009b)** -- D-MPNN minus each headline baseline, per subgroup and per bin,
  paired bootstrap CI over compounds, so a concentrated advantage is distinguishable from a
  uniform one.
* **Activity cliffs (FR-008)** -- stereo-only pairs with opposite labels: AUROC on the cliff
  compounds and, more directly, the fraction of pairs in which the model ranks the positive
  member above the negative one (0.5 = cannot tell them apart; a stereo-blind model scores
  exactly 0.5 on every pair).
* **Stereo-blind ceiling (FR-009)** -- carried beside every row from spec 029 FR-014.

B = 2,000 for every CI (NFR-003), seed recorded.
Outputs: out/stratified_by_similarity.csv, out/subgroup_performance.csv, out/subgroup_deltas.csv,
out/activity_cliff_performance.csv
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import zlib

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, PRIMARY_SPLIT, write_dataframe, write_manifest  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _metrics import BOOT_SEED, N_BOOT, auroc  # noqa: E402

HEADLINE = ["dmpnn_rdkit", "dmpnn_graph", "knn_nested_best", "lr_rdkit2d", "gbm_ecfp4", "ag_rdkit2d",
            "ag_morfeus3d", "ag_combined", "source_prior_3level"]
DELTA_BASELINES = ["knn_nested_best", "lr_rdkit2d", "source_prior_3level"]
BIN_ORDER = ["[0,0.3)", "[0.3,0.5)", "[0.5,0.7)", "[0.7,1]"]


def ravg_rows(g: pd.DataFrame) -> float:
    return _ravg(g.repeat.to_numpy(), g.y_true.to_numpy(), g.y_score.to_numpy())


def _ravg(rep, y, s) -> float:
    vals = []
    for r in np.unique(rep):
        m = rep == r
        v = auroc(y[m], s[m])
        if np.isfinite(v):
            vals.append(v)
    return float(np.mean(vals)) if vals else np.nan


def _compound_rows(g: pd.DataFrame):
    codes, uniq = pd.factorize(g.inchikey)
    rows = [np.where(codes == i)[0] for i in range(len(uniq))]
    lab = g.y_true.to_numpy()[[r[0] for r in rows]]
    return rows, lab


def _boot_ids(lab, rng):
    pos, neg = np.where(lab == 1)[0], np.where(lab == 0)[0]
    if len(pos) < 2 or len(neg) < 2:
        return None
    return [np.concatenate([rng.choice(pos, len(pos)), rng.choice(neg, len(neg))]) for _ in range(N_BOOT)]


def boot_ci(g: pd.DataFrame, rng) -> tuple[float, float]:
    """Class-stratified bootstrap over compounds; each compound keeps all its repeat rows."""
    rows, lab = _compound_rows(g)
    ids = _boot_ids(lab, rng)
    if ids is None:
        return np.nan, np.nan
    rep, y, s = g.repeat.to_numpy(), g.y_true.to_numpy(), g.y_score.to_numpy()
    vals = []
    for b in ids:
        idx = np.concatenate([rows[i] for i in b])
        vals.append(_ravg(rep[idx], y[idx], s[idx]))
    return float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))


def paired_delta(ga: pd.DataFrame, gb: pd.DataFrame, rng):
    key = ["repeat", "inchikey"]
    m = ga[key + ["y_true", "y_score"]].merge(gb[key + ["y_score"]], on=key, suffixes=("_a", "_b"))
    if m.empty or m.y_true.nunique() < 2:
        return np.nan, np.nan, np.nan
    rep, y, sa, sb = m.repeat.to_numpy(), m.y_true.to_numpy(), m.y_score_a.to_numpy(), m.y_score_b.to_numpy()
    point = _ravg(rep, y, sa) - _ravg(rep, y, sb)
    rows, lab = _compound_rows(m)
    ids = _boot_ids(lab, rng)
    if ids is None:
        return point, np.nan, np.nan
    vals = []
    for b in ids:
        idx = np.concatenate([rows[i] for i in b])
        vals.append(_ravg(rep[idx], y[idx], sa[idx]) - _ravg(rep[idx], y[idx], sb[idx]))
    return point, float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))


def row_seed(model: str, variant: str, split_type: str) -> int:
    """A stable integer seed per (model, variant, split) row.

    The first fix keyed the rng on ``ord()`` of the first 24 characters of the joined string,
    which collides: a model name of 23 characters or more pushes the variant off the end, so a
    row's combined and Biolog-only draws came back identical -- the shared-resample defect the
    fix existed to remove. ``crc32`` reads the whole key, and being integer-only it is the same
    under any interpreter (unlike ``hash()``, which Python randomises per process).
    """
    return zlib.crc32(f"{model}|{variant}|{split_type}".encode()) & 0x7FFFFFFF


def stereo_relation(smiles_a: str, smiles_b: str) -> str:
    """Classify a stereo pair as ``enantiomer``, ``diastereomer`` or ``unspecified``.

    The distinction decides what a pair accuracy can mean. Scalar 3D descriptors computed in
    an achiral environment (SASA, dispersion, buried volume, xTB energies on an isolated
    molecule) are **identical for enantiomers** up to conformer-sampling noise, so a model
    using only those cannot separate an enantiomeric pair by chemistry. Diastereomers differ
    in scalar properties and can be separated in principle.

    ``unspecified`` is the third case and it matters here: PM1 lists "D,L-Malic Acid", a
    racemate whose SMILES carries no assigned configuration at that centre. Pairing it with
    D-malic acid is neither an enantiomer nor a diastereomer comparison -- the conformer
    embedder has to invent a configuration for the unassigned centre, so the pair behaves
    like enantiomer noise or like identity, not like a true diastereomer. Calling it a
    diastereomer would put a pair that cannot test configuration into the group used to argue
    that configuration is being tested.
    """
    from rdkit import Chem

    ma, mb = Chem.MolFromSmiles(smiles_a), Chem.MolFromSmiles(smiles_b)
    if ma is None or mb is None:
        return "unparsed"

    def centres(mol):
        found = Chem.FindMolChiralCenters(mol, includeUnassigned=True,
                                          useLegacyImplementation=False)
        assigned = [c for c in found if c[1] != "?"]
        return len(found), len(assigned)

    (n_a, assigned_a), (n_b, assigned_b) = centres(ma), centres(mb)
    if n_a != assigned_a or n_b != assigned_b:
        return "unspecified"          # at least one centre is left unresolved (a racemate)
    if assigned_a != assigned_b or assigned_a == 0:
        return "unspecified"          # different numbers of centres, or no configuration at all

    inverted = Chem.MolFromSmiles(smiles_a)
    flip = {Chem.ChiralType.CHI_TETRAHEDRAL_CW: Chem.ChiralType.CHI_TETRAHEDRAL_CCW,
            Chem.ChiralType.CHI_TETRAHEDRAL_CCW: Chem.ChiralType.CHI_TETRAHEDRAL_CW}
    for atom in inverted.GetAtoms():
        if atom.GetChiralTag() in flip:
            atom.SetChiralTag(flip[atom.GetChiralTag()])
    return "enantiomer" if Chem.MolToSmiles(inverted) == Chem.MolToSmiles(mb) else "diastereomer"


def main() -> int:
    oof = pd.read_csv(out_path("oof_all_models.csv.gz"))
    ad = pd.read_csv(out_path("ad_report.csv"))
    ann = pd.read_csv(out_path("annotations_putida.csv"))
    ceil = json.loads((out_path("stereo_blind_ceiling.json")).read_text())
    oof = oof.merge(ad[["variant", "split_type", "repeat", "inchikey", "sim_bin", "max_sim_ecfp4"]],
                    on=["variant", "split_type", "repeat", "inchikey"], how="left", validate="many_to_one")
    oof = oof.merge(ann[["variant", "inchikey", "subgroup_ring", "chem_class"]], on=["variant", "inchikey"], how="left")
    rng = np.random.default_rng(BOOT_SEED)
    models = sorted(set(oof.model))

    strat, subg = [], []
    for (m, v, st), g in oof.groupby(["model", "variant", "split_type"]):
        want_ci = m in HEADLINE and st == PRIMARY_SPLIT
        for grouping, col in (("similarity_bin", "sim_bin"), ("ring_containing", "subgroup_ring"), ("chem_class", "chem_class")):
            for grp, gg in g.groupby(col):
                lo, hi = boot_ci(gg, rng) if (want_ci and grouping != "chem_class") else (np.nan, np.nan)
                row = dict(model=m, variant=v, split_type=st, grouping=grouping, group=grp,
                           n_compounds=gg.inchikey.nunique(), n_predictions=len(gg),
                           prevalence=round(float(gg.y_true.mean()), 4), auroc=round(ravg_rows(gg), 4),
                           auroc_ci_low=round(lo, 4), auroc_ci_high=round(hi, 4),
                           ci_note="" if np.isfinite(lo) else ("n too small for a CI" if grouping == "chem_class" else "CI computed for headline models on the primary split only"),
                           ad_fingerprint="ECFP4 counts (2048, achiral), MinMax" if grouping == "similarity_bin" else "")
                (strat if grouping == "similarity_bin" else subg).append(row)
    print("bins/subgroups done", flush=True)

    deltas = []
    for v in ("combined", "biolog_only"):
        for base in DELTA_BASELINES:
            ga_all = oof[(oof.model == "dmpnn_rdkit") & (oof.variant == v) & (oof.split_type == PRIMARY_SPLIT)]
            gb_all = oof[(oof.model == base) & (oof.variant == v) & (oof.split_type == PRIMARY_SPLIT)]
            if ga_all.empty or gb_all.empty:
                continue
            for grouping, col in (("all", None), ("ring_containing", "subgroup_ring"), ("similarity_bin", "sim_bin")):
                groups = [("all", ga_all)] if col is None else list(ga_all.groupby(col))
                for grp, ga in groups:
                    gb = gb_all if col is None else gb_all[gb_all[col] == grp]
                    gb = gb[gb.set_index(["repeat", "inchikey"]).index.isin(ga.set_index(["repeat", "inchikey"]).index)]
                    pt, lo, hi = paired_delta(ga, gb, rng)
                    deltas.append(dict(model_a="dmpnn_rdkit", model_b=base, variant=v, split_type=PRIMARY_SPLIT,
                                       grouping=grouping, group=grp, n_compounds=ga.inchikey.nunique(),
                                       # Prevalence is over pooled predictions, so the row must
                                       # carry that denominator too: n_compounds and prevalence
                                       # are otherwise read as a fraction of each other.
                                       n_predictions=len(ga),
                                       prevalence=round(float(ga.y_true.mean()), 4), delta_auroc=round(pt, 4),
                                       ci_low=round(lo, 4), ci_high=round(hi, 4),
                                       ci_excludes_zero=bool(np.isfinite(lo) and (lo > 0 or hi < 0))))
    print("deltas done", flush=True)

    cliffs = pd.read_csv(out_path("activity_cliffs.csv"))
    lab = pd.read_csv(out_path("labels_putida.csv"))
    s2k = dict(zip(lab.smiles_canonical, lab.inchikey))
    cliffs["ik_pos"] = cliffs.smiles_positive.map(s2k)
    cliffs["ik_neg"] = cliffs.smiles_negative.map(s2k)
    cliffs["pair_class"] = [stereo_relation(a, b)
                            for a, b in zip(cliffs.smiles_positive, cliffs.smiles_negative)]
    cl = []
    for (m, v, st), g in oof.groupby(["model", "variant", "split_type"]):
        c = cliffs[cliffs.variant == v]
        iks = set(c.ik_pos) | set(c.ik_neg)
        sub = g[g.inchikey.isin(iks)]
        pair_acc, per_pair = [], []
        for r, gr in g.groupby("repeat"):
            sc = gr.set_index("inchikey").y_score
            ok = c[c.ik_pos.isin(sc.index) & c.ik_neg.isin(sc.index)]
            if len(ok):
                diff = sc.loc[ok.ik_pos].to_numpy() - sc.loc[ok.ik_neg].to_numpy()
                scored = (diff > 0) + 0.5 * (diff == 0)
                pair_acc.append(float(scored.mean()))
                per_pair.append(scored)
        # Pair accuracy on 14 pairs moves by 1/14 = 0.07 per pair, so a bare point estimate
        # invites over-reading. Resample the *pairs* (the unit of analysis), averaging over
        # repeats first so the repeats are not treated as independent observations.
        acc_lo = acc_hi = np.nan
        if per_pair:
            by_pair = np.mean(np.vstack(per_pair), axis=0)
            # One rng per (model, variant, split) row, keyed by integers only so it is the
            # same under any interpreter. Re-creating default_rng(BOOT_SEED) here gave every
            # row the identical resample, which made the rows' intervals perfectly correlated:
            # "4 of 4 Morfeus-3D rows clear 0.5" then restated one resample four times rather
            # than reporting four results. The rows still share the same 14 pairs, which no
            # seeding can change -- that bound is recorded in `pair_accuracy_shared_pairs_note`.
            rng = np.random.default_rng([BOOT_SEED, row_seed(m, v, st)])
            boot = by_pair[rng.integers(0, len(by_pair), size=(N_BOOT, len(by_pair)))].mean(axis=1)
            acc_lo, acc_hi = (round(float(x), 4) for x in np.percentile(boot, [2.5, 97.5]))
        by_class = {}
        for klass in ("enantiomer", "diastereomer", "unspecified"):
            sel = c[c.pair_class == klass]
            accs = []
            for r, gr in g.groupby("repeat"):
                sc = gr.set_index("inchikey").y_score
                ok = sel[sel.ik_pos.isin(sc.index) & sel.ik_neg.isin(sc.index)]
                if len(ok):
                    d = sc.loc[ok.ik_pos].to_numpy() - sc.loc[ok.ik_neg].to_numpy()
                    accs.append(float(((d > 0) + 0.5 * (d == 0)).mean()))
            by_class[f"pair_accuracy_{klass}"] = round(float(np.mean(accs)), 4) if accs else np.nan
            by_class[f"n_pairs_{klass}"] = int(len(sel))
        cl.append(dict(model=m, variant=v, split_type=st, n_cliff_pairs=len(c), n_cliff_compounds=len(iks),
                       **by_class,
                       auroc_on_cliff_compounds=round(ravg_rows(sub), 4) if len(sub) else np.nan,
                       pair_ranking_accuracy=round(float(np.mean(pair_acc)), 4) if pair_acc else np.nan,
                       pair_accuracy_ci_low=acc_lo, pair_accuracy_ci_high=acc_hi,
                       pair_accuracy_n_boot=N_BOOT, pair_accuracy_boot_seed=BOOT_SEED,
                       pair_accuracy_boot_seed_scheme="per row: [BOOT_SEED, crc32(model|variant|split)]",
                       pair_accuracy_shared_pairs_note=(
                           "every row in this table is computed on the same stereo pairs, so rows "
                           "are not independent evidence: counting how many clear 0.5 counts "
                           "restatements of one small pair set, not separate findings"),
                       stereo_blind_ceiling_auroc=ceil[v]["ceiling_auroc"],
                       stereo_blind_ceiling_accuracy=ceil[v]["ceiling_accuracy"],
                       note="pair accuracy 0.5 = positive and negative stereoisomer not distinguished"))
    paths = {"stratified": write_dataframe(pd.DataFrame(strat), out_path("stratified_by_similarity.csv")),
             "subgroup": write_dataframe(pd.DataFrame(subg), out_path("subgroup_performance.csv")),
             "deltas": write_dataframe(pd.DataFrame(deltas), out_path("subgroup_deltas.csv")),
             "cliff_pairs": write_dataframe(cliffs, out_path("activity_cliffs_classified.csv")),
             "cliffs": write_dataframe(pd.DataFrame(cl), out_path("activity_cliff_performance.csv"))}
    write_manifest("32_stratified_analysis",                    # Every file this script reads. The stereochemistry section of RESULTS.md
                   # and activity_cliffs_classified.csv rest on the last four, so leaving them
                   # unhashed means a stale input there is invisible.
                   inputs={"oof_all": out_path("oof_all_models.csv.gz"),
                           "ad": out_path("ad_report.csv"),
                           "annotations": out_path("annotations_putida.csv"),
                           "stereo_ceiling": out_path("stereo_blind_ceiling.json"),
                           "activity_cliffs": out_path("activity_cliffs.csv"),
                           "labels": out_path("labels_putida.csv")},
                   outputs=paths, params=dict(n_boot=N_BOOT, seed=BOOT_SEED, headline=HEADLINE))
    print(pd.DataFrame(deltas).to_string(index=False) if deltas else "no D-MPNN yet")
    print(pd.DataFrame(cl)[lambda d: d.split_type == PRIMARY_SPLIT].to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
