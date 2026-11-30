#!/usr/bin/env python
"""Spec 031 TG-01 (FR-032, FR-033): forensic reconstruction of the published D-MPNN run.

Establishes, from stored artefacts only, how the published AUROC 0.868 / AUPRC 0.871 was
produced. Every answer is either ANSWERED (with the evidence path) or UNDETERMINABLE (with
what is missing). Nothing is inferred beyond what an artefact states, and nothing is tuned
toward 0.868 (FR-033): the re-prediction step only re-scores the *stored* checkpoints on the
*stored* test file.

Evidence sources (all read-only, ADR-021):

* ``pipeline/putida/biolog_data_V10_trained_on_all_data/`` -- the in-repo copy.
* ``--v9-dir`` (default ``~/Coding/biolog_data_V9_08192025 copy``) -- a sibling working
  directory **outside the repository** that holds the run whose stored predictions give
  0.868 exactly. It is optional: if absent, the answers that depend on it degrade to
  UNDETERMINABLE. Its small text artefacts are copied into
  ``out/published_run_evidence/`` (new names under the Phase P tree) so the conclusions
  survive a cold clone; checkpoints are not copied, only hashed.
* The installed chemprop 1.7.1 source, for the behavioural facts quoted with file:line.

Must run under the chemprop env (needs rdkit, sklearn, and the chemprop CLI)::

    ~/miniconda3/envs/chemprop/bin/python analysis/putida/scripts/20_published_run_forensics.py

Writes ``out/published_run_forensics.md``, ``out/published_run_forensics.json``,
``out/published_run_evidence/*`` and ``runs/forensics/*`` (re-predictions).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.metrics import auc, precision_recall_curve, roc_auc_score

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    CANONICAL_LABELS,
    OUT_DIR,
    REPO_ROOT,
    RUNS_DIR,
    canonical_smiles,
    file_hash,
    safe_write_path,
    write_dataframe,
    write_manifest,
    write_text,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

V10 = REPO_ROOT / "pipeline" / "putida" / "biolog_data_V10_trained_on_all_data"
V10C = V10 / "chemprop"
MANUSCRIPT_MD = REPO_ROOT / "GNN_manuscript " / "June2026" / "GNN manuscript.md"
DEFAULT_V9 = Path.home() / "Coding" / "biolog_data_V9_08192025 copy"
CHEMPROP_BIN = Path.home() / "miniconda3" / "envs" / "chemprop" / "bin"
EVID = out_path("published_run_evidence")
FOR_RUNS = RUNS_DIR / "forensics"

PUBLISHED = {"auroc": 0.868, "auprc": 0.871, "n_test": 52}


# ---------------------------------------------------------------- helpers


def rel(p: Path) -> str:
    try:
        return str(Path(p).resolve().relative_to(REPO_ROOT))
    except ValueError:
        return str(p).replace(str(Path.home()), "~")


def mtime(p: Path) -> str:
    return datetime.fromtimestamp(Path(p).stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")


def metrics(y, p) -> dict:
    pr, rc, _ = precision_recall_curve(y, p)
    # eval_V1.ipynb computed AUPRC as sklearn.metrics.auc(recall, precision); replicate it.
    return {"auroc": float(roc_auc_score(y, p)), "auprc_trapezoid": float(auc(rc, pr)), "n": int(len(y))}


def read_csv(p: Path) -> pd.DataFrame:
    return pd.read_csv(p, encoding="utf-8-sig")


def notebook_cells(path: Path) -> list[dict]:
    nb = json.loads(Path(path).read_text())
    cells = []
    for i, c in enumerate(nb["cells"]):
        outs = []
        for o in c.get("outputs", []):
            if "text" in o:
                outs.append("".join(o["text"]))
            elif "data" in o and "text/plain" in o["data"]:
                outs.append("".join(o["data"]["text/plain"]))
        cells.append({"i": i, "type": c["cell_type"], "src": "".join(c["source"]), "out": "\n".join(outs)})
    return cells


def find_cell(cells, needle: str) -> dict | None:
    return next((c for c in cells if needle in c["src"]), None)


def grep_line(path: Path, pattern: str, start: int = 1) -> tuple[int, str]:
    """First line (1-based, at or after ``start``) matching ``pattern``; raises if absent."""
    rx = re.compile(pattern)
    for n, line in enumerate(Path(path).read_text().splitlines(), 1):
        if n >= start and rx.search(line):
            return n, line.strip()
    raise LookupError(f"{pattern!r} not found in {path}")


def checkpoint_runs(ckroot: Path) -> pd.DataFrame:
    rows = []
    for d in sorted((p for p in ckroot.iterdir() if p.is_dir()), key=lambda p: int(p.name)):
        a = json.loads((d / "args.json").read_text())
        vlog = (d / "verbose.log").read_text()
        size = re.search(r"Total size = (\d+) \| train size = (\d+) \| val size = (\d+) \| test size = (\d+)", vlog)
        test = re.search(r"Model 0 test auc = ([0-9.]+)", vlog)
        best = re.search(r"best validation auc = ([0-9.]+) on epoch (\d+)", vlog)
        pts = list(d.rglob("model.pt"))
        rows.append({
            "run": d.name,
            "data_path": a["data_path"],
            "seed": a["seed"],
            "pytorch_seed": a["pytorch_seed"],
            "split_type": a["split_type"],
            "split_sizes": "/".join(str(x) for x in a["split_sizes"]),
            "num_folds": a["num_folds"],
            "ensemble_size": a["ensemble_size"],
            "class_balance": a["class_balance"],
            "features_generator": ",".join(a["features_generator"] or []),
            "no_features_scaling": a["no_features_scaling"],
            "save_smiles_splits": a["save_smiles_splits"],
            "config_path": a["config_path"],
            "depth": a["depth"], "hidden_size": a["hidden_size"], "ffn_hidden_size": a["ffn_hidden_size"],
            "ffn_num_layers": a["ffn_num_layers"], "dropout": a["dropout"], "epochs": a["epochs"],
            "total_n": int(size.group(1)), "train_n": int(size.group(2)),
            "val_n": int(size.group(3)), "internal_test_n": int(size.group(4)),
            "internal_test_auc": float(test.group(1)),
            "best_val_auc": float(best.group(1)), "best_epoch": int(best.group(2)),
            "trained_at": a["reproducibility"]["time"],
            "command_line": a["reproducibility"]["command_line"],
            "n_model_pt": len(pts),
            "model_pt_sha256": file_hash(pts[0]) if pts else None,
        })
    return pd.DataFrame(rows)


def repredict(test_csv: Path, ckdir: Path, out_csv: Path) -> bool:
    out_csv = safe_write_path(out_csv)  # chemprop writes this file itself; check the path first (ADR-021)
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    cmd = [str(CHEMPROP_BIN / "chemprop_predict"), "--test_path", str(test_csv), "--checkpoint_dir", str(ckdir),
           "--preds_path", str(out_csv), "--features_generator", "rdkit_2d_normalized",
           "--no_features_scaling", "--num_workers", "0"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode == 0 and out_csv.exists()


def struct_keys(smiles: pd.Series, isomeric: bool) -> pd.Series:
    return smiles.map(lambda s: canonical_smiles(s, isomeric=isomeric))


# ---------------------------------------------------------------- source facts


def source_facts() -> list[dict]:
    import chemprop  # noqa: F401  (chemprop env only)

    root = Path(chemprop.__file__).resolve().parent
    facts = []

    def add(key, relpath, pattern, start=1, note=""):
        n, line = grep_line(root / relpath, pattern, start)
        facts.append({"key": key, "file": f"chemprop/{relpath}", "line": n, "text": line, "note": note})
        return n

    # --num_folds re-splits at seed + fold
    add("num_folds_seed", "train/cross_validate.py", r"init_seed = args\.seed")
    add("num_folds_seed", "train/cross_validate.py", r"for fold_num in range\(args\.num_folds\)")
    add("num_folds_seed", "train/cross_validate.py", r"args\.seed = init_seed \+ fold_num",
        note="each 'fold' is a fresh split_data(...) call at seed+fold: overlapping random draws, not a partition")
    add("num_folds_seed", "train/run_training.py", r"seed=args\.seed,", note="split seed passed to split_data")
    # --seed vs --pytorch_seed
    add("seeds", "train/run_training.py", r"torch\.manual_seed\(args\.pytorch_seed\)",
        note="weight init uses --pytorch_seed only")
    add("seeds", "train/run_training.py", r"^\s*seed=args\.seed\s*$",
        note="train DataLoader shuffle uses --seed")
    add("seeds", "args.py", r"^\s*seed: int = 0")
    add("seeds", "args.py", r"^\s*pytorch_seed: int = 0")
    add("seeds", "train/cross_validate.py", r"args\.seed = init_seed \+ fold_num",
        note="cross_validate increments --seed per fold but never --pytorch_seed")
    # class_balance
    add("class_balance", "data/data.py", r"self\.length = 2 \* min\(len\(self\.positive_indices\), len\(self\.negative_indices\)\)",
        note="epoch length = 2*min(n_pos, n_neg); majority-class rows beyond that are not seen in an epoch")
    add("class_balance", "data/data.py", r"self\.length = len\(self\.dataset\)", note="without --class_balance")
    # rdkit_2d_normalized requires --no_features_scaling
    add("rdkit_norm", "args.py", r"'rdkit_2d_normalized' in self\.features_generator and self\.features_scaling")
    add("rdkit_norm", "args.py", r"--no_features_scaling must be specified")
    # MIN_ATOMS
    add("min_atoms", "interpret.py", r"^MIN_ATOMS = ", note="module constant")
    add("min_atoms", "interpret.py", r"MIN_ATOMS = args\.min_atoms",
        note="overwritten at run time by --min_atoms")
    add("min_atoms", "args.py", r"^\s*min_atoms: int = ", note="InterpretArgs default")
    add("min_atoms", "args.py", r"^\s*max_atoms: int = ")
    add("min_atoms", "args.py", r"^\s*prop_delta: float = ")
    add("min_atoms", "interpret.py", r"if len\(cur_atoms\) <= MIN_ATOMS:", note="rollout stops at MIN_ATOMS")
    add("min_atoms", "interpret.py", r"if score > args\.prop_delta:",
        note="rationales searched only for molecules scored above prop_delta")
    # predetermined / index_predetermined formats
    add("predetermined", "data/utils.py", r"elif split_type == 'predetermined':")
    add("predetermined", "data/utils.py", r"if not val_fold_index and sizes\[2\] != 0:",
        note="`not val_fold_index` is also True for val_fold_index == 0 (falsy) -> raises unless split_sizes[2]==0")
    add("predetermined", "data/utils.py", r"all_fold_indices = pickle\.load\(f\)\s*$",
        note="folds_file = pickle of a list of K index lists")
    add("predetermined", "data/utils.py", r"test = folds\[test_fold_index\]")
    add("predetermined", "data/utils.py", r"if i != test_fold_index and \(val_fold_index is None or i != val_fold_index\):",
        note="all remaining folds -> train")
    add("predetermined", "args.py", r"split_type == 'predetermined'\) == \(self\.folds_file is not None\)")
    add("index_predetermined", "data/utils.py", r"split_indices = args\.crossval_index_sets\[args\.seed\]",
        note="index_predetermined picks the [train,val,test] triple BY --seed")
    add("index_predetermined", "args.py", r"self\.num_folds = len\(self\.crossval_index_sets\)")
    add("index_predetermined", "args.py", r"^\s*self\.seed = 0\s*$",
        note="--seed is forcibly reset to 0 when --crossval_index_file is used")
    # hyperopt
    add("hyperopt", "hyperopt_utils.py", r'"linked_hidden_size": hp\.quniform\("linked_hidden_size", low=300, high=2400',
        note="'basic' space hidden size is hard-coded 300-2400; no CLI cap")
    add("hyperopt", "hyperparameter_optimization.py", r"mean_score, std_score = cross_validate\(args=hyper_args",
        note="trial objective = cross_validate TEST score of the hyperopt data's own split")
    add("hyperopt", "hyperparameter_optimization.py", r'folder_name = f"trial_seed_\{seed\}"')
    add("hyperopt", "args.py", r"self\.startup_random_iters = self\.num_iters // 2")
    # determinism
    hits = subprocess.run(["grep", "-rn", "use_deterministic_algorithms", str(root)], capture_output=True, text=True).stdout
    facts.append({"key": "determinism", "file": "chemprop/**", "line": None,
                  "text": "use_deterministic_algorithms: " + ("present" if hits.strip() else "absent from the whole package"),
                  "note": "supports FR-030 (CPU for the archived record)"})
    return facts, root


# ---------------------------------------------------------------- main


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--v9-dir", type=Path, default=DEFAULT_V9)
    ap.add_argument("--skip-repredict", action="store_true")
    args = ap.parse_args()

    j: dict = {"published_claim": PUBLISHED}
    inputs: dict[str, Path] = {}
    outputs: dict[str, Path] = {}

    # ---------------- V10 (in repo)
    v10_runs = checkpoint_runs(V10C / "checkpoints_rdkit")
    outputs["v10_runs"] = write_dataframe(v10_runs, out_path("published_run_forensics_v10_runs.csv"))
    v10_hp = json.loads((V10C / "hyperparameters.json").read_text())
    v10_preds = read_csv(V10C / "test_20_results_rdkit.csv")
    v10_shuf = read_csv(V10C / "activity_shuffled.csv")
    v10_act = read_csv(V10 / "activity.csv")
    perf_txt = (V10 / "performance_results.txt").read_text()
    readme_0819 = (V10 / "readme_08192024.md").read_text()
    for k, p in {"v10_hyperparameters": V10C / "hyperparameters.json", "v10_preds": V10C / "test_20_results_rdkit.csv",
                 "v10_activity_shuffled": V10C / "activity_shuffled.csv", "v10_activity": V10 / "activity.csv",
                 "v10_performance_results": V10 / "performance_results.txt", "v10_readme_08192024": V10 / "readme_08192024.md",
                 "v10_data_analysis_nb": V10 / "data_analysis_V2.ipynb", "v10_eval_nb": V10 / "eval_V1.ipynb",
                 "canonical_labels": CANONICAL_LABELS}.items():
        inputs[k] = p

    da = notebook_cells(V10 / "data_analysis_V2.ipynb")
    ev = notebook_cells(V10 / "eval_V1.ipynb")
    shuffle_cell = find_cell(da, "df = df.sample(frac=1).reset_index(drop=True)\ndf.to_csv(\"activity_shuffled.csv\"")
    split_cell = find_cell(da, "df_80 = df.sample(frac=0.8)")
    n20_cell = find_cell(da, "df_20.describe()")
    ev_load = find_cell(ev, "true_labels_df = pd.read_csv('activity_20.csv')")
    ev_summary = find_cell(ev, "Number of predictions")
    split_seeded = bool(split_cell and re.search(r"random_state|np\.random\.seed|seed\(", split_cell["src"]))
    shuffle_seeded = bool(shuffle_cell and re.search(r"random_state|np\.random\.seed", shuffle_cell["src"]))
    nb_scores = None
    if ev_load:
        m = re.search(r"array\(\[(.*?)\]\)", ev_load["out"], re.S)
        if m:
            nb_scores = np.array([float(x) for x in m.group(1).replace("\n", " ").split(",")])

    j["v10"] = {
        "hyperparameters": v10_hp,
        "n_checkpoint_runs": len(v10_runs),
        "data_paths": sorted(v10_runs.data_path.unique()),
        "preds_rows": len(v10_preds),
        "activity_is_canonical_labels_bytes": file_hash(V10 / "activity.csv") == file_hash(CANONICAL_LABELS),
        "shuffled_is_permutation_of_activity": sorted(zip(v10_shuf.SMILES, v10_shuf.ACTIVITY)) == sorted(zip(v10_act.SMILES, v10_act.ACTIVITY)),
        "internal_test_auc_mean": float(v10_runs.internal_test_auc.mean()),
        "internal_test_auc_sd": float(v10_runs.internal_test_auc.std(ddof=1)),
        "split_cell_index": split_cell and split_cell["i"], "split_seeded": split_seeded,
        "shuffle_cell_index": shuffle_cell and shuffle_cell["i"], "shuffle_seeded": shuffle_seeded,
    }
    # do the 52 notebook scores come from the V10 checkpoints? (they cannot, if V10 preds differ)
    if nb_scores is not None:
        j["v10"]["nb_scores_n"] = int(len(nb_scores))
        v10_map = dict(zip(v10_preds.SMILES, v10_preds.ACTIVITY))
        j["v10"]["nb_score0_vs_v10_same_smiles"] = [float(nb_scores[0]), float(v10_map.get(v10_shuf.SMILES.iloc[0], np.nan))]

    mt = {rel(p): mtime(p) for p in [V10C / "activity_shuffled.csv", V10 / "data_analysis_V2.ipynb", V10 / "performance_results.txt",
                                     V10 / "eval_V1.ipynb", V10C / "hyperparameters.json", V10C / "checkpoints_rdkit/0/args.json",
                                     V10C / "test_20_results_rdkit.csv"]}

    # ---------------- V9 (outside repo)
    v9 = args.v9_dir
    v9c = v9 / "chemprop"
    have_v9 = (v9c / "checkpoints_rdkit").is_dir() and (v9 / "activity_20.csv").exists()
    j["v9_present"] = have_v9
    leak = {}
    if have_v9:
        v9_runs = checkpoint_runs(v9c / "checkpoints_rdkit")
        outputs["v9_runs"] = write_dataframe(v9_runs, out_path("published_run_forensics_v9_runs.csv"))
        v9_hp = json.loads((v9c / "hyperparameters.json").read_text())
        a20 = read_csv(v9 / "activity_20.csv")
        a80 = read_csv(v9c / "activity_80.csv")
        t20 = read_csv(v9c / "test_20.csv")
        p20 = read_csv(v9c / "test_20_results_rdkit.csv")
        shuf9 = read_csv(v9 / "activity_shuffled.csv")
        m_stored = metrics(a20.ACTIVITY.values, p20.ACTIVITY.values)

        # evidence copies (small text only) under new names, ADR-021
        ext = {}
        copies = {
            "v9_activity_20.csv": v9 / "activity_20.csv", "v9_activity_80.csv": v9c / "activity_80.csv",
            "v9_test_20.csv": v9c / "test_20.csv", "v9_test_20_results_rdkit.csv": v9c / "test_20_results_rdkit.csv",
            "v9_hyperparameters.json": v9c / "hyperparameters.json", "v9_performance_results.txt": v9 / "performance_results.txt",
        }
        for r in v9_runs.run:
            for f in ("args.json", "verbose.log", "test_scores.csv"):
                copies[f"v9_checkpoints_rdkit_{r}_{f}"] = v9c / "checkpoints_rdkit" / r / f
        for name, src in copies.items():
            with open(src, encoding="utf-8", newline="") as fh:  # keep CRLF so hashes match
                dst = write_text(EVID / name, fh.read())
            assert file_hash(dst) == file_hash(src), name
            outputs[f"evidence_{name}"] = dst
            ext[name] = {"original": rel(src), "sha256": file_hash(src), "mtime": mtime(src)}
        for r in v9_runs.run:
            pt = next((v9c / "checkpoints_rdkit" / r).rglob("model.pt"))
            ext[f"v9_checkpoint_{r}_model.pt"] = {"original": rel(pt), "sha256": file_hash(pt), "mtime": mtime(pt),
                                                  "note": "hashed, not copied"}
        j["v9_external_artifacts"] = ext

        # split integrity
        mset = lambda df: sorted(zip(df.SMILES, df.ACTIVITY))  # noqa: E731
        j["v9"] = {
            "hyperparameters": v9_hp,
            "data_paths": sorted(v9_runs.data_path.unique()),
            "n_activity_80": len(a80), "n_activity_20": len(a20),
            "class_counts_20": a20.ACTIVITY.value_counts().sort_index().to_dict(),
            "test_20_smiles_equal_activity_20": bool((t20.SMILES == a20.SMILES).all()),
            "preds_smiles_equal_activity_20": bool((p20.SMILES == a20.SMILES).all()),
            "shuffled_identical_to_v10": file_hash(v9 / "activity_shuffled.csv") == file_hash(V10C / "activity_shuffled.csv"),
            "80_plus_20_equals_shuffled": mset(pd.concat([a80, a20])) == mset(shuf9),
            "80_20_exact_smiles_overlap": int(len(set(a80.SMILES) & set(a20.SMILES))),
            "20_rows_are_shuffled_rows_in_order": bool(
                list(a20.SMILES) == [s for s in shuf9.SMILES if s in set(a20.SMILES)]),
            "metrics_stored_preds": m_stored,
            "internal_test_auc_mean": float(v9_runs.internal_test_auc.mean()),
            "internal_test_auc_sd": float(v9_runs.internal_test_auc.std(ddof=1)),
        }
        if nb_scores is not None:
            j["v9"]["nb_scores_max_abs_diff_vs_v9_preds"] = float(np.max(np.abs(nb_scores - p20.ACTIVITY.values)))

        # structure-level leakage between the 209 and the 52
        for iso in (True, False):
            k80 = set(struct_keys(a80.SMILES, iso).dropna())
            k20 = struct_keys(a20.SMILES, iso)
            shared = a20[k20.isin(k80)].copy()
            tag = "isomeric" if iso else "stereo_stripped"
            leak[tag] = {"n_test_with_structure_in_train": int(len(shared)), "smiles": shared.SMILES.tolist()}
            if iso is False and len(shared):
                lab80 = dict(zip(struct_keys(a80.SMILES, False), a80.ACTIVITY))
                shared["train_label"] = struct_keys(shared.SMILES, False).map(lab80)
                leak[tag]["label_agree"] = int((shared.train_label == shared.ACTIVITY).sum())
                clean = ~k20.isin(k80)
                if clean.sum() > 5 and a20.ACTIVITY[clean].nunique() == 2:
                    leak[tag]["metrics_excluding_shared"] = metrics(a20.ACTIVITY[clean].values, p20.ACTIVITY[clean].values)
        j["v9"]["leakage_80_vs_20"] = leak

        # V10 models scored on the same 52 (in-sample: V10 trained on all 261)
        v10_on52 = a20.merge(v10_preds, on="SMILES", suffixes=("", "_v10"))
        j["v10"]["in_sample_metrics_on_v9_test52"] = metrics(v10_on52.ACTIVITY.values, v10_on52.ACTIVITY_v10.values)

        mt.update({rel(p): mtime(p) for p in [v9 / "activity_shuffled.csv", v9c / "activity_80.csv", v9 / "activity_20.csv",
                                              v9c / "test_20.csv", v9c / "hyperparameters.json",
                                              v9c / "checkpoints_rdkit/0/args.json", v9c / "checkpoints_rdkit/0/fold_0/model_0/model.pt",
                                              v9c / "test_20_results_rdkit.csv", v9 / "performance_results.txt",
                                              v9 / "readme_07312025.md"]})
        n, line = grep_line(v9 / "readme_07312025.md", r"chemprop_hyperopt --data_path activity_80\.csv")
        j["v9"]["readme_hyperopt_line"] = {"line": n, "text": line}

        # re-prediction under the installed 1.7.1 (checkpoint load test; no retraining)
        if not args.skip_repredict:
            out9 = FOR_RUNS / "v9_repredict_test_20.csv"
            ok9 = repredict(v9c / "test_20.csv", v9c / "checkpoints_rdkit", out9)
            j["v9"]["checkpoints_load_under_installed"] = ok9
            if ok9:
                rp = read_csv(out9)
                j["v9"]["repredict_max_abs_diff"] = float(np.max(np.abs(rp.ACTIVITY.values - p20.ACTIVITY.values)))
                j["v9"]["metrics_repredicted"] = metrics(a20.ACTIVITY.values, rp.ACTIVITY.values)
                outputs["v9_repredict"] = out9
    if not args.skip_repredict:
        out10 = FOR_RUNS / "v10_repredict_activity_shuffled.csv"
        ok10 = repredict(V10C / "activity_shuffled.csv", V10C / "checkpoints_rdkit", out10)
        j["v10"]["checkpoints_load_under_installed"] = ok10
        if ok10:
            rp = read_csv(out10)
            j["v10"]["repredict_max_abs_diff"] = float(np.max(np.abs(rp.ACTIVITY.values - v10_preds.ACTIVITY.values)))
            outputs["v10_repredict"] = out10
    j["mtimes"] = dict(sorted(mt.items(), key=lambda kv: kv[1]))

    # ---------------- manuscript methods text
    ms = MANUSCRIPT_MD.read_text()
    mline = next((i for i, l in enumerate(ms.splitlines(), 1) if "Bayesian optimization module" in l), None)
    mtext = ms.splitlines()[mline - 1] if mline else ""
    inputs["manuscript_md"] = MANUSCRIPT_MD
    j["manuscript"] = {
        "line": mline,
        "claims_ensemble_5": "ensemble of 5 models" in mtext,
        "claims_80_20": "80/20" in mtext,
        "claims_hidden_300_1600": "300–1600" in mtext,
        "claims_2000_seed_models": "2,000" in mtext,
    }

    # ---------------- source facts + interpret atom counts
    facts, chemprop_root = source_facts()
    j["chemprop_source_root"] = str(chemprop_root)
    j["source_facts"] = facts
    from rdkit import Chem

    lab = read_csv(CANONICAL_LABELS)
    heavy = lab.SMILES.map(lambda s: (Chem.MolFromSmiles(s).GetNumHeavyAtoms() if Chem.MolFromSmiles(s) else np.nan))
    j["heavy_atoms"] = {"n": int(heavy.notna().sum()), "median": float(heavy.median()),
                        "frac_le_8": float((heavy <= 8).mean()), "frac_le_15": float((heavy <= 15).mean()),
                        "frac_le_20": float((heavy <= 20).mean())}

    outputs["json"] = write_text(out_path("published_run_forensics.json"), json.dumps(j, indent=2, default=str) + "\n")
    md = render(j, v10_runs, v9_runs if have_v9 else None, perf_txt, readme_0819, split_cell, shuffle_cell, n20_cell, ev_summary)
    outputs["md"] = write_text(out_path("published_run_forensics.md"), md)
    write_manifest("20_published_run_forensics", inputs=inputs, outputs=outputs,
                   params={"v9_dir": rel(v9), "repredict": not args.skip_repredict},
                   notes="v9 originals live outside the repository; their text artefacts are copied into "
                         "out/published_run_evidence/ with original paths and hashes in published_run_forensics.json")
    print(md)
    return 0


# ---------------------------------------------------------------- report


def render(j, v10_runs, v9_runs, perf_txt, readme_0819, split_cell, shuffle_cell, n20_cell, ev_summary) -> str:
    v9p = j["v9_present"]
    v9 = j.get("v9", {})
    v10 = j["v10"]
    V9D = "~/Coding/biolog_data_V9_08192025 copy"
    P10 = "pipeline/putida/biolog_data_V10_trained_on_all_data"
    sf = j["source_facts"]

    def fact(key):
        return "\n".join(f"  - `{f['file']}:{f['line']}` — `{f['text']}`" + (f" — {f['note']}" if f["note"] else "")
                         for f in sf if f["key"] == key)

    L = []
    w = L.append
    w("# Published D-MPNN run — forensic reconstruction (spec 031 TG-01)\n")
    w("> Generated by `analysis/putida/scripts/20_published_run_forensics.py`. FR-032, FR-033.")
    w("> Read-only with respect to every source (ADR-021). Nothing here is a re-training or a reproduction attempt; "
      "the only computation on models is re-scoring the **stored** checkpoints on the **stored** test file.\n")

    w("## 0. The single most important finding\n")
    if v9p:
        ms = v9["metrics_stored_preds"]
        w(f"The published AUROC {ms['auroc']:.4f} / AUPRC {ms['auprc_trapezoid']:.4f} (n = {ms['n']}) was **not** produced by the "
          f"run stored in the repository. The repository copy (`{P10}/`) is a *later* retrain on **all 261 compounds** "
          f"(`data_path = activity_shuffled.csv` in all {v10['n_checkpoint_runs']} `args.json`), started "
          f"{v10_runs.trained_at.iloc[0]} — about five hours **after** `performance_results.txt` was written. "
          f"Any score of those checkpoints on the 52 compounds is in-sample "
          f"(AUROC {v10['in_sample_metrics_on_v9_test52']['auroc']:.3f} on the 52).\n")
        w(f"The run that does produce 0.868 survives only **outside the repository**, in `{V9D}/`. Its stored predictions "
          f"`chemprop/test_20_results_rdkit.csv` against `activity_20.csv` give exactly AUROC {ms['auroc']} / AUPRC "
          f"{ms['auprc_trapezoid']}; the 52 scores printed in `{P10}/eval_V1.ipynb` match them to "
          f"{v9.get('nb_scores_max_abs_diff_vs_v9_preds', float('nan')):.1e}. Its text artefacts are now copied under "
          f"`analysis/putida/out/published_run_evidence/` (originals' paths, mtimes and SHA-256 in `published_run_forensics.json`). "
          f"**The user should archive that directory (including its 10 checkpoints, 69 MB) — it is the only copy of the published model.**\n")
    else:
        w(f"The external V9 directory was not found; the stored repository run (`{P10}/`) is a retrain on all data and cannot "
          "be the source of the 52-compound metric. Most answers below are therefore UNDETERMINABLE.\n")

    w("## 1. The seven questions\n")
    w("| # | Question | Status | Answer | Evidence |")
    w("|---|---|---|---|---|")
    if v9p:
        r9 = v9_runs
        w(f"| 1 | Dataset trained on | **ANSWERED** | `activity_80.csv`, {v9['n_activity_80']} rows: an 80% row sample of "
          f"`activity_shuffled.csv` (261 rows), which is a row permutation of `activity.csv`, itself byte-identical to "
          f"`Data/Data with SMILES/activity_putida.csv` (combined Biolog + Fitness-Browser table, not deduplicated by structure). "
          f"80 ∪ 20 = shuffled exactly: {v9['80_plus_20_equals_shuffled']}. | `{V9D}/chemprop/checkpoints_rdkit/*/args.json` "
          f"(`data_path`), `{P10}/data_analysis_V2.ipynb` cells {shuffle_cell and shuffle_cell['i']}, {split_cell and split_cell['i']} |")
        w(f"| 2 | Split method, seeded? | **ANSWERED** | Outer 80/20: `df.sample(frac=0.8)` then `df.drop(df_80.index)` — "
          f"**unseeded** (no `random_state`, no global seed; the preceding shuffle `df.sample(frac=1)` is also unseeded). "
          f"Not stratified, not grouped by structure. The partition is *recoverable as files* "
          f"(`activity_80.csv`/`activity_20.csv`) but **not regenerable**. Inside training, chemprop `--split_type random` "
          f"80/10/10 of the 209 rows at each `--seed` (val {r9.val_n.iloc[0]}, internal test {r9.internal_test_n.iloc[0]}) "
          f"selects the best epoch. | `data_analysis_V2.ipynb` cell {split_cell and split_cell['i']}; `args.json` `split_type`, `split_sizes` |")
        w(f"| 3 | Seeds | **ANSWERED** (training) / **UNDETERMINABLE** (outer split) | 10 models, `--seed` = "
          f"{', '.join(map(str, r9.seed))}; `--pytorch_seed` = {sorted(set(r9.pytorch_seed))} for **all ten** (default, never "
          f"passed). So all members share the same weight-initialisation RNG seed and differ only by inner split and "
          f"loader order. The outer 80/20 split has no seed. | `args.json` `seed`, `pytorch_seed`, `reproducibility.command_line` |")
        hp = v9["hyperparameters"]
        rl = v9["readme_hyperopt_line"]
        w(f"| 4 | Hyperparameters; hyperopt; did tuning see the test set? | Values **ANSWERED**; tuning data **UNDETERMINABLE** | "
          f"`hyperparameters.json` = depth {hp['depth']}, hidden {hp['hidden_size']}, ffn_hidden {hp['ffn_hidden_size']}, "
          f"ffn_num_layers {hp['ffn_num_layers']}, dropout {hp['dropout']}; epochs {r9.epochs.iloc[0]} (default), batch 50, "
          f"lr defaults. These are values from the chemprop `basic` hyperopt grid (q=100 / 0.05), and the file was written "
          f"{j['mtimes'].get(V9D + '/chemprop/hyperparameters.json')} — 10.5 min after `activity_80.csv` and 1 min before training. "
          f"No hyperopt log, trial directory or command record survives. The only written command is a **how-to template** "
          f"(`readme_07312025.md:{rl['line']}`: `{rl['text']}`; byte-identical to the copy in `~/Coding/biolog_data_V6/`, dated 2025-07-31, i.e. written before this run) — it names `activity_80.csv`, "
          f"`--num_iters 20` and **no RDKit features**, but it is not a log. If it was followed, tuning did not see the 52; "
          f"its objective would still have been the internal-test score of a random split of the 209. "
          f"Whether hyperopt used `activity_80.csv` or `activity_shuffled.csv` (which contains the 52) **cannot be established**. "
          f"For contrast, V10's `hyperparameters.json` (hidden {v10['hyperparameters']['hidden_size']}) was produced by "
          f"`chemprop_hyperopt --data_path activity_shuffled.csv --num_iters 10` according to the hand-written command block of `{P10}/readme_08192024.md` (a note, not a log) — i.e. on all data. | "
          f"`{V9D}/chemprop/hyperparameters.json`; mtimes §3 |")
        w(f"| 5 | Ensemble size / num_folds | **ANSWERED** | 10 separate `chemprop_train` calls (`--ensemble_size 1`, `num_folds` 1), "
          f"seeds 0–9, averaged by `chemprop_predict --checkpoint_dir checkpoints_rdkit`. **Manuscript says an ensemble of 5** "
          f"(`GNN_manuscript /June2026/GNN manuscript.md:{j['manuscript']['line']}`) — contradicted by the artefacts. "
          f"`--num_folds` was not used, so the seed+fold re-splitting defect (§2) did not affect this run. | `args.json` `ensemble_size`, `num_folds`; "
          f"10 × `fold_0/model_0/model.pt` |")
        w(f"| 6 | `--class_balance`; `rdkit_2d_normalized` | **ANSWERED** | `class_balance = {sorted(set(r9.class_balance))}`; "
          f"`features_generator = {r9.features_generator.iloc[0]}` with `no_features_scaling = {r9.no_features_scaling.iloc[0]}`, "
          f"all ten models. | `args.json` |")
        c20 = v9["class_counts_20"]
        lk = v9["leakage_80_vs_20"]
        w(f"| 7 | Test-set size | **ANSWERED** | 52 compounds ({c20.get(0)} negative / {c20.get(1)} positive), "
          f"= `activity_20.csv`; `test_20.csv` is the same SMILES without labels ({v9['test_20_smiles_equal_activity_20']}). "
          f"Exact-SMILES overlap with training: {v9['80_20_exact_smiles_overlap']}; **same structure (canonical isomeric) in training: "
          f"{lk['isomeric']['n_test_with_structure_in_train']}; same stereo-stripped skeleton in training: "
          f"{lk['stereo_stripped']['n_test_with_structure_in_train']}** (label agrees in "
          f"{lk['stereo_stripped'].get('label_agree', 0)}). | `{V9D}/activity_20.csv`; this script |")
    else:
        for i, q in enumerate(["Dataset", "Split", "Seeds", "Hyperparameters/tuning", "Ensemble", "class_balance/rdkit", "Test size"], 1):
            w(f"| {i} | {q} | UNDETERMINABLE | V9 directory not available | — |")
    w("")

    if v9p:
        lk = v9["leakage_80_vs_20"]["stereo_stripped"]
        w("### Leakage inside the published 80/20 split\n")
        w(f"The outer split was by row, not by structure, on a table with duplicate structures and stereo-groups (ADR-017). "
          f"{lk['n_test_with_structure_in_train']} of the 52 test compounds have their stereo-stripped skeleton in the 209 training "
          f"rows: {', '.join('`'+s+'`' for s in lk['smiles'])}.")
        if "metrics_excluding_shared" in lk:
            me = lk["metrics_excluding_shared"]
            w(f"Dropping them, the same stored predictions give AUROC {me['auroc']:.3f} / AUPRC {me['auprc_trapezoid']:.3f} "
              f"(n = {me['n']}). This is descriptive only; it is not a corrected estimate (FR-033).")
        w("")
        w("### Variance visible in the stored run\n")
        w(f"Each of the ten V9 members also scored its own 21-compound internal test split: AUROC mean "
          f"{v9['internal_test_auc_mean']:.3f}, SD {v9['internal_test_auc_sd']:.3f}, range "
          f"{v9_runs.internal_test_auc.min():.3f}–{v9_runs.internal_test_auc.max():.3f}. The V10 retrain on all data shows "
          f"{v10['internal_test_auc_mean']:.3f} ± {v10['internal_test_auc_sd']:.3f} on its 27-compound internal splits. "
          f"Best-validation epochs range {v9_runs.best_epoch.min()}–{v9_runs.best_epoch.max()} of 30.\n")

    w("## 2. Verified facts from the installed chemprop 1.7.1 source\n")
    w(f"Installed package: `{j['chemprop_source_root']}` (editable install; local diff vs tag v1.7.1 touches only "
      "`torch.load(..., weights_only=False)` in `utils.py`, a warnings filter in `train/run_training.py`, and `python_requires` "
      "in `setup.py` — the identical patch is present in the vendored copy under `pipeline/`).\n")
    w("- **`--num_folds` re-splits at `seed + fold`** (CONFIRMED):"); w(fact("num_folds_seed"))
    w("- **`--seed` and `--pytorch_seed` are independent, both default 0** (CONFIRMED):"); w(fact("seeds"))
    w("- **`--class_balance` epoch length = 2·min(n_pos, n_neg)** (CONFIRMED):"); w(fact("class_balance"))
    w("- **`rdkit_2d_normalized` requires `--no_features_scaling`** (CONFIRMED — raises `ValueError`):"); w(fact("rdkit_norm"))
    hv = j["heavy_atoms"]
    w(f"- **`MIN_ATOMS=15` — CORRECTION to spec 031 FR-025.** The module constant is 15, but `interpret()` overwrites it "
      f"with `--min_atoms`, whose default is **8**; it is a CLI argument, not hard-coded:"); w(fact("min_atoms"))
    w(f"  - Heavy-atom counts in `activity_putida.csv` (n = {hv['n']}): median {hv['median']:.0f}; "
      f"≤ 8: {hv['frac_le_8']:.0%}; ≤ 15: {hv['frac_le_15']:.0%}; ≤ 20 (`max_atoms`): {hv['frac_le_20']:.0%}. "
      f"With the default `min_atoms` 8, molecules of ≤ 8 heavy atoms cannot be reduced, so whole-molecule rationales are "
      f"still expected for a large fraction. FR-025's wording should be amended to “`--min_atoms` default 8 (module constant "
      f"15 is overridden)”; the run should record the value it used.")
    w("- **Predetermined folds** (the format differs from `[[train, val, test]]`):"); w(fact("predetermined"))
    w("- **`index_predetermined` / `--crossval_index_file`** (do not use — it couples the split to `--seed`):"); w(fact("index_predetermined"))
    w("- **Hyperopt**:"); w(fact("hyperopt"))
    w("- **Determinism**:"); w(fact("determinism"))
    w("")

    w("## 3. Timeline (file modification times, local clock)\n")
    w("| mtime | file |"); w("|---|---|")
    for k, v in j["mtimes"].items():
        w(f"| {v} | `{k}` |")
    w("\nmtimes on Google-Drive-synced and copied directories can be reset by copying; they are used here only for ordering "
      "within one directory, where they agree with the `reproducibility.time` stamps inside `args.json`.\n")

    w("## 4. Checkpoints under the installed environment\n")
    if v9p and "checkpoints_load_under_installed" in v9:
        w(f"- V9 (published) checkpoints load under the installed chemprop 1.7.1 / torch / rdkit: "
          f"**{v9['checkpoints_load_under_installed']}**. Re-scoring `test_20.csv` reproduces the stored predictions with max "
          f"|Δ| = {v9['repredict_max_abs_diff']:.1e}, giving AUROC {v9['metrics_repredicted']['auroc']} / AUPRC "
          f"{v9['metrics_repredicted']['auprc_trapezoid']}. (The original run used a Python 3.9.6 venv with torch 2.8.0, "
          "rdkit 2025.3.5, descriptastorus 2.8.0 — `.venv/lib/*/site-packages` of the run directory.)")
    if "checkpoints_load_under_installed" in v10:
        w(f"- V10 (repository) checkpoints load: **{v10['checkpoints_load_under_installed']}**; re-scoring "
          f"`activity_shuffled.csv` reproduces `test_20_results_rdkit.csv` ({v10['preds_rows']} rows — the file name is "
          f"misleading; it is an all-data in-sample prediction) with max |Δ| = {v10['repredict_max_abs_diff']:.1e}.")
    w("")

    w("## 5. Discrepancies the manuscript methods must absorb\n")
    m = j["manuscript"]
    w(f"`GNN_manuscript /June2026/GNN manuscript.md:{m['line']}` states: 80/20 split ({'stated' if m['claims_80_20'] else '—'}); "
      "Bayesian optimisation over hidden size 300–1600 and depth 2–6; an ensemble of 5; and 2,000 seed-scan models.")
    w("- **Ensemble**: the artefacts show **10** members, not 5.")
    w("- **Search space**: chemprop 1.7.1's `basic` space is hidden 300–2400 (hard-coded); the selected 700 lies in both. "
      "The \"number of message-passing steps (2–5)\" in the text is the same parameter as depth; the code searches depth 2–6.")
    w("- **Tuning data and budget**: not recoverable (Q4).")
    w("- **Split**: unseeded, unstratified, row-level (not structure-level); leakage as above.")
    w("- **2,000-seed scan**: no artefact for it exists in either run directory.")
    w("- `readme_08192024.md` contains two inconsistent accounts of the session: hand-written commands (all-data hyperopt "
      "with `--num_iters 10`, train and predict on `activity_shuffled.csv`) matching V10, and an \"auto-generated summary\" "
      "(seeded split with `random_state=1`, `--num_iters 20` on `activity_80.csv`) that matches **neither** the notebook "
      "(unseeded) nor V10's `args.json`. The summary is not evidence. It is also dated 2024 while every artefact is 2025.\n")

    w("## 6. What this means for spec 031\n")
    w("- The published 0.868 is a single, unseeded, row-level 52-compound holdout scored by a 10-member ensemble whose "
      "hyperparameters came from a search of unknown data. It is **regenerable only from the external V9 checkpoints**, not "
      "from any seed. FR-033 stands: spec 031 replaces it, it does not reproduce it.")
    w("- The repository's `pipeline/putida/biolog_data_V10_trained_on_all_data/` checkpoints must never be scored on any of "
      "the 261 compounds as if out-of-sample.")
    w("- FR-025 needs the `min_atoms` correction in §2. The FR-006 hidden-size cap (≤ 600) cannot be expressed through "
      "the `chemprop_hyperopt` CLI (hard-coded 300–2400); see the TG-02 notes.")
    return "\n".join(L) + "\n"


if __name__ == "__main__":
    raise SystemExit(main())
