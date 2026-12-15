"""Put the latest bench result into the website. Usage: update_site.py runs/<name>/result.json  (texts: site/log.json)"""
import json
import re
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
res = json.loads(Path(sys.argv[1]).read_text())
d = json.loads((root / "site/log.json").read_text())
NAMES = [("parse_gui", "Read every control on screen"), ("open_gun_valve", "Open the beam valve"), ("acquire_image", "Take an image"),
         ("find_feature", "Find a particle"), ("change_magnification", "Change magnification"), ("change_beam_diameter", "Change beam size"),
         ("maximize_focus", "Focus"), ("store_image", "Save with the right name"), ("run_api_sequence", "Follow a 3 to 4 step script")]
rows = []
for key, name in NAMES:
    row = [name]
    for g in ("tem300", "tem200", "sem"):
        r = [float(x["ok"]) for x in res["runs"] if x["gui"] == g and x["task"] == key and x["ok"] is not None]
        if not r:
            row.append(dict(t="Not used", na=1))
        elif key == "parse_gui":
            row.append(dict(t="%d%%" % round(100 * sum(r) / len(r)), full=int(sum(r) / len(r) >= 0.9)))
        else:
            row.append(dict(t="%d of %d" % (sum(r), len(r)), full=int(sum(r) == len(r))))
    rows.append(row)
d.update(cols=["TEM, 300 kV", "TEM, 200 kV", "SEM"], tasks=rows)
assert abs(d["runs"][-1]["score"] - res["score"]) < 0.005, "the newest run in site/log.json is not this result"
p = root / "site/index.html"
p.write_text(re.sub(r"/\*DATA\*/.*?/\*END\*/", lambda m: "/*DATA*/" + json.dumps(d, ensure_ascii=False).replace("</", "<\\/") + "/*END*/", p.read_text(), flags=re.S))
print("site updated: score %.3f" % res["score"])
