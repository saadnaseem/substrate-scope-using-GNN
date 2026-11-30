#!/usr/bin/env python3
"""Run the whole pipeline in order, then the standing checks.

    python3 scripts/00_run_all.py

Every stage is idempotent. All but one read only local files; the routing stage
may query Europe PMC for papers it has never resolved, and caches every answer,
so a warm re-run makes zero requests and still costs nothing. Stops at the
first failure.
"""
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

STAGES = [
    ("plate setup", [sys.executable, os.path.join(HERE, "10_build_plate_setup.py")]),
    ("observations", [sys.executable, os.path.join(HERE, "20_migrate_observations.py")]),
    ("matrix", [sys.executable, os.path.join(HERE, "30_build_matrix.py")]),
    # routing before coverage: coverage's reason codes are derived from it
    ("routing", [sys.executable, os.path.join(HERE, "05_build_routing.py")]),
    ("coverage", [sys.executable, os.path.join(HERE, "40_build_coverage.py")]),
    ("workbook", [sys.executable, os.path.join(HERE, "90_build_workbook.py")]),
    ("unit tests", [sys.executable, "-m", "pytest", "-q"]),
    ("audit", [sys.executable, os.path.join(ROOT, "audit.py")]),
    ("gold regression", [sys.executable, os.path.join(HERE, "91_gold_regression.py")]),
]

t0 = time.time()
for name, cmd in STAGES:
    print("\n=== %s ===" % name)
    r = subprocess.run(cmd, cwd=ROOT)
    if r.returncode != 0:
        print("\nFAILED at: %s" % name)
        sys.exit(r.returncode)
print("\nall stages green in %.1fs" % (time.time() - t0))
