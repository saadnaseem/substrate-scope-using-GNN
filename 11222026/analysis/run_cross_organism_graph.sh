#!/bin/zsh
# Cross-organism graph-only Chemprop (spec 003): 4 datasets x 2 splits x 25 folds = 200 cells.
# Waits until the graph + RDKit run (lock cross_organism_chemprop) has finished, then starts.
#   Start:  cd ".../GNN/11222026" && nohup analysis/run_cross_organism_graph.sh > /dev/null 2>&1 &
#   Watch:  tail -f ~/gnn_runs/11222026/logs/cross_organism_graph.log
#   Status: MC_ARM=graph ~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --status
#   Resume: run the start command again; finished cells are skipped.
set -u
cd "${0:A:h}/.." || exit 1
LOGDIR="$HOME/gnn_runs/11222026/logs"; mkdir -p "$LOGDIR"
exec >>"$LOGDIR/cross_organism_graph.log" 2>&1
caffeinate -ims -w $$ &
echo "=== $(date '+%F %T') queued, PID $$, caffeinate PID $!"
LOCK="$HOME/gnn_runs/11222026/locks/cross_organism_chemprop.lock"
while [[ -f "$LOCK" ]] && kill -0 "$(cat "$LOCK" 2>/dev/null)" 2>/dev/null; do sleep 60; done
echo "=== $(date '+%F %T') graph + RDKit run finished; starting graph-only"
export PYTHONWARNINGS=ignore MC_ARM=graph
rc=0
~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --workers ${WORKERS:-8} || rc=1
~/miniconda3/envs/chemprop/bin/python analysis/10_cross_organism_chemprop.py --status
echo "=== $(date '+%F %T') end, exit $rc (nonzero: rerun to retry failed cells)"
exit $rc
