"""Pin the chemical classes, Tanimoto clusters and cross-validation folds (spec 001, roadmap F2).

Why this exists: every model in this paper must be scored on the same committed folds. This
script copies the upstream spec-029 fold files into input/upstream/ byte for byte, checks them
against the upstream manifest, and writes one tidy fold file plus the class/cluster table that
every later step reads. No new folds are drawn (spec 001 CON-002).

Split types (spec 001 FR-008, D-2 accepted in ADR-008):
  grouped  Tanimoto-cluster groups, 56 clusters (primary)
  random   stereo-group only, 188 groups (comparison)
  loco     leave-one-class-out, 10 classes over 5 folds (comparison)

Run from the 11222026/ folder:
    ~/miniconda3/envs/substrate-gnn/bin/python analysis/06_classes_splits.py
"""
import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem
from rdkit.Chem import rdFingerprintGenerator

ROOT = Path(__file__).resolve().parents[1]
UP = ROOT.parent / "analysis/putida/out"
PIN = ROOT / "input/upstream"
TABLE = ROOT / "input/analysis_table.csv"
ANNOT = PIN / "annotations_putida.csv"
OUT_CLASSES = ROOT / "input/classes_clusters.csv"
OUT_FOLDS = ROOT / "input/folds.csv"
OUT_SPLITS = ROOT / "output/tables/split_summary.csv"
OUT_CLASS_SUM = ROOT / "output/tables/class_summary.csv"
MANIFEST = ROOT / "output/manifest_06_classes_splits.json"

# this paper's split name -> upstream file stem
SPLITS = {"grouped": "tanimoto_cluster", "random": "random", "loco": "class_holdout"}
N_REPEATS, N_FOLDS = 5, 5


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def pin(name: str, expected: str | None) -> Path:
    """Copy an upstream file into input/upstream/ and check its hash (FR-003)."""
    src, dst = UP / name, PIN / name
    if not dst.exists():
        shutil.copy2(src, dst)
    got = sha256(dst)
    if sha256(src) != got:
        raise SystemExit(f"FR-003: pinned {name} differs from upstream; stop and investigate")
    if expected is not None and got != expected:
        raise SystemExit(f"FR-003: {name} hash {got[:12]} != upstream manifest {expected[:12]}")
    return dst


def ecfp4_counts(smiles: list[str]) -> np.ndarray:
    """ECFP4 count vectors, 2048 bits, achiral (as upstream si_leakage)."""
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=False)
    return np.array([gen.GetCountFingerprintAsNumPy(Chem.MolFromSmiles(s)) for s in smiles],
                    dtype=np.float32)


def minmax_to(Xa: np.ndarray, Xb: np.ndarray) -> np.ndarray:
    """MinMax similarity of every row of Xa to every row of Xb."""
    num = np.minimum(Xa[:, None, :], Xb[None, :, :]).sum(-1)
    den = np.maximum(Xa[:, None, :], Xb[None, :, :]).sum(-1)
    return np.divide(num, den, out=np.zeros_like(num), where=den > 0)


