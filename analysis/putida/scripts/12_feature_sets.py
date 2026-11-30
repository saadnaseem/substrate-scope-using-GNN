#!/usr/bin/env python
"""Feature matrices for spec 030's ladder, keyed by InChIKey.

Serves: sdd/specs/030-putida-descriptors-automl TG-04 (FR-013 … FR-016; CON-004).

Feature sets
------------
rdkit2d   the **identical** 200-column ``rdkit_2d_normalized`` matrix the D-MPNN receives
          (descriptastorus ``RDKit2DNormalized``, computed in the chemprop environment), so the
          2D arm of the descriptor model and the D-MPNN's descriptor input are byte-for-byte
          the same features -- feature-budget parity by construction (``tech-stack.md`` §7.5).
ecfp4     ECFP4 counts, 2048, achiral (from ``fingerprints.npz``, spec 029 TG-04).
morfeus3d regenerated Boltzmann-weighted 3D/xTB descriptors (``descriptors_morfeus_v2.csv``,
          spec 030 TG-02) -- emitted only once that file exists; the ensemble-SD columns are
          kept as features (FR-006); conformer-search bookkeeping is excluded (``_features.py``).
combined  rdkit2d + morfeus3d, on the rows both cover.

This script performs **no data-dependent step** (no scaling, imputation, filtering or
selection): those are fitted inside the outer training fold by ``13_automl_ladder.py``
(FR-014). Missing values are left as NaN and every row carrying one is named (FR-016).

Outputs: out/features_{rdkit2d,ecfp4,morfeus3d,combined}.csv, out/feature_sets_report.json,
out/morfeus_correlation.csv, out/morfeus_clusters.csv (FR-015, |rho| >= 0.8)
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, VARIANTS, write_dataframe, write_manifest, write_text  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _features import morfeus_features  # noqa: E402

CHEMPROP_PY = Path.home() / "miniconda3" / "envs" / "chemprop" / "bin" / "python"
CLUSTER_RHO = 0.8

_RDKIT2D_SNIPPET = r"""
import sys, json
from descriptastorus.descriptors import rdNormalizedDescriptors as R
import descriptastorus
g = R.RDKit2DNormalized()
smiles = json.load(sys.stdin)
rows = []
for s in smiles:
    r = g.process(s)
    rows.append([None if r is None else bool(r[0])] + ([None] * 200 if r is None else [float(x) for x in r[1:]]))
json.dump({"columns": [c for c, _ in g.columns], "rows": rows,
           "version": getattr(descriptastorus, "__version__", "unknown")}, sys.stdout)
"""


def universe() -> pd.DataFrame:
    frames = [pd.read_csv(out_path(f"dataset_{v}.csv"))[["inchikey", "smiles_canonical"]] for v in VARIANTS]
    return pd.concat(frames).drop_duplicates("inchikey").sort_values("inchikey").reset_index(drop=True)


def rdkit2d(u: pd.DataFrame) -> tuple[pd.DataFrame, str]:
    out = subprocess.run([str(CHEMPROP_PY), "-c", _RDKIT2D_SNIPPET],
                         input=json.dumps(u.smiles_canonical.tolist()), capture_output=True, text=True, check=True)
    res = json.loads(out.stdout)
    cols = [f"rd_{c}" for c in res["columns"]]
    M = pd.DataFrame([r[1:] for r in res["rows"]], columns=cols, dtype=float)
    M.insert(0, "descriptastorus_ok", [r[0] for r in res["rows"]])
    M.insert(0, "inchikey", u.inchikey.to_numpy())
    return M, res["version"]


def correlation_clusters(F: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Spearman correlation and complete-linkage clusters at |rho| >= 0.8 (FR-015)."""
    from scipy.cluster.hierarchy import fcluster, linkage
    from scipy.spatial.distance import squareform
    X = F.drop(columns=["inchikey"]).select_dtypes("number")
    X = X.loc[:, X.std() > 0]
    rho = X.corr(method="spearman").fillna(0.0)
    D = 1 - rho.abs().to_numpy()
    np.fill_diagonal(D, 0)
    Z = linkage(squareform(D, checks=False), method="complete")
    lab = fcluster(Z, t=1 - CLUSTER_RHO, criterion="distance")
    cl = pd.DataFrame(dict(descriptor=X.columns, cluster=lab))
    rep = cl.groupby("cluster").descriptor.apply(lambda s: " | ".join(s)).rename("members")
    cl = cl.merge(rep, left_on="cluster", right_index=True)
    return rho.reset_index().rename(columns={"index": "descriptor"}), cl


