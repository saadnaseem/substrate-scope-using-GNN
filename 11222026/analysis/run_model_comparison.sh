#!/bin/zsh
# Full model-comparison run (spec 002), resumable and kept awake.
#
#   Start (detached; survives closing the terminal):
#     cd ".../GNN/11222026" && nohup analysis/run_model_comparison.sh > /dev/null 2>&1 &
#   Watch:   tail -f ~/gnn_runs/11222026/logs/model_comparison.log
#   Status:  ~/miniconda3/envs/substrate-gnn/bin/python analysis/07_model_comparison.py status
#   Resume after a stop, crash or reboot: run the same start command again. Finished cells
#   (one per model x split x repeat x fold) are skipped; a cell that was mid-fit is redone.
#
# Keep-awake: caffeinate holds off idle sleep (-i), disk sleep (-m) and system sleep on AC power
# (-s) for as long as this script runs, then releases automatically. It cannot stop sleep when the
# lid is closed on battery: keep the Mac plugged in with the lid open.
set -u
cd "${0:A:h}/.." || exit 1
LOGDIR="$HOME/gnn_runs/11222026/logs"; mkdir -p "$LOGDIR"
LOG="$LOGDIR/model_comparison.log"
exec >>"$LOG" 2>&1   # local log, not on Drive (writing stdout into Drive failed before, T-004)

caffeinate -ims -w $$ &
echo "=== $(date '+%F %T') start, PID $$, caffeinate PID $!"

SG=~/miniconda3/envs/substrate-gnn/bin/python
CP=~/miniconda3/envs/chemprop/bin/python
WORKERS=${WORKERS:-8}   # 10 cores; leave two for the system
export PYTHONWARNINGS=ignore

rc=0
# 1. SVM and RF on MORFEUS: about 5 minutes
$SG analysis/07_model_comparison.py run --arms svm_morfeus rf_morfeus --workers $WORKERS || rc=1
# 2. AutoML on MORFEUS, seeded: 50 cells, about 6 min each at 8 in parallel, so about 45 minutes
$SG analysis/07_model_comparison.py run --arms automl_morfeus --workers $WORKERS || rc=1
# 3. Chemprop graph-only on the grouped split: 25 cells, about 10 min each at 8 in parallel
$CP analysis/07b_chemprop_cells.py --workers $WORKERS || rc=1

$SG analysis/07_model_comparison.py status
$CP analysis/07b_chemprop_cells.py --status
echo "=== $(date '+%F %T') end, exit $rc (nonzero: rerun to retry failed cells)"
exit $rc
