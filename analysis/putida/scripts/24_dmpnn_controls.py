#!/usr/bin/env python
"""Label-shuffle null for the D-MPNN (spec 031 TG-08, FR-027; ADR-024).

Run with the **chemprop** interpreter after ``21_dmpnn_harness.py`` has finished the primary
cells (each outer fold's selected configuration is read from their selections).

Protocol: 50 shuffles per variant. Each shuffle permutes the labels of the whole variant, then
re-runs the outer 5-fold CV on the repeat-0 committed folds with the same grouped inner
80/20 split for early stopping, the `+RDKit` arm, **each outer fold's own selected
configuration**, and one model per fold. Hyperparameter search is not repeated inside the
shuffle; that makes the null slightly less optimistic than the real pipeline, so the reported
p-value is mildly anti-conservative -- stated in the artefact. The same reduced pipeline is
run once on the true labels so the comparison is like-for-like.

Statistic: mean over the 5 outer folds of the test-fold AUROC reported by chemprop.
Outputs: out/permutation_null_dmpnn.csv, out/permutation_null_dmpnn_summary.json,
out/manifest_24_dmpnn_controls.json (seeds, per-fold configs, input/output hashes).

``--manifest-only`` re-hashes the committed artefacts without re-running the null.
``--rewrite-notes`` corrects this file's prose, refusing if any recorded hash moved.
``--replicate`` re-runs the null under the same seeds and writes the run-to-run deltas
to out/dmpnn_null_replication.json, without touching the reported artefacts;
``--compare-only`` re-derives that comparison from the two summaries already on disk.
"""

from __future__ import annotations

import importlib
import json
import os
import pickle
import shutil
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    N_FOLDS, OUT_DIR, PHASE_P_ROOT, PRIMARY_SPLIT, REPO_ROOT, VARIANTS, file_hash,
    load_splits, write_dataframe, write_manifest, write_text,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

H = importlib.import_module("21_dmpnn_harness")
N_SHUFFLES = 50
SEED = 31240
# Worker count is an environment knob, not a source edit: `runs/logs/run_dmpnn_post.sh`
# used to `sed -i` this line before each run, which mutated a tracked script.
WORKERS = int(os.environ.get("DMPNN_NULL_WORKERS", 5))
ARM = "rdkit"


def fold_configs(variant: str) -> dict[int, dict]:
    """The configuration each outer fold's own inner selection chose, keyed by fold.

    **Rubric loop 2 (ADR-031).** Loop 1 used one *modal* configuration pooled across all five
    outer folds. That is a weaker null than the pipeline it stands in for: the real pipeline
    picks a configuration per fold, so a null that fixes one configuration everywhere removes
    variance the real procedure has and makes its p-value harder to interpret. Using each
    fold's own selection keeps the null closer to the thing being tested. The search itself is
    still not repeated inside each shuffle (ADR-024) -- that remains the recorded reduction.
    """
    hp = pd.read_csv(out_path("dmpnn_hyperparams_per_fold.csv"))
    g = hp[(hp.arm == ARM) & (hp.variant == variant) & (hp.split_type == PRIMARY_SPLIT)
           & (hp.repeat == 0)]
    if g.empty:
        raise SystemExit(f"no per-fold hyperparameters for {variant}; run 21_dmpnn_harness.py")
    out = {}
    for r in g.itertuples():
        out[int(r.fold)] = dict(depth=int(r.depth), ffn_num_layers=int(r.ffn_num_layers),
                                dropout=float(r.dropout), hidden_size=int(r.hidden_size))
    missing = [k for k in range(N_FOLDS) if k not in out]
    if missing:
        raise SystemExit(f"{variant}: no selected configuration for fold(s) {missing}")
    return out


def run_one(args) -> dict:
    variant, shuffle, cfg = args
    sp = load_splits(variant, PRIMARY_SPLIT)
    y = sp.activity.to_numpy().copy()
    if shuffle >= 0:
        y = np.random.default_rng(SEED + shuffle).permutation(y)
    groups = sp.structure_key_flat.to_numpy()
    folds = sp.fold_r0.to_numpy()
    work = H.SCRATCH / "null" / f"{variant}_s{shuffle}"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True)
    data = work / "data.csv"
    pd.DataFrame(dict(smiles=sp.smiles_canonical, activity=y)).to_csv(data, index=False)
    aucs = []
    for k in range(N_FOLDS):
        te, tr = np.where(folds == k)[0], np.where(folds != k)[0]
        itr, iva = H.inner_split(tr, y, groups, H.INNER_SEED + k)
        fp = work / f"folds_{k}.pkl"
        with open(fp, "wb") as fh:
            pickle.dump([list(map(int, itr)), list(map(int, iva)), list(map(int, te))], fh)
        aucs.append(H.train(data, fp, work / f"f{k}", cfg[k], ARM, SEED + 10 * max(shuffle, 0) + k, 1))
        shutil.rmtree(work / f"f{k}", ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)
    return dict(variant=variant, shuffle=shuffle, mean_fold_auroc=float(np.mean(aucs)))


