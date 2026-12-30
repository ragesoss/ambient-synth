"""Prepare a private design study beside an ordinary local build. Nothing here runs on Pages."""
import json
from pathlib import Path
from shutil import copy
import sys

here = Path(__file__).resolve().parent
root = here.parents[1]
sys.path.insert(0, str(root))
from ambient import link
from ambient.app import options
from ambient.state import merge, whole

site = root / "_site"
if not (site / "index.html").exists():
    raise SystemExit("Run python3 tools/build.py first.")
target = site / "listen"
target.mkdir(exist_ok=True)
for name in ("index.html", "study.css", "study.js", "sleeves.js"):
    copy(here / name, target)
app = next(site.glob("app-*/art.js")).parent.name
data = options()
songs = {}
for tune in data["tunes"]:
    for genre, name in tune["in"].items():
        preset = next(p for p in data["presets"] if p["id"] == name)
        state = merge(whole(name), {"melody": {"line": True}, "evolve": {"rate": .66, "melody": .55}})
        songs[name] = {**preset, "settings": link.of(state)["settings"]}
out = {"app": app, "songs": songs, "tunes": data["tunes"], "genres": data["genres"],
       "views": json.loads((root / "web/share/views.json").read_text())}
(target / "study.json").write_text(json.dumps(out, ensure_ascii=False))
print("The design preview is at /listen/ in the local build.")
