"""Turning a candidate table into observation rows.

The split here is deliberate and is the main architectural decision in the
project:

  * The *semantic* judgements -- which axis holds compounds, which cells are
    which strain, what metric the numbers are in, what threshold the authors
    used -- go into a per-paper JSON **spec**.
  * The *mechanical* work -- resolving compound names to wells, parsing
    "15.47 ± 0.85", applying the threshold, emitting provenance -- is done
    by deterministic code here.

For the pilot the specs are written by hand while reading each paper, which
is what produces the gold set. In production a model writes the same spec
from the table plus the Methods section. Because the seam is a small JSON
document rather than "model emits final rows", we can diff a model's spec
against the human one and see exactly which judgement it got wrong -- and
the expensive, auditable part of the pipeline never depends on the model
getting arithmetic or string normalisation right.
"""

import datetime
import hashlib
import json
import os

from . import schema
from .plates import PlateReference, canon_well

SPEC_KEYS = {
    "pmcid", "doi", "locator", "orientation", "metric", "plate_hint",
    "plate_source", "compound_axis_index", "series", "call_rule", "notes",
    "conditions", "skip_rows", "skip_labels", "control_row_label",
    "header_row", "data_start_row", "plate_column", "well_column",
}


def load_spec(path):
    spec = json.load(open(path, encoding="utf-8"))
    unknown = set(spec) - SPEC_KEYS
    if unknown:
        raise ValueError(f"{os.path.basename(path)}: unknown spec keys {sorted(unknown)}")
    for req in ("pmcid", "locator", "orientation", "series"):
        if req not in spec:
            raise ValueError(f"{os.path.basename(path)}: missing required key '{req}'")
    return spec


def _obs_id(*parts):
    return hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()[:16]


def _apply_call_rule(value, sd, rule, cell_text, control=None):
    """Derive a three-state call from a raw value.

    Returns (call, basis, note). Never guesses: if no rule is given and the
    cell is not symbolic, the call is left empty rather than invented.

    `control` is the negative-control value for this series, when the table
    reports one. Preferring a control-relative rule over a fixed cut-off
    matters because raw OmniLog units are not comparable between papers,
    instruments or incubation times -- but "above this plate's own blank" is.
    """
    sym = schema.parse_binary(cell_text)
    if sym is not None and value is None:
        return sym, "author_stated", ""

    if not rule:
        return "", "", ""

    kind = rule.get("kind")
    if kind == "control_relative":
        if value is None:
            return "not_tested", "threshold_applied", "no value"
        if control is None:
            return "", "", "control_value_missing"
        factor = rule.get("factor", 2.0)
        cut = control * factor
        note = rule.get("note", "") or f"> {factor}x negative control ({control:g})"
        if rule.get("weak_factor") and value >= control * rule["weak_factor"] and value < cut:
            return "weak", "threshold_applied", note
        return ("positive" if value >= cut else "negative"), "threshold_applied", note
    if kind == "control_delta":
        # For ordinal scores (e.g. the DuctApe activity index, 0-9) a ratio to
        # the control is meaningless -- the scale is not ratio-scaled. Compare
        # by difference instead.
        if value is None:
            return "not_tested", "threshold_applied", "no value"
        if control is None:
            return "", "", "control_value_missing"
        delta = rule.get("delta", 1.0)
        note = rule.get("note", "") or f">= control + {delta} (control {control:g})"
        if rule.get("weak_delta") is not None and \
                value >= control + rule["weak_delta"] and value < control + delta:
            return "weak", "threshold_applied", note
        return ("positive" if value >= control + delta else "negative"), \
               "threshold_applied", note
    if kind == "threshold":
        thr = rule["threshold"]
        if value is None:
            return "not_tested", "threshold_applied", rule.get("note", "")
        if rule.get("weak_below") is not None and value < rule["weak_below"]:
            return "negative", "threshold_applied", rule.get("note", "")
        call = "positive" if value >= thr else "negative"
        return call, "threshold_applied", rule.get("note", f"threshold {thr}")
    if kind == "value_map":
        # Symbol -> call, e.g. {"C": "positive", "-": "negative", "NT": "not_tested"}.
        # Case-insensitive; an unlisted symbol yields no call rather than a guess.
        m = {str(k).strip().lower(): v for k, v in (rule.get("map") or {}).items()}
        key = str(cell_text).strip().lower()
        if key not in m:
            return "", "", f"unmapped_symbol:{cell_text[:12]}"
        return m[key], rule.get("basis", "author_stated"), rule.get("note", "")
    if kind == "author_stated":
        return (sym or ""), "author_stated", rule.get("note", "")
    if kind == "ordinal":
        # e.g. figure heatmap read as high/medium/low/none
        mapping = rule.get("map", {})
        call = mapping.get(str(cell_text).strip().lower(), "")
        return call, "ordinal_from_figure", rule.get("note", "")
    return "", "", ""