def _artefact_mtime(path) -> str | None:
    """Modification time of an output, so a late manifest can date the run it describes."""
    from datetime import datetime, timezone
    return (datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
            if path.is_file() else None)


def write_run_manifest(cfgs: dict, manifest_only: bool = False) -> None:
    """Record the seed, each fold's selected configuration and every input/output hash (CK-B).

    The seed lives in the code, so without this the artefacts carry no record of what
    produced them and ``REPRODUCE.md``'s "per-script seeds are recorded in each manifest"
    would be false for this null.
    """
    inputs = {"hyperparameters": out_path("dmpnn_hyperparams_per_fold.csv")}
    inputs |= {f"splits_{v}": out_path(f"splits_{v}_{PRIMARY_SPLIT}.csv") for v in VARIANTS}
    write_manifest(
        "24_dmpnn_controls",
        inputs=inputs,
        outputs={"null_runs": out_path("permutation_null_dmpnn.csv"),
                 "null_summary": out_path("permutation_null_dmpnn_summary.json")},
        params={"seed": SEED, "inner_seed": H.INNER_SEED, "n_shuffles": N_SHUFFLES, "arm": ARM,
                "split_type": PRIMARY_SPLIT, "folds": "fold_r0", "n_folds": N_FOLDS,
                "workers": WORKERS, "per_fold_config": cfgs,
                "config_selection": "each outer fold's own inner selection (loop 2, ADR-031); "
                                    "loop 1 used one modal configuration pooled across folds",
                # A manifest written after the fact hashes the artefacts as they are now, not
                # as they were at run time. A reader must be able to tell the two apart.
                "manifest_only": manifest_only,
                "artefact_mtime_utc": _artefact_mtime(out_path("permutation_null_dmpnn.csv"))},
        notes=("Label-shuffle null with each outer fold's own inner-selected configuration, one "
               "model per fold (loop 2, ADR-031); the "
               "hyperparameter search is not repeated inside shuffles (ADR-024), so p is mildly "
               "anti-conservative. Per-shuffle seed = SEED + shuffle; per-fold training seed = "
               "SEED + 10*max(shuffle, 0) + fold."
               + (" MANIFEST WRITTEN AFTER THE RUN (--manifest-only): the hashes are of the "
                  "committed artefacts as they stand now; that they are the inputs the run "
                  "actually used is not demonstrated by this manifest. artefact_mtime_utc gives "
                  "the output's modification time." if manifest_only else "")),
    )


def rewrite_notes(cfgs: dict) -> int:
    """Rewrite the manifest's prose after a wording fix, without re-running the null.

    The null costs ~50 CPU-hours, so a stale sentence cannot justify re-running it; but a
    manifest rewritten after the fact must not be allowed to claim provenance it no longer
    has. This path therefore refuses unless the manifest on disk recorded a real run
    (``manifest_only`` false) and every input and output hash it recorded still matches the
    file on disk -- that is, nothing but the prose has changed. It preserves the original
    run record and marks the file, so a reader can see the prose was edited later.
    """
    path = out_path("manifest_24_dmpnn_controls.json")
    prev = json.loads(path.read_text())
    if prev.get("params", {}).get("manifest_only", True):
        raise SystemExit("previous manifest was not written during a run; re-run step 24 instead")
    for section in ("inputs", "outputs"):
        for k, rec in prev[section].items():
            now = file_hash(REPO_ROOT / rec["path"])
            if now != rec["sha256"]:
                raise SystemExit(f"{section}.{k} has changed since the run; re-run step 24 instead")
    write_run_manifest(cfgs)
    m = json.loads(path.read_text())
    m["notes_rewritten_without_rerun"] = True
    m["run_record"] = {k: prev[k] for k in ("written_utc", "git_commit", "git_dirty",
                                            "producer_sha256") if k in prev}
    m["notes"] += (" The prose of this manifest was rewritten after the run (--rewrite-notes) to "
                   "correct stale wording; every input and output hash was verified unchanged "
                   "first, and run_record holds the original run's commit and producer hash.")
    write_text(path, json.dumps(m, indent=2) + "\n")
    return 0


