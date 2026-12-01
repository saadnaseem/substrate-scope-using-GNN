"""Cross-organism datasets and folds: S. cerevisiae and E. coli Nissle 1917 (spec 003).

Two views per organism (ADR-011):
  merged   every plate in the earlier published table, as one grows / no-growth label
           (S. cerevisiae: PM1, PM2A carbon; PM3B nitrogen; PM4A phosphorus/sulfur.
            E. coli Nissle: PM1, PM2 carbon; PM3 nitrogen)
  carbon   the carbon-source plates only (PM1 + PM2A / PM1 + PM2)

Rules, identical for both organisms and as in the S. cerevisiae audit (analysis/sacc/scripts/03_splits.py):
  * negative-control wells are dropped;
  * one row per structure (RDKit canonical isomeric SMILES);
  * structures with contradictory labels are DROPPED, not voted;
  * the plate category of each structure is kept for the no-molecule plate prior.

E. coli plate provenance is recovered by position: the 286-row activity table follows Biolog plate
order and keeps PM1's negative control but not PM2's or PM3's, so row i maps to Table S2 of the
Nissle 1917 vs K-12 paper as PM1 A01-H12, PM2 A02-H12, PM3 A02-H12. Each mapped row's name and label
are checked against Table S2.

Folds, as for P. putida (spec 001): 5 repeats x 5 folds, seeds 20261011-20261015, StratifiedGroupKFold.
  random   groups = stereo-stripped structure
  grouped  groups = average-linkage clusters of ECFP4 Tanimoto distance (2,048 bits, achiral), cut at 0.65

Run from 11222026/:  ~/miniconda3/envs/substrate-gnn/bin/python analysis/09_cross_organism_data.py
"""
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from rdkit import Chem, DataStructs, RDLogger
from rdkit.Chem import rdFingerprintGenerator
from scipy.cluster.hierarchy import fcluster, linkage
from scipy.spatial.distance import squareform
from sklearn.model_selection import StratifiedGroupKFold

RDLogger.DisableLog("rdApp.*")
ROOT = Path(__file__).resolve().parents[1]
PIN = ROOT / "input/upstream/cross_organism"
OUT = ROOT / "input/cross_organism"
TAB = ROOT / "output/tables"
MANIFEST = ROOT / "output/manifest_09_cross_organism_data.json"
SEEDS = [20261011, 20261012, 20261013, 20261014, 20261015]
N_FOLDS, CLUSTER_DISTANCE = 5, 0.65
CARBON = {"S_cerevisiae": {"PM1", "PM2A"}, "E_coli": {"PM1", "PM2"}}
# Structure corrections, keyed on (plate, well) of the source table. Each one is a name-resolution
# error found by aligning the activity table with Table S2; the source table's well name is authoritative.
ECOLI_CORRECTIONS = {
    ("PM2", "H11"): ("CC(=O)C(C)=O", "well is 2,3-Butanedione (Table S2); the activity table's '2,3-Butanone' "
                                     "was resolved to butanone CC(=O)CC"),
}


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def canon(smi):
    m = Chem.MolFromSmiles(str(smi)) if isinstance(smi, str) and smi.strip() else None
    return Chem.MolToSmiles(m) if m else None


def flat(smi):
    m = Chem.MolFromSmiles(smi)
    Chem.RemoveStereochemistry(m)
    return Chem.MolToSmiles(m)


def norm_name(x: str) -> str:
    x = str(x)
    try:  # undo the UTF-8-read-as-MacRoman mojibake in the activity table (e.g. 'Œ±' for 'α')
        x = x.encode("mac_roman").decode("utf-8")
    except (UnicodeDecodeError, UnicodeEncodeError):
        pass
    x = unicodedata.normalize("NFKD", x).lower().replace("3-0-", "3-o-")
    return re.sub(r"[^a-z0-9αβγδ]", "", x)


# ------------------------------------------------------------------ wells per organism


def yeast_wells() -> pd.DataFrame:
    d = pd.read_csv(PIN / "labels_sacc.csv")
    d = d[~d.compound.str.contains("negative", case=False, na=False)]
    return pd.DataFrame(dict(plate=d.plate, well=d.well, category=d.category, compound=d.compound,
                             activity=d.activity.astype(int), smiles=d.smiles))


