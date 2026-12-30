#!/usr/bin/env python3
"""Make a local, silent-until-Play comparison of three checkpoints from a fixed-chord walk."""

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ambient import compose, perform, tunes


def comparison(checkpoints, seed):
    times = sorted(map(int, checkpoints))
    if len(times) < 3:
        raise ValueError("Save at least three checkpoints.")
    first = checkpoints["0"]
    if first["name"] not in tunes.TUNES:
        raise ValueError("For this listening page, choose a built-in tune.")
    state = compose.preset(first["name"])
    out = {"name": first["name"], "seed": seed, "beats": first["beats"], "tempo": first["tempo"], "takes": []}
    for step in (0, times[len(times) // 2], times[-1]):
        t = checkpoints[str(step)]
        if t["chords"] != first["chords"]:
            raise ValueError("Use a walk over fixed chords for the shared backing.")
        p = perform.perform(state, seed=seed, tune=t, moves={}, fidelity=1, density=0.5)
        if step == 0:
            out.update(band=[n for n in p["events"] if n["part"] != "melody"], duration=p["duration"])
        if p["duration"] != out["duration"]:
            raise ValueError("These versions have different lengths.")
        out["takes"].append({"step": step, "notes": [[n["beat"], n["beats"], n["midi"]] for n in t["notes"] if n["how"] != "double"],
                             "lead": [n for n in p["events"] if n["part"] == "melody"]})
        out["credit"] = t["credit"]
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("walk", type=Path)
    parser.add_argument("--seed", default="204", help="performance dice, independent of the edit dice")
    args = parser.parse_args()
    if not (ROOT / "_site/notes-1.js").exists():
        parser.error("Build the local site first with python3 tools/build.py")
    data = comparison(json.loads(args.walk.read_text())["checkpoints"], args.seed)
    template = Path(__file__).with_suffix(".html").read_text()
    (ROOT / "_site/theseus.html").write_text(template.replace("/*DATA*/", json.dumps(data, separators=(",", ":")).replace("<", r"\u003c")))
    print("The local comparison is at /theseus.html until the next build.")
