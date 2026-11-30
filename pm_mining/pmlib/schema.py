"""The observation record, and the mechanical checks it must pass.

One row = one measured well in one paper for one strain. The microbe x
compound matrix the project ultimately wants is a *view* over this table,
never the table itself -- that is what lets us regenerate it at species or
strain level, filter by confidence, or re-threshold, without re-extracting.

The validators here are the cheap half of QC. They catch the errors that
are mechanically impossible (a well that does not exist on that plate, a
compound that is not in that well) without needing a human or a model.
"""

import csv
import re

FIELDS = [
    # provenance -- always populated, never inferred
    "obs_id",
    "paper_doi",
    "pmcid",
    "evidence_locator",        # table_1 | file.xlsx!Sheet1!B14 | figure_3
    "evidence_quote",          # verbatim source text for this value
    "extraction_track",        # A | B | C | D | E
    "extractor",               # model id / script name + version
    "extracted_at",

    # organism
    "organism_verbatim",
    "organism_name",
    "strain_verbatim",
    "strain_id",
    "ncbi_taxid",

    # what was tested
    "plate",
    "well",
    "plate_source",            # stated | methods | inferred | unknown
    "compound_verbatim",
    "compound_name",
    "kegg_id",
    "cas",
    "nutrient_category",

    # the measurement
    "value_raw",
    "value_sd",
    "metric",                  # growth_rate | AUC | OD590 | ordinal | binary | ...
    "call",                    # positive | negative | weak | not_tested
    "call_basis",              # author_stated | threshold_applied | ordinal_from_figure
    "threshold_note",

    # conditions
    "temperature_c",
    "ph",
    "medium",
    "incubation_h",
    "condition_note",

    # quality
    "resolution_status",       # unique | disambiguated | ambiguous | unmatched
    "confidence",
    "flags",                   # ;-separated
    "review_status",           # auto | flagged | human_confirmed | human_corrected
]

CALLS = {"positive", "negative", "weak", "not_tested"}
PLATE_SOURCES = {"stated", "methods", "inferred", "unknown"}
TRACKS = {"A", "B", "C", "D", "E"}


def blank():
    return {k: "" for k in FIELDS}


def validate(row, ref):
    """Mechanical checks. Returns a list of flag strings (empty == clean).

    These are the errors a parser makes that a human never would, so they
    are worth catching before anything reaches review.
    """
    flags = []

    if not row.get("paper_doi") and not row.get("pmcid"):
        flags.append("no_provenance")
    if not row.get("evidence_locator"):
        flags.append("no_locator")
    if not row.get("evidence_quote"):
        flags.append("no_quote")

    call = (row.get("call") or "").strip()
    if call and call not in CALLS:
        flags.append(f"bad_call:{call}")
    if row.get("plate_source") and row["plate_source"] not in PLATE_SOURCES:
        flags.append("bad_plate_source")
    if row.get("extraction_track") and row["extraction_track"] not in TRACKS:
        flags.append("bad_track")

    plate, well = row.get("plate", ""), row.get("well", "")
    if plate and well:
        ref_well = ref.by_plate_well.get((plate, well))
        if ref_well is None:
            flags.append("well_not_on_plate")
        else:
            # the compound recorded must be the compound that is in that well
            if row.get("compound_name") and \
                    row["compound_name"].lower() != ref_well["compound"].lower():
                flags.append("compound_well_mismatch")
            if row.get("kegg_id") and ref_well["kegg_compound"] and \
                    row["kegg_id"] != ref_well["kegg_compound"]:
                flags.append("kegg_mismatch")
            if ref_well["is_negative_control"] == "yes":
                flags.append("is_control_well")
    elif plate or well:
        flags.append("incomplete_plate_well")

    # a value without a metric cannot be interpreted or compared
    if row.get("value_raw") not in ("", None) and not row.get("metric"):
        flags.append("value_without_metric")

    # a positive/negative call has to come from somewhere
    if call in ("positive", "negative", "weak") and not row.get("call_basis"):
        flags.append("call_without_basis")

    # A stated plate/well whose compound disagrees with the reference is a
    # transcription error somewhere -- surfaced by compound_well_mismatch above.
    if row.get("resolution_status") in ("ambiguous", "unmatched", "plate_conflict"):
        flags.append("unresolved_compound")

    if row.get("plate_source") == "inferred":
        flags.append("plate_inferred")

    return flags


NUM = re.compile(r"^\s*([<>~≈]?\s*[-+]?\d+(?:[.,]\d+)?)\s*(?:[±+/-]{1,3}\s*(\d+(?:[.,]\d+)?))?")


def parse_value(cell):
    """Split '15.47 ± 0.85' into (15.47, 0.85). Handles comma decimals.

    Returns (value, sd, note) where note records anything we dropped, so a
    censored value like '<0.01' is never silently turned into 0.01.
    """
    if cell is None:
        return None, None, ""
    s = str(cell).strip()
    if not s:
        return None, None, ""
    m = NUM.match(s)
    if not m:
        return None, None, "unparsed:" + s[:40]
    raw, sd = m.group(1), m.group(2)
    note = ""
    if raw[0] in "<>~≈":
        note = "censored:" + raw[0]
        raw = raw[1:]
    try:
        val = float(raw.replace(",", ".").replace(" ", ""))
    except ValueError:
        return None, None, "unparsed:" + s[:40]
    sdv = None
    if sd:
        try:
            sdv = float(sd.replace(",", "."))
        except ValueError:
            sdv = None
    return val, sdv, note


BINARY_MAP = {
    "+": "positive", "++": "positive", "+++": "positive", "++++": "positive",
    "-": "negative", "–": "negative", "—": "negative", "0": "negative",
    "w": "weak", "±": "weak", "+/-": "weak", "(+)": "weak",
    "yes": "positive", "y": "positive", "no": "negative", "n": "negative",
    "positive": "positive", "negative": "negative", "growth": "positive",
    "no growth": "negative", "nd": "not_tested", "n.d.": "not_tested",
    "na": "not_tested", "n/a": "not_tested", "": "not_tested",
}


def parse_binary(cell):
    """Map a symbolic growth call to the controlled vocabulary, or None."""
    if cell is None:
        return None
    return BINARY_MAP.get(str(cell).strip().lower())


def write(path, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in FIELDS})


def read(path):
    return list(csv.DictReader(open(path, encoding="utf-8-sig")))
