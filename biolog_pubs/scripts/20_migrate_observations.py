#!/usr/bin/env python3
"""TG-03/TG-04 -- build out/observations.csv, the grain of the whole project.

Reads the pilot's 2,099 observations and re-expresses them in schema v2: the
four-value call vocabulary derived from each table's declared readout_class
(ADR-010), strain identity and role (ADR-009), a citable pub_id, and the
combined metadata column.

Nothing is invented here. A row whose compound never resolved to a well has no
key, so it goes to out/observations_unresolved.csv rather than being given a
guessed one -- absent is not negative, and unresolved is not absent.

Satisfies FR-005..FR-011, FR-017, FR-018 of spec 001, and FR-008, FR-014..FR-016,
FR-021 of spec 002 -- the strain review registry is consulted here and the
designations it does not cover are published as a queue rather than defaulted.
"""
import collections
import csv
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pmcurate import calls, paths, plates, schema, strains          # noqa: E402


def read(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


def pub_id_index():
    """doi -> pub_id and PMCID -> pub_id.

    Both are needed: two of the six pilot papers carry a DOI that differs from
    the corpus's, and resolve only through their PMC id.
    """
    by_doi, by_pmc = {}, {}
    for r in read(paths.PUB_IDS):
        if r["doi"]:
            by_doi[r["doi"].strip().lower()] = r["pub_id"]
        if r["pmc_id"]:
            by_pmc["PMC" + r["pmc_id"].strip()] = r["pub_id"]
    return by_doi, by_pmc


def raw_verdict_of(row):
    """The author's own wording for this cell (FR-008).

    The pilot's evidence_quote is '<compound> | <series> = <symbol>', so the
    symbol after the last '=' is literally what the paper printed -- '+', '-',
    'C', '*', '2'. That is more faithful than value_raw, which is already
    coerced to a float. Falls back to value_raw when the quote has no symbol.
    """
    quote = str(row.get("evidence_quote", "") or "")
    m = re.search(r"=\s*(.+?)\s*$", quote)
    if m and m.group(1):
        return m.group(1)
    return str(row.get("value_raw", "") or "")


t0 = time.time()
pilot = read(paths.PILOT_OBS)
plate_setup = read(paths.PLATE_SETUP)
well_index = plates.well_index(plate_setup)
declarations = calls.load_readout_classes()
# spec 002 FR-013: absent registry aborts here, before a single row is written
registry = strains.load_review_registry(paths.STRAIN_REVIEW)
by_doi, by_pmc = pub_id_index()

rows, unresolved = [], []
skipped = collections.Counter()
call_counts = collections.Counter()
readout_counts = collections.Counter()

for src in pilot:
    plate_id = plates.canon_plate(src["plate"])
    well = plates.canon_well(src["well"])

    # FR-007: no declaration means we stop, not guess
    readout = calls.readout_for(src["pmcid"], src["evidence_locator"], declarations)
    readout_counts[readout] += 1

    pub_id = (by_doi.get((src["paper_doi"] or "").strip().lower())
              or by_pmc.get((src["pmcid"] or "").strip(), ""))
    if not pub_id:
        skipped["no_pub_id"] += 1
        continue

    call = calls.migrate_pilot_call(src["call"], readout)
    strain_id, strain_role = strains.resolve(src["strain_verbatim"] or src["strain_id"],
                                             src["organism_name"], registry)

    row = {
        "pub_id": pub_id,
        "obs_id": src["obs_id"],
        "organism_name": src["organism_name"],
        "strain_id": strain_id,
        "strain_role": strain_role,
        "plate_id": plate_id,
        "well": well,
        # the plate reference is authoritative for what is in the well; the
        # paper's own string is kept as compound_verbatim (CON-003)
        "compound": well_index.get((plate_id, well), ""),
        "call": call,
        "raw_verdict": raw_verdict_of(src),
        "readout_class": readout,
        "metric": src["metric"],
        "value_raw": src["value_raw"],
        "value_sd": src["value_sd"],
        "call_basis": src["call_basis"],
        "metadata": schema.build_metadata(src),
        "evidence_locator": src["evidence_locator"],
        "evidence_quote": src["evidence_quote"],
        "confidence": src["confidence"],
        "flags": src["flags"],
        "paper_doi": src["paper_doi"],
        "pmcid": src["pmcid"],
        "organism_verbatim": src["organism_verbatim"],
        "strain_verbatim": src["strain_verbatim"],
        "compound_verbatim": src["compound_verbatim"],
        "ncbi_taxid": src["ncbi_taxid"],
        "plate_source": src["plate_source"],
        "kegg_id": src["kegg_id"],
        "cas": src["cas"],
        "nutrient_category": src["nutrient_category"],
        "threshold_note": src["threshold_note"],
        "resolution_status": src["resolution_status"],
        "review_status": src["review_status"],
        "extraction_track": src["extraction_track"],
        "extractor": src["extractor"],
        "extracted_at": src["extracted_at"],
    }

    if (plate_id, well) not in well_index:
        # no key -> cannot be an observation. Kept, counted, never guessed.
        row["_reason"] = "compound did not resolve to a PM1-PM10 well"
        unresolved.append(row)
        skipped["unresolved_well"] += 1
        continue

    schema.validate_row(row, well_index)
    call_counts[call or "(no call)"] += 1
    rows.append(row)

rows.sort(key=lambda r: (r["organism_name"], r["strain_id"], r["plate_id"],
                         r["well"], r["pub_id"]))

# --- the review queue (spec 002 FR-014..FR-016) ----------------------------
# One row per distinct designation, not per observation: reviewing 'EGDe' once
# answers it for all 22 of its rows. Aggregated over every row that reached a
# role, unresolved ones included, because an unreviewed strain is unreviewed
# whether or not its compound resolved to a well.
queue = {}
for r in rows + unresolved:
    if r["strain_role"] != strains.UNREVIEWED:
        continue
    key = strains.review_key(r["organism_name"], r["strain_verbatim"])
    entry = queue.setdefault(key, {"organism_name": key[0],
                                   "strain_verbatim": key[1],
                                   "proposed_strain_id": r["strain_id"],
                                   "n_rows": 0, "_pubs": set()})
    entry["n_rows"] += 1
    entry["_pubs"].add(r["pub_id"])

queue_rows = []
for key in sorted(queue):
    entry = queue[key]
    entry["pub_ids"] = "|".join(sorted(entry.pop("_pubs")))
    queue_rows.append(entry)

# FR-016: written even when empty, so no check ever reads a stale queue
plates.write_csv(paths.STRAIN_REVIEW_QUEUE,
                 ["organism_name", "strain_verbatim", "proposed_strain_id",
                  "n_rows", "pub_ids"], queue_rows)

plates.write_csv(paths.OBSERVATIONS, schema.OBSERVATION_FIELDS, rows)
plates.write_csv(os.path.join(paths.OUT, "observations_unresolved.csv"),
                 schema.OBSERVATION_FIELDS + ["_reason"], unresolved)

print("observations")
print("  rows in        : %d (pilot)" % len(pilot))
print("  rows out       : %d" % len(rows))
print("  rows skipped   : %d  %s" % (sum(skipped.values()), dict(skipped) or "{}"))
print("  readout_class  : %s" % dict(readout_counts))
print("  calls          : %s" % dict(call_counts))
print("  organisms      : %d   strains: %d"
      % (len({r["organism_name"] for r in rows}),
         len({(r["organism_name"], r["strain_id"]) for r in rows})))
print("  strain_role    : %s"
      % dict(collections.Counter(r["strain_role"] for r in rows)))
print("  blank strain_id: %d" % sum(1 for r in rows if not r["strain_id"]))
print("  reviewed strains: %d in registry, %d unreviewed designations queued"
      % (len(registry), len(queue_rows)))
print("  elapsed        : %.2fs" % (time.time() - t0))