def run_null(cfgs: dict) -> tuple[pd.DataFrame, dict]:
    """Run the true-label pipeline and the 50 shuffles for both variants."""
    jobs = []
    for v in VARIANTS:
        jobs.append((v, -1, cfgs[v]))
        jobs += [(v, i, cfgs[v]) for i in range(N_SHUFFLES)]
    with ProcessPoolExecutor(WORKERS) as ex:
        res = pd.DataFrame(list(ex.map(run_one, jobs)))
    summary = {}
    for v in VARIANTS:
        obs = res[(res.variant == v) & (res.shuffle == -1)].mean_fold_auroc.item()
        null = res[(res.variant == v) & (res.shuffle >= 0)].mean_fold_auroc.to_numpy()
        summary[v] = dict(config=cfgs[v], arm=ARM, split_type=PRIMARY_SPLIT, folds="fold_r0",
                          observed_reduced_pipeline=round(obs, 4), n_shuffles=len(null),
                          null_mean=round(float(null.mean()), 4), null_sd=round(float(null.std(ddof=1)), 4),
                          null_q95=round(float(np.percentile(null, 95)), 4),
                          p=float((1 + (null >= obs).sum()) / (len(null) + 1)),
                          caveat="hyperparameter search not repeated inside shuffles (ADR-024): p mildly anti-conservative")
    return res, summary


def _hyperparameter_table_hash_matches() -> bool:
    """Did both runs select from the same per-fold hyperparameter table?

    An earlier version compared the two runs' ``config`` blocks. Both come from one
    ``fold_configs()`` call in one process, so that comparison was always true and checked
    nothing. What can actually differ between runs is the table they read, so the check is
    the first run's recorded input hash against the file as it stands now.
    """
    m = out_path("manifest_24_dmpnn_controls.json")
    if not m.is_file():
        return False
    rec = json.loads(m.read_text()).get("inputs", {}).get("hyperparameters")
    return bool(rec) and rec["sha256"] == file_hash(out_path("dmpnn_hyperparams_per_fold.csv"))