def extract_table(table, spec, ref: PlateReference, track="B", extractor="manual-spec/0.1",
                  stats=None):
    """Apply a spec to a parsed table and emit observation rows.

    `spec["series"]` lists the value columns (or rows) to harvest, each with
    the organism it belongs to:

        "series": [
          {"column": 1, "organism": "Saccharomyces cerevisiae",
           "strain": "Cheongdo"},
          {"column": 2, "organism": "Saccharomyces cerevisiae",
           "strain": "EC1118"}
        ]
    """
    now = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    header = [str(c) for c in table.get("header", [])]
    rows = table.get("rows", [])
    plate_hint = spec.get("plate_hint") or []
    plate_source = spec.get("plate_source", "methods" if plate_hint else "unknown")
    metric = spec.get("metric", "")
    rule = spec.get("call_rule")
    cond = spec.get("conditions", {}) or {}
    skip_labels = {s.strip().lower() for s in spec.get("skip_labels", [])}
    skip_rows = set(spec.get("skip_rows", []))
    control_label = (spec.get("control_row_label") or "").strip().lower()

    # Some tables carry a second header row (lineage over strain, assay type
    # over organism). header_row says which parsed row is the real header;
    # data_start_row says where values begin.
    hr = spec.get("header_row")
    if hr is not None:
        header = [str(c) for c in rows[hr]]
    dsr = spec.get("data_start_row")
    if dsr is not None:
        rows = rows[dsr:]

    if spec["orientation"] == "cols_are_compounds":
        # transpose so the compound axis is always the row label
        grid = [header] + rows
        grid = [list(x) for x in zip(*grid)]
        header, rows = grid[0], grid[1:]

    cidx = spec.get("compound_axis_index", 0)
    plate_col = spec.get("plate_column")
    well_col = spec.get("well_column")
    # the control row is identified by its compound label; when a table states
    # the plate per row, the label column is the chemical column

    # Per-series negative-control value, read from the control row before the
    # main pass so a control-relative rule has a baseline to compare against.
    # Keyed by column when the whole table is one plate, and by
    # (plate, column) when the table spans several -- a 25-plate supplementary
    # sheet has 25 different negative-control wells and using the first one for
    # all of them would misclassify most of the table.
    controls = {}
    if control_label:
        for row in rows:
            if cidx >= len(row) or str(row[cidx]).strip().lower() != control_label:
                continue
            pl = (ref.canon_plate(row[plate_col])
                  if plate_col is not None and plate_col < len(row) else None)
            for s_ in spec["series"]:
                ci = s_["column"]
                if ci < len(row):
                    v, _, _ = schema.parse_value(row[ci])
                    if v is not None:
                        controls[(pl, ci) if pl else ci] = v
            if plate_col is None:
                break

    out = []

    for ri, row in enumerate(rows):
        if ri in skip_rows:
            continue
        if cidx >= len(row):
            continue
        label = str(row[cidx]).strip()
        if not label or label.lower() in skip_labels:
            continue
        # The control row is the baseline for the call rule, not an observation.
        if control_label and label.lower() == control_label:
            continue

        # The best supplementary tables state the plate and well outright.
        # When they do, that is authoritative and the compound name becomes a
        # cross-check instead of the lookup key -- which removes the plate
        # ambiguity that is the main precision risk everywhere else.
        if plate_col is not None and well_col is not None \
                and plate_col < len(row) and well_col < len(row):
            pl = ref.canon_plate(row[plate_col])
            wl = canon_well(row[well_col])
            stated = ref.by_plate_well.get((pl, wl)) if wl else None
            if stated is not None:
                res = {"status": "stated", "wells": [stated],
                       "matched_key": None, "stereo_relaxed": False}
            elif pl and pl not in ref.plates_present:
                # The row states a plate outside the reference (PM9-PM25
                # osmolyte / pH / chemical-sensitivity panels). That is out of
                # scope, not a failure -- counted and skipped rather than
                # emitted as thousands of flagged rows that bury real problems.
                if stats is not None:
                    stats["out_of_scope_plate"] = stats.get("out_of_scope_plate", 0) + 1
                    stats.setdefault("out_of_scope_plates", set()).add(pl)
                continue
            else:
                res = {"status": "unmatched", "wells": [],
                       "matched_key": None, "stereo_relaxed": False}
        else:
            res = ref.resolve(label, plate_hint)
        wells = res["wells"]
        # An ambiguous compound still gets a row -- flagged, not dropped, so
        # the ambiguity is visible in the data rather than silently resolved.
        # A plate_conflict gets a row with NO well: the compound is real but
        # sits only on plates this paper did not report running.
        well = wells[0] if (wells and res["status"] != "plate_conflict") else None

        for s in spec["series"]:
            ci = s["column"]
            if ci >= len(row):
                continue
            cell = str(row[ci]).strip()
            if cell == "" and not s.get("keep_empty"):
                continue
            val, sd, vnote = schema.parse_value(cell)
            # A series may carry its own rule. This is what makes tables whose
            # cells encode *two* organisms at once tractable: e.g. "2 = both
            # mutant and WT grow, 1 = only the mutant" becomes two series over
            # the same column with different maps.
            s_rule = s.get("call_rule", rule)
            ckey = ((ref.canon_plate(row[plate_col]), ci)
                    if plate_col is not None and plate_col < len(row) else ci)
            call, basis, tnote = _apply_call_rule(val, sd, s_rule, cell, controls.get(ckey))

            r = schema.blank()
            r.update({
                "obs_id": _obs_id(spec["pmcid"], spec["locator"], ri, ci, label,
                                  s.get("strain", ""), s.get("organism", "")),
                "paper_doi": spec.get("doi", ""),
                "pmcid": spec["pmcid"],
                "evidence_locator": f"{spec['locator']}!r{ri + 1}c{ci}",
                "evidence_quote": f"{label} | {header[ci] if ci < len(header) else ''} = {cell}",
                "extraction_track": track,
                "extractor": extractor,
                "extracted_at": now,

                "organism_verbatim": s.get("organism_verbatim", s.get("organism", "")),
                "organism_name": s.get("organism", ""),
                "strain_verbatim": s.get("strain_verbatim", s.get("strain", "")),
                "strain_id": s.get("strain", ""),
                "ncbi_taxid": s.get("ncbi_taxid", ""),

                "plate": well["plate_short"] if well else "",
                "well": well["well"] if well else "",
                "plate_source": ("stated" if res["status"] == "stated"
                                 else (plate_source if well else "unknown")),
                "compound_verbatim": label,
                "compound_name": well["compound"] if well else "",
                "kegg_id": well["kegg_compound"] if well else "",
                "cas": well["cas"] if well else "",
                "nutrient_category": well["nutrient_category"] if well else "",

                "value_raw": "" if val is None else val,
                "value_sd": "" if sd is None else sd,
                "metric": metric if val is not None else ("binary" if call else ""),
                "call": call,
                "call_basis": basis,
                "threshold_note": "; ".join(x for x in (tnote, vnote) if x),

                "temperature_c": cond.get("temperature_c", ""),
                "ph": cond.get("ph", ""),
                "medium": cond.get("medium", ""),
                "incubation_h": cond.get("incubation_h", ""),
                "condition_note": "; ".join(
                    x for x in (cond.get("note", ""), s.get("condition_note", "")) if x),

                "resolution_status": res["status"],
                "confidence": _confidence(res, val, call),
                "review_status": "auto",
            })
            extra = ["stereo_relaxed"] if res.get("stereo_relaxed") else []
            if res["status"] == "plate_conflict":
                extra.append("plate_conflict:" + ",".join(
                    sorted({w["plate_short"] for w in res["wells"]})))
            if res.get("stereo_relaxed"):
                r["confidence"] = round(max(float(r["confidence"]) - 0.25, 0.0), 2)
            r["flags"] = ";".join(schema.validate(r, ref) + extra)
            out.append(r)

    return out


def _confidence(res, val, call):
    """A blunt, explainable confidence -- not a calibrated probability.

    Starts at 1.0 and is docked for each thing we had to guess.
    """
    c = 1.0
    if res["status"] == "stated":
        return round(min(c, 1.0), 2) if (val is not None or call) else 0.7
    if res["status"] == "disambiguated":
        c -= 0.1
    elif res["status"] == "ambiguous":
        c -= 0.4
    elif res["status"] == "unmatched":
        c -= 0.8
    if val is None and not call:
        c -= 0.3
    return round(max(c, 0.0), 2)
