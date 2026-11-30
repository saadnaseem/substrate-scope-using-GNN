"""Spec 031 FR-025: the three aborts in ``25_dmpnn_interpret.py`` must actually refuse.

The 2026-10-13 run lost ~5 h to chemprop 1.7.1 printing SMILES as a list repr
(``['O=C(O)CO']``). RDKit cannot parse that, and — worse — had it not crashed, every
compound would have mapped to a NaN InChIKey and the summary would have described an empty
merge. The parse/map/validate step is split out of ``run_cell`` so each refusal is
reachable without a trained checkpoint.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def _load_25():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("dmpnn_interpret_25", SCRIPTS / "25_dmpnn_interpret.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


pytest.importorskip("rdkit")  # the module under test imports rdkit at module level


@pytest.fixture(scope="module")
def m():
    return _load_25()


@pytest.fixture
def test_frame():
    """Two test compounds, as ``preds.csv`` and the split file would supply them."""
    smi = pd.Series({"KEY-A": "CCO", "KEY-B": "CC(=O)O"}, name="smiles_canonical")
    te = pd.DataFrame({"inchikey": ["KEY-A", "KEY-B"], "y_true": [1, 0], "y_score": [0.9, 0.2]})
    return smi, te


def test_happy_path_maps_every_rationale_to_a_test_compound(m, test_frame):
    smi, te = test_frame
    out = m.parse_interpret_stdout("smiles,score,rationale,rationale_score\nCCO,0.91,CCO,0.88\n",
                                   "cell", smi, te)
    assert list(out.inchikey) == ["KEY-A"]
    assert out.heavy_atoms.iloc[0] == 3
    assert out.y_true.iloc[0] == 1


def test_list_repr_smiles_are_unwrapped_not_passed_through(m, test_frame):
    """chemprop 1.7.1 prints ``['CCO']``; left alone it maps to nothing and parses as nothing."""
    smi, te = test_frame
    out = m.parse_interpret_stdout("['CCO'],0.91,['CCO'],0.88\n", "cell", smi, te)
    assert list(out.smiles) == ["CCO"]


def test_unmapped_smiles_aborts(m, test_frame):
    """A compound that is not in the test fold would merge to no label at all."""
    smi, te = test_frame
    with pytest.raises(RuntimeError, match="do not map to a test compound"):
        m.parse_interpret_stdout("c1ccccc1,0.91,c1ccccc1,0.88\n", "cell", smi, te)


def test_unparseable_smiles_aborts(m, test_frame):
    """A string RDKit cannot read must stop the run, not become a silent NaN row."""
    smi, te = test_frame
    smi = pd.concat([smi, pd.Series({"KEY-C": "not a molecule"}, name="smiles_canonical")])
    te = pd.concat([te, pd.DataFrame({"inchikey": ["KEY-C"], "y_true": [1], "y_score": [0.7]})],
                   ignore_index=True)
    with pytest.raises(RuntimeError, match="RDKit cannot parse"):
        m.parse_interpret_stdout("not a molecule,0.91,not a molecule,0.88\n", "cell", smi, te)


def test_empty_output_is_returned_not_faked(m, test_frame):
    smi, te = test_frame
    assert m.parse_interpret_stdout("", "cell", smi, te).empty


def test_cell_fingerprint_changes_when_the_inputs_change(m, tmp_path):
    """The stdout cache is keyed to this value; a retrained cell must invalidate it."""
    cell = tmp_path / "cell"
    (cell / "final" / "fold_0").mkdir(parents=True)
    ckpt = cell / "final" / "fold_0" / "model.pt"
    ckpt.write_bytes(b"weights-v1")
    first = m.cell_fingerprint(cell, ["CCO"])
    assert first == m.cell_fingerprint(cell, ["CCO"]), "fingerprint is not stable"
    assert m.cell_fingerprint(cell, ["CC(=O)O"]) != first, "input SMILES do not affect it"
    ckpt.write_bytes(b"weights-v2")
    assert m.cell_fingerprint(cell, ["CCO"]) != first, "retrained checkpoint does not affect it"
