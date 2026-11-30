#!/usr/bin/env python3
"""Build the microbe x compound matrix as a *view* over the observations.

The matrix is regenerated from out/observations_*.csv on demand, which is
the point of keeping the observation table at (paper, strain, plate, well)
grain: you can re-cut it at species or strain level, drop low-confidence
rows, or change how cross-paper disagreements are resolved, without ever
re-running extraction.

Usage:
    05_build_matrix.py [--level strain|species] [--min-confidence 0.6]
                       [--conflict majority|recent|highest_confidence]
"""
import argparse
import collections
import csv
import glob
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from pmlib.plates import PlateReference                            # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(ROOT, "out")

RANK = {"positive": 3, "weak": 2, "negative": 1}


def load_observations():
    rows = []
    for path in sorted(glob.glob(os.path.join(OUT_DIR, "observations_*.csv"))):
        rows.extend(csv.DictReader(open(path, encoding="utf-8-sig")))
    return rows


def resolve_conflict(calls, strategy):
    """calls: list of (call, confidence, year, doi). Returns (call, note)."""
    usable = [c for c in calls if c[0] in RANK]
    if not usable:
        return "not_tested", ""
    distinct = {c[0] for c in usable}
    if len(distinct) == 1:
        return usable[0][0], ""

    note = "conflict:" + "/".join(sorted(distinct))
    if strategy == "highest_confidence":
        return max(usable, key=lambda c: c[1])[0], note
    if strategy == "recent":
        return max(usable, key=lambda c: (c[2] or "", c[1]))[0], note
    counts = collections.Counter(c[0] for c in usable)
    top = counts.most_common()
    if len(top) > 1 and top[0][1] == top[1][1]:
        # a genuine tie stays visible rather than being broken arbitrarily
        return "conflicted", note
    return top[0][0], note


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--level", choices=["strain", "species"], default="strain")
    ap.add_argument("--min-confidence", type=float, default=0.0)
    ap.add_argument("--conflict", choices=["majority", "recent", "highest_confidence"],
                    default="majority")
    ap.add_argument("--include-flagged", action="store_true",
                    help="include rows carrying validation flags (default: exclude)")
    args = ap.parse_args()

    ref = PlateReference()
    obs = load_observations()
    if not obs:
        print("no observations found in", OUT_DIR)
        return
    print(f"observations loaded: {len(obs)}")

    kept, dropped = [], collections.Counter()
    for o in obs:
        if not args.include_flagged and o.get("flags"):
            dropped["flagged"] += 1
            continue
        try:
            conf = float(o.get("confidence") or 0)
        except ValueError:
            conf = 0.0
        if conf < args.min_confidence:
            dropped["low_confidence"] += 1
            continue
        if not o.get("plate") or not o.get("well"):
            dropped["unresolved_well"] += 1
            continue
        if o.get("call") not in RANK:
            dropped["no_call"] += 1
            continue
        kept.append(o)
    print(f"  kept {len(kept)}; dropped {dict(dropped)}")

    def organism_key(o):
        if args.level == "species":
            return o["organism_name"] or o["organism_verbatim"]
        name = o["organism_name"] or o["organism_verbatim"]
        return f"{name} {o['strain_id']}".strip() if o["strain_id"] else name

    cells = collections.defaultdict(list)
    for o in kept:
        try:
            conf = float(o.get("confidence") or 0)
        except ValueError:
            conf = 0.0
        cells[(organism_key(o), o["plate"], o["well"])].append(
            (o["call"], conf, o.get("extracted_at", ""), o.get("paper_doi", "")))

    organisms = sorted({k[0] for k in cells})
    wells = sorted({(k[1], k[2]) for k in cells},
                   key=lambda pw: (int(pw[0][2:]), pw[1]))
    print(f"  organisms: {len(organisms)}   wells: {len(wells)}")

    # long form -- the useful one for modelling
    long_path = os.path.join(OUT_DIR, f"matrix_long_{args.level}.csv")
    n_conflict = 0
    with open(long_path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        w.writerow(["organism", "plate", "well", "compound", "kegg_id",
                    "nutrient_category", "call", "n_observations",
                    "n_papers", "papers", "note"])
        for (org, plate, well), calls in sorted(cells.items()):
            call, note = resolve_conflict(calls, args.conflict)
            if note:
                n_conflict += 1
            rw = ref.by_plate_well.get((plate, well), {})
            papers = sorted({c[3] for c in calls if c[3]})
            w.writerow([org, plate, well, rw.get("compound", ""),
                        rw.get("kegg_compound", ""), rw.get("nutrient_category", ""),
                        call, len(calls), len(papers), ";".join(papers), note])

    # wide form -- the "chart" shape
    wide_path = os.path.join(OUT_DIR, f"matrix_wide_{args.level}.csv")
    with open(wide_path, "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.writer(fh)
        header = ["organism"] + [
            f"{p}:{wl} {ref.by_plate_well.get((p, wl), {}).get('compound', '')}"
            for p, wl in wells]
        w.writerow(header)
        for org in organisms:
            row = [org]
            for p, wl in wells:
                calls = cells.get((org, p, wl))
                row.append(resolve_conflict(calls, args.conflict)[0] if calls else "")
            w.writerow(row)

    print(f"\nwrote {long_path}")
    print(f"wrote {wide_path}")
    print(f"  cells: {len(cells)}   cross-paper conflicts: {n_conflict}")
    print("  call distribution:",
          dict(collections.Counter(resolve_conflict(v, args.conflict)[0]
                                   for v in cells.values())))


if __name__ == "__main__":
    main()
