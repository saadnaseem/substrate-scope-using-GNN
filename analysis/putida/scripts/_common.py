"""Shared helpers for Phase P (specs 029-032).

Two jobs:

1. **Write isolation (ADR-021).** Phase P may write only under ``analysis/putida/``.
   Everything else in the tree -- the raw data, the manuscript, ``pipeline/``, the
   Saccharomyces analysis -- is read-only. ``safe_write_path`` raises before any
   bytes are written if a caller strays outside. This is enforced in code rather
   than by convention because the project had no version control until
   2026-10-11 and an accidental overwrite was unrecoverable.

2. **Determinism and provenance.** Artefacts are hashed into a manifest so a
   second run can be proven byte-identical, and so downstream specs can verify
   they are consuming the fold definitions they think they are
   (``tech-stack.md`` S7.3).
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------- paths

#: Repository root, resolved from this file's location (``analysis/putida/scripts``).
REPO_ROOT = Path(__file__).resolve().parents[3]

#: The only directory Phase P may write to (ADR-021).
PHASE_P_ROOT = REPO_ROOT / "analysis" / "putida"

OUT_DIR = PHASE_P_ROOT / "out"
SCRIPTS_DIR = PHASE_P_ROOT / "scripts"
FIG_DIR = PHASE_P_ROOT / "figures"
RUNS_DIR = PHASE_P_ROOT / "runs"

#: Read-only inputs. Named explicitly so a typo becomes an error rather than a
#: silently-empty dataframe.
CANONICAL_LABELS = REPO_ROOT / "Data" / "Data with SMILES" / "activity_putida.csv"
RAW_WORKBOOK = (
    REPO_ROOT
    / "GNN_manuscript "  # trailing space is part of the real directory name
    / "raw data_manuscript"
    / "biolog and fitness activity data in putida.xlsx"
)
PM_PLATE_MAPS = REPO_ROOT / "PM data" / "pm_plate_maps.csv"
#: Names and descriptors only -- never labels (ADR-015).
COMPOUND_DONOR = REPO_ROOT / "pipeline" / "putida" / "tanimoto" / "compound.csv"


class WriteIsolationError(RuntimeError):
    """Raised when a caller tries to write outside ``analysis/putida/`` (ADR-021)."""


# ---------------------------------------------------------------- artefact versions (ADR-034)

#: Which committed artefacts have been superseded, and by which version. ADR-021 says a
#: regenerated artefact takes a new name and never replaces the original; ADR-032 proposed
#: exempting ``out/`` and ``figures/`` from that, and the USER rejected it (ADR-034). So a
#: step that changes a committed artefact writes ``<stem>.v<N>.<ext>`` instead, and every
#: reader resolves the same name through this registry, so the chain stays intact.
VERSION_REGISTRY = PHASE_P_ROOT / "artefact_versions.json"

_VERSIONS: dict[str, int] | None = None


def artefact_versions() -> dict[str, int]:
    """{path relative to ``analysis/putida/``: version} -- absent means version 1."""
    global _VERSIONS
    if _VERSIONS is None:
        _VERSIONS = (json.loads(VERSION_REGISTRY.read_text())["versions"]
                     if VERSION_REGISTRY.is_file() else {})
    return _VERSIONS


def versioned(path: str | os.PathLike[str]) -> Path:
    """The current version's path for ``path``: ``out/x.csv`` -> ``out/x.v2.csv`` if registered.

    The version goes before the *first* suffix, so ``oof.csv.gz`` becomes ``oof.v2.csv.gz``
    and the extension a reader dispatches on is unchanged. A path outside the Phase P tree,
    or not in the registry, comes back unchanged.
    """
    p = Path(path)
    try:
        rel = p.relative_to(PHASE_P_ROOT).as_posix()
    except ValueError:
        return p
    v = int(artefact_versions().get(rel, 1))
    if v <= 1:
        return p
    stem, dot, rest = p.name.partition(".")
    return p.with_name(f"{stem}.v{v}.{rest}" if dot else f"{p.name}.v{v}")


def out_path(name: str) -> Path:
    """``out/<name>`` at its current version. Every read and write of ``out/`` goes here."""
    return versioned(OUT_DIR / name)


def fig_path(name: str) -> Path:
    """``figures/<name>`` at its current version."""
    return versioned(FIG_DIR / name)


class ArtefactOverwriteError(RuntimeError):
    """Raised when a write would change a committed artefact in place (ADR-021, ADR-034)."""


#: Manifest fields that record *when*, *from which commit* and *by which revision of the
#: script* a step ran, rather than what it produced. A deterministic re-run differs from the
#: committed manifest only in these (older manifests also lack the last two), so the
#: overwrite check compares manifests without them.
_RUN_FIELDS = frozenset({"written_utc", "git_commit", "git_dirty", "producer_sha256"})

_HEAD_BLOBS: dict[str, str] | None = None


def _head_blobs() -> dict[str, str]:
    """{repo-relative path: blob SHA} for every file under out/ and figures/ at HEAD."""
    global _HEAD_BLOBS
    if _HEAD_BLOBS is None:
        _HEAD_BLOBS = {}
        rel = [str(d.relative_to(REPO_ROOT)) for d in (PHASE_P_ROOT / "out", PHASE_P_ROOT / "figures")]
        try:
            r = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-tree", "-r", "-z", "HEAD", "--", *rel],
                               capture_output=True, timeout=30)
        except (OSError, subprocess.SubprocessError):
            return _HEAD_BLOBS
        if r.returncode == 0:
            for rec in r.stdout.decode().split("\0"):
                if "\t" in rec:
                    meta, path = rec.split("\t", 1)
                    _HEAD_BLOBS[path] = meta.split()[2]
    return _HEAD_BLOBS


def _head_bytes(blob: str) -> bytes:
    """The committed bytes of one blob."""
    return subprocess.run(["git", "-C", str(REPO_ROOT), "cat-file", "blob", blob],
                          capture_output=True, check=True).stdout


def _strip_run_fields(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _strip_run_fields(v) for k, v in x.items() if k not in _RUN_FIELDS}
    if isinstance(x, list):
        return [_strip_run_fields(v) for v in x]
    return x


def check_not_overwritten(target: Path) -> None:
    """Refuse, after the fact, a write that changed a file committed at HEAD.

    Called on every artefact the shared writers produce. If ``target`` is tracked at HEAD and
    its new bytes differ, the committed bytes are put back and this raises, so the tree is
    left as it was. A re-run that reproduces the committed result passes, which is what lets a
    clean checkout regenerate everything (criterion B) without a new version: byte-identical
    data files are simply rewritten, and a manifest that differs only in run fields is left
    as committed -- its record of the original run stays, and the re-run has shown it holds.
    """
    try:
        rel = target.resolve().relative_to(REPO_ROOT).as_posix()
    except ValueError:
        return
    blob = _head_blobs().get(rel)
    if blob is None:
        return
    new = target.read_bytes()
    if hashlib.sha1(b"blob %d\0" % len(new) + new).hexdigest() == blob:
        return
    old = _head_bytes(blob)
    if target.suffix == ".json":
        try:
            if _strip_run_fields(json.loads(old)) == _strip_run_fields(json.loads(new)):
                target.write_bytes(old)
                return
        except ValueError:
            pass
    target.write_bytes(old)
    raise ArtefactOverwriteError(
        f"ADR-021/ADR-034: this write would change {rel}, which is committed. The committed "
        f"bytes have been restored. To supersede it, add "
        f"'{target.relative_to(PHASE_P_ROOT).as_posix()}' to analysis/putida/artefact_versions.json "
        f"with the next version number (and record why in an ADR); the step will then write "
        f"the new version beside it."
    )


def safe_write_path(path: str | os.PathLike[str]) -> Path:
    """Return ``path`` resolved, or raise if it falls outside the Phase P tree.

    Every Phase P write goes through this function. It resolves symlinks and
    ``..`` segments before comparing, so a path that escapes by traversal is
    caught too.

    Raises:
        WriteIsolationError: if the resolved path is not under ``analysis/putida/``.
    """
    resolved = Path(path).expanduser().resolve()
    phase_p = PHASE_P_ROOT.resolve()
    if resolved != phase_p and phase_p not in resolved.parents:
        raise WriteIsolationError(
            f"ADR-021: Phase P may only write under {phase_p}.\n"
            f"  Refused: {resolved}\n"
            "  The raw data, the manuscript and pipeline/ are read-only. "
            "Regenerated artefacts take new names; nothing is replaced in place."
        )
    return resolved


def write_text(path: str | os.PathLike[str], text: str) -> Path:
    """Write ``text`` to ``path`` after the isolation check, creating parents."""
    target = safe_write_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)
    check_not_overwritten(target)
    return target


#: gzip stores the write time in its header, so the default ``compression="gzip"`` gives a
#: different SHA-256 on every run and silently breaks every downstream manifest that hashes
#: the file. Pinning mtime to 0 makes the bytes a function of the data alone.
GZIP = {"method": "gzip", "mtime": 0}


def write_dataframe(df: Any, path: str | os.PathLike[str], **kwargs: Any) -> Path:
    """Write a dataframe to CSV after the isolation check.

    ``index=False`` by default: a positional index that silently becomes a
    column is a common source of spurious diffs between runs.
    """
    target = safe_write_path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    kwargs.setdefault("index", False)
    df.to_csv(target, **kwargs)
    check_not_overwritten(target)
    return target


# ---------------------------------------------------------------- hashing


def file_hash(path: str | os.PathLike[str]) -> str:
    """SHA-256 of a file's bytes, for manifests and determinism checks."""
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _git_dirty() -> bool | None:
    """Does the working tree differ from HEAD? None outside a repo.

    Without this, ``git_commit`` is actively misleading: every manifest written while a
    change is in progress records HEAD, even though the script that produced the artefact
    was the modified one. A reader who checked out that commit would get different code.
    """
    try:
        out = subprocess.run(["git", "-C", str(REPO_ROOT), "status", "--porcelain"],
                             capture_output=True, text=True, timeout=10)
        return bool(out.stdout.strip()) if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def _producer_sha256(name: str) -> str | None:
    """SHA-256 of the script that wrote this manifest, by its ``NN_name`` stem.

    This is what actually pins the producing code: the commit alone cannot, because the
    artefact may have been written by an uncommitted edit of that script.
    """
    for candidate in sorted(SCRIPTS_DIR.glob(f"{name.split('_')[0]}_*.py")):
        if candidate.stem == name:
            return file_hash(candidate)
    return None


