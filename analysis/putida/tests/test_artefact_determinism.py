"""Committed artefacts must hash the same on every run.

Two artefact kinds embed the wall clock and so drift byte-for-byte while their content is
unchanged: gzip (header mtime) and PDF (/CreationDate). Both are hashed in manifests that
`--check` compares, so unpinned, every re-run looks like a change and a real change looks
like noise. Both pins are tested here, each with a negative test that fails if the defect
ever stops existing.

`oof_all_models.csv.gz` and `oof_descriptors_with_ad.csv.gz` are inputs to steps 31, 32, 33
and 09, each of which records their SHA-256 in its manifest. gzip writes the current time
into its header by default, so a plain `compression="gzip"` would give those files a new
hash on every run and silently invalidate the whole downstream provenance chain, while
every number stayed identical. `_common.GZIP` pins the header time to 0, and `_figlib.save` pins the figure metadata.
"""

from __future__ import annotations

import gzip
import hashlib
import importlib.util
import sys
from pathlib import Path

import pandas as pd
import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path, fig_path  # noqa: E402  (ADR-034 version resolver)


@pytest.fixture(scope="module")
def common():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("phasep_common", SCRIPTS / "_common.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _frame():
    return pd.DataFrame({"inchikey": ["A", "B", "C"], "y_true": [1, 0, 1], "y_score": [0.9, 0.2, 0.7]})


def test_pinned_gzip_is_byte_identical_across_writes(common, tmp_path):
    a, b = tmp_path / "one", tmp_path / "two"
    a.mkdir(), b.mkdir()
    import time

    _frame().to_csv(a / "f.csv.gz", index=False, compression=common.GZIP)
    time.sleep(1.1)   # gzip header time has 1-second resolution
    _frame().to_csv(b / "f.csv.gz", index=False, compression=common.GZIP)
    assert _sha(a / "f.csv.gz") == _sha(b / "f.csv.gz")


def test_default_gzip_is_not_byte_identical(common, tmp_path):
    """The defect this guards against: without the pin, the hash changes on every run."""
    import time

    a, b = tmp_path / "one", tmp_path / "two"
    a.mkdir(), b.mkdir()
    _frame().to_csv(a / "f.csv.gz", index=False, compression="gzip")
    time.sleep(1.1)
    _frame().to_csv(b / "f.csv.gz", index=False, compression="gzip")
    assert _sha(a / "f.csv.gz") != _sha(b / "f.csv.gz"), (
        "default gzip became deterministic; the GZIP pin may no longer be needed")


def test_pinned_gzip_round_trips_the_data(common, tmp_path):
    f = tmp_path / "f.csv.gz"
    _frame().to_csv(f, index=False, compression=common.GZIP)
    pd.testing.assert_frame_equal(pd.read_csv(f), _frame())


def test_gzip_pin_sets_mtime_zero_in_the_header(common, tmp_path):
    """The header's 4-byte MTIME field is what makes the bytes drift; it must be zero."""
    f = tmp_path / "f.csv.gz"
    _frame().to_csv(f, index=False, compression=common.GZIP)
    assert int.from_bytes(f.read_bytes()[4:8], "little") == 0
    assert gzip.decompress(f.read_bytes()).startswith(b"inchikey")


# ------------------------------------------------------------------ figures

def _figlib():
    sys.path.insert(0, str(SCRIPTS))
    spec = importlib.util.spec_from_file_location("figlib_det", SCRIPTS / "_figlib.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _render(fmt: str, **save_kw) -> bytes:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import io

    fig, ax = plt.subplots()
    ax.plot([0, 1], [0, 1])
    buf = io.BytesIO()
    fig.savefig(buf, format=fmt, **save_kw)
    plt.close(fig)
    return buf.getvalue()


@pytest.mark.parametrize("fmt, meta", [("pdf", {"CreationDate": None}),
                                       ("png", {"Software": None})])
def test_pinned_figure_metadata_is_byte_identical(fmt, meta):
    """A figure's hash must be a function of the picture, not of the clock.

    `figure_manifest.json` records each figure's SHA-256 and `09_figures.py --check` compares
    it. A PDF writes its creation time into /CreationDate, so without pinning, every redraw
    changes the hash and `--check` can no longer distinguish a stale figure from a re-run.
    """
    import time

    first = _render(fmt, metadata=meta)
    time.sleep(1.1)   # PDF timestamps have 1-second resolution
    assert first == _render(fmt, metadata=meta)


def test_unpinned_pdf_is_not_byte_identical():
    """The defect this guards against; if it ever stops holding, the pin can go."""
    import time

    first = _render("pdf")
    time.sleep(1.1)
    assert first != _render("pdf"), "matplotlib PDFs became deterministic; the pin may be moot"


def test_figlib_save_pins_metadata_for_both_formats():
    """The pin must live in the shared save path, not in individual figure functions."""
    src = (SCRIPTS / "_figlib.py").read_text()
    assert '"CreationDate": None' in src, "PDF creation date is not pinned in _figlib.save"
    assert '"Software": None' in src, "PNG software tag is not pinned in _figlib.save"


# ------------------------------------------------- the provenance chain itself

OUT = Path(__file__).resolve().parents[1] / "out"
REPO_ROOT = Path(__file__).resolve().parents[3]
FIGS = Path(__file__).resolve().parents[1] / "figures"


def _producer_outputs() -> dict[str, str]:
    """path -> sha256 for every artefact a producer manifest claims to have written."""
    import json

    prod = {}
    # Every manifest whose outputs another step consumes, not only the two at the head of the
    # chain: pairwise_tests.csv is manifest 31's output and script 34's input, so a drift there
    # would be just as invisible.
    for name in ("manifest_30_unify_metrics.json", "manifest_15_descriptor_controls.json",
                 "manifest_31_pairwise_tests.json", "manifest_32_stratified_analysis.json"):
        f = out_path(name)
        if f.is_file():
            prod.update({v["path"]: v["sha256"] for v in json.loads(f.read_text())["outputs"].values()})
    return prod


@pytest.mark.skipif(not (out_path("manifest_30_unify_metrics.json")).is_file(),
                    reason="pipeline not built")
def test_every_consumer_hash_matches_its_producer():
    """What 31, 32, 34 and the figures consumed must be what 30 and 15 wrote.

    This is the check that a by-hand recompression breaks: the data stays correct while the
    recorded provenance quietly stops describing it. The gzip and figure pins above make the
    hashes stable; this asserts the chain they protect is actually joined up.
    """
    import json

    prod = _producer_outputs()
    assert prod, "no producer manifest outputs found"
    mismatches = []
    for f in sorted(OUT.glob("manifest_3*.json")):
        for label, entry in json.loads(f.read_text())["inputs"].items():
            if entry["path"] in prod and entry["sha256"] != prod[entry["path"]]:
                mismatches.append(f"{f.name}:{label} -> {entry['path']}")
    fm = fig_path("figure_manifest.json")
    if fm.is_file():
        for name, entry in json.loads(fm.read_text()).items():
            for path, sha in entry["inputs"].items():
                if path in prod and sha != prod[path]:
                    mismatches.append(f"figure {name} -> {path}")
    assert not mismatches, "consumers read artefacts no producer manifest accounts for: " + \
        "; ".join(mismatches)


@pytest.mark.skipif(not (out_path("manifest_30_unify_metrics.json")).is_file(),
                    reason="pipeline not built")
def test_producer_hashes_match_the_files_on_disk():
    """A manifest must describe the bytes that are actually committed beside it."""
    import json

    repo = Path(__file__).resolve().parents[3]
    stale = [p for p, sha in _producer_outputs().items()
             if (repo / p).is_file() and _sha(repo / p) != sha]
    assert not stale, f"producer manifest hashes no longer match the files: {stale}"


# --- The superseded plain-text OOF table (ADR-033) ---------------------------------------

def test_oof_all_models_only_grew_relative_to_the_committed_copy():
    """ADR-033 claims the `.gz` is strictly additive. This checks it against the real file.

    The claim was first written as "identical content", which was false — the `.gz` holds
    200,990 rows against the committed 183,080, because Phase P added seven arms (ADR-033, ADR-036). The honest
    claim is the one the deletion actually rests on: nothing was removed, and every model
    present in both files scores identically. Asserting it here means the ADR cannot drift
    away from the artefact it describes, and a future regeneration that silently drops or
    alters an older model's predictions fails instead of passing unnoticed.
    """
    import gzip
    import io
    import json
    import subprocess

    import pandas as pd

    gz = out_path("oof_all_models.csv.gz")
    if not gz.is_file():
        pytest.skip("oof_all_models.csv.gz not built")
    rec = next((a for a in json.loads((out_path("withdrawn_artefacts.json")).read_text())["artefacts"]
                if a["path"].endswith("oof_all_models.csv")), None)
    assert rec, "the superseded plain-text table has no record in withdrawn_artefacts.json"

    old = subprocess.run(["git", "show", "HEAD:analysis/putida/out/oof_all_models.csv"],
                         cwd=REPO_ROOT, capture_output=True)
    if old.returncode != 0:
        pytest.skip("the superseded copy is no longer in HEAD; the claim is then history")
    o = pd.read_csv(io.BytesIO(old.stdout))
    with gzip.open(gz, "rb") as fh:
        n = pd.read_csv(fh)

    assert len(o) == rec["rows_before"] and len(n) == rec["rows_after"], \
        "withdrawn_artefacts.json records row counts that no longer match the files"
    added = sorted(set(n.model) - set(o.model))
    removed = sorted(set(o.model) - set(n.model))
    assert added == sorted(rec["models_added"]), f"models_added is stale: {added}"
    assert removed == [] == rec["models_removed"], f"a model was dropped: {removed}"

    key = ["variant", "split_type", "repeat", "fold", "inchikey"]
    for m in sorted(set(o.model) & set(n.model)):
        a = o[o.model == m].sort_values(key).reset_index(drop=True)
        b = n[n.model == m].sort_values(key).reset_index(drop=True)
        assert a.shape == b.shape, f"{m}: row count changed"
        pd.testing.assert_series_equal(a.y_score.round(10), b.y_score.round(10),
                                       check_names=False, obj=f"{m}.y_score")
