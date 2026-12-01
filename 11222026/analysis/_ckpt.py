"""Checkpoint helpers shared by the model-comparison runners (spec 002 NFR-001, NFR-002).

A *cell* is one (arm, split, repeat, fold) fit. Its files are written atomically (temporary file,
then rename) and its record JSON is written last, listing the SHA-256 of every companion file.
A cell counts as finished only if the record parses and every companion matches its hash, so a
run killed at any moment (sleep, crash, power loss) leaves either a finished cell or one that the
next run discards and redoes.

Standard library + pandas only, so the same module runs in the substrate-gnn and chemprop envs.
"""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Local (non-Drive) working area: scratch, model binaries, logs (NFR-005).
LOCAL = Path(os.environ.get("GNN_RUNS_LOCAL", Path.home() / "gnn_runs" / "11222026"))
FOLDS = ROOT / "input/folds.csv"
CLASSES = ROOT / "input/classes_clusters.csv"
TABLE = ROOT / "input/analysis_table.csv"
FOLD_MANIFEST = ROOT / "output/manifest_06_classes_splits.json"


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def atomic_write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    with open(tmp, "wb") as fh:
        fh.write(data)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def atomic_write_csv(df, path: Path) -> None:
    atomic_write_bytes(path, df.to_csv(index=False).encode())


def write_cell(cell_dir: Path, cell: str, record: dict, companions: dict) -> Path:
    """Write companion frames, then the record (last) with their hashes.

    ``companions`` maps a suffix (e.g. ``"oof.csv"``) to a DataFrame or to ``bytes``.
    """
    files = {}
    for suffix, obj in companions.items():
        p = cell_dir / f"{cell}.{suffix}"
        atomic_write_bytes(p, obj if isinstance(obj, bytes) else obj.to_csv(index=False).encode())
        files[suffix] = sha256(p)
    record = {**record, "files": files}
    rec = cell_dir / f"{cell}.json"
    atomic_write_bytes(rec, (json.dumps(record, indent=1, default=str) + "\n").encode())
    return rec


def cell_done(cell_dir: Path, cell: str) -> bool:
    """True only if the record parses and every companion file matches its recorded hash."""
    rec = cell_dir / f"{cell}.json"
    if not rec.is_file():
        return False
    try:
        files = json.loads(rec.read_text())["files"]
    except (ValueError, KeyError):
        return False
    return all((cell_dir / f"{cell}.{s}").is_file() and sha256(cell_dir / f"{cell}.{s}") == h
               for s, h in files.items())


def clear_cell(cell_dir: Path, cell: str) -> None:
    """Remove a partial cell (record first, so a crash here cannot leave a false 'finished')."""
    for p in [cell_dir / f"{cell}.json", *cell_dir.glob(f"{cell}.*"), *cell_dir.glob(f".{cell}.*")]:
        p.unlink(missing_ok=True)


def verify_folds() -> None:
    """Spec 002 FR-003: folds and class table must be the ones spec 001 published."""
    outs = json.loads(FOLD_MANIFEST.read_text())["outputs"]
    for p in (FOLDS, CLASSES):
        if sha256(p) != outs[str(p.relative_to(ROOT))]:
            raise SystemExit(f"FR-003: {p.name} differs from manifest_06; rerun 06_classes_splits.py")


class RunLock:
    """One runner at a time per lock name (NFR-002). A lock left by a dead PID is cleared."""

    def __init__(self, name: str):
        self.path = LOCAL / "locks" / f"{name}.lock"

    def __enter__(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                pid = int(self.path.read_text().strip())
                os.kill(pid, 0)
            except (ValueError, ProcessLookupError):
                self.path.unlink()  # stale
            except PermissionError:
                raise SystemExit(f"another runner holds {self.path}")
            else:
                raise SystemExit(f"another runner (PID {pid}) holds {self.path}; not starting")
        self.path.write_text(str(os.getpid()))
        return self

    def __exit__(self, *exc):
        self.path.unlink(missing_ok=True)
