"""Guards of the model-comparison harness (spec 002 NFR-001, NFR-002, FR-003, EC-1/EC-2)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analysis"))
import _ckpt  # noqa: E402


def _cell(tmp_path):
    df = pd.DataFrame({"a": [1, 2], "b": [0.1, 0.2]})
    _ckpt.write_cell(tmp_path, "c1", {"x": 1}, {"oof.csv": df})
    return tmp_path / "c1.oof.csv"


def test_NFR_001_finished_cell_is_recognised(tmp_path):
    _cell(tmp_path)
    assert _ckpt.cell_done(tmp_path, "c1")
    assert not list(tmp_path.glob(".*tmp*")), "temporary files left behind"


def test_NFR_001_torn_companion_is_not_finished(tmp_path):
    p = _cell(tmp_path)
    with open(p, "a") as fh:
        fh.write("junk\n")
    assert not _ckpt.cell_done(tmp_path, "c1")


def test_NFR_001_missing_record_or_companion_is_not_finished(tmp_path):
    p = _cell(tmp_path)
    p.unlink()
    assert not _ckpt.cell_done(tmp_path, "c1")
    _cell(tmp_path)
    (tmp_path / "c1.json").unlink()
    assert not _ckpt.cell_done(tmp_path, "c1")


def test_NFR_001_unparseable_record_is_not_finished(tmp_path):
    _cell(tmp_path)
    (tmp_path / "c1.json").write_text("{not json")
    assert not _ckpt.cell_done(tmp_path, "c1")


def test_NFR_001_clear_cell_removes_everything(tmp_path):
    _cell(tmp_path)
    (tmp_path / ".c1.oof.csv.tmp-123").write_text("x")
    _ckpt.clear_cell(tmp_path, "c1")
    assert not list(tmp_path.iterdir())


def test_NFR_002_live_lock_refuses(tmp_path, monkeypatch):
    monkeypatch.setattr(_ckpt, "LOCAL", tmp_path)
    with _ckpt.RunLock("t"):
        with pytest.raises(SystemExit):
            with _ckpt.RunLock("t"):
                pass
    assert not (tmp_path / "locks/t.lock").exists()


def test_NFR_002_stale_lock_is_cleared(tmp_path, monkeypatch):
    monkeypatch.setattr(_ckpt, "LOCAL", tmp_path)
    dead = subprocess.Popen([sys.executable, "-c", "pass"])
    dead.wait()
    (tmp_path / "locks").mkdir()
    (tmp_path / "locks/t.lock").write_text(str(dead.pid))
    with _ckpt.RunLock("t"):
        assert (tmp_path / "locks/t.lock").read_text() == str(os.getpid())


def test_FR_003_fold_hash_mismatch_stops(tmp_path, monkeypatch):
    folds = tmp_path / "input/folds.csv"
    classes = tmp_path / "input/classes_clusters.csv"
    folds.parent.mkdir()
    folds.write_text("a\n1\n")
    classes.write_text("b\n2\n")
    man = tmp_path / "m.json"
    man.write_text(json.dumps({"outputs": {"input/folds.csv": _ckpt.sha256(folds),
                                           "input/classes_clusters.csv": "0" * 64}}))
    for k, v in dict(ROOT=tmp_path, FOLDS=folds, CLASSES=classes, FOLD_MANIFEST=man).items():
        monkeypatch.setattr(_ckpt, k, v)
    with pytest.raises(SystemExit, match="FR-003"):
        _ckpt.verify_folds()


def test_FR_003_real_folds_match_manifest():
    _ckpt.verify_folds()  # the committed folds and class table are the published ones


def test_EC_4_single_class_fold_aborts(monkeypatch, tmp_path):
    import importlib.util
    spec = importlib.util.spec_from_file_location(
        "mc07", Path(__file__).resolve().parents[1] / "analysis/07_model_comparison.py")
    mc = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mc)
    keys, X, y, groups, folds = mc.load_data()
    y1 = y.copy()
    _, te = mc.fold_index(folds, keys, "grouped", 0, 0)
    y1[te] = 1  # force a one-class test fold
    monkeypatch.setattr(mc, "load_data", lambda: (keys, X, y1, groups, folds))
    msg = mc.run_cell("svm_morfeus", "grouped", 0, 0, out_cells=tmp_path)
    assert "ABORT single-class fold" in msg and not list(tmp_path.rglob("*.json"))
