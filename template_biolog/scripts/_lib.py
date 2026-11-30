"""Shared paths, hashing, write isolation and the TRACE.md writer for template_biolog.

template_biolog is self-contained: its input tables live in ``inputs/`` and the manuscript's
descriptor code it reuses lives in ``vendor/`` (see ``vendor/PROVENANCE.md``). It writes only
under its own folder; ``safe_path`` raises before a byte is written elsewhere.
"""

from __future__ import annotations

import hashlib
import importlib.util
import os
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]          # template_biolog/
REPO = ROOT.parent                                  # whatever repository holds this folder
SCRIPTS = ROOT / "scripts"
DATA = ROOT / "data"
OUT = ROOT / "out"
RUNS = ROOT / "runs"
INPUT = ROOT / "input"
TRACE = ROOT / "TRACE.md"

# ---- read-only inputs (never written) -----------------------------------------------------
INPUTS = ROOT / "inputs"
VENDOR = ROOT / "vendor"                                                # manuscript code, copied (PROVENANCE.md)
PLATE_MAPS = INPUTS / "pm_plate_maps.csv"                               # 960 wells, Rev. E
PM18_REF = INPUTS / "pm_plate_reference_PM1-PM8.csv"                    # CAS + KEGG, PM1-PM8
BIOLOG_PUBS_ERRATA = INPUTS / "pm_errata_biolog_pubs.csv"
PHENOTYPES = INPUTS / "phenotypes.csv"                                  # seeded organism calls
ORGANISMS = INPUTS / "organisms.csv"
MANUSCRIPT_STRUCTURES = INPUTS / "putida_manuscript_structures.csv"     # cross-reference flag only
#: Optional: the manuscript's own descriptor checkpoints. Present only inside the private
#: manuscript repository; when absent, nothing is reused and every compound is computed.
MANUSCRIPT_CKPT_PH7 = Path(os.environ.get("MANUSCRIPT_CKPT_PH7",
                                          REPO / "analysis" / "putida" / "runs" / "descriptors" / "ph7"))

# ---- this tree's files ---------------------------------------------------------------------
MANUAL = DATA / "manual_structures.csv"
STRUCTURE_CACHE = DATA / "structure_cache.json"
RESOLVED_RAW = DATA / "resolved_raw.json"
WELLS = OUT / "wells.csv"
COMPOUNDS = OUT / "compounds.csv"
WELL_COMPOUND = OUT / "well_compound.csv"
REVIEW_QUEUE = OUT / "review_queue.csv"
MORFEUS = OUT / "descriptors_morfeus_v2.csv"
MORFEUS_FAILURES = OUT / "descriptors_failures.csv"
RDKIT2D = OUT / "features_rdkit2d.csv"
DICTIONARY = OUT / "descriptor_dictionary.csv"
SUGAR_FORMS = OUT / "sugar_forms.csv"                              # cyclic <-> open-chain, 44 reducing sugars
MORFEUS_OPEN = OUT / "descriptors_morfeus_v2_openchain.csv"
MORFEUS_OPEN_FAILURES = OUT / "descriptors_openchain_failures.csv"
RDKIT2D_OPEN = OUT / "features_rdkit2d_openchain.csv"
TEMPLATE = OUT / "biolog_pm_template.xlsx"
CKPT = RUNS / "descriptors" / "ph7"

ENC = "utf-8-sig"       # the plate map is full of Greek letters; every CSV is read/written this way
MODEL_PLATES = ("PM1", "PM2A", "PM3B", "PM4A", "PM5", "PM6", "PM7", "PM8")   # user decision D-01
ALL_PLATES = MODEL_PLATES + ("PM9", "PM10")


def safe_path(path) -> Path:
    """Return ``path`` if it is inside template_biolog/, else raise. Creates the parent directory."""
    p = Path(path).resolve()
    if ROOT.resolve() not in p.parents and p != ROOT.resolve():
        raise PermissionError(f"template_biolog may only write under {ROOT}; refused: {p}")
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def sha12(path) -> str:
    """First 12 hex characters of the file's SHA-256, or '-' if it does not exist."""
    p = Path(path)
    if not p.exists():
        return "-"
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:12]


def rel(path) -> str:
    """Path relative to the repository root, for the trace (never an absolute /Users path)."""
    p = Path(path).resolve()
    try:
        return str(p.relative_to(REPO.resolve()))
    except ValueError:
        return p.name


def trace(title: str, goal: str, inputs: list, command: str, outputs: list, notes: str = "") -> str:
    """Append one entry to TRACE.md. ``inputs``/``outputs`` are paths or (path, note) pairs."""
    text = TRACE.read_text(encoding="utf-8") if TRACE.exists() else ""
    n = max([int(m) for m in re.findall(r"^## T-(\d+)", text, flags=re.M)] or [0]) + 1

    def lines(items):
        out = []
        for it in items:
            p, note = (it if isinstance(it, tuple) else (it, ""))
            out.append(f"  - `{rel(p)}` · {sha12(p)}" + (f" · {note}" if note else ""))
        return "\n".join(out) if out else "  - none"

    entry = (f"\n## T-{n:03d} · {date.today().isoformat()} · {title}\n"
             f"- Goal: {goal}\n- Inputs:\n{lines(inputs)}\n- Command: `{command}`\n"
             f"- Outputs:\n{lines(outputs)}\n- Notes: {notes or 'none'}\n")
    with open(safe_path(TRACE), "a", encoding="utf-8") as fh:
        fh.write(entry)
    return f"T-{n:03d}"


def load_script(path: Path, name: str):
    """Import a script whose file name is not a valid module name (e.g. ``10_descriptors.py``)."""
    sys.path.insert(0, str(Path(path).parent))
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod
