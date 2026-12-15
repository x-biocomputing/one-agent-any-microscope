#!/bin/sh
# The three scores we report: agent/score_all.sh <name>. Run it again after an interruption: finished parts are kept.
# fresh = layouts never opened before (seed 8123), l2 = floating panels, l1 = practised layouts (seed 2026)
D="$(cd "$(dirname "$0")" && pwd)"; N="$1"
ready() {  # on a laptop: only while plugged in and charged a little
  command -v pmset >/dev/null || return 0
  pmset -g batt | grep -q "AC Power" && [ "$(pmset -g batt | grep -oE '[0-9]+%' | tr -d %)" -ge 15 ]
}
part() {
  [ -f "$D/../runs/${N}_$1_$2/result.json" ] && return
  until ready; do sleep 30; done
  K="$1"; G="$2"; shift 2
  "$D/bench.sh" "${N}_${K}_$G" --guis $G "$@" > "$D/../runs/${N}_${K}_$G.log" 2>&1
}
for G in tem300 tem200 sem; do part fresh $G --placements 3 --seed 8123; done
for G in tem300 tem200 sem; do part l2 $G --placements 1 --level 2; done
for G in tem300 tem200 sem; do part l1 $G --placements 3; done
grep -H "level . score" "$D"/../runs/${N}_*.log