def _git_commit() -> str | None:
    """Current commit, or None outside a repo. Recorded so an artefact can be
    traced to the code that produced it -- together with ``git_dirty`` and
    ``producer_sha256``, which say whether that commit is the whole story."""
    try:
        out = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        return out.stdout.strip() or None if out.returncode == 0 else None
    except (OSError, subprocess.SubprocessError):
        return None


def write_manifest(
    name: str,
    *,
    inputs: dict[str, str | os.PathLike[str]],
    outputs: dict[str, str | os.PathLike[str]],
    params: dict[str, Any] | None = None,
    notes: str | None = None,
) -> Path:
    """Write a provenance manifest hashing every input and output.

    Args:
        name: manifest stem, e.g. ``"01_build_label_table"``.
        inputs: label -> path of each file read.
        outputs: label -> path of each file written.
        params: seeds and any other parameter that changes the result.
        notes: anything a reader needs in order to interpret the artefacts.
    """
    manifest = {
        "name": name,
        "written_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "git_commit": _git_commit(),
        # HEAD alone does not identify the producing code when the tree is dirty.
        "git_dirty": _git_dirty(),
        "producer_sha256": _producer_sha256(name),
        "params": params or {},
        "inputs": {
            k: {"path": str(Path(v).relative_to(REPO_ROOT)), "sha256": file_hash(v)}
            for k, v in inputs.items()
        },
        "outputs": {
            k: {"path": str(Path(v).relative_to(REPO_ROOT)), "sha256": file_hash(v)}
            for k, v in outputs.items()
        },
    }
    if notes:
        manifest["notes"] = notes
    return write_text(out_path(f"manifest_{name}.json"), json.dumps(manifest, indent=2) + "\n")