def main() -> None:
    PIN.mkdir(parents=True, exist_ok=True)
    manifest_up = pin("splits_manifest.json", None)
    up = json.loads(manifest_up.read_text())
    table = pd.read_csv(TABLE)
    keys = set(table.inchikey)
    if sha256(PIN / "dataset_combined.csv") != up["datasets"]["combined"]["sha256"]:
        raise SystemExit("FR-003: pinned dataset_combined.csv is not the one the folds were drawn on")

    # ---- classes and clusters (FR-004, FR-005)
    ann = pd.read_csv(ANNOT)
    ann = ann[ann.variant == "combined"]
    if set(ann.inchikey) != keys:
        raise SystemExit(f"FR-002: annotation keys differ: {sorted(set(ann.inchikey) ^ keys)}")
    classes = ann[["inchikey", "compound_name", "structure_key_flat", "chem_class", "tanimoto_cluster",
                   "scaffold", "ring_containing", "activity", "evidence_group"]]
    classes = classes.sort_values("inchikey").reset_index(drop=True)
    assert classes.chem_class.notna().all() and classes.chem_class.nunique() == 10
    assert classes.tanimoto_cluster.nunique() == up["datasets"]["combined"]["n_tanimoto_clusters"] == 56
    lab = table.set_index("inchikey").activity
    assert (classes.set_index("inchikey").activity == lab.reindex(classes.inchikey)).all()

    # ---- folds (FR-007, FR-008, FR-010)
    rows, pinned = [], {}
    for split, stem in SPLITS.items():
        name = f"splits_combined_{stem}.csv"
        pinned[name] = pin(name, up["files"][name]["sha256"])
        sp = pd.read_csv(pinned[name])
        if set(sp.inchikey) != keys:
            raise SystemExit(f"FR-002: {name} keys differ: {sorted(set(sp.inchikey) ^ keys)}")
        for r in range(N_REPEATS):
            col = sp[f"fold_r{r}"]
            assert set(col) == set(range(N_FOLDS)), f"{name} r{r}: folds {sorted(set(col))}"
            # EC-3: a stereo group never spans two folds
            spread = sp.groupby("structure_key_flat")[f"fold_r{r}"].nunique().max()
            assert spread == 1, f"EC-3: {name} r{r} splits a stereo group across folds"
            rows.append(pd.DataFrame(dict(inchikey=sp.inchikey, split_type=split, repeat=r, fold=col)))
    folds = pd.concat(rows).sort_values(["split_type", "repeat", "fold", "inchikey"]).reset_index(drop=True)

    # ---- split summary (FR-009, FR-012, EC-1)
    X = ecfp4_counts(table.set_index("inchikey").loc[classes.inchikey, "smiles_canonical"].tolist())
    idx = {k: i for i, k in enumerate(classes.inchikey)}
    ev = classes.set_index("inchikey").evidence_group
    summ = []
    for (split, r, k), g in folds.groupby(["split_type", "repeat", "fold"]):
        te = [idx[x] for x in g.inchikey]
        tr = [i for i in range(len(idx)) if i not in set(te)]
        nn = minmax_to(X[te], X[tr]).max(axis=1)  # each test compound's nearest training neighbour
        y = lab.loc[g.inchikey]
        e = ev.loc[g.inchikey].value_counts()
        summ.append(dict(split_type=split, repeat=r, fold=k, n_train=len(tr), n_test=len(te),
                         test_prevalence=round(float(y.mean()), 4), single_label_test=bool(y.nunique() < 2),
                         nn_sim_mean=round(float(nn.mean()), 4), nn_sim_median=round(float(np.median(nn)), 4),
                         nn_sim_max=round(float(nn.max()), 4),
                         # leakage fractions as in upstream si_leakage / REVIEW_CRITERIA
                         frac_nn_ge_0999=round(float((nn >= 0.999).mean()), 4),
                         frac_nn_ge_07=round(float((nn >= 0.7).mean()), 4),
                         test_biolog=int(e.get("biolog", 0)), test_fitness_browser=int(e.get("fitness_browser", 0)),
                         test_both=int(e.get("both", 0))))
    summ = pd.DataFrame(summ)

    # ---- class summary (FR-006, EC-2)
    cs = classes.groupby("chem_class").agg(n=("inchikey", "size"), prevalence=("activity", "mean"))
    cs = cs.join(pd.crosstab(classes.chem_class, classes.evidence_group)).reset_index()
    cs["prevalence"] = cs.prevalence.round(4)

    for p in (OUT_CLASSES, OUT_FOLDS, OUT_SPLITS, OUT_CLASS_SUM):
        p.parent.mkdir(parents=True, exist_ok=True)
    classes.to_csv(OUT_CLASSES, index=False)
    folds.to_csv(OUT_FOLDS, index=False)
    summ.to_csv(OUT_SPLITS, index=False)
    cs.to_csv(OUT_CLASS_SUM, index=False)

    outputs = (OUT_CLASSES, OUT_FOLDS, OUT_SPLITS, OUT_CLASS_SUM)
    man = {
        "step": "06_classes_splits",
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "producer_sha256": sha256(Path(__file__)),
        "inputs": {str(p.relative_to(ROOT)): sha256(p) for p in
                   [TABLE, ANNOT, manifest_up, PIN / "dataset_combined.csv", *pinned.values()]},
        "outputs": {str(p.relative_to(ROOT)): sha256(p) for p in outputs},
        "split_names": SPLITS,
        "repeat_seeds": up["repeat_seeds"],
        "evidence_group_is_model_feature": False,  # FR-011
        "similarity": "ECFP4 counts, 2048, achiral, MinMax; nearest training neighbour per test compound",
    }
    MANIFEST.write_text(json.dumps(man, indent=2) + "\n")
    agg = summ.groupby("split_type").agg(nn_sim_mean=("nn_sim_mean", "mean"),
                                         frac_ge_0999=("frac_nn_ge_0999", "mean"),
                                         frac_ge_07=("frac_nn_ge_07", "mean"),
                                         single_label_folds=("single_label_test", "sum"),
                                         n_test_min=("n_test", "min"), n_test_max=("n_test", "max"))
    print(agg.to_string())
    print(json.dumps(man["outputs"], indent=1))


if __name__ == "__main__":
    main()
