import csv
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pmcurate import paths, plates                                  # noqa: E402


def _read(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="session")
def plate_setup():
    return _read(paths.PLATE_SETUP)


@pytest.fixture(scope="session")
def well_index(plate_setup):
    return plates.well_index(plate_setup)


@pytest.fixture(scope="session")
def observations():
    return _read(paths.OBSERVATIONS)


@pytest.fixture(scope="session")
def long_strain():
    return _read(paths.MATRIX_LONG_STRAIN)


@pytest.fixture(scope="session")
def coverage():
    return _read(paths.COVERAGE_QC)


@pytest.fixture(scope="session")
def publications():
    return _read(paths.PUBLICATIONS)


@pytest.fixture
def good_row(well_index):
    """A minimal row that passes validate_row -- the base for fault injection."""
    key = ("PM1", "A02")
    assert key in well_index
    return {
        "obs_id": "test0001", "pub_id": "BPM0001",
        "organism_name": "Escherichia coli", "strain_id": "K-12 MG1655",
        "strain_role": "wild_type",
        "plate_id": key[0], "well": key[1], "compound": well_index[key],
        "call": "no_color_change", "raw_verdict": "-",
        "readout_class": "respiration", "metric": "binary",
        "evidence_quote": "L-Arabinose | K-12 = -", "evidence_locator": "table_1",
    }
