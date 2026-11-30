#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "═══════════════════════════════════════════════════════"
echo " Tanimoto kNN Baseline Pipeline — P. putida KT2440"
echo "═══════════════════════════════════════════════════════"

run_step() {
    local step="$1"; local script="$2"
    echo ""
    echo "── Step $step ──────────────────────────────────────────"
    python "src/$script"
}

run_step "1 – SMILES Validation"   "00_validate_smiles.py"
run_step "2 – Fingerprints"        "01_fingerprints.py"
run_step "3 – Chemical Space"      "02_chemical_space.py"
run_step "4 – Dataset Splits"      "03_split.py"
run_step "5 – kNN Classifier"      "04_knn_baseline.py"
run_step "6 – Evaluation"          "05_evaluate.py"

echo ""
echo "═══════════════════════════════════════════════════════"
echo " Pipeline complete. Results in ./results/"
echo "═══════════════════════════════════════════════════════"
