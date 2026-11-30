#!/usr/bin/env python3
"""Run every spec in specs/ and emit the observation table.

A spec names one table in one paper and says how to read it. This script
does the mechanical part and validates the result.

Usage:
    04_extract.py                 # run all specs
    04_extract.py PMC8147183      # run specs for one paper
"""
import collections
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pmlib import extract, schema, sources, tables                 # noqa: E402
from pmlib.plates import PlateReference                            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SPECS = os.path.join(ROOT, "specs")
OUT = os.path.join(ROOT, "out", "observations_pilot.csv")
EXTRACT_DIR = os.path.join(ROOT, "cache", "extracted")


def find_table(spec):
    """Locate the table a spec refers to, in full text or a supplementary file."""
    loc = spec["locator"]
    if "!" in loc:                       # supplementary: "file.xlsx!Sheet1"
        fname = loc.split("!")[0]
        path = os.path.join(EXTRACT_DIR, spec["pmcid"], fname)
        if not os.path.exists(path):
            path = sources.extract_supplementary(
                spec["pmcid"], fname, os.path.join(EXTRACT_DIR, spec["pmcid"]))
        if not path:
            return None, "C"
        for t in tables.parse_file(path):
            if t["locator"] == loc:
                return t, "C"
        return None, "C"
    xml = sources.full_text_xml(spec["pmcid"])
    if not xml:
        return None, "B"
    for t in tables.jats_tables(xml):
        if t["locator"] == loc:
            return t, "B"
    return None, "B"


def main(only=None):
    ref = PlateReference()
    paths = sorted(glob.glob(os.path.join(SPECS, "*.json")))
    if only:
        paths = [p for p in paths if only in os.path.basename(p)]
    print(f"specs: {len(paths)}")

    all_rows, problems = [], []
    for p in paths:
        name = os.path.basename(p)
        try:
            spec = extract.load_spec(p)
        except Exception as e:
            problems.append((name, f"bad spec: {e}"))
            continue
        table, track = find_table(spec)
        if table is None:
            problems.append((name, f"table {spec['locator']} not found"))
            continue
        st = {}
        rows = extract.extract_table(table, spec, ref, track=track, stats=st)
        if not rows:
            problems.append((name, "spec produced 0 rows"))
        all_rows.extend(rows)
        flagged = sum(1 for r in rows if r["flags"])
        oos = st.get("out_of_scope_plate", 0)
        extra = (f"  +{oos} rows skipped: plates outside PM1-8 "
                 f"({','.join(sorted(st.get('out_of_scope_plates', []), key=lambda x: int(x[2:])))})"
                 ) if oos else ""
        print(f"  {name:44} {len(rows):5} rows  {flagged:4} flagged  [{track}]{extra}")

    if not all_rows:
        print("\nno observations produced")
        for n, why in problems:
            print("  !", n, "--", why)
        return

    schema.write(OUT, all_rows)
    print(f"\nwrote {OUT}  ({len(all_rows)} observations)")

    print("\n-- QC --")
    print("  papers          :", len({r['pmcid'] for r in all_rows}))
    print("  organisms       :", len({(r['organism_name'], r['strain_id']) for r in all_rows}))
    print("  distinct wells  :", len({(r['plate'], r['well']) for r in all_rows if r['plate']}))
    print("  plates          :", dict(collections.Counter(
        r['plate'] for r in all_rows if r['plate'])))
    print("  calls           :", dict(collections.Counter(r['call'] for r in all_rows)))
    print("  call basis      :", dict(collections.Counter(
        r['call_basis'] for r in all_rows if r['call_basis'])))
    print("  metrics         :", dict(collections.Counter(
        r['metric'] for r in all_rows if r['metric'])))
    print("  resolution      :", dict(collections.Counter(r['resolution_status'] for r in all_rows)))
    flags = collections.Counter(f for r in all_rows for f in r['flags'].split(';') if f)
    print("  flags           :", dict(flags) if flags else "none")
    clean = sum(1 for r in all_rows if not r['flags'])
    print(f"  clean rows      : {clean}/{len(all_rows)} ({100*clean/len(all_rows):.0f}%)")

    if problems:
        print("\n-- problems --")
        for n, why in problems:
            print("  !", n, "--", why)


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)
