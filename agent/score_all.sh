#!/bin/sh
# The three scores we report: the layouts we practised on, then layouts never used before, then floating panels.
D="$(cd "$(dirname "$0")" && pwd)"
"$D/bench.sh" v5_l1 --placements 3 > "$D/../runs/v5_l1.log" 2>&1
"$D/bench.sh" v5_fresh --placements 2 --seed 4711 > "$D/../runs/v5_fresh.log" 2>&1
"$D/bench.sh" v5_l2 --placements 1 --level 2 > "$D/../runs/v5_l2.log" 2>&1
grep -h "score" "$D"/../runs/v5_*.log
