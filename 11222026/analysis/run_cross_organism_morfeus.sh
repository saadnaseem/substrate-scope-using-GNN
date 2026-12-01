#!/bin/zsh
# Cross-organism MORFEUS arm (spec 003 FR-008, FR-009):
#   1. MORFEUS/xTB descriptors for the 427 yeast + E. coli structures (12_cross_organism_descriptors.py)
#   2. SVM, random forest, AutoML: 3 models x 4 datasets x 2 splits x 25 folds = 600 cells
# Waits until both Chemprop runs (graph + RDKit, then graph only) have finished, then starts.
#   Start:  cd ".../GNN/11222026" && nohup analysis/run_cross_organism_morfeus.sh > /dev/null 2>&1 &
#   Watch:  tail -f ~/gnn_runs/11222026/logs/cross_organism_morfeus.log
#   Status: ~/miniconda3/envs/substrate-gnn/bin/python analysis/12_cross_organism_descriptors.py --status
#           ~/miniconda3/envs/substrate-gnn/bin/python analysis/13_cross_organism_morfeus.py --status
#   Resume: run the start command again; finished structures and cells are skipped.
set -u
cd "${0:A:h}/.." || exit 1
LOGDIR="$HOME/gnn_runs/11222026/logs"; mkdir -p "$LOGDIR"
exec >>"$LOGDIR/cross_organism_morfeus.log" 2>&1
caffeinate -ims -w $$ &
echo "=== $(date '+%F %T') queued, PID $$, caffeinate PID $!"
# wait for both Chemprop launchers and any Chemprop worker
while pgrep -f "run_cross_organism(_graph)?\.sh" >/dev/null || pgrep -f "10_cross_organism_chemprop\.py" >/dev/null; do
  sleep 60
done
echo "=== $(date '+%F %T') Chemprop runs finished; starting MORFEUS descriptors"
export PYTHONWARNINGS=ignore
PY=~/miniconda3/envs/substrate-gnn/bin/python
rc=0
$PY analysis/12_cross_organism_descriptors.py --workers ${WORKERS:-8} || rc=1
$PY analysis/12_cross_organism_descriptors.py --status
if [[ $rc -ne 0 ]]; then
  echo "=== $(date '+%F %T') descriptor step did not finish; not starting the models (rerun to resume)"
  exit 1
fi
echo "=== $(date '+%F %T') starting SVM / RF / AutoML"
$PY analysis/13_cross_organism_morfeus.py --workers ${WORKERS:-8} || rc=1
$PY analysis/13_cross_organism_morfeus.py --status
echo "=== $(date '+%F %T') end, exit $rc (nonzero: rerun to retry failed cells)"
exit $rc
