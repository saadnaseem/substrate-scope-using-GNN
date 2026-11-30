"""Statistics typed into hand-written documents must still match the artefacts.

`VERDICT.md`, `RESULTS.md` and the rest are generated, so they cannot drift. These are not:
`REVIEWER_RESPONSE.md`, `RUBRIC_SCORES.md` and the spec `validation.md` files are written by
hand, and every pipeline re-run can silently falsify a number in them. That has now happened
twice — q = 0.088 survived a BH-family change, and p = 0.025 survived the bootstrap p-floor
correction — and both times a reviewer caught it rather than a check.

Dated ADRs in `sdd/product/decisions.md` are deliberately excluded: they are historical
records of what was known on a date, annotated in place when a value changes.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
import sys  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from _common import out_path  # noqa: E402  (ADR-034 version resolver)
REPO = ROOT.parents[1]
OUT = ROOT / "out"

#: Hand-written files whose quoted statistics must track the artefacts.
HAND_WRITTEN = [
    ROOT / "REVIEWER_RESPONSE.md",
    ROOT / "RUBRIC_SCORES.md",
    REPO / "sdd" / "specs" / "032-putida-model-comparison" / "validation.md",
    REPO / "sdd" / "specs" / "031-putida-chemprop-dmpnn" / "validation.md",
]


@pytest.fixture(scope="module")
def headline():
    """The Biolog-only D-MPNN vs nested-kNN row: the comparison these documents discuss."""
    import pandas as pd

    f = out_path("pairwise_tests.csv")
    if not f.is_file():
        pytest.skip("pairwise_tests.csv not built")
    df = pd.read_csv(f)
    row = df[(df.model_a == "dmpnn_rdkit") & (df.model_b == "knn_nested_best")
             & (df.variant == "biolog_only") & (df.split_type == "random")]
    assert len(row) == 1, "expected exactly one headline Biolog-only row"
    return row.iloc[0]


def _texts():
    return {p: p.read_text() for p in HAND_WRITTEN if p.is_file()}


def test_quoted_bh_q_values_match_the_artefact(headline):
    """Any 'BH (q = x)' in a hand-written file must be the current adjusted p-value."""
    current = f"{headline.bootstrap_p_bh:.3f}"
    wrong = []
    for path, text in _texts().items():
        for m in re.finditer(r"BH \(q = (\d\.\d+)", text):
            if m.group(1) != current:
                wrong.append(f"{path.name}: q = {m.group(1)} (artefact {current})")
    assert not wrong, "stale BH q-values: " + "; ".join(wrong)


def test_quoted_pooled_p_values_match_the_artefact(headline):
    """The 'p X vs Y' pooled-vs-per-fold contrast must quote the current bootstrap p."""
    current = f"{headline.bootstrap_p:.3f}"
    nb = f"{headline.nb_p:.3f}"
    wrong = []
    for path, text in _texts().items():
        for m in re.finditer(r"p (\d\.\d+) vs (\d\.\d+)", text):
            if (m.group(1), m.group(2)) != (current, nb):
                wrong.append(f"{path.name}: p {m.group(1)} vs {m.group(2)} "
                             f"(artefact {current} vs {nb})")
    assert not wrong, "stale pooled/per-fold p-values: " + "; ".join(wrong)


def test_quoted_headline_delta_matches_the_artefact(headline):
    """The +0.058 margin these documents argue about must be the committed one."""
    current = f"{headline.delta_auroc:+.3f}"
    for path, text in _texts().items():
        for m in re.finditer(r"\+0\.0(5\d)\b", text):
            assert f"+0.0{m.group(1)}" == current, (
                f"{path.name} quotes +0.0{m.group(1)}, artefact has {current}")


def test_no_hand_written_file_quotes_an_impossible_p_value():
    """With B = 2,000 a bootstrap p below 1/(B+1) cannot be resolved, so 0.000 is wrong."""
    bad = []
    for path, text in _texts().items():
        if re.search(r"\b[pq] = 0\.000(?!\d)", text) or re.search(r"\b[pq] 0\.000(?!\d)", text):
            bad.append(path.name)
    assert not bad, f"files quoting an unresolvable p/q value: {bad}"


def test_the_generated_reports_agree_with_the_hand_written_ones(headline):
    """VERDICT.md is generated from the artefact; the hand-written files must not disagree."""
    verdict = ROOT / "VERDICT.md"
    if not verdict.is_file():
        pytest.skip("VERDICT.md not built")
    text = verdict.read_text()
    assert f"{headline.bootstrap_p_bh:.3f}" in text
    for path, hand in _texts().items():
        for m in re.finditer(r"BH \(q = (\d\.\d+)", hand):
            assert m.group(1) in text, (
                f"{path.name} quotes q = {m.group(1)}, which does not appear in VERDICT.md")
