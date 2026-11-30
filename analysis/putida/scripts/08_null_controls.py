#!/usr/bin/env python
"""Honesty controls for the similarity floor.

Serves: sdd/specs/029-putida-tanimoto-chemspace TG-08 (FR-041 … FR-043, NFR-006; CK-32 … CK-34).

1. Label-permutation null (FR-041): labels shuffled, then the **whole** nested kNN pipeline --
   inner-fold selection of fingerprint, chirality and k, outer-fold scoring -- re-run inside
   each of N_LABEL_SHUFFLES shuffles, on the primary split (repeat 0 folds).
2. Within-class feature permutation (FR-042): a **modified, fit-point-only version** of Ojala &
   Garriga (2010)'s test 2 (ADR-035). Test 2 permutes every row within class before CV; that is
   the construction ADR-030 withdrew, because a held-out row's features then carry its class.
   Here, within each outer fold, each fingerprint column is permuted among **training** compounds of the same class,
   using training labels only, leaving held-out rows untouched; the similarity matrix is
   rebuilt per fold and the pipeline re-run. It preserves each feature's class-conditional
   distribution while destroying feature dependencies, so it asks whether the classifier uses
   joint structure rather than single-feature/label association -- a question the plain label
   permutation, which rejects even for weak class structure, cannot answer. **Caveat:** the
   permuted training rows are scored against held-out rows that keep their real features, and
   that train/test mismatch can lower the null AUROC on its own, so the test leans towards
   "observed exceeds null". A rejection is read with that caveat; a non-rejection is not
   weakened by it.
3. Random-fingerprint negative control (FR-043): every compound receives a random count vector
   drawn independently of its structure (same global density); the pipeline is run on the
   committed folds, all 5 repeats. Its AUROC 95% CI must contain 0.5; **if it does not, this
   script exits non-zero**, because a control that performs is evidence of a leak.

Outputs (current versions, ADR-034): out/permutation_null.csv, out/within_class_null.v2.csv
(fold-correct, ADR-030's fix), out/scrambled_control.csv, out/null_controls_summary.v2.json,
out/manifest_08_null_controls.v2.json. Paths are resolved through ``out_path`` from
``artefact_versions.json``, so a later version bump changes the file names without code edits.

The first within-class implementation permuted over the whole dataset with the full label
vector and leaked labels into the test fold (ADR-030). ADR-030 kept it behind
``--leaky-within-class-null`` for audit until the fix landed; the fix has landed, so that path
is deleted (ADR-035). ``git show 69b1df0:analysis/putida/scripts/08_null_controls.py`` recovers
it for anyone who wants to reproduce the defect.
"""

from __future__ import annotations

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, PRIMARY_SPLIT, VARIANTS, fold_columns, load_splits, write_dataframe, write_manifest, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _knn import nested_best_oof, nested_best_oof_per_fold  # noqa: E402
from _metrics import auroc, summarise  # noqa: E402

N_LABEL_SHUFFLES = 1000
N_WITHIN_CLASS = 200
SEED = 20261011
INNER_SEED = 7001
PANEL_ORDER = ["ecfp4", "ecfp6", "fcfp4", "rdkit_path", "atom_pair", "torsion", "avalon", "maccs"]
CANDIDATES = [f"{fp}__{c}" for fp in PANEL_ORDER for c in ("achiral", "chiral")]
WORKERS = 8

#: Whether the default run includes the fold-correct within-class null (FR-042, ADR-035).
#: Tests assert the committed summary against this, not against the source text.
RUN_FOLD_CORRECT = True

_STATE: dict = {}

# Stable integer codes for the two points at which a permutation is drawn
# (see ``within_class_seed_key``).
SITE = {"inner": 0, "outer": 1}


def minmax(X: np.ndarray) -> np.ndarray:
    X = X.astype(np.float32)
    mn = np.minimum(X[:, None, :], X[None, :, :]).sum(-1)
    mx = np.maximum(X[:, None, :], X[None, :, :]).sum(-1)
    with np.errstate(invalid="ignore", divide="ignore"):
        return np.where(mx > 0, mn / mx, 0.0)