def ecoli_wells() -> tuple[pd.DataFrame, dict]:
    raw = pd.read_excel(PIN / "Nissle_TableS2.xlsx", header=None)
    rows, plate = [], None
    for _, r in raw.iloc[3:].iterrows():
        c = str(r[0]).strip()
        if re.fullmatch(r"PM\d+[AB]?", c):
            plate = c
            continue
        m = re.match(r"([A-H]\d{2})\s*\((.*)\)\s*$", c)
        if m and plate:
            rows.append(dict(plate=plate, well=m.group(1), s2_name=m.group(2).strip(), s2_decision=str(r[3]).strip()))
    s2 = pd.DataFrame(rows)
    order = pd.concat([s2[s2.plate == "PM1"],
                       s2[(s2.plate == "PM2") & (s2.well != "A01")],
                       s2[(s2.plate == "PM3") & (s2.well != "A01")]]).reset_index(drop=True)
    act = pd.read_excel(PIN / "Ecoli_substrate_utilization.xlsx", sheet_name="substrates")
    assert len(act) == len(order) == 286, (len(act), len(order))
    d = pd.concat([act.reset_index(drop=True), order], axis=1)
    d["name_match"] = [norm_name(a) == norm_name(b) for a, b in zip(d.compound_name, d.s2_name)]
    d["label_match"] = (d.activity == (d.s2_decision == "+").astype(int))
    qc = dict(rows=len(d), name_exact_after_normalising=int(d.name_match.sum()),
              name_mismatches=d.loc[~d.name_match, ["row_id", "compound_name", "plate", "well", "s2_name"]]
              .astype(str).to_dict("records"),
              label_agreement_with_TableS2_Nissle=int(d.label_match.sum()),
              label_mismatches=d.loc[~d.label_match, ["row_id", "compound_name", "activity", "s2_decision"]]
              .astype(str).to_dict("records"))
    d = d[~d.s2_name.str.contains("negative control", case=False)].copy()
    for (pl, wl), (smi, why) in ECOLI_CORRECTIONS.items():
        hit = (d.plate == pl) & (d.well == wl)
        assert hit.sum() == 1, (pl, wl)
        d.loc[hit, "SMILES"] = smi
    qc["structure_corrections"] = [dict(plate=pl, well=wl, smiles=smi, reason=why)
                                   for (pl, wl), (smi, why) in ECOLI_CORRECTIONS.items()]
    cat = np.where(d.plate.isin(CARBON["E_coli"]), "Carbon", "Nitrogen")
    return pd.DataFrame(dict(plate=d.plate, well=d.well, category=cat, compound=d.compound_name,
                             activity=d.activity.astype(int), smiles=d.SMILES)), qc


# ------------------------------------------------------------------ datasets and folds