def write_replication(rep: dict) -> int:
    """Compare a second run of the null against the first, field by field.

    chemprop 1.7.1 sets no deterministic algorithms, so this step cannot reproduce its own
    output hashes and ``test_artefact_determinism.py`` (which compares bytes) cannot cover
    it. Without replication evidence the p-value would rest on a single unrepeated run -- a
    reproducibility claim nobody has checked.

    So criterion B is restated for this step in the only form it can take: a second run under
    the same seeds must land within tolerance on the quantities that are reported. Each field
    is judged against its own tolerance, because they are not the same kind of number. The
    AUROC fields are continuous and 0.02 is well inside the seed noise the metric already
    carries. ``p``, with 50 shuffles, is not continuous at all: it moves in steps of
    1/51 = 0.0196, so a tolerance of 0.02 would let it move a whole step -- for the
    Biolog-only variant, the difference between two null exceedances and one. Its tolerance is
    therefore **one step minus a hair**: the two runs must count the same exceedances. The
    test decision has to agree as well, which is the property the manuscript would rely on.

    The comparison is written to an artefact rather than asserted in prose, and
    ``RUBRIC_SCORES.md``, ``34_write_reports.py`` and ``33_figures.py`` all read it: until it
    exists and says ``within_tolerance``, the null is not reported anywhere.
    """
    first = json.loads((out_path("permutation_null_dmpnn_summary.json")).read_text())
    auroc_fields = ("observed_reduced_pipeline", "null_mean", "null_sd", "null_q95")
    p_step = 1.0 / (N_SHUFFLES + 1)
    tol = {f: 0.02 for f in auroc_fields} | {"p": p_step * 0.999}
    out = {"what": "second run of the same null under identical seeds; chemprop sets no "
                   "deterministic algorithms, so agreement is within tolerance, not by hash",
           "seed": SEED, "inner_seed": H.INNER_SEED, "n_shuffles": N_SHUFFLES,
           "tolerance_auroc": 0.02, "tolerance_p": round(tol["p"], 6),
           "p_step_size": round(p_step, 6),
           "p_tolerance_rationale": (f"p is discrete with {N_SHUFFLES} shuffles and moves in "
                                     f"steps of 1/{N_SHUFFLES + 1} = {p_step:.4f}; the "
                                     f"tolerance is just under one step, so the two runs must "
                                     f"count the same null exceedances"),
           "hyperparameter_table_unchanged": _hyperparameter_table_hash_matches(),
           "variants": {}}
    failures = []
    for v in VARIANTS:
        d = {}
        for f in (*auroc_fields, "p"):
            diff = abs(float(first[v][f]) - float(rep[v][f]))
            ok = diff <= tol[f]
            d[f] = {"run_1": first[v][f], "run_2": rep[v][f], "abs_diff": round(diff, 4),
                    "tolerance": round(tol[f], 6), "within": ok}
            if not ok:
                failures.append(f"{v}.{f} moved {diff:.4f} (tolerance {tol[f]:.4f})")
        d["both_reject_at_0.05"] = bool(first[v]["p"] < 0.05 and rep[v]["p"] < 0.05)
        if not d["both_reject_at_0.05"]:
            failures.append(f"{v}: the two runs disagree on the test decision at 0.05")
        out["variants"][v] = d
    if not out["hyperparameter_table_unchanged"]:
        failures.append("the per-fold hyperparameter table is not the one manifest 24 recorded")
    out["max_abs_diff"] = round(max(
        (x["abs_diff"] for v in out["variants"].values()
         for x in v.values() if isinstance(x, dict)), default=0.0), 4)
    out["failures"] = failures
    out["within_tolerance"] = not failures
    out["conclusion"] = ("the reported quantities reproduce within their stated tolerances and "
                         "the test decision is unchanged" if out["within_tolerance"] else
                         "the second run falls outside the stated tolerance: the null is NOT "
                         "reproducible at this precision and must not be reported")
    write_text(out_path("permutation_null_dmpnn_replicate_summary.json"),
               json.dumps(rep, indent=2) + "\n")
    write_text(out_path("dmpnn_null_replication.json"), json.dumps(out, indent=2) + "\n")
    write_manifest(
        "24b_dmpnn_null_replication",
        inputs={"first_run": out_path("permutation_null_dmpnn_summary.json"),
                "hyperparameters": out_path("dmpnn_hyperparams_per_fold.csv")},
        outputs={"replicate": out_path("permutation_null_dmpnn_replicate_summary.json"),
                 "comparison": out_path("dmpnn_null_replication.json")},
        params={"seed": SEED, "inner_seed": H.INNER_SEED, "n_shuffles": N_SHUFFLES, "arm": ARM,
                "tolerance_auroc": out["tolerance_auroc"], "tolerance_p": out["tolerance_p"],
                "max_abs_diff": out["max_abs_diff"], "within_tolerance": out["within_tolerance"]},
        notes=("Second independent run of 24_dmpnn_controls.py under identical seeds. Its purpose "
               "is to state what reproducibility means for a step whose library sets no "
               "deterministic algorithms: agreement within per-field tolerances on the reported "
               "quantities, not matching hashes."),
    )
    print(json.dumps(out, indent=1))
    return 0 if out["within_tolerance"] else 1


def main(manifest_only: bool = False, notes_only: bool = False,
         replicate: bool = False, compare_only: bool = False) -> int:
    cfgs = {v: fold_configs(v) for v in VARIANTS}
    if compare_only:
        # Re-derive the comparison from two summaries already on disk. The expensive half is
        # the second run; the comparison rule is cheap and may need to change (it has), and
        # re-running 50 CPU-hours to apply a stricter rule to numbers that already exist
        # would be waste, not rigour.
        f = out_path("permutation_null_dmpnn_replicate_summary.json")
        if not f.is_file():
            raise SystemExit("no replicate summary on disk; run with --replicate first")
        return write_replication(json.loads(f.read_text()))
    if notes_only:
        return rewrite_notes(cfgs)
    if manifest_only:
        # Re-hash the committed artefacts without spending ~50 CPU-hours re-running the null.
        # Used when the manifest is added after the run, never to claim a fresh run.
        write_run_manifest(cfgs, manifest_only=True)
        return 0
    res, summary = run_null(cfgs)
    if replicate:
        return write_replication(summary)
    write_dataframe(res, out_path("permutation_null_dmpnn.csv"))
    write_text(out_path("permutation_null_dmpnn_summary.json"), json.dumps(summary, indent=2) + "\n")
    write_run_manifest(cfgs)
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(manifest_only="--manifest-only" in sys.argv,
                          notes_only="--rewrite-notes" in sys.argv,
                          replicate="--replicate" in sys.argv,
                          compare_only="--compare-only" in sys.argv))
