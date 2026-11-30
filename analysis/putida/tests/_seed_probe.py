"""Helper for ``test_008_within_class_null.py``: print one permutation draw as JSON.

Run as a subprocess under different ``PYTHONHASHSEED`` values. It must print the same thing
every time; if the within-class seeding ever goes back through ``hash()`` of a string, it
will not, and the test that calls this fails.
"""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(sys.argv[1])
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("nc8", ROOT / "scripts" / "08_null_controls.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

keys = [m.within_class_seed_key(3, ("inner", 7001, 2)), m.within_class_seed_key(3, ("outer", 4))]
X = np.arange(40 * 6).reshape(40, 6) % 5
y = np.array([0, 1] * 20)
Z = m.permute_within_class_training_only(X, y, np.arange(30), np.random.default_rng(keys[0]))
print(json.dumps({"keys": keys, "perm": Z.tolist()}))
