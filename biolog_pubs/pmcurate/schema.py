"""Observation schema v2 -- the grain, and the checks it must survive.

One row = one measured well, in one paper, for one strain. Everything else the
project ships is a view over this table (ADR-005), which is what lets the matrix
be re-cut at strain or species level without re-extracting anything.

v2 = the pilot's 35 fields, plus `pub_id` (citable id), `raw_verdict` (the
author's own wording), `readout_class` (ADR-010), `strain_role` (ADR-009) and
`metadata` (the combined condition column the curator asked for). `plate`
becomes `plate_id` to match the plate reference's key. No field was removed, so
nothing that the pilot recorded is lost.
"""
from . import calls
from . import strains

#: Reader-facing order: identity, then what was tested, then the call, then
#: provenance. The curator reads left to right; the machine does not care.
OBSERVATION_FIELDS = [
    # who and where
    "pub_id", "obs_id",
    "organism_name", "strain_id", "strain_role",
    "plate_id", "well", "compound",
    # the answer
    "call", "raw_verdict", "readout_class", "metric",
    "value_raw", "value_sd", "call_basis",
    # the conditions, as one column with the field names retained (FR-009)
    "metadata",
    # provenance
    "evidence_locator", "evidence_quote", "confidence", "flags",
    "paper_doi", "pmcid",
    # verbatim source strings, kept so a mapping stays re-decidable
    "organism_verbatim", "strain_verbatim", "compound_verbatim",
    "ncbi_taxid", "plate_source",
    "kegg_id", "cas", "nutrient_category",
    "threshold_note", "resolution_status", "review_status",
    "extraction_track", "extractor", "extracted_at",
]

#: Condition fields folded into `metadata`, in this order. Field names are kept
#: inside the string so the merge loses nothing (FR-009).
METADATA_FIELDS = ["medium", "temperature_c", "ph", "incubation_h", "condition_note"]


def build_metadata(source_row):
    """`{'medium': 'IFY-0', 'temperature_c': '37'}` -> `'medium=IFY-0; temperature_c=37'`.

    Empty fields are omitted rather than emitted as `field=`, so a row with no
    recorded conditions gives an empty cell instead of a row of noise.
    """
    parts = []
    for field in METADATA_FIELDS:
        value = str(source_row.get(field, "") or "").strip()
        if value:
            parts.append("%s=%s" % (field, value))
    return "; ".join(parts)


class ValidationError(ValueError):
    pass


def validate_row(row, well_index):
    """The mechanical half of QC -- the errors that are impossible, not merely
    suspicious. Returns the row; raises on the first violation.

    `well_index` is `{(plate_id, well): compound_full}` from the plate setup.
    """
    calls.validate_call(row.get("call", ""))

    if row.get("readout_class") not in calls.READOUT_CLASSES:
        raise ValidationError(
            "%s: readout_class %r not in %s"
            % (row.get("obs_id"), row.get("readout_class"), list(calls.READOUT_CLASSES)))

    # FR-010 -- a blank strain is a broken matrix key, not a cosmetic gap
    if not str(row.get("strain_id", "")).strip():
        raise ValidationError("%s: blank strain_id" % row.get("obs_id"))

    if row.get("strain_role") not in strains.STRAIN_ROLES:
        raise ValidationError(
            "%s: strain_role %r not in %s"
            % (row.get("obs_id"), row.get("strain_role"), list(strains.STRAIN_ROLES)))

    if not row.get("pub_id"):
        raise ValidationError("%s: no pub_id -- every call must be citable"
                              % row.get("obs_id"))

    key = (row.get("plate_id"), row.get("well"))
    if key not in well_index:
        raise ValidationError(
            "%s: (%s, %s) is not a well on any plate in scope"
            % (row.get("obs_id"), key[0], key[1]))

    # a negative claim needs evidence; a positive one does too, but a missing
    # quote on a negative is the failure mode that silently poisons labels
    if row["call"] in (calls.NO_GROWTH, calls.NO_COLOR_CHANGE):
        if not str(row.get("evidence_quote", "")).strip():
            raise ValidationError(
                "%s: call %r with no evidence_quote -- refusing to assert a "
                "negative we cannot show" % (row.get("obs_id"), row["call"]))

    # a differential table answers a different question, so it must carry no call
    if row["readout_class"] == "differential" and row["call"] != calls.NO_CALL:
        raise ValidationError(
            "%s: differential readout must carry no call, got %r"
            % (row.get("obs_id"), row["call"]))

    return row
