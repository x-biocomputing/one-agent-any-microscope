#!/bin/sh
# The three scores we report, with the three microscopes side by side: agent/score_all.sh <name>
# practised layouts (seed 2026), layouts never opened before (seed 8123), floating panels (level 2)
D="$(cd "$(dirname "$0")" && pwd)"; N="$1"; export AGENT_THREADS=2
for G in tem300 tem200 sem; do (
  "$D/bench.sh" "${N}_l1_$G" --guis $G --placements 3 > "$D/../runs/${N}_l1_$G.log" 2>&1
  "$D/bench.sh" "${N}_fresh_$G" --guis $G --placements 3 --seed 8123 > "$D/../runs/${N}_fresh_$G.log" 2>&1
  "$D/bench.sh" "${N}_l2_$G" --guis $G --placements 1 --level 2 > "$D/../runs/${N}_l2_$G.log" 2>&1
) & done; wait
grep -H "level . score" "$D"/../runs/${N}_*.log
