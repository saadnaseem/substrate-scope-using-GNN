#!/usr/bin/env python
"""Step 04 -- MORFEUS v2 descriptors for every descriptor-eligible compound in out/compounds.csv.

The protocol is **the manuscript's, unchanged**: this script imports
``vendor/10_descriptors.py`` (a verbatim copy of the manuscript's
``analysis/putida/scripts/10_descriptors.py``) and calls its ``process_compound`` for each
structure (pH 7.0 dominant microstate by Dimorphite-DL -> ETKDGv3 ensemble -> MMFF94 ->
GFN2-xTB/ALPB(water) optimisation of the low-energy window -> morfeus SASA / Dispersion /
BuriedVolume / XTB -> Boltzmann average at 298.15 K, with the ensemble SD of every descriptor).
Nothing in that file is edited.

Reuse: where a compound's pH 7 species is identical to one the manuscript already computed
(``analysis/putida/runs/descriptors/ph7``, present only inside the private manuscript
repository; set ``MANUSCRIPT_CKPT_PH7`` to point elsewhere), that checkpoint is reused through the upstream
``reuse_from`` path, which re-checks the species string before copying -- so a P. putida
compound has byte-identical descriptors here and in the manuscript.

Checkpoints: runs/descriptors/ph7/<InChIKey>.json (one per compound; the run is resumable).
Outputs: out/descriptors_morfeus_v2.csv, out/descriptors_failures.csv

Usage:
    python template_biolog/scripts/04_descriptors.py --workers 8          # compute what is missing
    python template_biolog/scripts/04_descriptors.py --assemble-only      # just rebuild the CSVs
"""

from __future__ import annotations

import argparse
import json
import multiprocessing as mp
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _desc_worker import descriptor_module, work  # noqa: E402
from _lib import (CKPT, COMPOUNDS, ENC, MORFEUS, MORFEUS_FAILURES, MANUSCRIPT_CKPT_PH7, VENDOR,  # noqa: E402
                  RUNS, safe_path, trace)

WINDOW_KCAL, MAX_CONFS = 10.0, 50          # the manuscript's settings (descriptors_manifest.json)


def eligible() -> pd.DataFrame:
    c = pd.read_csv(COMPOUNDS, encoding=ENC)
    c = c[c.descriptor_eligible == "yes"].rename(columns={"model_smiles": "smiles_canonical"})
    return c[["smiles_canonical", "inchikey"]].drop_duplicates("inchikey").reset_index(drop=True)


def reuse_index() -> dict:
    """pH 7 species SMILES -> manuscript checkpoint path (read-only)."""
    idx = {}
    for p in sorted(MANUSCRIPT_CKPT_PH7.glob("*.json")):
        r = json.loads(p.read_text())
        if r.get("status") == "ok" and r.get("species_smiles"):
            idx.setdefault(r["species_smiles"], str(p))
    return idx


def run(structures: pd.DataFrame, workers: int, retry_failed: bool, limit: int | None, ckpt: Path = CKPT) -> None:
    D = descriptor_module()
    reuse = reuse_index()
    tasks, n_reuse = [], 0
    for r in structures.itertuples():
        p = ckpt / f"{r.inchikey}.json"
        if p.exists():
            prev = json.loads(p.read_text())
            if prev.get("status") == "ok" or not retry_failed:
                continue
        t = {"smiles_canonical": r.smiles_canonical, "inchikey": r.inchikey, "form": "ph7",
             "window_kcal": WINDOW_KCAL, "max_confs": MAX_CONFS}
        try:
            sp = D.assign_species(r.smiles_canonical, "ph7")["species_smiles"]
            if sp in reuse:
                t["reuse_from"] = reuse[sp]
                n_reuse += 1
        except Exception:  # noqa: BLE001 -- process_compound will record the failure properly
            pass
        tasks.append(t)
    # Reused ones are instant and go first; then smallest first, so the table is nearly complete
    # early and the few very large molecules (cyclodextrins, 66-88 heavy atoms) trail at the end.
    tasks.sort(key=lambda t: (0 if "reuse_from" in t else 1, D._size_key(t["smiles_canonical"])))
    if limit:
        tasks = tasks[:limit]
    print(f"[{datetime.now():%H:%M:%S}] {len(tasks)} to compute ({n_reuse} reuse a manuscript checkpoint), "
          f"{len(structures) - len(tasks)} already done, workers={workers}", flush=True)
    t0, done = time.time(), 0
    with mp.get_context("spawn").Pool(workers, maxtasksperchild=4) as pool:
        for rec in pool.imap_unordered(work, tasks):
            safe_path(ckpt / f"{rec['inchikey']}.json").write_text(json.dumps(rec, indent=1) + "\n")
            done += 1
            print(f"[{datetime.now():%H:%M:%S}] {done}/{len(tasks)} {rec['status']:6s} {rec['seconds']:7.1f}s "
                  f"nconf={rec.get('n_xtb_conformers')} q={rec.get('net_charge')} "
                  f"{'reused ' if rec.get('reused_from_form') else ''}{rec['smiles_canonical'][:60]}"
                  + (f"  REASON={rec['failure_reason']}" if rec["status"] != "ok" else ""), flush=True)
    print(f"[{datetime.now():%H:%M:%S}] finished in {time.time() - t0:.0f}s wall", flush=True)


def assemble(structures: pd.DataFrame, ckpt_root: Path = RUNS / "descriptors", out: Path = MORFEUS,
             out_fail: Path = MORFEUS_FAILURES) -> dict:
    D = descriptor_module()
    D.CKPT_ROOT = ckpt_root                     # collect() resolves <CKPT_ROOT>/ph7/<key>.json
    df, failures, missing, seconds = D.collect("ph7", structures, mode="boltzmann")
    df.to_csv(safe_path(out), index=False, encoding=ENC)
    fail = pd.DataFrame(failures + [dict(m, species_smiles="", reason="not computed yet") for m in missing],
                        columns=["smiles_canonical", "inchikey", "species_smiles", "reason"])
    fail.to_csv(safe_path(out_fail), index=False, encoding=ENC)
    stats = dict(eligible=len(structures), ok=len(df), failed=len(failures), not_computed=len(missing),
                 reused=int(df.reused_from_form.notna().sum()) if len(df) else 0,
                 cpu_hours=round(sum(seconds) / 3600, 2))
    print(json.dumps(stats))
    return stats


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--assemble-only", action="store_true")
    ap.add_argument("--limit", type=int, default=None, help="compute at most N compounds (smoke test)")
    args = ap.parse_args()
    structures = eligible()
    if not args.assemble_only:
        run(structures, args.workers, args.retry_failed, args.limit)
    stats = assemble(structures)
    trace("MORFEUS v2 descriptors (step 04)",
          "Boltzmann-weighted 3D/xTB descriptors under the manuscript protocol, for the PM1-PM8 compounds",
          [(COMPOUNDS, f"{stats['eligible']} eligible structures"),
           (VENDOR / "10_descriptors.py", "protocol code, imported unmodified")],
          "python template_biolog/scripts/04_descriptors.py" + (" --assemble-only" if args.assemble_only else f" --workers {args.workers}"),
          [(MORFEUS, f"{stats['ok']} rows"), (MORFEUS_FAILURES, f"{stats['failed']} failed, {stats['not_computed']} not computed")],
          f"{stats['reused']} rows reuse a manuscript checkpoint (identical pH 7 species); "
          f"{stats['cpu_hours']} CPU-h recorded in checkpoints; window {WINDOW_KCAL} kcal/mol, max {MAX_CONFS} xTB conformers.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
