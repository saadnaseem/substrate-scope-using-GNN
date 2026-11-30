#!/usr/bin/env python
"""chemprop_interpret rationales -- hypothesis-generating only (spec 031 TG-09, FR-025, FR-026).

Run with the **chemprop** interpreter. For each repeat-0 primary cell of the pre-registered
arm (``rdkit``, ``combined``), the cell's own 5-member ensemble -- trained without the cell's
test compounds -- is interpreted on that cell's test compounds, so every compound is explained
by a model that never saw it.

Facts recorded with the output (ADR-024):
* ``interpret.py`` defines ``MIN_ATOMS = 15`` but the CLI's ``--min_atoms`` (default 8)
  overrides it; this run uses ``--min_atoms 8 --max_atoms 20 --prop_delta 0.5``. A third of
  this dataset has <= 8 heavy atoms, so many rationales are empty or the whole molecule. The
  threshold is **not** lowered to manufacture rationales.
* chemprop only searches for rationales where the predicted probability exceeds
  ``prop_delta``, i.e. for positive predictions.
* Rationales describe what the model attends to. They are NOT biochemical mechanism
  (mission §9); nothing here is a transporter or pathway claim.

Outputs: out/interpret_dmpnn.csv, out/interpret_dmpnn_summary.json,
out/manifest_25_dmpnn_interpret.json (fold, prediction and checkpoint hashes).

``--manifest-only`` re-hashes the committed artefacts without re-interpreting.
"""

from __future__ import annotations

import hashlib
import importlib
import json
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import pandas as pd
from rdkit import Chem

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import (  # noqa: E402
    N_FOLDS, OUT_DIR, PHASE_P_ROOT, file_hash, unlist_smiles, write_dataframe, write_manifest,
    write_text,
)
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

H = importlib.import_module("21_dmpnn_harness")
ARGS = ["--property_id", "1", "--min_atoms", "8", "--max_atoms", "20", "--prop_delta", "0.5"]


def cell_fingerprint(cell: Path, smiles: list[str]) -> str:
    """SHA-256 over the ensemble checkpoints and the exact input SMILES of one cell.

    Written beside the cached stdout. Without it a cell retrained after the cache was
    written would silently contribute explanations from the previous model, which is
    hidden state the artefacts could not reveal.
    """
    ck = sorted((cell / "final").rglob("*.pt"))
    parts = [f"{p.relative_to(cell)}:{file_hash(p)}" for p in ck]
    parts.append("args:" + " ".join(ARGS))
    parts.append("smiles:" + hashlib.sha256("\n".join(smiles).encode()).hexdigest())
    return hashlib.sha256("\n".join(parts).encode()).hexdigest()


def parse_interpret_stdout(stdout: str, name: str, smi: pd.Series, te: pd.DataFrame) -> pd.DataFrame:
    """Parse chemprop_interpret output into rows keyed by InChIKey, or abort.

    Split out of :func:`run_cell` so the three failure modes that cost the 2026-10-13 run
    (list-repr SMILES, SMILES that map to no test compound, SMILES RDKit cannot parse) are
    reachable from a test without a trained checkpoint.
    """
    lines = [ln for ln in stdout.splitlines() if ln.count(",") >= 2 and not ln.startswith("smiles")]
    rows = []
    for ln in lines:
        parts = ln.split(",")
        rows.append(dict(cell=name, smiles=unlist_smiles(parts[0]), score=parts[1],
                         rationale=unlist_smiles(parts[2]) if len(parts) > 2 else "",
                         rationale_score=parts[3] if len(parts) > 3 else ""))
    out = pd.DataFrame(rows)
    if out.empty:
        return out
    ik = dict(zip(smi.to_numpy(), smi.index))
    out["inchikey"] = out.smiles.map(ik)
    # Every explained compound must map back to a test compound. A NaN here means the merge
    # below would attach no label or score to it, and the summary would describe nothing.
    unmapped = out[out.inchikey.isna()].smiles.tolist()
    if unmapped:
        raise RuntimeError(f"{name}: {len(unmapped)} interpreted SMILES do not map to a test compound, "
                           f"e.g. {unmapped[:3]}")
    out = out.merge(te[["inchikey", "y_true", "y_score"]], on="inchikey", how="left")
    mols = [Chem.MolFromSmiles(s) for s in out.smiles]
    bad = [s for s, m in zip(out.smiles, mols) if m is None]
    if bad:
        raise RuntimeError(f"{name}: RDKit cannot parse {len(bad)} SMILES, e.g. {bad[:3]}")
    out["heavy_atoms"] = [m.GetNumHeavyAtoms() for m in mols]
    return out


