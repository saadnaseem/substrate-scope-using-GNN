"""Spec 031 / ADR-031: the D-MPNN null reads each outer fold's own selected configuration.

Rubric loop 1 ran the label-shuffle null under one *modal* configuration pooled across all
five outer folds. That is a weaker null than the pipeline it stands in for — the real
pipeline selects per fold, so fixing one configuration everywhere removes variance the
procedure has. Loop 2 replaced it with ``fold_configs``, and the p-value moved in the
expected direction (Biolog-only 0.0196 to 0.0392).

``fold_configs`` is therefore load-bearing for a reported negative control, and it has two
ways to be silently wrong rather than loudly wrong: a selection table that is missing (the
harness never ran) and one that is incomplete (a fold's row absent, which would leave the
null running on four folds while the observed statistic uses five). Both must abort. These
tests pin the happy path against the selection table and both abort paths.
"""

from __future__ import annotations

import importlib.util
import sys
import types
import pathlib
from pathlib import Path

import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS, OUT = ROOT / "scripts", ROOT / "out"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
HP = out_path("dmpnn_hyperparams_per_fold.csv")
KEYS = ("depth", "ffn_num_layers", "dropout", "hidden_size")

pytestmark = pytest.mark.skipif(
    not HP.is_file(), reason="Phase P artefacts not built; run analysis/putida/run_all.sh")


