# Compound name → SMILES → 3D descriptors

Resolves a list of compound names to SMILES through **OPSIN**, **PubChem PUG-REST** and
**NCI CACTUS**, in that order, and carries the resolved structures through to MORFEUS/xTB
descriptors.

Vendored from <https://github.com/saadnaseem/IUPAC_to_SMILES> (S. Naseem). That repository is
the upstream; this copy is included so the name-resolution step travels with the study rather
than living only in a separate repository.

---

## Why it is here

A Biolog plate names its wells, it does not draw them. Every structure-based model in this
study therefore begins with a name-to-structure step, and that step is a source of error in its
own right: common names are ambiguous, stereochemistry is often implied rather than stated, and
public resolvers disagree. Shipping the resolver makes that step inspectable instead of assumed.

**This is not the only resolution route in the repository, and not the one the committed
descriptor table came from.** See *Relationship to the rest of the repository* below before
citing it as provenance.

## Files

| File | What it is |
|---|---|
| `smiles.py` | The resolver. Reads a CSV with a `compound` column, writes `compound, smiles, source, error`. |
| `requirements.txt` | `requests` only. |
| `raw_putida.csv` | Input: 272 rows, 244 distinct compound names, with activity labels. |
| `raw_putida_smiles.csv` | The 244 distinct names; 217 resolved, 27 left empty. |
| `raw_putida_smiles_with_activity.csv` | The same, with the activity column merged back. |
| `raw_putida_smiles_with_activity_with_SMILES.csv` | After manual repair of the unresolved rows. |
| `..._morfeus_descriptors.csv` | Plus MORFEUS descriptors. |
| `..._morfeus_descriptors_with_xtb.csv` | Plus the xTB electronic terms (IP, EA, HOMO, LUMO, electrophilicity, nucleophilicity, electrofugality, nucleofugality, dipole). 244 rows × 27 columns. |
| `other_identifiers/` | A second, structured pass: a pydantic-typed PubChem resolver with RDKit validation and a pytest suite. |

### How the 244 resolved

| Service | Compounds |
|---|---|
| OPSIN | 144 |
| PubChem | 72 |
| CACTUS | 1 |
| none — filled in afterwards, `source` left empty | 27 |

The 27 the chain could not resolve are the predictable hard cases: Greek-letter positions,
anomeric methyl glycosides, and γ-lactones — `α-Methyl-D-Galactoside`,
`D-Galactonic Acid-γ-Lactone`, `β-Methyl-D-Glucoside`. Some had already lost characters to a
text-encoding error upstream (`D,L-_-Glycerol-Phosphate`, where the `_` was an `α`), which no
resolver can recover from. They carry a SMILES in `..._with_SMILES.csv` and later files but an
empty `source`, so they are identifiable: filter on `source.isna()`.

Descriptor status on the final table: 241 `ok`, 2 `skip_multifragment` (salts that did not
reduce to a single component), 1 `conformer_failed`.

## Running it

```bash
python -m pip install -r requirements.txt
```

```bash
python smiles.py raw_putida.csv raw_putida_smiles.csv raw_putida_smiles_with_activity.csv
```

The input CSV needs a `compound` column; an `activity` column is carried through if present.
Names are trimmed and deduplicated case-insensitively. The script sleeps 0.1 s between requests;
raise that before running a large list, since all three services are free public endpoints.

For the typed pass with RDKit validation:

```bash
cd other_identifiers && python -m pip install -r requirements.txt && python -m pytest
```

## Relationship to the rest of the repository

Three things a reader should know before treating these CSVs as the study's provenance:

1. **The main pipeline resolves names differently.** `template_biolog/scripts/02_resolve.py`
   goes to PubChem by name, CAS, KEGG and ChEBI id, builds peptides residue by residue with
   RDKit, and caches every response; `template_biolog/scripts/03_compounds.py` then adjudicates
   between those routes. That path is curated and auditable. This one is a single ordered
   fallback chain with no adjudication step.
2. **The two do not fully agree.** Canonicalizing both with RDKit (isomeric), 193 of the 236
   parseable structures here also appear in `compound_features_morfeus.csv`; the rest differ.
   Dropping stereochemistry, 177 of 198 agree. The disagreement is not characterised — most of
   it is likely salt, tautomer and stereochemistry handling, but that has not been checked
   compound by compound.
3. **`smiles.py` does not validate with RDKit.** It trusts whatever the three services return.
   The `other_identifiers/` pass does validate; `smiles.py` does not.

So: use this to see how the names were turned into structures and to rerun that step, not as
the audit trail for the numbers in the manuscript. For those, the chain is
`template_biolog/` → `analysis/putida/out/dataset_*.csv`, described in `SUPPLEMENTARY.md`.

## External services

- OPSIN — <https://opsin.ch.cam.ac.uk/>
- PubChem PUG-REST — <https://pubchem.ncbi.nlm.nih.gov/>
- NCI CACTUS — <https://cactus.nci.nih.gov/>

All three are free and rate-limited. Respect their usage policies; do not run large jobs without
a delay between requests.

## Known limitations

- **Name ambiguity.** A common name can map to several structures; PubChem returns a best guess
  and the script takes it.
- **Stereochemistry.** Whether you get canonical or isomeric SMILES depends on the service and
  on how specific the name was. For a Biolog panel, where D/L distinctions carry real phenotypic
  meaning, this matters: see the stereoisomer analysis in `analysis/putida/RESULTS.md`.
- **No cache.** Every run re-queries. The main pipeline's resolver caches; this one does not.
- **Network dependence.** The three services can change their behaviour over time, so a rerun
  today need not reproduce these CSVs exactly. Record the run date.
