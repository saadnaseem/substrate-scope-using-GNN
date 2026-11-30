Test file: @smiles_iupac.csv with compound,SMILES  column names 


# PRD: SMILES Identifier Interconversion Engine

## 1. Product Summary

Build a **robust cheminformatics conversion engine** that takes **SMILES as primary input** and produces high-confidence chemical identifiers:

* Molecular formula
* IUPAC name (best available)
* InChI
* InChIKey
* PubChem CID

Key design principles:

* **Strip to parent compound** (remove salts/counterions)
* **Preserve input representation** (no tautomer canonicalization)
* **Prefer authoritative sources** (PubChem) when available
* **Deterministic, auditable results**
* **Batch-friendly for hundreds of compounds**
* **CSV in / CSV out**

---

## 2. Decisions Locked In (from you)

| Topic         | Decision                                       |
| ------------- | ---------------------------------------------- |
| Salt handling | **Strip to parent (largest organic fragment)** |
| Tautomers     | **Preserve input as-is**                       |
| IUPAC quality | **Best available (PubChem preferred)**         |
| Scale         | **Hundreds of compounds**                      |
| Output format | **CSV**                                        |

These are now hard constraints for design.

---

## 3. Core Conversion Strategy (Authoritative)

### Why InChIKey-first resolution

As you noted (correctly):

> PubChem ID resolution is often more reliable via **InChIKey** than raw SMILES.

So the pipeline **intentionally computes InChI/InChIKey early**, then uses them as the anchor for all external lookups.

---

## 4. Canonical Pipeline (SMILES → Everything)

### Step 0 — Input ingestion

* Read CSV
* User specifies column name (e.g. `smiles`)
* Preserve original SMILES verbatim in output

---

### Step 1 — Parse & standardize (offline, RDKit)

**Libraries**

* `rdkit`
* `rdkit.Chem.rdMolStandardize`

**Actions**

1. Parse SMILES
2. Strip salts:

   * Split into fragments
   * Keep **largest organic fragment**
3. Sanitize molecule (strict, but recoverable)
4. Preserve stereochemistry and tautomeric form

**Outputs**

* `canonical_smiles` (RDKit canonical, parent-only)
* `parent_warning` if salts were removed

> ⚠️ No tautomer canonicalization (explicit per your choice)

---

### Step 2 — Deterministic identifiers (offline)

From RDKit molecule:

* Molecular formula
* InChI
* InChIKey

**Notes**

* Runtime check: does RDKit have InChI support?
* If not:

  * fallback to **Open Babel** for InChI/InChIKey
* Always record which backend was used

---

### Step 3 — PubChem resolution (online, preferred)

**Resolver priority order**

1. **InChIKey → CID** (primary)
2. InChI → CID
3. Canonical SMILES → CID (last resort)

**Why**

* InChIKey is normalized, compact, index-friendly
* SMILES strings vary heavily by standardization rules

**API**

* PubChem PUG REST (no API key required)

---

### Step 4 — Authoritative enrichment (once CID exists)

Fetch from PubChem:

* IUPAC name (preferred)
* PubChem molecular formula
* PubChem canonical SMILES
* PubChem InChI / InChIKey (for consistency check)

**Conflict handling**

* If RDKit formula ≠ PubChem formula:

  * Keep both
  * Flag `formula_mismatch=true`

---

## 5. Output Schema (CSV columns)

Minimum required columns:

| Column            | Description                           |
| ----------------- | ------------------------------------- |
| input_smiles      | Original SMILES (unchanged)           |
| parent_smiles     | RDKit canonical, parent-only          |
| molecular_formula | RDKit-derived                         |
| inchi             | Computed                              |
| inchikey          | Computed                              |
| pubchem_cid       | Resolved or empty                     |
| iupac_name        | PubChem preferred                     |
| warnings          | Semicolon-delimited                   |
| provenance        | JSON string (tool + source per field) |

Optional (recommended):

* `pubchem_formula`
* `rdkit_formula`
* `salt_stripped` (true/false)

---

## 6. Libraries & External Dependencies

### Core (required)

* **RDKit**
* **PubChem PUG REST**
* `requests`, `pandas`, `pydantic`

### Optional / fallback

* **Open Babel** (only if RDKit InChI unavailable)
* `diskcache` or SQLite for CID cache

### No API keys required

* PubChem is public
* Keep design extensible for future ChemSpider/etc.

---

## 7. Performance & Scale

For **hundreds of compounds**:

* Sequential or lightly parallel execution is fine
* Rate limit PubChem requests (e.g., ≤5/sec)
* Cache by InChIKey to avoid redundant calls
* Entire run expected in seconds–minutes

---

## 8. Error & Edge-Case Policy

### Hard failures (row-level)

* Invalid SMILES
* RDKit parse failure

→ Row returned with:

* Empty derived fields
* Error code + message

### Soft failures

* PubChem lookup fails
* IUPAC missing

→ Still return RDKit identifiers

### Explicit warnings

* Salt stripped
* Stereo undefined
* PubChem mismatch

---

## 9. Cursor Coding Agent Milestones (Actionable)

### Milestone 1 — Core scaffolding

* Repo layout
* CSV reader/writer
* Typed record model
* CLI entrypoint

### Milestone 2 — RDKit pipeline

* SMILES parsing
* Parent stripping
* Formula + InChI + InChIKey
* Unit tests with known compounds

### Milestone 3 — PubChem resolver

* InChIKey → CID
* CID → properties
* Retry/backoff + polite throttling
* Resolver tests with cached responses

### Milestone 4 — Batch engine

* CSV → CSV enrichment
* Progress reporting
* Per-row error isolation

### Milestone 5 — Provenance & QA

* Field-level provenance
* Mismatch detection
* Warning taxonomy

### Milestone 6 — Cursor agent workflows

* “Add new identifier”
* “Debug a failed row”
* “Extend resolver logic”

---

## 10. Known Limitations (Document Clearly)

* Mixtures beyond “largest fragment” are intentionally collapsed
* IUPAC names depend on PubChem availability
* Tautomers preserved → distinct identifiers possible
* Not designed for polymers, proteins, or Markush structures

---

## 11. Final Clarifying Questions (last ones)

These are **implementation details**, not design blockers:

1. Should the parent selection prefer **largest heavy-atom count** or **largest molecular weight**?
2. Should we emit **one row per input** always, or optionally explode mixtures into multiple rows (off by default)?
3. Do you want a **dry-run mode** (validate SMILES + compute InChI only, no PubChem calls)?

If you want, next I can:

* Turn this into **Cursor tickets with exact file/module names**
* Draft the **initial code skeleton**
* Provide **example unit tests** with known SMILES → CID expectations