def collapse(w: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    w = w.assign(smiles_canonical=w.smiles.map(canon)).dropna(subset=["smiles_canonical"])
    g = w.groupby("smiles_canonical").agg(
        activity=("activity", "max"), n_labels=("activity", "nunique"), n_wells=("activity", "size"),
        plates=("plate", lambda s: ";".join(sorted(set(s)))),
        category=("category", lambda s: ";".join(sorted(set(s)))),
        compounds=("compound", lambda s: " | ".join(sorted(set(map(str, s))))))
    conflicted = int((g.n_labels > 1).sum())
    g = g[g.n_labels == 1].drop(columns="n_labels").reset_index()
    g["structure_key_flat"] = g.smiles_canonical.map(flat)
    g["inchikey"] = [Chem.MolToInchiKey(Chem.MolFromSmiles(s)) for s in g.smiles_canonical]
    return g.sort_values("smiles_canonical").reset_index(drop=True), conflicted


def make_folds(df, groups, seed):
    fold = np.empty(len(df), dtype=int)
    sgkf = StratifiedGroupKFold(n_splits=N_FOLDS, shuffle=True, random_state=seed)
    for k, (_, te) in enumerate(sgkf.split(np.zeros(len(df)), df.activity, groups)):
        fold[te] = k
    return fold


def clusters(smiles):
    gen = rdFingerprintGenerator.GetMorganGenerator(radius=2, fpSize=2048, includeChirality=False)
    fps = [gen.GetFingerprint(Chem.MolFromSmiles(s)) for s in smiles]
    sim = np.array([DataStructs.BulkTanimotoSimilarity(f, fps) for f in fps])
    dist = np.clip(1 - sim, 0, 1)
    np.fill_diagonal(dist, 0)
    lab = fcluster(linkage(squareform(dist, checks=False), method="average"), t=CLUSTER_DISTANCE, criterion="distance")
    return lab, sim


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    TAB.mkdir(parents=True, exist_ok=True)
    yw = yeast_wells()
    ew, eqc = ecoli_wells()
    summary, outputs = [], {}
    for org, wells in (("S_cerevisiae", yw), ("E_coli", ew)):
        for view in ("merged", "carbon"):
            w = wells if view == "merged" else wells[wells.plate.isin(CARBON[org])]
            df, conflicted = collapse(w)
            lab, sim = clusters(df.smiles_canonical.tolist())
            df["tanimoto_cluster"] = lab
            # stereoisomers share an achiral fingerprint, so they share a cluster; check it
            assert df.groupby("structure_key_flat").tanimoto_cluster.nunique().max() == 1
            for split, groups in (("random", df.structure_key_flat), ("grouped", df.tanimoto_cluster)):
                for r, seed in enumerate(SEEDS):
                    df[f"{split}_r{r}"] = make_folds(df, groups.to_numpy(), seed)
            name = f"{org}_{view}"
            p = OUT / f"{name}.csv"
            df.to_csv(p, index=False)
            outputs[str(p.relative_to(ROOT))] = sha256(p)
            # per-split checks: single-label test folds, nearest-neighbour similarity
            for split in ("random", "grouped"):
                single, nn = 0, []
                for r in range(5):
                    f = df[f"{split}_r{r}"].to_numpy()
                    for k in range(5):
                        te, tr = f == k, f != k
                        single += int(df.activity[te].nunique() < 2)
                        nn.extend(sim[np.ix_(te, tr)].max(axis=1))
                nn = np.array(nn)
                summary.append(dict(dataset=name, organism=org, view=view, split=split, n=len(df),
                                    positives=int(df.activity.sum()), prevalence=round(df.activity.mean(), 4),
                                    conflicts_dropped=conflicted, n_groups=int(groups.nunique()) if split == "random"
                                    else int(df.tanimoto_cluster.nunique()),
                                    single_label_test_folds=single, nn_tanimoto_mean=round(nn.mean(), 4),
                                    frac_nn_ge_07=round((nn >= 0.7).mean(), 4), frac_nn_eq_1=round((nn >= 0.999).mean(), 4),
                                    categories=json.dumps(df.category.value_counts().to_dict())))
    s = pd.DataFrame(summary)
    s["n_groups"] = [len(set(pd.read_csv(OUT / f"{d}.csv")["structure_key_flat"])) if sp == "random"
                     else len(set(pd.read_csv(OUT / f"{d}.csv")["tanimoto_cluster"])) for d, sp in zip(s.dataset, s.split)]
    p = TAB / "cross_organism_datasets.csv"
    s.to_csv(p, index=False)
    outputs[str(p.relative_to(ROOT))] = sha256(p)
    man = dict(step="09_cross_organism_data", written_utc=datetime.now(timezone.utc).isoformat(timespec="seconds"),
               producer_sha256=sha256(Path(__file__)),
               inputs={str(q.relative_to(ROOT)): sha256(q) for q in sorted(PIN.glob("*")) if q.is_file()},
               outputs=outputs, seeds=SEEDS, cluster_distance=CLUSTER_DISTANCE, ecoli_alignment_qc=eqc)
    MANIFEST.write_text(json.dumps(man, indent=1, ensure_ascii=False) + "\n")
    print(s.drop(columns="categories").to_string(index=False))
    print("E. coli alignment:", {k: v for k, v in eqc.items() if not isinstance(v, list)})
    print("name mismatches:", eqc["name_mismatches"][:12])
    print("label mismatches:", eqc["label_mismatches"][:12])


if __name__ == "__main__":
    main()
