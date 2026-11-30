"""Manifest 13 must hash what the ladder actually read, and row seeds must not collide.

Both guards come from the adversarial rubric re-score of 2026-11-29 (ADR-040):

* manifest 13 hashed only `splits_manifest.json`, so a stale feature table — the thing the 200
  AutoGluon cells were actually fitted on — would have gone unnoticed. An input-hash manifest
  that omits the inputs is not one.
* the first fix for the shared activity-cliff resample keyed the rng on the first 24 characters
  of `model|variant|split`, which silently collides for long model names and brought the defect
  back for exactly the rows most likely to matter.
"""

from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
from _common import out_path  # noqa: E402


def _load(stem: str, name: str):
    spec = importlib.util.spec_from_file_location(name, SCRIPTS / f"{stem}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def ladder():
    sys.modules.setdefault("autogluon", types.ModuleType("autogluon"))  # not needed to read tables
    return _load("13_automl_ladder", "automl_ladder_13")


def test_the_manifest_hashes_every_feature_table_the_ladder_can_read(ladder):
    m = out_path("manifest_13_automl_ladder.json")
    if not m.is_file():
        pytest.skip("manifest 13 not built; run analysis/putida/run_all.sh")
    recorded = set(json.loads(m.read_text())["inputs"])
    expected = set(ladder.feature_inputs()) | {"splits_manifest"}
    assert expected <= recorded, f"manifest 13 does not hash {sorted(expected - recorded)}"
    for key, v in json.loads(m.read_text())["inputs"].items():
        assert v.get("sha256"), f"input {key} is listed without a hash"


def test_every_feature_file_the_loader_reads_is_in_the_manifest_table(ladder):
    """The table and the loader must not drift apart: a new rung's file would be unhashed."""
    src = (SCRIPTS / "13_automl_ladder.py").read_text()
    body = src[src.index("def feature_matrix("):src.index("\ndef ", src.index("def feature_matrix(") + 1)]
    named = {v for v in ladder.FEATURE_FILES.values()}
    for line in body.splitlines():
        if 'out_path("' in line:
            f = line.split('out_path("', 1)[1].split('"', 1)[0]
            assert f in named, f"feature_matrix reads {f}, which FEATURE_FILES does not list"


def test_the_manifest_says_the_autogluon_fit_was_not_seeded(ladder):
    """The cells record `inner_seed`; the manifest has to say what that seed did not cover."""
    m = out_path("manifest_13_automl_ladder.json")
    if not m.is_file():
        pytest.skip("manifest 13 not built")
    params = json.loads(m.read_text())["params"]
    assert params.get("ag_fit_seeded") is False
    assert "not seeded" in params.get("inner_seed_note", "").lower()


# --- the activity-cliff row seed ---------------------------------------------------------

@pytest.fixture(scope="module")
def strat():
    return _load("32_stratified_analysis", "stratified_32")


def test_row_seeds_differ_whenever_any_part_of_the_key_differs(strat):
    keys = [("dmpnn_rdkit", "combined", "random"), ("dmpnn_rdkit", "biolog_only", "random"),
            ("dmpnn_rdkit", "combined", "scaffold")]
    seeds = [strat.row_seed(*k) for k in keys]
    assert len(set(seeds)) == len(seeds), "rows differing in variant or split share a seed"


def test_a_long_model_name_does_not_swallow_the_variant(strat):
    """The 24-character truncation this replaced collided exactly here."""
    long_name = "knn_rdkit_path__achiral"          # 23 characters
    assert strat.row_seed(long_name, "combined", "random") != \
        strat.row_seed(long_name, "biolog_only", "random")
    assert strat.row_seed(long_name, "combined", "random") != \
        strat.row_seed(long_name, "combined", "scaffold")


def test_every_row_in_the_committed_table_has_its_own_seed(strat):
    import pandas as pd

    f = out_path("activity_cliff_performance.csv")
    if not f.is_file():
        pytest.skip("activity-cliff table not built")
    d = pd.read_csv(f)
    seeds = {strat.row_seed(r.model, r.variant, r.split_type) for r in d.itertuples()}
    assert len(seeds) == len(d), "two rows of the committed table share a bootstrap seed"


def test_the_table_records_that_its_rows_are_not_independent(strat):
    import pandas as pd

    f = out_path("activity_cliff_performance.csv")
    if not f.is_file():
        pytest.skip("activity-cliff table not built")
    d = pd.read_csv(f)
    assert "crc32" in d.pair_accuracy_boot_seed_scheme.iloc[0]
    note = d.pair_accuracy_shared_pairs_note.iloc[0]
    assert "same stereo pairs" in note and "not independent" in note, \
        "the table must say its rows rest on one pair set, which no seeding changes"
