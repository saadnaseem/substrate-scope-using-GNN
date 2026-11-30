"""Minimal stand-in for the manuscript's _common.py, so vendor/10_descriptors.py imports unchanged.

template_biolog calls only the per-compound functions of 10_descriptors.py (assign_species,
process_compound, collect, boltzmann ...). Those need ``canonical_smiles`` (copied verbatim below)
and the module-level path constants. The manuscript's own writers and its version registry are
not used here; they raise if anything reaches them.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]           # template_biolog/
OUT_DIR = ROOT / "out"
RUNS_DIR = ROOT / "runs"
CANONICAL_LABELS = ROOT / "inputs" / "not_used_by_template_biolog.csv"


def _not_used(*_a, **_k):
    raise NotImplementedError("the manuscript's writers are not used by template_biolog")


safe_write_path = write_dataframe = write_manifest = write_text = out_path = _not_used


def canonical_smiles(smiles: str, *, isomeric: bool = True) -> str | None:
    """RDKit canonical SMILES, or None if the string will not parse.

    ``isomeric=False`` strips stereochemistry, giving the grouping key that keeps
    D- and L- forms on the same side of a split (ADR-009, ADR-017).
    """
    from rdkit import Chem  # imported lazily: this module is also used by tests

    if not isinstance(smiles, str) or not smiles.strip():
        return None
    mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        return None
    return Chem.MolToSmiles(mol, isomericSmiles=isomeric)
