#!/bin/zsh
# Permuted-label null for the MORFEUS arms (spec 002 FR-019), resumable and kept awake.
#   Start:  cd ".../GNN/11222026" && nohup analysis/run_perm_null.sh > /dev/null 2>&1 &
#   Watch:  tail -f ~/gnn_runs/11222026/logs/perm_null.log
#   Resume: run the start command again; finished cells are skipped.
# Keep the Mac plugged in with the lid open (caffeinate cannot stop lid-close sleep on battery).
set -u
cd "${0:A:h}/.." || exit 1
LOGDIR="$HOME/gnn_runs/11222026/logs"; mkdir -p "$LOGDIR"
exec >>"$LOGDIR/perm_null.log" 2>&1
caffeinate -ims -w $$ &
echo "=== $(date '+%F %T') start, PID $$, caffeinate PID $!"
SG=~/miniconda3/envs/substrate-gnn/bin/python
export PYTHONWARNINGS=ignore
rc=0
# 20 shuffles x 5 folds x 2 splits per arm; SVM and RF first (about 20 min), then AutoML
$SG analysis/07_model_comparison.py run --perm --arms svm_morfeus rf_morfeus --workers ${WORKERS:-8} || rc=1
$SG analysis/07_model_comparison.py run --perm --arms automl_morfeus --workers ${WORKERS:-8} || rc=1
$SG analysis/07_model_comparison.py status
echo "=== $(date '+%F %T') end, exit $rc (nonzero: rerun to retry failed cells)"
exit $rc
