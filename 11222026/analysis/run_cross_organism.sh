#!/bin/zsh
# Cross-organism Chemprop + RDKit (spec 003): 4 datasets x 2 splits x 25 folds = 200 cells.
#   Start:  cd ".../GNN/11222026" && nohup analysis/run_cross_organism.sh > /dev/null 2>&1 &
#   Watch:  tail -f ~/gnn_runs/11222026/logs/cross_organism.log
#   Status: ~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --status
#   Resume: run the start command again; finished cells are skipped.
# Keep the Mac plugged in with the lid open (caffeinate cannot stop lid-close sleep on battery).
set -u
cd "${0:A:h}/.." || exit 1
LOGDIR="$HOME/gnn_runs/11222026/logs"; mkdir -p "$LOGDIR"
exec >>"$LOGDIR/cross_organism.log" 2>&1
caffeinate -ims -w $$ &
echo "=== $(date '+%F %T') start, PID $$, caffeinate PID $!"
export PYTHONWARNINGS=ignore
rc=0
~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --workers ${WORKERS:-8} || rc=1
~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --status
echo "=== $(date '+%F %T') end, exit $rc (nonzero: rerun to retry failed cells)"
exit $rc