def run_cell(k: int) -> pd.DataFrame:
    name = f"rdkit__combined__random__r0f{k}"
    cell = PHASE_P_ROOT / "runs" / "dmpnn" / name
    P = pd.read_csv(cell / "preds.csv")
    te = P[P.role == "outer_test"]
    sp = pd.read_csv(out_path("splits_combined_random.csv"))
    smi = sp.set_index("inchikey").smiles_canonical
    inputs = smi.loc[te.inchikey].to_numpy().tolist()
    # The interpretation is ~1 h per cell; its raw stdout is cached inside the Phase P tree so a
    # parsing defect need not cost a re-run (the 2026-10-13 run lost ~5 h to one), and an
    # interrupted run resumes like the 21 and 13 harnesses do. The cache is keyed to the
    # checkpoints and inputs it was produced from, so a retrained cell invalidates it.
    #
    # The committed stdout files have no committed stamp, because which checkpoints produced
    # them cannot be established after the fact. A clean checkout therefore re-interprets
    # rather than trusting them, which also needs the checkpoints (git-ignored). REPRODUCE.md
    # states this; the cache helps only within a working tree that already trained the cells.
    cached = cell / "interpret_stdout.txt"
    stamp = cell / "interpret_stdout.sha256"
    want = cell_fingerprint(cell, inputs)
    have = stamp.read_text().strip() if stamp.is_file() else None
    if cached.is_file() and have == want:
        stdout = cached.read_text()
    else:
        if cached.is_file() and have != want:
            print(f"{name}: cached interpretation is stale ({have} != {want}); re-running", flush=True)
        work = H.SCRATCH / "interpret" / name
        shutil.rmtree(work, ignore_errors=True)
        work.mkdir(parents=True)
        pd.DataFrame(dict(smiles=inputs)).to_csv(work / "in.csv", index=False)
        cmd = [str(H.BIN / "chemprop_interpret"), "--data_path", str(work / "in.csv"),
               "--checkpoint_dir", str(cell / "final"), *ARGS, *H.RD, "--no_cuda"]
        r = subprocess.run(cmd, capture_output=True, text=True, env=H.ENV)
        if r.returncode != 0:
            raise RuntimeError(f"{name}: chemprop_interpret exited {r.returncode}\n{r.stderr[-2000:]}")
        stdout = r.stdout
        write_text(cached, stdout)
        write_text(stamp, want + "\n")
    return parse_interpret_stdout(stdout, name, smi, te)


def _artefact_mtime(path) -> str | None:
    """Modification time of an output, so a late manifest can date the run it describes."""
    from datetime import datetime, timezone
    return (datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds")
            if path.is_file() else None)


def write_run_manifest(manifest_only: bool = False) -> None:
    """Hash the folds, the per-cell predictions and the ensemble checkpoints behind the output.

    The rationales depend on five trained ensembles that are not themselves committed
    (checkpoints are git-ignored, ~3.6 GB), so their hashes are the only record tying the
    artefact to the models that produced it.
    """
    inputs: dict[str, Path] = {"splits": out_path("splits_combined_random.csv")}
    params_cells = {}
    for k in range(N_FOLDS):
        name = f"rdkit__combined__random__r0f{k}"
        cell = PHASE_P_ROOT / "runs" / "dmpnn" / name
        inputs[f"preds_r0f{k}"] = cell / "preds.csv"
        sp = pd.read_csv(out_path("splits_combined_random.csv")).set_index("inchikey").smiles_canonical
        te = pd.read_csv(cell / "preds.csv").query("role == 'outer_test'")
        params_cells[name] = cell_fingerprint(cell, sp.loc[te.inchikey].to_numpy().tolist())
    write_manifest(
        "25_dmpnn_interpret",
        inputs=inputs,
        outputs={"rationales": out_path("interpret_dmpnn.csv"),
                 "summary": out_path("interpret_dmpnn_summary.json")},
        params={"settings": " ".join(ARGS), "arm": "rdkit", "variant": "combined",
                "split_type": "random", "repeat": 0, "n_cells": N_FOLDS,
                "cell_fingerprints": params_cells,
                # A manifest written after the fact hashes the artefacts as they are now, not
                # as they were at run time. A reader must be able to tell the two apart.
                "manifest_only": manifest_only,
                "artefact_mtime_utc": _artefact_mtime(out_path("interpret_dmpnn.csv"))},
        notes=("Hypothesis-generating only (FR-026). Each cell's test compounds are interpreted by "
               "that cell's own ensemble, which never saw them. cell_fingerprints hash the ensemble "
               "checkpoints and input SMILES; a retrained cell changes its fingerprint and "
               "invalidates the cached stdout."
               + (" MANIFEST WRITTEN AFTER THE RUN (--manifest-only): the hashes are of the "
                  "committed artefacts as they stand now; that they are the inputs the run "
                  "actually used is not demonstrated by this manifest. artefact_mtime_utc gives "
                  "the output's modification time." if manifest_only else "")),
    )


def main(manifest_only: bool = False) -> int:
    if manifest_only:
        # Re-hash the committed artefacts without re-running the ~5 h interpretation. Used when
        # the manifest is added after the run, never to claim a fresh run.
        write_run_manifest(manifest_only=True)
        return 0
    with ProcessPoolExecutor(N_FOLDS) as ex:
        res = pd.concat(list(ex.map(run_cell, range(N_FOLDS))), ignore_index=True)
    res["score"] = pd.to_numeric(res.score, errors="coerce")
    positive = res[res.score > 0.5]
    empty = positive.rationale.isin(["", "None", "nan"]) | positive.rationale.isna()
    whole = positive.rationale == positive.smiles
    summ = dict(
        n_compounds=int(len(res)), n_positive_predictions=int(len(positive)),
        empty_rationale_rate=round(float(empty.mean()), 4) if len(positive) else None,
        whole_molecule_rationale_rate=round(float(whole.mean()), 4) if len(positive) else None,
        frac_heavy_atoms_le_8=round(float((res.heavy_atoms <= 8).mean()), 4),
        settings=" ".join(ARGS),
        label="HYPOTHESIS-GENERATING ONLY. Rationales describe the model, not biochemical mechanism (FR-026).",
        min_atoms_note="interpret.py defines MIN_ATOMS=15 but --min_atoms (default 8) overrides it (ADR-024).",
    )
    write_dataframe(res, out_path("interpret_dmpnn.csv"))
    write_text(out_path("interpret_dmpnn_summary.json"), json.dumps(summ, indent=2) + "\n")
    write_run_manifest()
    print(json.dumps(summ, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(manifest_only="--manifest-only" in sys.argv))
