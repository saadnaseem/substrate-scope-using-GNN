#!/usr/bin/env python
"""D-MPNN uncertainty, seed variance and applicability domain, reported as results.

Serves: sdd/specs/031-putida-chemprop-dmpnn TG-07 (FR-021 … FR-024, FR-033a; NFR-007).

Two variance components are separated, because a single "seed SD" conflates them:

* **seed variance with folds fixed** -- each of the 5 ensemble members is a different
  ``pytorch_seed`` trained on the identical data, so the SD of pooled-OOF AUROC across members,
  within a repeat, isolates initialisation noise (FR-023);
* **repeat variance** -- SD across the 5 repeats, where folds *and* seeds change.

Ensemble variance per compound is reported against its absolute error and against similarity
to training (FR-021, FR-024). UQ caveat (FR-022): no uncertainty-quantification method is
established as consistently superior for molecular property prediction; the principal
comparative study (Hirschfeld et al. 2020, doi:10.1021/acs.jcim.0c00502) evaluated regression
tasks only.

Outputs: out/uncertainty_dmpnn.csv, out/dmpnn_seed_variance.csv, out/uncertainty_dmpnn_summary.csv,
out/dmpnn_subgroup_performance.csv (FR-033a: ring-containing vs acyclic, and by similarity bin)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import spearmanr

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _common import OUT_DIR, PHASE_P_ROOT, write_dataframe, write_manifest  # noqa: E402
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
from _metrics import auroc, threshold_metrics  # noqa: E402

ARCHIVE = PHASE_P_ROOT / "runs" / "dmpnn"
UQ_CAVEAT = ("No uncertainty-quantification method is established as consistently superior for molecular "
             "property prediction; the principal comparative study (Hirschfeld et al. 2020, "
             "doi:10.1021/acs.jcim.0c00502) evaluated regression tasks only.")


def main() -> int:
    oof = pd.read_csv(out_path("oof_dmpnn.csv"))
    ad = pd.read_csv(out_path("ad_report.csv"))
    ann = pd.read_csv(out_path("annotations_putida.csv"))
    u = oof.merge(ad[["variant", "split_type", "repeat", "inchikey", "max_sim_ecfp4", "sim_bin", "in_domain"]],
                  on=["variant", "split_type", "repeat", "inchikey"], how="left", validate="many_to_one")
    u["abs_error"] = np.abs(u.y_true - u.y_score)
    u["ensemble_sd"] = np.sqrt(u.ensemble_var)

    # member-level predictions for pure seed variance
    mem = []
    for f in sorted(ARCHIVE.glob("*/preds.csv")):
        meta = json.loads((f.parent / "cell.json").read_text())
        P = pd.read_csv(f)
        P = P[P.role == "outer_test"]
        for j in range(meta["ensemble_size"]):
            mem.append(pd.DataFrame(dict(model=f"dmpnn_{meta['arm']}", variant=meta["variant"],
                                         split_type=meta["split_type"], repeat=meta["repeat"], member=j,
                                         inchikey=P.inchikey, y_true=P.y_true, y_score=P[f"member_{j}"])))
    mem = pd.concat(mem, ignore_index=True)
    seed_rows = []
    for (m, v, st), g in mem.groupby(["model", "variant", "split_type"]):
        within = []
        for r, gr in g.groupby("repeat"):
            if gr.inchikey.nunique() != gr.groupby("member").inchikey.nunique().max():
                continue
            within.append(np.std([auroc(x.y_true.to_numpy(), x.y_score.to_numpy()) for _, x in gr.groupby("member")], ddof=1))
        ens = oof[(oof.model == m) & (oof.variant == v) & (oof.split_type == st)]
        rep = [auroc(x.y_true.to_numpy(), x.y_score.to_numpy()) for _, x in ens.groupby("repeat")]
        rep_mcc = [threshold_metrics(x.y_true.to_numpy(), x.y_score.to_numpy())["mcc"] for _, x in ens.groupby("repeat")]
        seed_rows.append(dict(model=m, variant=v, split_type=st,
                              seed_sd_auroc_folds_fixed=round(float(np.mean(within)), 4) if within else np.nan,
                              single_model_auroc_mean=round(float(np.mean([auroc(x.y_true.to_numpy(), x.y_score.to_numpy())
                                                                           for _, x in g.groupby(["repeat", "member"])])), 4),
                              ensemble_auroc_per_repeat=";".join(f"{a:.4f}" for a in rep),
                              repeat_sd_auroc=round(float(np.std(rep, ddof=1)), 4) if len(rep) > 1 else np.nan,
                              repeat_sd_mcc=round(float(np.std(rep_mcc, ddof=1)), 4) if len(rep_mcc) > 1 else np.nan,
                              n_repeats=len(rep)))
    seed = pd.DataFrame(seed_rows)

    summ = []
    for (m, v, st), g in u.groupby(["model", "variant", "split_type"]):
        rho = spearmanr(g.ensemble_sd, g.abs_error).statistic
        rho_sim = spearmanr(g.ensemble_sd, g.max_sim_ecfp4).statistic
        q = g.ensemble_sd.quantile(0.5)
        lo, hi = g[g.ensemble_sd <= q], g[g.ensemble_sd > q]
        summ.append(dict(model=m, variant=v, split_type=st, n_predictions=len(g),
                         spearman_sd_vs_abs_error=round(float(rho), 4),
                         spearman_sd_vs_max_sim=round(float(rho_sim), 4),
                         auroc_low_uncertainty_half=round(auroc(lo.y_true.to_numpy(), lo.y_score.to_numpy()), 4),
                         auroc_high_uncertainty_half=round(auroc(hi.y_true.to_numpy(), hi.y_score.to_numpy()), 4),
                         auroc_in_domain=round(auroc(g[g.in_domain].y_true.to_numpy(), g[g.in_domain].y_score.to_numpy()), 4),
                         auroc_out_of_domain=round(auroc(g[~g.in_domain].y_true.to_numpy(), g[~g.in_domain].y_score.to_numpy()), 4),
                         frac_in_domain=round(float(g.in_domain.mean()), 4), uq_caveat=UQ_CAVEAT))
    summ = pd.DataFrame(summ)

    sub = []
    a = ann.set_index(["variant", "inchikey"])
    u["subgroup_ring"] = [a.loc[(v, k), "subgroup_ring"] for v, k in zip(u.variant, u.inchikey)]
    for grouping in ("subgroup_ring", "sim_bin"):
        for (m, v, st, grp), g in u.groupby(["model", "variant", "split_type", grouping]):
            per = [auroc(x.y_true.to_numpy(), x.y_score.to_numpy()) for _, x in g.groupby("repeat")]
            sub.append(dict(model=m, variant=v, split_type=st, grouping=grouping, group=grp,
                            n=g.inchikey.nunique(), prevalence=round(g.groupby("inchikey").y_true.first().mean(), 4),
                            auroc=round(float(np.nanmean(per)), 4) if not np.all(np.isnan(per)) else np.nan))
    paths = {
        "uncertainty": write_dataframe(u, out_path("uncertainty_dmpnn.csv")),
        "seed_variance": write_dataframe(seed, out_path("dmpnn_seed_variance.csv")),
        "uncertainty_summary": write_dataframe(summ, out_path("uncertainty_dmpnn_summary.csv")),
        "subgroup": write_dataframe(pd.DataFrame(sub), out_path("dmpnn_subgroup_performance.csv")),
    }
    write_manifest("23_dmpnn_uncertainty", inputs={"oof_dmpnn": out_path("oof_dmpnn.csv"), "ad": out_path("ad_report.csv")},
                   outputs=paths)
    print(seed.to_string(index=False))
    print(summ.drop(columns="uq_caveat").to_string(index=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
