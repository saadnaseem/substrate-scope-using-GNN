#!/usr/bin/env bash
# One command regenerates every Phase P number and figure from the canonical inputs
# (spec 032 FR-031, NFR-005; spec 029 CK-37). Writes only under analysis/putida/ (ADR-021).
#
#   bash analysis/putida/run_all.sh            # everything (CPU; ~12-20 h on a 10-core laptop)
#   bash analysis/putida/run_all.sh --quick    # skip the two long model runs; re-aggregate cached cells
#
# The D-MPNN (031) and AutoGluon (030) harnesses cache one result file per outer-fold cell and
# resume where they stopped, so an interrupted run is restarted by running this script again.
set -euo pipefail
cd "$(dirname "$0")/../.."

PY=${PHASE_P_PY:-$HOME/miniconda3/envs/substrate-gnn/bin/python}      # Python 3.12, environment/model-py312.lock
CP=${PHASE_P_CHEMPROP_PY:-$HOME/miniconda3/envs/chemprop/bin/python}  # Python 3.11, chemprop 1.7.1, environment/chemprop171.lock
export PHASE_P_SCRATCH=${PHASE_P_SCRATCH:-${TMPDIR:-/tmp}/phaseP}
S=analysis/putida/scripts
QUICK=${1:-}

step() { echo; echo "=== $* ==="; }

step "029 FP.0: label table, stereo audit, committed folds"
$PY $S/00_verify_dataset_facts.py
$PY $S/01_build_label_table.py --check-schema
$PY $S/02_audit_labels.py --variant all
$PY $S/03_splits.py

step "029 FP.1: fingerprints, similarity floor, AD, chemical space, nulls"
$PY $S/04_fingerprints.py
$PY $S/05_baselines.py
$PY $S/06_applicability_domain.py
$PY $S/07_chemical_space.py
$PY $S/08_null_controls.py
$PY $S/09_verify_citations.py

step "030: descriptors, feature sets, ladder"
$PY $S/10_descriptors.py --workers 8 --window-kcal 10 --max-xtb-confs 50
$PY $S/11_descriptor_ablations.py --workers 8 --window-kcal 10 --max-xtb-confs 50
$PY $S/12_feature_sets.py
if [[ "$QUICK" != "--quick" ]]; then
  $PY -W ignore $S/13_automl_ladder.py --rungs lr_rdkit2d gbm_ecfp4 --splits all --workers 4
  # ag_morfeus3d_minconf is NOT requested: every one of its cells raises KeyError on the
  # single-conformer table's missing ensemble-SD columns, and 13_automl_ladder.py exits 1
  # on a failed cell, which under `set -euo pipefail` aborted this script before steps 14,
  # 15, 2x and 30-34 -- i.e. before every number this phase reports. The rung is dropped,
  # not repaired (ADR-028); `tests/test_run_all_pipeline.py` keeps it out.
  $PY -W ignore $S/13_automl_ladder.py --rungs ag_combined ag_morfeus3d ag_rdkit2d ag_morfeus3d_neutral --splits random --workers 4
fi
$PY -W ignore $S/13_automl_ladder.py --summarise
$PY -W ignore $S/14_importance.py
$PY -W ignore $S/15_descriptor_controls.py

step "031: D-MPNN"
$CP $S/20_published_run_forensics.py
if [[ "$QUICK" != "--quick" ]]; then
  $CP -W ignore $S/21_dmpnn_harness.py --workers 5
fi
$PY $S/22_dmpnn_calibration.py
$PY $S/23_dmpnn_uncertainty.py
if [[ "$QUICK" != "--quick" ]]; then
  $CP -W ignore $S/24_dmpnn_controls.py
  $CP -W ignore $S/25_dmpnn_interpret.py
fi

step "032: unified table, paired tests, stratified analysis, figures"
$PY $S/30_unify_metrics.py
$PY $S/31_pairwise_tests.py
$PY $S/32_stratified_analysis.py
$PY $S/09_figures.py
$PY $S/33_figures.py
$PY $S/09_figures.py --check
$PY $S/36_pm_panel_scope.py
$PY $S/34_write_reports.py
$PY -m pytest -q analysis/putida
echo; echo "Phase P regenerated. Verdict (current version, ADR-034):"; ls analysis/putida/out/primary_verdict*.json | sort -V | tail -1
