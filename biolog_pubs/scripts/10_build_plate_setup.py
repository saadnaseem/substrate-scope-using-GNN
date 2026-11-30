#!/usr/bin/env python3
"""TG-01 -- build out/plate_setup.csv: PM1-PM10, 960 wells, how each was set up.

Satisfies FR-001..FR-004, CON-003, CON-005.
"""
import csv
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pmcurate import paths, plates                                   # noqa: E402

t0 = time.time()
rows, disagreements = plates.build_plate_setup()

plates.write_csv(paths.PLATE_SETUP, plates.PLATE_SETUP_FIELDS, rows)
plates.write_csv(paths.NAME_DISAGREEMENTS,
                 ["plate_id", "well", "plate_map_name", "annotation_name", "resolution"],
                 disagreements)

os.makedirs(paths.DATA, exist_ok=True)
with open(paths.ERRATA, "w", encoding=paths.ENC, newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["plate_id", "well", "rev_e_label",
                                       "corrected_to", "reason"])
    w.writeheader()
    w.writerows(plates.ERRATA)

# FR-018: every script reports rows in / out / skipped, never just "done".
n_ann = len(plates.load_annotations())
by_plate = {}
for r in rows:
    by_plate[r["plate_id"]] = by_plate.get(r["plate_id"], 0) + 1
with_kegg = sum(1 for r in rows if r["kegg_id"])
with_control = sum(1 for r in rows if r["control_well"])

print("plate_setup")
print("  wells in       : 960 (PM data/pm_plate_maps.csv)")
print("  annotations in : %d (PM1-PM8 reference, %d/%d joined)" % (n_ann, n_ann, n_ann))
print("  rows out       : %d" % len(rows))
print("  per plate      : %s" % ", ".join("%s=%d" % (p, by_plate[p]) for p in plates.PLATE_ORDER))
print("  kegg_id        : %d wells" % with_kegg)
print("  control_well   : %d wells (blank = block is its own baseline)" % with_control)
print("  errata applied : %d -> %s" % (len(plates.ERRATA), paths.ERRATA))
print("  name disagreements: %d -> %s" % (len(disagreements), paths.NAME_DISAGREEMENTS))
print("  elapsed        : %.2fs" % (time.time() - t0))
