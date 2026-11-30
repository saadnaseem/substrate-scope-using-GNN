#!/usr/bin/env bash
# Unattended builder -> reviewer -> fix loop (alternative to the Stop hook).
# Usage: scripts/review_loop.sh "Train a D-MPNN on data/substrates.csv and report test metrics"
#   MAX_ROUNDS=5 BUILDER_MODEL=sonnet REVIEWER_MODEL=opus scripts/review_loop.sh "..."
#
# The builder keeps one session (resumed each round); the reviewer is fresh every round.

set -euo pipefail
TASK="${1:?Usage: $0 \"task description\"}"
MAX_ROUNDS="${MAX_ROUNDS:-5}"
BUILDER_MODEL="${BUILDER_MODEL:-opus}"
REVIEWER_MODEL="${REVIEWER_MODEL:-opus}"
LOG_DIR=".claude/reviews/loop_$(date +%Y%m%d-%H%M%S)"
mkdir -p "$LOG_DIR"
export IS_REVIEWER=1   # disables the Stop hook so the two loops don't stack

REVIEW_PROMPT=$(sed -n '/^---$/,/^---$/!p' .claude/agents/reviewer.md)

echo ">> Round 0: building"
OUT=$(claude -p "$TASK

When done, summarize what you changed and how to run it." \
  --model "$BUILDER_MODEL" --permission-mode acceptEdits --output-format json)
SID=$(echo "$OUT" | jq -r .session_id)
echo "$OUT" | jq -r .result > "$LOG_DIR/build_0.md"

for ((i=1; i<=MAX_ROUNDS; i++)); do
  echo ">> Round $i: reviewing"
  REVIEW=$(claude -p "$REVIEW_PROMPT" --model "$REVIEWER_MODEL" \
    --allowedTools "Read" "Grep" "Glob" "Bash(git status:*)" "Bash(git diff:*)" \
      "Bash(git log:*)" "Bash(pytest:*)" "Bash(python -m pytest:*)" "Bash(ls:*)" "Bash(cat:*)")
  echo "$REVIEW" > "$LOG_DIR/review_$i.md"

  if echo "$REVIEW" | grep -m1 -qE 'VERDICT: *PASS'; then
    echo ">> APPROVED on round $i. Logs: $LOG_DIR"
    exit 0
  fi

  echo ">> Round $i: fixing"
  claude -p "An independent reviewer did not approve your work. Address every [must] item
(and [should] items where reasonable), re-run the relevant checks, then summarize the fixes.

$REVIEW" --resume "$SID" --model "$BUILDER_MODEL" --permission-mode acceptEdits \
    --output-format json | jq -r .result > "$LOG_DIR/fix_$i.md"
done

echo ">> Not approved after $MAX_ROUNDS rounds. Last review: $LOG_DIR/review_$MAX_ROUNDS.md"
exit 1