def _init(state):
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    _STATE.update(state)


def _label_job(i: int) -> float:
    s = _STATE
    yp = np.random.default_rng(SEED + i).permutation(s["y"])
    sc = nested_best_oof(s["sims"], yp, s["folds"], s["groups"], INNER_SEED, CANDIDATES)
    return auroc(yp, sc)


def within_class_seed_key(shuffle: int, tag) -> list[int]:
    """The RNG key for one permutation draw: integers only, by construction.

    An earlier version ran the tag's strings through ``hash()``. Python randomises string
    hashing per interpreter unless ``PYTHONHASHSEED`` is set, and nothing here sets it, so
    every run -- and every worker process inside a run -- drew a different stream. The null
    could not be regenerated and no manifest hash could reproduce. Returning a list of plain
    integers makes that failure impossible rather than merely fixed, and lets a test assert it
    across processes.
    """
    return [SEED, 20_000, int(shuffle), SITE[tag[0]], *(int(t) for t in tag[1:])]


def permute_within_class_training_only(X: np.ndarray, y: np.ndarray, tr: np.ndarray,
                                       rng: np.random.Generator) -> np.ndarray:
    """Permute each feature column within class, among training rows only.

    Returns a copy in which every row outside ``tr`` is **bit-identical to its input**. That
    is the whole correctness condition: the defective version (ADR-030) permuted over all
    rows, so a held-out compound's features were shuffled among its own class and carried
    that class's identity into the test fold, which is why its null sat above the real model.

    Within the training rows, each column is permuted independently inside each class, so
    every feature keeps its class-conditional distribution exactly while the dependencies
    between features are destroyed -- the property Ojala & Garriga (2010)'s test 2 relies on,
    applied to the fitted rows only (see the module docstring for what that changes).
    """
    Z = X.copy()
    for g in (0, 1):
        idx = tr[y[tr] == g]
        if idx.size < 2:
            continue
        for j in np.where(Z[idx].any(axis=0))[0]:
            Z[idx, j] = Z[rng.permutation(idx), j]
    return Z


def _within_fold_job(i: int) -> float:
    """Within-class feature permutation that may only use **training-fold** labels (FR-042).

    This is the fix ADR-030 specified. The defective version (deleted, ADR-035) permuted each
    feature column within class across the whole dataset, so a held-out compound's features
    were shuffled among its own class and carried that class's identity into the test fold;
    its scores were not out-of-sample, and its null sat above the real model.

    Here the permutation is rebuilt at **every point where rows are fitted** -- once per
    inner split and once per outer fold -- and touches only the rows being fitted on, using
    only their labels. An outer test row and an inner-validation row alike keep their own
    features exactly, so nothing about their class can reach them through the permutation.
    Rebuilding per inner split matters because the inner AUROC chooses fingerprint, chirality
    and k: a permutation shared across the whole outer training fold would leak into that
    choice, which is the original defect displaced one level down rather than removed.
    The similarity matrices are recomputed at each of those points, which is what
    ``nested_best_oof_per_fold`` and ``inner_select_rebuilt`` are for.

    What the control then asks follows Ojala & Garriga (2010)'s test 2 in a modified form: with
    each feature's class-conditional distribution preserved among the fitted rows but the
    dependencies between features destroyed, can the classifier still separate the classes?
    Unlike test 2, held-out rows are not permuted, so the null can sit lower than test 2's
    would (the caveat in the module docstring).
    """
    s = _STATE
    y, folds, groups = s["y"], s["folds"], s["groups"]

    def make_sims(fit_idx: np.ndarray, tag) -> dict:
        # Permute among the rows that may be fitted on at this point, and only those. Called
        # once per inner split and once per outer fold, so neither an inner-validation row
        # nor an outer test row is ever shuffled using its own label.
        rng = np.random.default_rng(within_class_seed_key(i, tag))
        return {c: minmax(permute_within_class_training_only(s["X"][c], y, fit_idx, rng))
                for c in CANDIDATES}

    sc = nested_best_oof_per_fold(make_sims, y, folds, groups, INNER_SEED, CANDIDATES)
    return auroc(y, sc)