# ---------------------------------------------------------------- chemistry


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


def unlist_smiles(s: str) -> str:
    """Undo chemprop 1.7.1's list repr: ``"['O=C(O)CO']"`` -> ``"O=C(O)CO"``.

    chemprop supports multi-molecule inputs, so its CLI tools print the SMILES column as a
    Python list. Handed to RDKit unchanged it fails to parse; used as a join key it matches
    nothing. A list of more than one molecule is an error here -- every Phase P input is a
    single molecule, so one would mean the wrong file was read.
    """
    import ast

    s = str(s).strip()
    if not (s.startswith("[") and s.endswith("]")):
        return s
    items = ast.literal_eval(s)
    if not isinstance(items, list) or len(items) != 1:
        raise ValueError(f"expected one molecule in chemprop's SMILES list, got {s!r}")
    return str(items[0]).strip()


# ---------------------------------------------------------------- committed folds (FP.0)

#: Phase P dataset variants and split types (spec 029 FR-017, FR-022).
VARIANTS = ("combined", "biolog_only")
SPLIT_TYPES = ("random", "scaffold", "class_holdout", "tanimoto_cluster")
#: The primary split for every headline metric (spec 029 FR-017a, ADR-022).
PRIMARY_SPLIT = "random"
N_REPEATS = 5
N_FOLDS = 5


class FoldManifestError(RuntimeError):
    """Raised when a consumer's fold file does not match the committed manifest (CK-18)."""


def load_splits(variant: str, split_type: str):
    """Return the committed fold assignment for ``variant`` x ``split_type``.

    Verifies the file's SHA-256 against ``out/splits_manifest.json`` and aborts on any
    mismatch, so no model in specs 030-032 can train on a partition other than the committed
    one (spec 029 FR-021, NFR-004; ``tech-stack.md`` §7.3). The returned frame has one row per
    compound and columns ``fold_r0 … fold_r{N_REPEATS-1}``.
    """
    import pandas as pd

    manifest_path = out_path("splits_manifest.json")
    if not manifest_path.is_file():
        raise FoldManifestError(f"no split manifest at {manifest_path}; run 03_splits.py")
    manifest = json.loads(manifest_path.read_text())
    key = f"splits_{variant}_{split_type}.csv"
    entry = manifest["files"].get(key)
    if entry is None:
        raise FoldManifestError(f"{key} is not in the committed manifest")
    path = out_path(key)
    actual = file_hash(path)
    if actual != entry["sha256"]:
        raise FoldManifestError(
            f"CK-18: {key} hash {actual[:12]} != manifest {entry['sha256'][:12]}; "
            "the fold file has changed since it was committed"
        )
    dataset = out_path(f"dataset_{variant}.csv")
    if file_hash(dataset) != manifest["datasets"][variant]["sha256"]:
        raise FoldManifestError(f"CK-18: dataset_{variant}.csv no longer matches the manifest")
    return pd.read_csv(path)


def fold_columns() -> list[str]:
    return [f"fold_r{r}" for r in range(N_REPEATS)]
