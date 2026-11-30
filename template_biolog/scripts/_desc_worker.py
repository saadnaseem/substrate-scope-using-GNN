"""Worker for step 04. Lives in its own importable module so ``multiprocessing`` (spawn) can
pickle it; the manuscript's descriptor code is loaded lazily, once per worker process."""

from __future__ import annotations

_D = None


def descriptor_module():
    """``vendor/10_descriptors.py``: the manuscript's descriptor code, copied verbatim."""
    global _D
    if _D is None:
        from _lib import VENDOR, load_script
        _D = load_script(VENDOR / "10_descriptors.py", "putida_descriptors")
    return _D


def work(task: dict) -> dict:
    return descriptor_module().process_compound(task)
