#!/bin/bash
# The D-MPNN post-processing steps, as they were run. Paths are repo-relative; the worker count
# is an environment variable rather than a `sed -i` on a tracked script, which is what this file
# used to do.
set -euo pipefail
cd "$(cd "$(dirname "${BASH_SOURCE[0]}")/../../.." && pwd)"

export PHASE_P_SCRATCH="${PHASE_P_SCRATCH:-${TMPDIR:-/tmp}/phaseP}/dmpnn"
export DMPNN_NULL_WORKERS="${DMPNN_NULL_WORKERS:-5}"
PY="${CHEMPROP_PYTHON:-$HOME/miniconda3/envs/chemprop/bin/python}"

"$PY" -W ignore analysis/putida/scripts/24_dmpnn_controls.py \
    > analysis/putida/runs/logs/24_dmpnn_controls.log 2>&1
"$PY" -W ignore analysis/putida/scripts/25_dmpnn_interpret.py \
    > analysis/putida/runs/logs/25_dmpnn_interpret.log 2>&1
