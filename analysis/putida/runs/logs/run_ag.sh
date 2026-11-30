#!/bin/bash
# The AutoGluon ladder, as it was run. Paths are repo-relative: this file used to hard-code an
# absolute home directory and a scratch path containing the user's email address, both of which
# are specific to one machine and one person.
set -euo pipefail
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

# Override either of these for another machine or environment.
export PHASE_P_SCRATCH="${PHASE_P_SCRATCH:-${TMPDIR:-/tmp}/phaseP}"
PY="${SUBSTRATE_GNN_PYTHON:-$HOME/miniconda3/envs/substrate-gnn/bin/python}"

"$PY" -W ignore analysis/putida/scripts/13_automl_ladder.py \
    --rungs ag_combined ag_morfeus3d ag_rdkit2d --splits random --workers 4 \
    > analysis/putida/runs/logs/13_ag_primary.log 2>&1
"$PY" -W ignore analysis/putida/scripts/13_automl_ladder.py \
    --rungs ag_morfeus3d_neutral ag_morfeus3d_minconf --splits random --workers 4 \
    > analysis/putida/runs/logs/13_ag_ablations.log 2>&1
