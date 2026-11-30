"""Spec 029 FR-042: the within-class feature-permutation control.

The first implementation permuted each feature column within class across the **whole**
dataset, using the full label vector. A held-out compound's features were therefore shuffled
among its own class and carried that class's identity into the test fold, which put the null
above the real model's score. That is a leak, not a result, and the control was withdrawn
rather than published with a caveat (ADR-030, rubric §3.3); FR-042 was recorded as unmet.

ADR-030's specified fix is now the default: the permutation is rebuilt at every point where
rows are fitted — each inner split and each outer fold — and touches only the rows being
fitted on, using only their labels. Outer test rows and inner-validation rows keep their own
features. Rebuilding per inner split matters because the inner AUROC chooses fingerprint,
chirality and k; a permutation shared across the outer training fold would leak into that
choice, which is the original defect displaced one level rather than removed.

These tests hold the construction to that: held-out rows untouched, class-conditional
distributions preserved, a discriminating case that fails on the construction this replaced,
the defective construction no longer reachable (ADR-035 deleted it once the fix landed), and
the reports quoting the control's numbers only when the artefact says it was soundly run —
and matching them.
"""

from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS, OUT = ROOT / "scripts", ROOT / "out"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
REPORTS = ("VERDICT.md", "RESULTS.md", "LIMITATIONS.md", "MANUSCRIPT_CHANGES.md")


