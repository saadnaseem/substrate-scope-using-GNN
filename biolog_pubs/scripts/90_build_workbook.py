#!/usr/bin/env python3
"""TG-06 -- package out/*.csv into out/pm_curated.xlsx.

  --check   verify the workbook matches the CSVs, without rewriting it.

Satisfies FR-017, FR-018, NFR-001, NFR-004, NFR-005.
"""
import csv
import datetime
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pmcurate import paths, workbook                                # noqa: E402

CHECK = "--check" in sys.argv


def csv_rows(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        return sum(1 for _ in csv.reader(fh)) - 1


if CHECK:
    from openpyxl import load_workbook
    if not os.path.exists(paths.WORKBOOK):
        raise SystemExit("no workbook at %s -- build it first" % paths.WORKBOOK)
    wb = load_workbook(paths.WORKBOOK, read_only=True)
    names = [n for n, _ in workbook.SHEETS]
    if wb.sheetnames != names:
        raise SystemExit("sheet order %s != expected %s" % (wb.sheetnames, names))
    bad = []
    for name, path in workbook.SHEETS:
        want, got = csv_rows(path), wb[name].max_row - 1
        if want != got:
            bad.append("%s: xlsx %d != csv %d" % (name, got, want))
        print("  %-14s %6d rows  == %s" % (name, got, os.path.basename(path)))
    if bad:
        raise SystemExit("sheet/CSV parity failed: %s" % "; ".join(bad))
    print("workbook --check OK (5 sheets, parity with CSVs)")
    sys.exit(0)

t0 = time.time()
path, counts = workbook.build()
elapsed = time.time() - t0
size_mb = os.path.getsize(path) / 1e6

with open(os.path.join(paths.OUT, "BUILD.txt"), "w", encoding="utf-8") as fh:
    fh.write("pm-curate build\n")
    fh.write("built_at: %s\n" % datetime.datetime.now().isoformat(timespec="seconds"))
    fh.write("workbook: %s (%.2f MB)\n" % (os.path.basename(path), size_mb))
    for name in counts:
        fh.write("%s: %d rows\n" % (name, counts[name]))
    fh.write("\nThe build time lives here, not in a workbook cell, so that the\n"
             "workbook is byte-identical between runs over unchanged inputs.\n")

print("workbook -> %s" % path)
for name, n in counts.items():
    print("  %-14s %6d rows" % (name, n))
print("  size          : %.2f MB (budget 50 MB)" % size_mb)
print("  elapsed       : %.2fs (budget 60 s)" % elapsed)
