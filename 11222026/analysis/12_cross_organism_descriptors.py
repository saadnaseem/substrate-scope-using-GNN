"""Cross-organism MORFEUS/xTB descriptors (spec 003 FR-008).

Every structure of the four cross-organism datasets gets the spec-030 descriptors, computed by the
upstream `10_descriptors.py` imported unchanged (its `process_compound` and `collect`); only the
checkpoint location is redirected to local disk. A structure already computed for P. putida is
reused only when its pH-7 species is identical (the upstream `reuse_from` rule); everything else is
computed from scratch. Failures are checkpointed with their reason and never emitted as rows.

Checkpoints: ~/gnn_runs/11222026/cross_organism_descriptors/ph7/<inchikey>.json, one per structure,
written atomically. Rerunning skips finished structures (--retry-failed retries failures).
Output: input/cross_organism/descriptors_morfeus_cross_organism.csv,
        output/tables/cross_organism_descriptor_failures.csv,
        output/manifest_12_cross_organism_descriptors.json

    ~/miniconda3/envs/substrate-gnn/bin/python analysis/12_cross_organism_descriptors.py --workers 8
    ~/miniconda3/envs/substrate-gnn/bin/python analysis/12_cross_organism_descriptors.py --status
    MC_SMOKE=1 ... --limit 3        (separate checkpoint folder; no outputs written)
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import multiprocessing as mp
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ckpt import LOCAL, ROOT, RunLock, atomic_write_bytes, sha256  # noqa: E402

SMOKE = os.environ.get("MC_SMOKE") == "1"
UPSTREAM = ROOT.parent / "analysis/putida/scripts"
PUTIDA_CKPT = ROOT.parent / "analysis/putida/runs/descriptors/ph7"
DATA = ROOT / "input/cross_organism"
DATASETS = ("S_cerevisiae_merged", "S_cerevisiae_carbon", "E_coli_merged", "E_coli_carbon")
CKPT = LOCAL / ("smoke" if SMOKE else "") / "cross_organism_descriptors" / "ph7"
OUT_CSV = DATA / "descriptors_morfeus_cross_organism.csv"
OUT_FAIL = ROOT / "output/tables/cross_organism_descriptor_failures.csv"
MANIFEST = ROOT / "output/manifest_12_cross_organism_descriptors.json"
WINDOW_KCAL, MAX_CONFS, FORM = 10.0, 50, "ph7"  # the P. putida production settings (spec 030)


def _load_upstream():
    spec = importlib.util.spec_from_file_location("descriptors10", UPSTREAM / "10_descriptors.py")
    mod = importlib.util.module_from_spec(spec)
    sys.modules["descriptors10"] = mod
    spec.loader.exec_module(mod)
    mod.PROTOCOL["xtb_window_kcal_mmff"] = WINDOW_KCAL
    mod.PROTOCOL["xtb_max_conformers"] = MAX_CONFS
    return mod


D = _load_upstream()


def _proc(task: dict) -> dict:  # top-level so spawn workers can unpickle it
    return D.process_compound(task)


def structures() -> pd.DataFrame:
    frames = [pd.read_csv(DATA / f"{d}.csv", usecols=["smiles_canonical", "inchikey"]) for d in DATASETS]
    st = pd.concat(frames).drop_duplicates("inchikey").sort_values("inchikey").reset_index(drop=True)
    assert st.smiles_canonical.is_unique, "two InChIKeys share a SMILES"
    return st


def ckpt(inchikey: str) -> Path:
    return CKPT / f"{inchikey}.json"


def status_of(inchikey: str):
    p = ckpt(inchikey)
    if not p.exists():
        return None
    try:
        return json.loads(p.read_text()).get("status")
    except ValueError:
        return None  # partial file: treated as missing


def run(st: pd.DataFrame, workers: int, retry_failed: bool, limit: int) -> int:
    tasks = []
    for r in st.itertuples():
        s = status_of(r.inchikey)
        if s == "ok" or (s is not None and not retry_failed):
            continue
        t = dict(smiles_canonical=r.smiles_canonical, inchikey=r.inchikey, form=FORM,
                 window_kcal=WINDOW_KCAL, max_confs=MAX_CONFS)
        ref = PUTIDA_CKPT / f"{r.inchikey}.json"
        if ref.exists():
            t["reuse_from"] = str(ref)  # used only if the species matches (checked upstream)
        tasks.append(t)
    n_done = len(st) - len(tasks)
    sign = 1 if SMOKE else -1  # production: largest first (load balance); smoke: smallest first
    tasks.sort(key=lambda t: ("reuse_from" not in t, sign * D._size_key(t["smiles_canonical"])))
    if SMOKE and limit:  # one reuse case plus the smallest new structures
        reuse = [t for t in tasks if "reuse_from" in t][:1]
        tasks = reuse + [t for t in tasks if "reuse_from" not in t][: max(limit - len(reuse), 0)]
    if limit:
        tasks = tasks[:limit]
    CKPT.mkdir(parents=True, exist_ok=True)
    n_reuse = sum("reuse_from" in t for t in tasks)
    print(f"[{datetime.now():%F %T}] {len(tasks)} structures to compute ({n_reuse} with a P. putida "
          f"checkpoint), {n_done} done earlier, {workers} workers"
          f"{' [SMOKE]' if SMOKE else ''}", flush=True)
    fails, t0 = 0, time.time()
    with mp.get_context("spawn").Pool(workers, maxtasksperchild=4) as pool:
        for i, rec in enumerate(pool.imap_unordered(_proc, tasks), 1):
            atomic_write_bytes(ckpt(rec["inchikey"]), (json.dumps(rec, indent=1) + "\n").encode())
            fails += rec["status"] != "ok"
            print(f"[{datetime.now():%F %T}] {i}/{len(tasks)} {rec['status']:6s} {rec['seconds']:7.1f}s "
                  f"nconf={rec.get('n_xtb_conformers')} q={rec.get('net_charge')}"
                  f"{' reused' if rec.get('reused_from_form') else ''} {rec['smiles_canonical'][:60]}"
                  + (f"  REASON={rec['failure_reason']}" if rec["status"] != "ok" else ""), flush=True)
    print(f"[{datetime.now():%F %T}] finished in {time.time() - t0:.0f}s; {fails} failed", flush=True)
    return fails


def assemble(st: pd.DataFrame) -> None:
    D.CKPT_ROOT = CKPT.parent  # upstream ckpt_path(form, key) = CKPT_ROOT / form / key.json
    rows, failures, missing, seconds = D.collect(FORM, st)
    if missing:
        raise SystemExit(f"{len(missing)} structures have no checkpoint yet (e.g. {missing[0]['smiles_canonical']})")
    rows["is_zwitterion"] = rows["is_zwitterion"].astype(int)
    rows = rows.sort_values("inchikey").reset_index(drop=True)
    OUT_CSV.write_text(rows.to_csv(index=False))
    fail = pd.DataFrame(failures, columns=["smiles_canonical", "inchikey", "species_smiles", "reason"])
    for d in DATASETS:
        keys = set(pd.read_csv(DATA / f"{d}.csv").inchikey)
        fail[d] = fail.inchikey.isin(keys)
    OUT_FAIL.parent.mkdir(parents=True, exist_ok=True)
    OUT_FAIL.write_text(fail.to_csv(index=False))
    per_ds = {d: dict(structures=int(len(k := set(pd.read_csv(DATA / f"{d}.csv").inchikey))),
                      with_descriptors=int(rows.inchikey.isin(k).sum())) for d in DATASETS}
    man = dict(step="12_cross_organism_descriptors",
               written_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
               producer_sha256=sha256(Path(__file__)), upstream_sha256=sha256(UPSTREAM / "10_descriptors.py"),
               protocol=D.PROTOCOL, tool_versions=D.tool_versions(),
               n_structures=len(st), n_ok=len(rows), n_failed=len(failures),
               n_reused_from_putida=int(rows.reused_from_form.notna().sum()),
               compute_seconds_total=round(float(sum(seconds)), 1), per_dataset=per_ds,
               inputs={f"input/cross_organism/{d}.csv": sha256(DATA / f"{d}.csv") for d in DATASETS},
               outputs={str(p.relative_to(ROOT)): sha256(p) for p in (OUT_CSV, OUT_FAIL)})
    MANIFEST.write_text(json.dumps(man, indent=1, default=str) + "\n")
    print(f"wrote {OUT_CSV.relative_to(ROOT)}: {len(rows)} structures, {len(failures)} failed")
    for d, v in per_ds.items():
        print(f"  {d:22s} {v['with_descriptors']}/{v['structures']} with descriptors")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--retry-failed", action="store_true")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--assemble-only", action="store_true")
    args = ap.parse_args()
    st = structures()
    if args.status:
        s = pd.Series([status_of(k) for k in st.inchikey]).fillna("pending").value_counts()
        print(f"{len(st)} structures: " + ", ".join(f"{k} {v}" for k, v in s.items()))
        return 0
    if not args.assemble_only:
        with RunLock("cross_organism_descriptors" + ("_smoke" if SMOKE else "")):
            run(st, args.workers, args.retry_failed, args.limit)
    if SMOKE or args.limit:
        return 0
    assemble(st)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