def main() -> int:
    u = universe()
    report: dict = {"n_structures": len(u)}
    outputs = {}

    rd, ver = rdkit2d(u)
    report["rdkit2d"] = dict(n_features=rd.shape[1] - 2, descriptastorus_version=ver,
                             n_rows_flagged_not_ok=int((rd.descriptastorus_ok == False).sum()),  # noqa: E712
                             rows_with_nan=rd.loc[rd.drop(columns=["inchikey"]).isna().any(axis=1), "inchikey"].tolist())
    outputs["rdkit2d"] = write_dataframe(rd, out_path("features_rdkit2d.csv"))

    fp = np.load(out_path("fingerprints.npz"), allow_pickle=True)
    e = pd.DataFrame(fp["ecfp4__achiral"], columns=[f"ecfp4_{i}" for i in range(2048)])
    e.insert(0, "inchikey", fp["inchikey"])
    e = e.set_index("inchikey").loc[u.inchikey].reset_index()
    report["ecfp4"] = dict(n_features=2048, n_nonconstant=int((e.drop(columns="inchikey").std() > 0).sum()))
    outputs["ecfp4"] = write_dataframe(e, out_path("features_ecfp4.csv"))

    mpath = out_path("descriptors_morfeus_v2.csv")
    if mpath.is_file():
        m = pd.read_csv(mpath)
        key = "inchikey" if "inchikey" in m.columns else None
        if key is None:
            raise SystemExit("descriptors_morfeus_v2.csv lacks an inchikey column")
        num = morfeus_features(m)
        m3 = num.reindex(u.inchikey).reset_index()
        report["morfeus3d"] = dict(
            n_features=m3.shape[1] - 1,
            n_structures_with_descriptors=int(m3.drop(columns="inchikey").notna().any(axis=1).sum()),
            rows_missing_entirely=m3.loc[m3.drop(columns="inchikey").isna().all(axis=1), "inchikey"].tolist(),
            rows_with_any_nan=m3.loc[m3.drop(columns="inchikey").isna().any(axis=1), "inchikey"].tolist(),
        )
        outputs["morfeus3d"] = write_dataframe(m3, out_path("features_morfeus3d.csv"))
        comb = rd.drop(columns=["descriptastorus_ok"]).merge(m3, on="inchikey")
        outputs["combined"] = write_dataframe(comb, out_path("features_combined.csv"))
        report["combined"] = dict(n_features=comb.shape[1] - 1)
        rho, cl = correlation_clusters(m3.dropna(how="all", subset=m3.columns[1:]))
        outputs["morfeus_correlation"] = write_dataframe(rho, out_path("morfeus_correlation.csv"))
        outputs["morfeus_clusters"] = write_dataframe(cl, out_path("morfeus_clusters.csv"))
        report["morfeus3d"]["n_correlation_clusters"] = int(cl.cluster.nunique())
    else:
        report["morfeus3d"] = "descriptors_morfeus_v2.csv not yet produced (spec 030 TG-02)"

    # the 5 rows carrying missing values in the published descriptor file (FR-016)
    pub = pd.read_csv(Path(__file__).resolve().parents[3] / "compound_features_morfeus.csv")
    report["published_morfeus_rows_with_missing"] = (
        pub.loc[pub.isna().any(axis=1)].iloc[:, :2].astype(str).agg(" / ".join, axis=1).tolist())
    outputs["report"] = write_text(out_path("feature_sets_report.json"), json.dumps(report, indent=2) + "\n")
    write_manifest("12_feature_sets", inputs={"fingerprints": out_path("fingerprints.npz")}, outputs=outputs,
                   params={"cluster_rho": CLUSTER_RHO}, notes="no data-dependent preprocessing here (FR-014)")
    print(json.dumps({k: (v if not isinstance(v, dict) else {a: b for a, b in v.items() if not isinstance(b, list) or len(b) < 8})
                      for k, v in report.items()}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
