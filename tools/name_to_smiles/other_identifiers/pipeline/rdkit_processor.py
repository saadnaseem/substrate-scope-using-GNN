from __future__ import annotations

import logging
from typing import Dict, Tuple

from rdkit import Chem
from rdkit.Chem import rdMolDescriptors
from rdkit.Chem.inchi import MolToInchi, MolToInchiKey

logger = logging.getLogger(__name__)


class RDKitUnavailableError(RuntimeError):
    """Raised when RDKit cannot compute required identifiers."""


def parse_smiles(smiles: str) -> Chem.Mol:
    """Parse SMILES with strict sanitization."""
    mol = Chem.MolFromSmiles(smiles, sanitize=True)
    if mol is None:
        raise ValueError(f"Failed to parse SMILES: {smiles}")
    return mol


def _largest_fragment_by_heavy_atoms(mol: Chem.Mol) -> Chem.Mol:
    fragments = Chem.GetMolFrags(mol, asMols=True, sanitizeFrags=True)
    if not fragments:
        return mol
    return max(fragments, key=lambda m: m.GetNumHeavyAtoms())


def strip_to_parent(mol: Chem.Mol) -> Tuple[Chem.Mol, bool]:
    """
    Keep the largest fragment by heavy-atom count.
    Returns (parent_mol, salt_stripped_flag).
    """
    parent = _largest_fragment_by_heavy_atoms(mol)
    salt_stripped = len(Chem.GetMolFrags(mol, asMols=False, sanitizeFrags=False)) > 1
    return parent, salt_stripped


def compute_identifiers(mol: Chem.Mol) -> Dict[str, str]:
    """Compute canonical SMILES, formula, InChI, and InChIKey."""
    try:
        canonical_smiles = Chem.MolToSmiles(mol, canonical=True, isomericSmiles=True)
        formula = rdMolDescriptors.CalcMolFormula(mol)
        inchi = MolToInchi(mol)
        inchikey = MolToInchiKey(mol)
    except Exception as exc:  # pragma: no cover - defensive
        raise RDKitUnavailableError("Failed to compute RDKit identifiers") from exc
    if not inchi or not inchikey:
        raise RDKitUnavailableError("RDKit InChI support unavailable")
    return {
        "parent_smiles": canonical_smiles,
        "molecular_formula": formula,
        "inchi": inchi,
        "inchikey": inchikey,
    }


def process_smiles(smiles: str) -> Dict[str, object]:
    """
    Full RDKit pipeline for a single SMILES string.
    Returns dict with identifiers, salt flag, and warnings.
    """
    warnings = []
    mol = parse_smiles(smiles)
    parent_mol, salt_stripped = strip_to_parent(mol)
    if salt_stripped:
        warnings.append("salt_stripped")
    identifiers = compute_identifiers(parent_mol)
    identifiers.update(
        {
            "salt_stripped": salt_stripped,
            "warnings": warnings,
        }
    )
    return identifiers