def _within_fold_reading(observed: float, wnull: np.ndarray) -> str:
    """Interpret the fold-correct within-class control as the test it now is."""
    p = float((1 + (wnull >= observed).sum()) / (len(wnull) + 1))
    if p < 0.05:
        return (f"observed AUROC {observed:.4f} exceeds the within-class null (mean "
                f"{wnull.mean():.4f}, p {p:.4f}): the kNN exploits joint fingerprint structure "
                f"beyond per-feature class-conditional frequencies (modified, fit-point-only "
                f"version of Ojala & Garriga 2010 test 2; the train/test mismatch it creates can "
                f"lower the null, so this rejection carries that caveat)")
    return (f"observed AUROC {observed:.4f} lies inside the within-class null distribution "
            f"(mean {wnull.mean():.4f}, p {p:.4f}): on this data the pipeline's advantage is "
            f"not distinguishable from what per-feature class-conditional frequencies alone "
            f"would give")


def main() -> int:
    fp = np.load(out_path("fingerprints.npz"), allow_pickle=True)
    simz = np.load(out_path("similarity_minmax.npz"), allow_pickle=True)
    uidx = {k: i for i, k in enumerate(fp["inchikey"])}
    label_rows, within_rows, scr_rows, summary = [], [], [], {}
    for variant in VARIANTS:
        sp = load_splits(variant, PRIMARY_SPLIT)
        idx = np.array([uidx[k] for k in sp.inchikey])
        y = sp.activity.to_numpy()
        groups = sp.structure_key_flat.to_numpy()
        folds = sp["fold_r0"].to_numpy()
        sims = {c: simz[c][np.ix_(idx, idx)] for c in CANDIDATES}
        X = {c: fp[c][idx] for c in CANDIDATES}
        observed = auroc(y, nested_best_oof(sims, y, folds, groups, INNER_SEED, CANDIDATES))
        state = dict(y=y, groups=groups, folds=folds, sims=sims, X=X)

        with ProcessPoolExecutor(WORKERS, initializer=_init, initargs=(state,)) as ex:
            null = np.array(list(ex.map(_label_job, range(N_LABEL_SHUFFLES), chunksize=10)))
        print(f"{variant}: label null done", flush=True)
        # The within-class control (FR-042): training-fold rows and labels only, held-out
        # features untouched (ADR-030's specified fix, ADR-035).
        if not RUN_FOLD_CORRECT:
            raise SystemExit("RUN_FOLD_CORRECT is False: re-enabling a withdrawn control state "
                             "needs its own ADR (ADR-035 made the fold-correct run the default)")
        with ProcessPoolExecutor(WORKERS, initializer=_init, initargs=(state,)) as ex:
            wnull = np.array(list(ex.map(_within_fold_job, range(N_WITHIN_CLASS), chunksize=2)))
        print(f"{variant}: within-class null done (fold-correct, FR-042)", flush=True)

        label_rows.append(pd.DataFrame(dict(variant=variant, shuffle=range(N_LABEL_SHUFFLES), null_auroc=null)))
        within_rows.append(pd.DataFrame(dict(variant=variant, shuffle=range(N_WITHIN_CLASS),
                                             null_auroc=wnull, permutation="fold_correct")))

        # random-fingerprint control on the committed folds, all repeats
        rng = np.random.default_rng(SEED + 99)
        density = float((X["ecfp4__achiral"] > 0).mean())
        rsims = {}
        for c in CANDIDATES:
            R = rng.poisson(1.0, size=X[c].shape) * (rng.random(X[c].shape) < density)
            rsims[c] = minmax(R)
        S = np.column_stack([nested_best_oof(rsims, y, sp[col].to_numpy(), groups, INNER_SEED, CANDIDATES)
                             for col in fold_columns()])
        res = summarise(y, S)
        scr_rows.append(dict(variant=variant, control="random_fingerprint", split_type=PRIMARY_SPLIT,
                             auroc=res["auroc"], auroc_ci_low=res["auroc_ci_low"], auroc_ci_high=res["auroc_ci_high"],
                             ci_contains_chance=res["auroc_ci_low"] <= 0.5 <= res["auroc_ci_high"],
                             density=round(density, 4)))
        summary[variant] = dict(
            split_type=PRIMARY_SPLIT, repeat_used="fold_r0", model="knn_nested_best",
            observed_auroc_r0=round(observed, 4),
            label_null=dict(n_shuffles=N_LABEL_SHUFFLES, mean=round(float(null.mean()), 4),
                            sd=round(float(null.std(ddof=1)), 4), q95=round(float(np.percentile(null, 95)), 4),
                            q99=round(float(np.percentile(null, 99)), 4),
                            p=float((1 + (null >= observed).sum()) / (N_LABEL_SHUFFLES + 1))),
            within_class_null=(
                dict(construction="fit-point-correct: the within-class permutation is rebuilt "
                                  "at every point where rows are fitted (each inner split and "
                                  "each outer fold) and touches only the rows being fitted on, "
                                  "using only their labels; outer test rows and inner-validation "
                                  "rows keep their own features (ADR-030's specified fix). A "
                                  "modified, fit-point-only version of Ojala & Garriga (2010) "
                                  "test 2, which permutes all rows before CV; the train/test "
                                  "mismatch this creates can lower the null on its own, biasing "
                                  "the test towards 'observed exceeds null' (ADR-035)",
                     n_shuffles=N_WITHIN_CLASS, mean=round(float(wnull.mean()), 4),
                     sd=round(float(wnull.std(ddof=1)), 4),
                     q05=round(float(np.percentile(wnull, 5)), 4),
                     q95=round(float(np.percentile(wnull, 95)), 4),
                     p_observed_exceeds=float((1 + (wnull >= observed).sum()) / (N_WITHIN_CLASS + 1)),
                     p_floor=round(1.0 / (N_WITHIN_CLASS + 1), 6),
                     # What was run, and nothing more: no verdict on FR-042. Whether the run
                     # meets the requirement is recorded in spec 029's validation.md, and
                     # what it shows is `reading`, which can fall either way.
                     requirement_status=(
                         f"Run for spec 029 FR-042: within-class feature permutation, "
                         f"fit-point-correct construction, {N_WITHIN_CLASS} shuffles on the "
                         f"fold_r0 outer folds of the {PRIMARY_SPLIT} split, seed {SEED}."),
                     reading=_within_fold_reading(observed, wnull))
                ),
            random_fingerprint_control=scr_rows[-1],
            seed=SEED,
        )
        print(variant, json.dumps(summary[variant], indent=1), flush=True)

    paths = {
        "permutation_null": write_dataframe(pd.concat(label_rows), out_path("permutation_null.csv")),
        **({"within_class_null": write_dataframe(pd.concat(within_rows),
                                                 out_path("within_class_null.csv"))}
           if within_rows else {}),
        "scrambled_control": write_dataframe(pd.DataFrame(scr_rows), out_path("scrambled_control.csv")),
        "summary": write_text(out_path("null_controls_summary.json"), json.dumps(summary, indent=2, default=str) + "\n"),
    }
    write_manifest("08_null_controls", inputs={"similarity": out_path("similarity_minmax.npz")}, outputs=paths,
                   params=dict(n_label=N_LABEL_SHUFFLES, n_within=N_WITHIN_CLASS, seed=SEED,
                               within_class_seed_scheme="np.random.default_rng([SEED, 20000, shuffle, "
                                                        "SITE[site], *tag]) with SITE={'inner': 0, 'outer': 1}; "
                                                        "integers only, so it is reproducible across processes",
                               inner_seed=INNER_SEED,
                               within_class_permutation="fold_correct (ADR-030 fix): training-fold rows "
                                                        "and labels only; held-out features untouched"))
    bad = [r for r in scr_rows if not r["ci_contains_chance"]]
    if bad:
        print("CK-34 FAIL: random-fingerprint control scored above chance -> possible leak", bad, file=sys.stderr)
        return 2
    print("CK-34 PASS: random-fingerprint control CI contains 0.5 in every variant")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
