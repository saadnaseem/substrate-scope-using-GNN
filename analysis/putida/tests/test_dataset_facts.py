"""Assert the dataset facts that ADR-015 … ADR-017 depend on.

These ADRs set Phase P's scope using numbers computed interactively. If any of
them is wrong, a scope decision is wrong. The tests re-derive each number from
the raw inputs rather than reading a cached artefact, so they fail if the inputs
change underneath the ADRs.

Run:
    python -m pytest analysis/putida/tests -q
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

# The verification script's filename starts with a digit, so it cannot be a
# normal import. Load it by path and reuse its functions, so the tests exercise
# the same code that produces out/dataset_facts.json rather than a copy.
_spec = importlib.util.spec_from_file_location(
    "verify_dataset_facts", SCRIPTS / "00_verify_dataset_facts.py"
)
assert _spec and _spec.loader
vdf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(vdf)


@pytest.fixture(scope="module")
def inputs():
    return vdf.load_inputs()


@pytest.fixture(scope="module")
def labels(inputs):
    return inputs[0]


# ------------------------------------------------------------------ ADR-017


def test_row_count_is_261(labels):
    """The canonical file is 261 rows (ADR-015)."""
    assert len(labels) == 261


def test_every_smiles_parses(labels):
    """A SMILES that will not parse must abort a build, so none may exist here."""
    assert labels.canonical.isna().sum() == 0


def test_261_rows_are_only_233_unique_structures(labels):
    """ADR-017: the dataset is smaller than its row count suggests."""
    assert labels.canonical.nunique() == 233


def test_28_duplicate_rows_of_which_7_conflict(labels):
    """ADR-017: duplicates exist and some carry contradictory labels.

    Contradictory structures are dropped, never voted (ADR-008), so this count
    is load-bearing for the attrition flow.
    """
    assert len(labels) - labels.canonical.nunique() == 28
    by_structure = labels.groupby("canonical").ACTIVITY.nunique()
    assert int((by_structure > 1).sum()) == 7


def test_stereochemistry_collapses_to_194_structures(labels):
    """ADR-017: stripping stereochemistry merges 233 structures down to 194."""
    assert labels.flat.nunique() == 194


def test_13_stereo_groups_carry_conflicting_labels(labels):
    """The stereo-blind error floor.

    Default RDKit Morgan fingerprints ignore stereochemistry, so these 13 groups
    are pairs a stereo-blind model literally cannot tell apart while their labels
    differ. This is a ceiling on any such model and must be reported beside its
    score (spec 029 FR-014, spec 032 FR-009).
    """
    by_flat = labels.groupby("flat").ACTIVITY.nunique()
    assert int((by_flat > 1).sum()) == 13


# ------------------------------------------------------------------ ADR-016


def test_evidence_source_is_recovered_for_every_row(inputs):
    """ADR-016 requires 100% provenance coverage; below that the build aborts."""
    labels, workbook, _ = inputs
    merged = vdf.assign_positionally(labels, workbook, vdf.ADOPTED_BOUNDARY)
    assert merged.source.isna().sum() == 0
    assert len(merged) == len(labels)


def test_fitness_browser_contributes_no_negatives(inputs):
    """The structural asymmetry the whole confound rests on.

    The Fitness Browser only records conditions in which the organism grew, so a
    negative cannot exist in that source. Asserted at every plausible boundary,
    not just the adopted one.
    """
    labels, workbook, _ = inputs
    for boundary in range(vdf.PLAUSIBLE_MIN_BOUNDARY, 186):
        merged = vdf.assign_positionally(labels, workbook, boundary)
        fitness = merged[merged.source == "fitness_browser"]
        assert fitness.ACTIVITY.min() == 1, f"a negative appeared at boundary {boundary}"


def test_biolog_prevalence_is_about_0_40(inputs):
    """Biolog's own prevalence is ~0.40, not the combined table's ~0.53.

    The difference is what makes the combined prevalence an artefact of assembly
    rather than a property of the chemistry.
    """
    labels, workbook, _ = inputs
    merged = vdf.assign_positionally(labels, workbook, vdf.ADOPTED_BOUNDARY)
    biolog = merged[merged.source == "biolog"]
    assert 0.38 <= biolog.ACTIVITY.mean() <= 0.42


def test_source_prior_auroc_is_near_0_70_at_every_plausible_boundary(inputs):
    """ADR-016's headline number is robust to the boundary guess.

    The workbook has no source column, so the Biolog block is identified
    positionally. A conclusion that moved with the guess would not be
    publishable. The sweep must stay inside a narrow band.
    """
    labels, workbook, _ = inputs
    for boundary in range(vdf.PLAUSIBLE_MIN_BOUNDARY, 186):
        merged = vdf.assign_positionally(labels, workbook, boundary)
        auroc = vdf.source_prior_auroc(merged, "source")
        assert 0.68 <= auroc <= 0.72, f"boundary {boundary} gave AUROC {auroc:.4f}"


def test_independent_plate_assignment_agrees(inputs):
    """A second, independent route to the same conclusion.

    Assigning the source by PM1/PM2A catalogue membership uses compound names,
    not row positions. Agreement with the positional estimate is evidence; a
    restatement of the same assumption would not be.
    """
    labels, workbook, pm_names = inputs
    merged = vdf.assign_by_plate_membership(labels, workbook, pm_names)
    auroc = vdf.source_prior_auroc(merged, "source")
    assert 0.68 <= auroc <= 0.72


def test_source_prior_is_far_below_the_published_dmpnn(inputs):
    """The confound does not explain the headline, which is why the thesis is live.

    The published D-MPNN reported AUROC 0.868. If the source prior reached it,
    the result would be recorded as confounded under tech-stack.md S7.14. It does
    not -- there is real signal for the molecule to explain, and ADR-020's
    hypothesis is testable rather than already refuted.
    """
    labels, workbook, _ = inputs
    merged = vdf.assign_positionally(labels, workbook, vdf.ADOPTED_BOUNDARY)
    assert 0.868 - vdf.source_prior_auroc(merged, "source") > 0.10


# ------------------------------------------------------------------ ADR-015


def test_the_two_dataset_copies_disagree_on_7_labels(inputs):
    """ADR-015's reason for naming one file canonical.

    The published Tanimoto baseline used compound.csv and the published D-MPNN
    used activity_putida.csv. They disagree on 7 structures, so the two published
    numbers were never measured on the same dataset and cannot be compared.
    """
    import pandas as pd

    labels, _, _ = inputs
    donor = pd.read_csv(vdf.COMPOUND_DONOR)
    donor["canonical"] = donor.SMILES.map(vdf.canonical_smiles)
    shared = labels.merge(
        donor[["canonical", "activity", "compound"]].dropna(subset=["canonical"]),
        on="canonical",
    )
    conflicts = shared[shared.ACTIVITY != shared.activity]
    assert conflicts.canonical.nunique() == 7


def test_five_of_the_seven_conflicts_are_amino_acids(inputs):
    """Evidence the conflicts share a cause rather than being 7 typos.

    Glycine, leucine, methionine, phenylalanine and threonine all flip together.
    That pattern is why the adjudication is an open question for the user rather
    than something to resolve silently.
    """
    import pandas as pd

    labels, _, _ = inputs
    donor = pd.read_csv(vdf.COMPOUND_DONOR)
    donor["canonical"] = donor.SMILES.map(vdf.canonical_smiles)
    shared = labels.merge(
        donor[["canonical", "activity", "compound"]].dropna(subset=["canonical"]),
        on="canonical",
    )
    names = {c.lower() for c in shared[shared.ACTIVITY != shared.activity].compound}
    amino = {"glycine", "l-leucine", "l-methionine", "l-phenylalanine", "l-threonine"}
    assert amino <= names
