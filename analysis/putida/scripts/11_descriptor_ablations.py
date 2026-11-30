#!/usr/bin/env python
"""Spec 030 TG-03 -- the two descriptor ablations (FR-003, FR-007).

1. **Neutral-form ablation** (``descriptors_neutral_ablation.csv``). The full
   10_descriptors.py protocol (same conformer, xTB/ALPB and Boltzmann settings) on
   the *uncharged* form of each structure: RDKit Uncharger on the largest fragment,
   xTB charge = the resulting formal charge. This bounds the published run's
   protonation error. Permanent cations (quaternary ammonium) cannot be
   neutralised; they keep their charge and are flagged by ``net_charge != 0``.
   Where the uncharged form is the very species the pH-7 run already computed
   (e.g. sugars, polyols), the pH-7 checkpoint is reused rather than recomputed --
   identical species, identical protocol, identical seed -- and the row carries
   ``reused_from_form = ph7``.

2. **Lowest-energy-conformer ablation** (``descriptors_minconf_ablation.csv``).
   The descriptors of the single lowest xTB-energy conformer of the pH-7 ensemble,
   read from the 10_descriptors.py checkpoints (no recompute).

Both files are emitted on the **same rows**: the structures complete in the pH-7
run *and* the neutral run. The downstream metric delta is computed by the
modelling scripts (TG-05), not here.

Usage:
    python analysis/putida/scripts/11_descriptor_ablations.py --workers 8 \
        --window-kcal 10 --max-xtb-confs 50
"""

from __future__ import annotations

import argparse
import importlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import CANONICAL_LABELS, OUT_DIR, write_dataframe, write_manifest, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

d10 = importlib.import_module("10_descriptors")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--window-kcal", type=float, default=10.0)
    ap.add_argument("--max-xtb-confs", type=int, default=50)
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--assemble-only", action="store_true")
    args = ap.parse_args()
    d10.PROTOCOL["xtb_window_kcal_mmff"] = args.window_kcal
    d10.PROTOCOL["xtb_max_conformers"] = args.max_xtb_confs

    structures = d10.load_structures()
    t0 = time.time()
    if not args.assemble_only:
        d10.run("neutral", structures, args.workers, args.window_kcal, args.max_xtb_confs,
                retry_failed=args.retry_failed, reuse_form="ph7")
    wall = time.time() - t0
    if args.assemble_only:  # keep the compute run's wall time, recorded in its log
        import re
        log = d10.CKPT_ROOT / "run_neutral.log"
        m = re.findall(r"form=neutral: finished in (\d+)s wall", log.read_text()) if log.exists() else []
        wall = float(m[0]) if m else None

    ph7, ph7_fail, ph7_missing, _ = d10.collect("ph7", structures, mode="boltzmann")
    neu, neu_fail, neu_missing, neu_secs = d10.collect("neutral", structures, mode="boltzmann")
    mc, _, _, _ = d10.collect("ph7", structures, mode="minconf")

    common = sorted(set(ph7["inchikey"]) & set(neu["inchikey"]))
    neu = neu[neu["inchikey"].isin(common)].sort_values("smiles_canonical").reset_index(drop=True)
    mc = mc[mc["inchikey"].isin(common)].sort_values("smiles_canonical").reset_index(drop=True)
    assert list(neu["inchikey"]) == list(mc["inchikey"]), "ablation files must share rows"

    p_neu = out_path("descriptors_neutral_ablation.csv")
    p_mc = out_path("descriptors_minconf_ablation.csv")
    write_dataframe(neu, p_neu)
    write_dataframe(mc, p_mc)

    dropped = sorted(set(ph7["inchikey"]) - set(common))
    summary = {
        "spec": "030 TG-03",
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "n_structures": len(structures),
        "n_rows_both_ablations": len(common),
        "ph7_complete_but_dropped_from_ablations": [
            {"inchikey": k, "smiles_canonical": ph7.loc[ph7.inchikey == k, "smiles_canonical"].iloc[0]}
            for k in dropped],
        "neutral_failures": neu_fail,
        "neutral_not_run": neu_missing,
        "neutral_rows_reused_from_ph7": int((neu["reused_from_form"] == "ph7").sum()),
        "neutral_rows_recomputed": int((neu["reused_from_form"] != "ph7").sum()),
        "neutral_rows_nonzero_charge": neu.loc[neu["net_charge"] != 0, ["smiles_canonical", "species_smiles", "net_charge"]]
        .to_dict(orient="records"),
        "neutral_wall_seconds": wall,
        "neutral_sum_compound_seconds": float(sum(neu_secs)),
        "protocol": d10.PROTOCOL,
        "minconf_rule": "conformer with the lowest xTB GFN2/ALPB(water) total energy in the pH-7 ensemble; "
        "no _sd columns (single conformer)",
    }
    p_sum = out_path("descriptors_ablations_summary.json")
    write_text(p_sum, json.dumps(summary, indent=2, default=str) + "\n")
    write_manifest("11_descriptor_ablations", inputs={"labels": CANONICAL_LABELS},
                   outputs={"neutral": p_neu, "minconf": p_mc, "summary": p_sum},
                   params={"window_kcal": args.window_kcal, "max_xtb_confs": args.max_xtb_confs,
                           "seed": d10.PROTOCOL["embed_random_seed"]})
    print(f"ablations: {len(common)} shared rows; neutral failures {len(neu_fail)}; "
          f"dropped from ablations {len(dropped)}")


if __name__ == "__main__":
    main()