def _load_08(argv: list[str]):
    """Import step 8 with a chosen ``sys.argv``; the gate is read at import time."""
    sys.path.insert(0, str(SCRIPTS))
    old = sys.argv
    sys.argv = argv
    try:
        spec = importlib.util.spec_from_file_location("null_controls_08", SCRIPTS / "08_null_controls.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod
    finally:
        sys.argv = old
        sys.path.remove(str(SCRIPTS))


@pytest.fixture(scope="module")
def m():
    return _load_08(["08_null_controls.py"])


def test_held_out_rows_are_never_touched_by_the_permutation(m):
    """The correctness condition of ADR-030's fix, stated as a test.

    The defective control permuted each feature column within class across **all** rows, so a
    held-out compound's features were shuffled among its own class and carried that class's
    identity into the test fold — which is why its null sat above the real model rather than
    at chance. The fix may use training rows and training labels only. This asserts the
    property directly: every row outside the training index comes back bit-identical.
    """
    import numpy as np

    rng = np.random.default_rng(0)
    X = rng.integers(0, 3, size=(40, 12))
    y = np.array([0, 1] * 20)
    tr = np.arange(0, 30)
    te = np.arange(30, 40)
    Z = m.permute_within_class_training_only(X, y, tr, np.random.default_rng(7))
    assert np.array_equal(Z[te], X[te]), "a held-out row's features were changed"
    assert not np.array_equal(Z[tr], X[tr]), "nothing was permuted at all"


def test_the_permutation_preserves_each_feature_class_distribution(m):
    """Within class, a column must be a rearrangement — that is what makes it test 2."""
    import numpy as np

    rng = np.random.default_rng(1)
    X = rng.integers(0, 4, size=(40, 8))
    y = np.array([0] * 20 + [1] * 20)
    tr = np.arange(40)
    Z = m.permute_within_class_training_only(X, y, tr, np.random.default_rng(3))
    for g in (0, 1):
        idx = np.where(y == g)[0]
        for j in range(X.shape[1]):
            assert sorted(Z[idx, j]) == sorted(X[idx, j]), f"class {g}, column {j} altered"


def test_permuting_over_every_row_does_reach_the_held_out_rows(m):
    """The discriminating case for the test above, named for what it actually does.

    It does not call the withdrawn worker; it calls the same helper with the fit index set to
    every row, which is the construction that worker used. Without this, the held-out-rows
    test would also pass for a control that permutes nothing at all, and could not tell the
    fix from the defect it corrects.
    """
    import numpy as np

    rng = np.random.default_rng(0)
    X = rng.integers(0, 3, size=(40, 12))
    y = np.array([0, 1] * 20)
    everything = np.arange(40)
    Z = m.permute_within_class_training_only(X, y, everything, np.random.default_rng(7))
    te = np.arange(30, 40)
    assert not np.array_equal(Z[te], X[te]), \
        "permuting over all rows left the held-out rows alone; the fixture cannot discriminate"


def test_the_defective_construction_is_no_longer_reachable(m):
    """ADR-030 kept the leaky permutation runnable only until the fix landed; ADR-035 deletes it.

    Asserted on behaviour as well as names: the only within-class worker left must be the
    fold-correct one, the old flag must change nothing, and no audit artefact may be tracked.
    """
    import subprocess

    for gone in ("_within_job", "_within_reading", "write_leaky_audit", "RUN_WITHIN_CLASS"):
        assert not hasattr(m, gone), f"{gone} is still defined in 08_null_controls.py"
    flagged = _load_08(["08_null_controls.py", "--leaky-within-class-null"])
    assert not any(hasattr(flagged, g) for g in ("_within_job", "RUN_WITHIN_CLASS"))
    tracked = subprocess.run(["git", "-C", str(ROOT), "ls-files", "out/within_class_null_LEAKY_AUDIT_*"],
                             capture_output=True, text=True, check=True).stdout.strip()
    assert not tracked, f"an audit artefact is tracked: {tracked}"


def test_the_committed_summary_is_not_stale_against_the_current_script(m):
    """Code, artefact and test must describe the same state — this is what checks that.

    The failure it catches is specific and has already happened: the script was changed to
    run the corrected control by default while `null_controls_summary.json` still carried the
    withdrawal from the previous implementation. Nothing then disagreed loudly; the suite
    only failed because another test happened to assert one particular state.

    So the assertion is the relation rather than the state. If the script would run the
    control, the committed summary must show one; if it would not, the summary must show the
    withdrawal. Either is fine on its own, the combination is not, and this keeps failing
    until the artefact is regenerated.
    """
    summary = json.loads((out_path("null_controls_summary.json")).read_text())
    withdrawn = any(str(r.get("within_class_null", {}).get("status", "")).startswith("NOT RUN")
                    for r in summary.values())
    # Read the script's own declaration, not its source text (ADR-035).
    runs_by_default = bool(m.RUN_FOLD_CORRECT)
    assert runs_by_default != withdrawn, (
        "08_null_controls.py runs the within-class control by default but "
        "null_controls_summary.json still records it as NOT RUN: re-run step 08 and commit "
        "within_class_null, the summary and the manifest at their registered versions (ADR-034)"
        if runs_by_default else
        "the summary reports a within-class control the current script would not produce")


@pytest.mark.skipif(not (out_path("null_controls_summary.json")).is_file(),
                    reason="Phase P artefacts not built; run analysis/putida/run_all.sh")
def test_the_summary_records_what_was_run_not_a_verdict(m):
    """FR-042 is discharged by a sound control; what that control then shows is a measurement.

    An earlier version wrote a fixed "FR-042 is SATISFIED" string into the summary whatever
    the numbers showed, and this test asserted that string back — checking text, not a
    result. So the assertions here are about the construction and the presence of a measured
    p, and the reading is only required to match the p it was computed from, whichever way it
    falls.
    """
    summary = json.loads((out_path("null_controls_summary.json")).read_text())
    assert summary, "null_controls_summary.json is empty"
    for variant, rec in summary.items():
        wc = rec.get("within_class_null")
        assert wc, f"{variant}: no within_class_null block"
        assert "NOT RUN" not in str(wc.get("status", "")), f"{variant}: still marked NOT RUN"
        assert wc["construction"].startswith("fit-point-correct"), f"{variant}: {wc['construction']!r}"
        assert "inner split" in wc["construction"] and "outer fold" in wc["construction"]
        p_obs = wc["p_observed_exceeds"]
        assert 0.0 < p_obs <= 1.0
        # 08 records p_floor rounded to 6 decimal places, so compare at that precision
        assert wc["p_floor"] == pytest.approx(1.0 / (wc["n_shuffles"] + 1), abs=5e-7)
        assert p_obs >= wc["p_floor"] - 1e-12
        assert "SATISFIED" not in wc["requirement_status"].upper().replace("NOT SATISFIED", ""), \
            "the summary asserts a verdict instead of recording what was run"
        # the reading must agree with the number it describes, in whichever direction
        rejects = p_obs < 0.05
        assert ("exceeds the within-class null" in wc["reading"]) is rejects, \
            f"{variant}: the reading disagrees with p {p_obs}"
        assert "LEAKS LABELS" not in wc["reading"]


@pytest.mark.skipif(not (out_path("within_class_null.csv")).is_file(), reason="step 08 not run")
def test_the_committed_within_class_artefact_is_the_fold_correct_one():
    """A leaked column must never reach the file the reports read."""
    import pandas as pd

    d = pd.read_csv(out_path("within_class_null.csv"))
    assert set(d.permutation) == {"fold_correct"}, \
        f"within_class_null.csv carries {sorted(set(d.permutation))}"


@pytest.mark.parametrize("report", REPORTS)
@pytest.mark.skipif(not (ROOT / "RESULTS.md").is_file(), reason="reports not generated")
def test_the_reports_quote_this_control_only_when_it_is_sound(report):
    """While the control leaked, no number from it could appear anywhere.

    Publishing a leaked control with the leak explained is the re-presentation rubric §3.3
    forbids, so every sentence mentioning it had to be about its absence. Now that ADR-030's
    fix has been run the opposite holds: the control is a test, and withholding its result
    would be the mirror failure. Which rule applies is read from the artefact, never assumed,
    so this test is right in both states and catches a regression into either.
    """
    summary_path = out_path("null_controls_summary.json")
    sound = False
    if summary_path.is_file():
        wc = next(iter(json.loads(summary_path.read_text()).values())).get("within_class_null", {})
        sound = not str(wc.get("status", "")).startswith("NOT RUN")
    text = (ROOT / report).read_text()
    if sound:
        assert "withdrawn, not reported" not in text, \
            f"{report} still calls the fixed control withdrawn"
        # Absence of the old wording is not presence of the right numbers. Wherever a report
        # carries this control, the figures in it must be the artefact's.
        if "Within-class feature-permutation null" not in text:
            return
        for variant, rec in json.loads(summary_path.read_text()).items():
            wc = rec["within_class_null"]
            for value, fmt in ((rec["observed_auroc_r0"], "{:.4f}"),
                               (wc["mean"], "{:.4f}"), (wc["sd"], "{:.4f}")):
                assert fmt.format(value) in text, \
                    f"{report}: {variant} quotes no {fmt.format(value)} from the artefact"
            assert str(wc["n_shuffles"]) in text
        return
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if "within-class" not in sentence.lower() and "within_class" not in sentence.lower():
            continue
        stripped = re.sub(r"(FR|ADR|TG|CK)-\d+|§\s?[\d.]+|spec\s+\d+", "", sentence,
                          flags=re.IGNORECASE)
        assert not re.search(r"\d", stripped), \
            f"{report} quotes a number beside the withdrawn within-class null: {sentence.strip()!r}"


# --- The control has to be regenerable (criterion B) --------------------------------------

def test_the_seed_key_is_integers_only(m):
    """A seed element that is not a stable integer cannot be reproduced.

    The first version of this seeding ran the tag's strings through `hash()`, which Python
    randomises per interpreter. Every run, and every worker process inside a run, drew a
    different stream: the control was unregenerable and no manifest hash could reproduce.
    """
    for tag in (("inner", 7001, 0), ("outer", 3)):
        key = m.within_class_seed_key(5, tag)
        assert all(isinstance(x, int) and not isinstance(x, bool) for x in key), key
    assert m.within_class_seed_key(5, ("inner", 1, 2)) != m.within_class_seed_key(5, ("outer", 1))


def test_the_permutation_is_identical_across_interpreter_hash_seeds():
    """The property the bug broke, checked where it broke: across processes.

    Two subprocesses with different `PYTHONHASHSEED` values draw the same permutation and the
    same seed keys. An in-process test cannot catch this, because the randomisation is chosen
    once per interpreter.
    """
    import os
    import subprocess

    probe = Path(__file__).resolve().parent / "_seed_probe.py"
    outs = []
    for hashseed in ("0", "12345"):
        env = {**os.environ, "PYTHONHASHSEED": hashseed}
        r = subprocess.run([sys.executable, str(probe), str(ROOT)],
                           capture_output=True, text=True, env=env)
        assert r.returncode == 0, r.stderr
        outs.append(r.stdout)
    assert outs[0] == outs[1], "the within-class permutation depends on PYTHONHASHSEED"


@pytest.mark.skipif(not out_path("similarity_minmax.npz").is_file(), reason="step 04 not run")
def test_the_null_rebuilds_the_same_similarity_the_observed_score_uses(m):
    """Observed AUROC uses the precomputed matrices; the null rebuilds them with `minmax()`.

    Any difference between the two would enter the p-value as if it were the permutation's
    effect. With an identity permutation the rebuilt matrix must equal the precomputed one.
    """
    import numpy as np

    sys.path.insert(0, str(SCRIPTS))
    from _common import load_splits

    fp = np.load(out_path("fingerprints.npz"), allow_pickle=True)
    simz = np.load(out_path("similarity_minmax.npz"), allow_pickle=True)
    uidx = {k: i for i, k in enumerate(fp["inchikey"])}
    for variant in ("combined", "biolog_only"):
        idx = np.array([uidx[k] for k in load_splits(variant, "random").inchikey])
        for c in m.CANDIDATES:
            assert np.array_equal(m.minmax(fp[c][idx]), simz[c][np.ix_(idx, idx)]), \
                f"{variant}/{c}: rebuilt similarity differs from similarity_minmax.npz"
