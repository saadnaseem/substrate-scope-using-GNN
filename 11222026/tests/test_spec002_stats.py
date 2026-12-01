"""Known-input tests for the statistics in 08_model_comparison_summary.py (spec 002 FR-015, FR-019)."""
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from scipy import stats

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("s08", ROOT / "analysis/08_model_comparison_summary.py")
s08 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(s08)


def test_FR_015_holm_known_values():
    got = s08._holm(np.array([0.01, 0.04, 0.03]))
    assert np.allclose(got, [0.03, 0.06, 0.06])
    assert np.allclose(s08._holm(np.array([0.5, 0.9])), [1.0, 1.0])  # capped at 1, monotone


def _pf(diff_by_arm, n_test=45):
    rng = np.random.default_rng(1)
    base = rng.uniform(0.6, 0.9, 25)
    rows = []
    for split in s08.SPLITS:
        for arm in s08.ARMS + ["source_prior"]:
            for i in range(25):
                rows.append(dict(arm=arm, split_type=split, repeat=i // 5, fold=i % 5, n_test=n_test,
                                 auroc=base[i] + diff_by_arm.get(arm, 0.0) + 0.01 * rng.standard_normal()))
    return pd.DataFrame(rows)


def test_FR_015_corrected_t_matches_hand_calculation():
    pf = _pf({"chemprop_rdkit": 0.004})  # small effect, so p is not rounded to 0
    out = s08.paired_table(pf)
    row = out[(out.split_type == "grouped") & (out.arm_a == "svm_morfeus") & (out.arm_b == "chemprop_rdkit")].iloc[0]
    w = pf[pf.split_type == "grouped"].pivot_table(index=["repeat", "fold"], columns="arm", values="auroc")
    d = (w["svm_morfeus"] - w["chemprop_rdkit"]).to_numpy()
    se = np.sqrt(d.var(ddof=1) * (1 / 25 + 45 / (226 - 45)))
    p = 2 * stats.t.sf(abs(d.mean() / se), 24)
    assert row.mean_diff == pytest.approx(d.mean(), abs=1e-4)
    assert row.p_corrected_t == pytest.approx(p, abs=1e-4)
    # the correction makes it more conservative than the naive paired t
    assert row.p_corrected_t > stats.ttest_rel(w["svm_morfeus"], w["chemprop_rdkit"]).pvalue


def test_FR_015_families_have_the_right_sizes():
    out = s08.paired_table(_pf({}))
    assert (out.comparison == "model_vs_model").sum() == 20
    assert (out.comparison == "model_vs_prior").sum() == 10
    mm = out[out.comparison == "model_vs_model"]
    assert (mm.p_corrected_t_holm_grid >= mm.p_corrected_t_holm_split - 1e-12).all()


def test_FR_019_perm_null_p_and_completeness(tmp_path, monkeypatch):
    out, up = tmp_path / "out", tmp_path / "up"
    up.mkdir()
    (up / "permutation_null_dmpnn_summary.json").write_text(json.dumps({"combined": dict(
        observed_reduced_pipeline=0.8, n_shuffles=50, null_mean=0.5, null_sd=0.05, null_q95=0.58, p=0.02)}))
    import sys
    sys.path.insert(0, str(ROOT / "analysis"))
    import _ckpt
    d = out / "cells_perm" / "svm_morfeus"
    for p in range(20):
        for k in range(5):
            null_value = 0.9 if p == 0 else 0.5  # one shuffle beats the observed value
            _ckpt.write_cell(d, f"svm_morfeus__grouped__r0f{k}__perm{p:02d}",
                             dict(shuffle=p, outer_auroc=null_value), {"oof.csv": b"x\n"})
    for k in range(4):  # an incomplete random-split null: shuffle 0 has only 4 of 5 folds
        _ckpt.write_cell(d, f"svm_morfeus__random__r0f{k}__perm00", dict(shuffle=0, outer_auroc=0.5),
                         {"oof.csv": b"x\n"})
    monkeypatch.setattr(s08, "OUT", out)
    monkeypatch.setattr(s08, "UP", up)
    pf = pd.DataFrame([dict(arm="svm_morfeus", split_type="grouped", repeat=0, fold=k, auroc=0.7) for k in range(5)])
    res = s08.perm_null(pf).set_index(["arm", "split_type"])
    row = res.loc[("svm_morfeus", "grouped")]
    assert row.n_shuffles == 20 and row.observed == pytest.approx(0.7)
    assert row.p == pytest.approx((1 + 1) / 21, abs=1e-4)
    assert ("svm_morfeus", "random") not in res.index  # no complete shuffle -> no row
