"""Regression and negative tests for spec 029 Stage 1 (TG-01 … TG-03).

They read the committed artefacts in ``analysis/putida/out/`` and assert the contract the
three modelling specs rely on. Named after the requirement each one closes.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path  # noqa: E402  (ADR-034 version resolver)

import _common  # noqa: E402
from _common import (  # noqa: E402
    N_FOLDS,
    N_REPEATS,
    OUT_DIR,
    SPLIT_TYPES,
    VARIANTS,
    FoldManifestError,
    file_hash,
    fold_columns,
    load_splits,
)

LABELS = out_path("labels_putida.csv")
pytestmark = pytest.mark.skipif(not LABELS.is_file(), reason="run 01-03 first")


def test_FR_002_provenance_recovered_for_every_row():
    labels = pd.read_csv(LABELS)
    assert len(labels) == 261
    assert set(labels.evidence_source) == {"biolog", "fitness_browser"}


def test_FR_002_fitness_browser_rows_are_all_positive():
    """ADR-016: the Fitness Browser records growth only. A negative there means a bad join."""
    labels = pd.read_csv(LABELS)
    assert labels.loc[labels.evidence_source == "fitness_browser", "activity"].eq(1).all()


def test_FR_002_row_counts_match_ADR_023():
    labels = pd.read_csv(LABELS)
    assert labels.evidence_source.value_counts().to_dict() == {"biolog": 175, "fitness_browser": 86}


def test_FR_004_FR_005_chemistry_columns_non_null():
    labels = pd.read_csv(LABELS)
    assert labels[["inchikey", "smiles_canonical", "structure_key_flat"]].notna().all().all()


def test_FR_010_column_contract():
    labels = pd.read_csv(LABELS)
    for col in ("inchikey", "smiles_canonical", "structure_key_flat", "compound_name", "activity",
                "evidence_source", "variant_membership", "name_source", "provenance_ref"):
        assert col in labels.columns


@pytest.mark.parametrize("variant", VARIANTS)
def test_NFR_002_no_contradictory_structure_in_any_variant(variant):
    ds = pd.read_csv(out_path(f"dataset_{variant}.csv"))
    assert ds.smiles_canonical.is_unique
    assert ds.groupby("smiles_canonical").activity.nunique().max() == 1


def test_FR_006_conflicts_dropped_not_voted():
    ds = pd.read_csv(out_path("dataset_combined.csv"))
    conflicts = pd.read_csv(out_path("audit_label_conflicts.csv"))
    dropped = conflicts[conflicts.conflict_type == "exact_structure_dropped_from_combined"]
    assert len(dropped) == 7
    assert not set(dropped.smiles_canonical) & set(ds.smiles_canonical)


def test_FR_009_biolog_only_contains_only_biolog():
    ds = pd.read_csv(out_path("dataset_biolog_only.csv"))
    assert set(ds.evidence_group) == {"biolog"}
    assert len(ds) == 172


def test_FR_011_seven_inter_file_conflicts_reported():
    conflicts = pd.read_csv(out_path("audit_label_conflicts.csv"))
    assert (conflicts.conflict_type == "inter_file_vs_compound_csv").sum() == 7


def test_FR_008_attrition_reaches_each_modelling_table():
    att = pd.read_csv(out_path("attrition_putida.csv"))
    for variant in VARIANTS:
        final = att[(att.variant == variant) & (att.step == 6)].n_rows.item()
        assert final == len(pd.read_csv(out_path(f"dataset_{variant}.csv")))
    assert att.reason.notna().all()


def test_FR_014_stereo_ceiling_recomputable_from_published_counts():
    ceilings = json.loads((out_path("stereo_blind_ceiling.json")).read_text())
    for c in ceilings.values():
        forced = sum(min(g["n_pos"], g["n_neg"]) for g in c["conflicting_group_counts"])
        assert forced == c["forced_errors"]
        assert c["ceiling_accuracy"] == round((c["n"] - forced) / c["n"], 4)


@pytest.mark.parametrize("variant", VARIANTS)
@pytest.mark.parametrize("split_type", SPLIT_TYPES)
def test_FR_017_FR_018_folds_are_complete_and_stereo_nested(variant, split_type):
    sp = load_splits(variant, split_type)
    assert list(sp.columns[-N_REPEATS:]) == fold_columns()
    for col in fold_columns():
        assert set(sp[col]) == set(range(N_FOLDS))
        assert sp.groupby("structure_key_flat")[col].nunique().max() == 1
        assert sp.groupby("group_key")[col].nunique().max() == 1


def test_FR_019_scaffold_caveat_is_a_field():
    manifest = json.loads((out_path("splits_manifest.json")).read_text())
    for variant in VARIANTS:
        entry = manifest["files"][f"splits_{variant}_scaffold.csv"]
        assert "ring vs no-ring" in entry["caveat_ring_vs_noring"]
        assert entry["acyclic_fraction"] > 0.6


def test_FR_020_leakage_report_has_every_fold():
    leak = pd.read_csv(out_path("leakage_report.csv"))
    assert len(leak) == len(VARIANTS) * len(SPLIT_TYPES) * N_REPEATS * N_FOLDS
    for col in ("frac_ge_0_999", "frac_ge_0_7", "median_max_tanimoto", "fingerprint"):
        assert leak[col].notna().all()


def test_CK_18_tampered_fold_file_aborts(tmp_path, monkeypatch):
    """Negative test: a consumer must refuse a fold file that differs from the manifest."""
    for f in OUT_DIR.glob("splits_*"):
        shutil.copy(f, tmp_path / f.name)
    for v in VARIANTS:
        shutil.copy(out_path(f"dataset_{v}.csv"), tmp_path / f"dataset_{v}.csv")
    monkeypatch.setattr(_common, "OUT_DIR", tmp_path)
    _common.load_splits("combined", "random")  # untampered copy loads
    victim = tmp_path / "splits_combined_random.csv"
    df = pd.read_csv(victim)
    df.loc[0, "fold_r0"] = (df.loc[0, "fold_r0"] + 1) % N_FOLDS
    df.to_csv(victim, index=False)
    with pytest.raises(FoldManifestError):
        _common.load_splits("combined", "random")


def test_NFR_003_label_build_is_deterministic():
    """Rebuild and compare hashes (CK-09).

    The rebuild writes into the committed ``out/``, and the manifest carries a fresh
    ``written_utc`` every time, so running the suite used to leave that file modified and put
    test-run noise into any commit made afterwards. The manifest is snapshotted and restored;
    the data files are compared, which is what the determinism claim is about.
    """
    names = ["labels_putida.csv", "dataset_combined.csv", "dataset_biolog_only.csv",
             "attrition_putida.csv", "audit_label_conflicts.csv"]
    manifest = out_path("manifest_01_build_label_table.json")
    before = {n: file_hash(out_path(n)) for n in names}
    manifest_before = manifest.read_bytes() if manifest.is_file() else None
    try:
        subprocess.run([sys.executable, str(SCRIPTS / "01_build_label_table.py")], check=True,
                       capture_output=True)
        assert {n: file_hash(out_path(n)) for n in names} == before
    finally:
        if manifest_before is not None:
            manifest.write_bytes(manifest_before)
