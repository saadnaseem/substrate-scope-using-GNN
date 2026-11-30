#!/usr/bin/env python3
"""TG-07 -- the extraction regression baseline (FR-020, NFR-006).

The 6 hand-written pilot specs are the gold set. This script checks three
things, of which only the second is a simple diff:

  1. Accounting -- every one of the pilot's 2,099 observations is either in
     out/observations.csv or explained in out/observations_unresolved.csv.
     A row that silently vanishes is the failure mode a diff would miss.

  2. Baseline -- calls match data/gold_calls.csv, a frozen snapshot. Created on
     first run (and said so, loudly), a real regression check thereafter.

  3. Direction -- an invariant stated independently of pmcurate.calls: a pilot
     `positive` may never become a negative call, a pilot `negative` may never
     become `growth`, and `weak` stays `weak`. This is what would catch a
     mapping table edited the wrong way round, which checks 1 and 2 would not
     if the baseline were regenerated at the same time.
"""
import collections
import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pmcurate import paths                                          # noqa: E402

GOLD = os.path.join(paths.DATA, "gold_calls.csv")
THRESHOLD = 0.95

#: What each pilot call is *allowed* to become. Written out by hand, on purpose:
#: if this duplicated calls.NEGATIVE_BY_READOUT the check would be circular.
ALLOWED = {
    "positive": {"growth", ""},
    "negative": {"no_growth", "no_color_change", ""},
    "weak": {"weak", ""},
    "not_tested": {""},
    "": {""},
}


def read(path):
    with open(path, encoding=paths.ENC, newline="") as fh:
        return list(csv.DictReader(fh))


pilot = read(paths.PILOT_OBS)
obs = read(paths.OBSERVATIONS)
unresolved_path = os.path.join(paths.OUT, "observations_unresolved.csv")
unresolved = read(unresolved_path) if os.path.exists(unresolved_path) else []

now = {r["obs_id"]: r for r in obs}
explained = {r["obs_id"] for r in unresolved}

# --- 1. accounting ---------------------------------------------------------
missing = [r["obs_id"] for r in pilot
           if r["obs_id"] not in now and r["obs_id"] not in explained]
print("1. accounting")
print("   pilot observations : %d" % len(pilot))
print("   in observations    : %d" % len(now))
print("   explained elsewhere: %d" % len(explained))
print("   unaccounted for    : %d" % len(missing))
if missing:
    for o in missing[:10]:
        print("     lost: %s" % o)

# --- 2. baseline -----------------------------------------------------------
print("2. baseline")
if not os.path.exists(GOLD):
    with open(GOLD, "w", encoding=paths.ENC, newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["obs_id", "call", "readout_class"])
        for r in sorted(obs, key=lambda x: x["obs_id"]):
            w.writerow([r["obs_id"], r["call"], r["readout_class"]])
    print("   CREATED %s from this run -- it is a baseline, not yet a check."
          % os.path.relpath(GOLD, paths.ROOT))
    print("   Review it, then future runs are compared against it.")
    baseline_ok, agreement = True, 1.0
else:
    gold = {r["obs_id"]: r for r in read(GOLD)}
    shared = [o for o in gold if o in now]
    same = [o for o in shared if gold[o]["call"] == now[o]["call"]]
    agreement = len(same) / len(shared) if shared else 1.0
    print("   baseline rows      : %d" % len(gold))
    print("   compared           : %d" % len(shared))
    print("   agree              : %d (%.2f%%)" % (len(same), 100 * agreement))
    for o in [x for x in shared if x not in set(same)][:10]:
        print("     %s: baseline %r -> now %r"
              % (o, gold[o]["call"], now[o]["call"]))
    baseline_ok = agreement >= THRESHOLD

# --- 3. direction ----------------------------------------------------------
violations = []
for r in pilot:
    new = now.get(r["obs_id"])
    if new is None:
        continue
    allowed = ALLOWED.get(r["call"])
    if allowed is None:
        violations.append((r["obs_id"], r["call"], "unmapped pilot call"))
    elif new["call"] not in allowed:
        violations.append((r["obs_id"], r["call"], new["call"]))
print("3. direction")
print("   checked            : %d" % len(now))
print("   violations         : %d" % len(violations))
for v in violations[:10]:
    print("     %s: pilot %r -> %r (not permitted)" % v)
print("   distribution       : %s"
      % dict(collections.Counter(
          "%s->%s" % (r["call"], now[r["obs_id"]]["call"])
          for r in pilot if r["obs_id"] in now)))

ok = not missing and baseline_ok and not violations
print()
print("gold regression: %s" % ("PASS" if ok else "FAIL"))
sys.exit(0 if ok else 1)