@pytest.fixture(scope="module")
def m():
    """Import step 24 with its chemprop-side harness stubbed.

    ``24_dmpnn_controls.py`` runs under the chemprop interpreter and imports the harness at
    module scope; the test suite runs under the main environment. Only ``INNER_SEED`` is read
    from the harness, and not by ``fold_configs``, so a stub lets these tests exercise the
    real function here instead of being skipped wherever chemprop is absent.
    """
    sys.path.insert(0, str(SCRIPTS))
    stub = types.ModuleType("21_dmpnn_harness")
    stub.INNER_SEED = 31031
    sys.modules.setdefault("21_dmpnn_harness", stub)
    spec = importlib.util.spec_from_file_location("dmpnn_controls_24", SCRIPTS / "24_dmpnn_controls.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.mark.parametrize("variant", ["combined", "biolog_only"])
def test_each_fold_gets_its_own_selection_from_the_table(m, variant):
    got = m.fold_configs(variant)
    hp = pd.read_csv(HP)
    want = hp[(hp.arm == m.ARM) & (hp.variant == variant)
              & (hp.split_type == m.PRIMARY_SPLIT) & (hp.repeat == 0)]
    assert sorted(got) == list(range(m.N_FOLDS)), "one configuration per outer fold, no more"
    assert len(want) == m.N_FOLDS, "the selection table itself is incomplete for this variant"
    for r in want.itertuples():
        assert got[int(r.fold)] == {"depth": int(r.depth), "ffn_num_layers": int(r.ffn_num_layers),
                                    "dropout": float(r.dropout), "hidden_size": int(r.hidden_size)}


def test_the_configurations_are_not_all_the_same(m):
    """If every fold selected the same thing, loop 2 would be loop 1 under a new name.

    This is not a property of the code but of the committed selections; the test states it so
    that the distinction ADR-031 draws stays true of the artefacts, not just of the intent.
    """
    cfgs = m.fold_configs("combined")
    assert len({tuple(c[k] for k in KEYS) for c in cfgs.values()}) > 1


def test_a_missing_selection_table_aborts(m, tmp_path, monkeypatch):
    monkeypatch.setattr(m, "OUT_DIR", tmp_path)
    import _common  # out_path() resolves against _common.OUT_DIR (ADR-034)
    monkeypatch.setattr(_common, "OUT_DIR", tmp_path)
    pd.read_csv(HP).iloc[:0].to_csv(tmp_path / "dmpnn_hyperparams_per_fold.csv", index=False)
    with pytest.raises(SystemExit, match="21_dmpnn_harness"):
        m.fold_configs("combined")


def test_a_fold_missing_from_the_table_aborts_rather_than_running_short(m, tmp_path, monkeypatch):
    hp = pd.read_csv(HP)
    dropped = 3
    keep = ~((hp.arm == m.ARM) & (hp.variant == "combined") & (hp.split_type == m.PRIMARY_SPLIT)
             & (hp.repeat == 0) & (hp.fold == dropped))
    monkeypatch.setattr(m, "OUT_DIR", tmp_path)
    import _common  # out_path() resolves against _common.OUT_DIR (ADR-034)
    monkeypatch.setattr(_common, "OUT_DIR", tmp_path)
    hp[keep].to_csv(tmp_path / "dmpnn_hyperparams_per_fold.csv", index=False)
    with pytest.raises(SystemExit, match=rf"fold\(s\) \[{dropped}\]"):
        m.fold_configs("combined")


# --- Reproducibility, in the only form this step can offer (criterion B5) ---------------

REPL = out_path("dmpnn_null_replication.json")
REPORTS = ("VERDICT.md", "RESULTS.md", "MANUSCRIPT_CHANGES.md", "LIMITATIONS.md")


@pytest.fixture
def sandbox(m, monkeypatch):
    """A scratch out/ that the ADR-021 write guard will accept.

    `_common.safe_write_path` refuses any write outside `analysis/putida/`, which is the
    point of it, so these tests cannot use pytest's tmp_path. They get a throwaway directory
    *inside* the Phase P tree instead, seeded with the first run's summary and the
    hyperparameter table, and it is removed afterwards.
    """
    import json
    import shutil as _sh
    import tempfile

    d = pathlib.Path(tempfile.mkdtemp(dir=OUT, prefix="_tmp_replication_"))
    try:
        (d / "permutation_null_dmpnn_summary.json").write_text(
            (out_path("permutation_null_dmpnn_summary.json")).read_text())
        (d / "dmpnn_hyperparams_per_fold.csv").write_text(HP.read_text())
        monkeypatch.setattr(m, "OUT_DIR", d)
        import _common
        monkeypatch.setattr(_common, "OUT_DIR", d)
        yield d, json.loads((d / "permutation_null_dmpnn_summary.json").read_text())
    finally:
        _sh.rmtree(d, ignore_errors=True)


def test_no_document_claims_a_replication_that_has_not_happened():
    """Runs whether or not the artefact exists — that is the whole point.

    An earlier version of this test skipped when the file was missing, which is exactly when
    it mattered: `REPRODUCE.md` said criterion B5 was "met" and cited an artefact that had
    never been produced, and the suite stayed green because the only test of that claim was
    skipped. A claim with no artefact behind it is the failure the criteria call fabrication,
    so the check is unconditional and it reads the artefact, not the prose.
    """
    import json

    replicated = REPL.is_file() and json.loads(REPL.read_text()).get("within_tolerance")
    reproduce = (ROOT / "REPRODUCE.md").read_text()
    rubric = (ROOT / "RUBRIC_SCORES.md").read_text()
    if replicated:
        assert "dmpnn_null_replication.json" in rubric, \
            "the row is scored from the replication, so it must cite it"
        return
    assert "has not been completed" in reproduce, (
        "REPRODUCE.md must say the replication has not been run while "
        f"{REPL.name} is absent or outside tolerance")
    assert "**3**" in rubric.split("D-MPNN label-shuffle null")[1][:400], \
        "the D-MPNN null row must score 3 while its replication is missing"
    # And the p-values must not be anywhere a reader would take them as reported.
    summary = out_path("permutation_null_dmpnn_summary.json")
    if summary.is_file():
        ps = [f"{v['p']:.4f}" for v in json.loads(summary.read_text()).values()]
        for name in REPORTS:
            f = ROOT / name
            if not f.is_file():
                continue
            text = f.read_text()
            for pv in ps:
                assert pv not in text, f"{name} quotes the withheld null's p ({pv})"


def test_a_second_run_outside_tolerance_is_reported_as_not_reproducible(m, sandbox):
    """The guard has to be able to say no, and say it in the artefact.

    Everything downstream — the rubric row, the reports, the si_nulls panel — keys on
    ``within_tolerance``. A check that cannot fail would quietly bless any second run, so
    this feeds it a replicate that moved far too much and asserts both the exit code and the
    wording the other documents rely on.
    """
    import json

    d, first = sandbox
    rep = json.loads(json.dumps(first))
    for v in rep:
        rep[v]["observed_reduced_pipeline"] = float(first[v]["observed_reduced_pipeline"]) - 0.25
        rep[v]["p"] = 0.6
    assert m.write_replication(rep) == 1
    out = json.loads((d / "dmpnn_null_replication.json").read_text())
    assert out["within_tolerance"] is False
    assert "must not be reported" in out["conclusion"]
    assert out["failures"], "a failing comparison must say which fields failed"
    assert any("disagree on the test decision" in f for f in out["failures"])


def test_the_p_tolerance_is_tighter_than_one_shuffle_step(m, sandbox):
    """p is discrete here; a tolerance of one step would wave through a changed verdict.

    With 50 shuffles p moves in steps of 1/51. For the Biolog-only variant (p 0.0392) one
    step is the difference between two null exceedances and one, which is a different result,
    not noise. This asserts the guard rejects a move of exactly one step.
    """
    import json

    d, first = sandbox
    step = 1.0 / (m.N_SHUFFLES + 1)
    rep = json.loads(json.dumps(first))
    for v in rep:
        rep[v]["p"] = float(first[v]["p"]) + step
    assert m.write_replication(rep) == 1
    out = json.loads((d / "dmpnn_null_replication.json").read_text())
    assert out["tolerance_p"] < out["p_step_size"]
    assert any(".p moved" in f for f in out["failures"])


def test_an_identical_second_run_passes(m, sandbox, monkeypatch):
    """The guard must also be able to say yes, or it is just a refusal."""
    import json

    d, first = sandbox
    # manifest_24 is not copied into the sandbox, so its hash check is stubbed; it has its
    # own test below.
    monkeypatch.setattr(m, "_hyperparameter_table_hash_matches", lambda: True)
    assert m.write_replication(json.loads(json.dumps(first))) == 0
    out = json.loads((d / "dmpnn_null_replication.json").read_text())
    assert out["within_tolerance"] and not out["failures"]


def test_the_hyperparameter_table_check_reads_the_recorded_hash(m):
    """The replaced check compared two values that could never differ.

    `configurations_identical` compared the two runs' config blocks, but both came from one
    `fold_configs()` call in one process, so it was always true. What can differ between runs
    is the table they select from, so the check is manifest 24's recorded input hash against
    the file on disk.
    """
    assert m._hyperparameter_table_hash_matches() is True
