from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class CompoundInput(BaseModel):
    compound: str = Field(..., description="Original compound name from input")
    smiles: str = Field(..., description="Original SMILES string")


class CompoundResult(BaseModel):
    compound: str
    input_smiles: str
    parent_smiles: Optional[str] = None
    molecular_formula: Optional[str] = None
    inchi: Optional[str] = None
    inchikey: Optional[str] = None
    pubchem_cid: Optional[int] = None
    iupac_name: Optional[str] = None
    pubchem_formula: Optional[str] = None
    salt_stripped: bool = False
    warnings: List[str] = Field(default_factory=list)
    provenance: Dict[str, Any] = Field(default_factory=dict)
    error: Optional[str] = None

    def to_row(self) -> Dict[str, Any]:
        """Return a flat dict suitable for DataFrame/CSV export."""
        return {
            "compound": self.compound,
            "input_smiles": self.input_smiles,
            "parent_smiles": self.parent_smiles or "",
            "molecular_formula": self.molecular_formula or "",
            "inchi": self.inchi or "",
            "inchikey": self.inchikey or "",
            "pubchem_cid": self.pubchem_cid if self.pubchem_cid is not None else "",
            "iupac_name": self.iupac_name or "",
            "pubchem_formula": self.pubchem_formula or "",
            "salt_stripped": self.salt_stripped,
            "warnings": ";".join(self.warnings) if self.warnings else "",
            "provenance": self.provenance,
            "error": self.error or "",
        }

