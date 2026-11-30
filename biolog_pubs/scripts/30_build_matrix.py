#!/usr/bin/env python3
"""TG-05 -- the matrix views over out/observations.csv.

Three outputs, all derived, none authoritative:
  matrix_strain.csv         wide, (organism, strain) x compound -- the deliverable
  matrix_long_strain.csv    the same data long, with conflict accounting
  matrix_species_LOSSY.csv  strains collapsed -- kept for the questions that
                            genuinely are species-level, named LOSSY because
                            ADR-009 measured what the collapse costs

Rows whose readout was `differential` carry no call and are excluded: a table
answering "which genotype grew faster" cannot fill a cell meaning "does it
grow". They stay in observations.csv with their provenance intact.

Satisfies FR-012, FR-013, FR-014.
"""
import collections
import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pmcurate import paths, plates                                  # noqa: E402

CALL_RANK = {"growth": 0, "weak": 1, "no_color_change": 2, "no_growth": 3}


def read(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


def resolve(calls_seen):
    """Majority call over a list of calls; None when there is no majority.

    A tie is reported as a conflict with no majority rather than broken by an
    arbitrary rule -- at this scale a made-up tie-break would be invisible and
    wrong more often than it is right (revisited in Phase 3).
    """
    counts = collections.Counter(calls_seen)
    top = counts.most_common()
    if len(top) == 1:
        return top[0][0], False
    if top[0][1] > top[1][1]:
        return top[0][0], True
    return "", True


t0 = time.time()
obs = read(paths.OBSERVATIONS)
plate_setup = read(paths.PLATE_SETUP)
compound_of = plates.well_index(plate_setup)
plate_pos = {p: i for i, p in enumerate(plates.PLATE_ORDER)}

called = [r for r in obs if r["call"]]
excluded = len(obs) - len(called)

# ---- long, strain level -----------------------------------------------------
groups = collections.defaultdict(list)
for r in called:
    groups[(r["organism_name"], r["strain_id"], r["strain_role"],
            r["plate_id"], r["well"])].append(r)

long_rows = []
for key, rs in sorted(groups.items(),
                      key=lambda kv: (kv[0][0], kv[0][1],
                                      plate_pos.get(kv[0][3], 99), kv[0][4])):
    organism, strain, role, plate_id, well = key
    call, conflict = resolve([r["call"] for r in rs])
    papers = sorted({r["pub_id"] for r in rs})
    long_rows.append({
        "organism_name": organism, "strain_id": strain, "strain_role": role,
        "plate_id": plate_id, "well": well,
        "compound": compound_of.get((plate_id, well), ""),
        "call": call,
        "conflict": "yes" if conflict else "",
        "calls_seen": "; ".join(sorted({r["call"] for r in rs})) if conflict else "",
        "n_observations": len(rs),
        "n_papers": len(papers),
        "papers": "; ".join(papers),
    })

plates.write_csv(paths.MATRIX_LONG_STRAIN,
                 ["organism_name", "strain_id", "strain_role", "plate_id", "well",
                  "compound", "call", "conflict", "calls_seen",
                  "n_observations", "n_papers", "papers"],
                 long_rows)

# ---- wide, strain level ----------------------------------------------------
# Only wells that were actually measured become columns. All 960 would make the
# sheet 96% empty and say nothing extra -- an absent column and an empty cell
# both mean "not tested" (CON-004).
wells = sorted({(r["plate_id"], r["well"]) for r in long_rows},
               key=lambda k: (plate_pos.get(k[0], 99), k[1]))
col_of = {k: "%s:%s %s" % (k[0], k[1], compound_of.get(k, "")) for k in wells}

wide = collections.defaultdict(dict)
for r in long_rows:
    wide[(r["organism_name"], r["strain_id"], r["strain_role"])][
        col_of[(r["plate_id"], r["well"])]] = r["call"]

wide_fields = ["organism_name", "strain_id", "strain_role"] + [col_of[k] for k in wells]
if len(wide_fields) > 16384:
    raise SystemExit("matrix has %d columns, over Excel's 16,384 limit" % len(wide_fields))

wide_rows = []
for (organism, strain, role), cells in sorted(wide.items()):
    row = {"organism_name": organism, "strain_id": strain, "strain_role": role}
    row.update(cells)
    wide_rows.append(row)
plates.write_csv(paths.MATRIX_STRAIN, wide_fields, wide_rows)

# ---- species level, explicitly lossy ---------------------------------------
sp = collections.defaultdict(list)
for r in long_rows:
    sp[(r["organism_name"], r["plate_id"], r["well"])].append(r)

sp_rows = []
for (organism, plate_id, well), rs in sorted(
        sp.items(), key=lambda kv: (kv[0][0], plate_pos.get(kv[0][1], 99), kv[0][2])):
    call, conflict = resolve([r["call"] for r in rs])
    sp_rows.append({
        "organism_name": organism, "plate_id": plate_id, "well": well,
        "compound": compound_of.get((plate_id, well), ""),
        "call": "conflicted" if conflict else call,
        "conflict": "yes" if conflict else "",
        "calls_seen": "; ".join(sorted({r["call"] for r in rs})),
        "n_strains": len({r["strain_id"] for r in rs}),
        "strains": "; ".join(sorted({r["strain_id"] for r in rs})),
        "n_papers": len({p for r in rs for p in r["papers"].split("; ")}),
        "_warning": "LOSSY VIEW -- strains of one species genuinely differ; "
                    "see sdd/product/decisions.md ADR-009",
    })
plates.write_csv(paths.MATRIX_SPECIES_LOSSY,
                 ["organism_name", "plate_id", "well", "compound", "call", "conflict",
                  "calls_seen", "n_strains", "strains", "n_papers", "_warning"],
                 sp_rows)

n_conf_strain = sum(1 for r in long_rows if r["conflict"])
n_conf_sp = sum(1 for r in sp_rows if r["conflict"])
print("matrix")
print("  observations in : %d  (excluded, no call: %d)" % (len(obs), excluded))
print("  strain long     : %d rows, %d conflicted (%.1f%%)"
      % (len(long_rows), n_conf_strain, 100.0 * n_conf_strain / max(len(long_rows), 1)))
print("  strain wide     : %d rows x %d columns" % (len(wide_rows), len(wide_fields)))
print("  species LOSSY   : %d rows, %d conflicted (%.1f%%)"
      % (len(sp_rows), n_conf_sp, 100.0 * n_conf_sp / max(len(sp_rows), 1)))
print("  wells measured  : %d of 960" % len(wells))
print("  elapsed         : %.2fs" % (time.time() - t0))
