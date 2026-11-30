"""TG-03 checks: schema v2 and the row validator."""
import pytest

from pmcurate import schema
from pmcurate.schema import ValidationError


def test_FR_009_metadata_keeps_field_names():
    out = schema.build_metadata({"medium": "IFY-0 base", "temperature_c": "37",
                                 "condition_note": "Lineage I"})
    assert out == "medium=IFY-0 base; temperature_c=37; condition_note=Lineage I"


def test_FR_009_metadata_omits_empty_fields():
    assert schema.build_metadata({}) == ""
    assert schema.build_metadata({"ph": "", "medium": "BHI"}) == "medium=BHI"


def test_schema_v2_keeps_every_pilot_field():
    """No column the pilot recorded may be dropped."""
    for field in ("obs_id", "paper_doi", "pmcid", "evidence_locator",
                  "evidence_quote", "organism_verbatim", "strain_verbatim",
                  "ncbi_taxid", "plate_source", "compound_verbatim",
                  "value_raw", "value_sd", "metric", "call", "call_basis",
                  "threshold_note", "resolution_status", "confidence", "flags",
                  "review_status", "extraction_track", "extractor", "extracted_at"):
        assert field in schema.OBSERVATION_FIELDS, field


def test_schema_v2_adds_the_new_columns():
    for field in ("pub_id", "raw_verdict", "readout_class", "strain_role",
                  "metadata", "plate_id"):
        assert field in schema.OBSERVATION_FIELDS, field
    assert "plate" not in schema.OBSERVATION_FIELDS


def test_validator_accepts_a_good_row(good_row, well_index):
    assert schema.validate_row(dict(good_row), well_index)


@pytest.mark.parametrize("field,value", [
    ("call", "positive"),
    ("call", "negative"),
    ("readout_class", "colour"),
    ("strain_role", "knockout"),
    ("strain_id", ""),
    ("strain_id", "   "),
    ("pub_id", ""),
])
def test_validator_rejects_bad_fields(good_row, well_index, field, value):
    row = dict(good_row)
    row[field] = value
    with pytest.raises((ValidationError, ValueError)):
        schema.validate_row(row, well_index)


def test_validator_rejects_unknown_well(good_row, well_index):
    row = dict(good_row)
    row["well"] = "A13"
    with pytest.raises(ValidationError):
        schema.validate_row(row, well_index)
    row = dict(good_row)
    row["plate_id"] = "PM99"
    with pytest.raises(ValidationError):
        schema.validate_row(row, well_index)


def test_validator_rejects_unevidenced_negative(good_row, well_index):
    """The failure mode that silently poisons labels."""
    for call in ("no_growth", "no_color_change"):
        row = dict(good_row)
        row["call"] = call
        row["evidence_quote"] = ""
        with pytest.raises(ValidationError):
            schema.validate_row(row, well_index)


def test_validator_rejects_differential_with_a_call(good_row, well_index):
    row = dict(good_row)
    row["readout_class"] = "differential"
    row["call"] = "growth"
    with pytest.raises(ValidationError):
        schema.validate_row(row, well_index)


def test_validator_allows_unevidenced_positive(good_row, well_index):
    """Asymmetric on purpose: an unevidenced positive is a data-quality warning,
    an unevidenced negative is a fabricated claim."""
    row = dict(good_row)
    row["call"] = "growth"
    row["evidence_quote"] = ""
    assert schema.validate_row(row, well_index)
