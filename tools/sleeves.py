"""One turn through a written melody, printed as a record sleeve."""

import hashlib
import json
from math import cos, sin, tau
from pathlib import Path


def edition(tune):
    """The written line before a band moves the pickup or changes chart speed."""
    return {"beats": tune["metre"] * sum(tune["parts"]),
            "notes": [[start, duration, (pitch - 60) * 100]
                      for start, duration, pitch, *_ in tune["pickup"] + tune["melody"]]}


def catalogue(root):
    for path in sorted((root / "tunes").glob("*.json")):
        tune = json.loads(path.read_text(encoding="utf-8"))
        score = edition(tune)
        digest = hashlib.sha256(json.dumps(score, separators=(",", ":")).encode()).hexdigest()[:12]
        yield tune, score, f"{path.stem}-spindle-v1-8000-{digest}.webp"


# Paper and three inks. The melody chooses among them.
PALETTES = (
    "242450 546cde e992a8 f5de9b",
    "f6dc9b e9863b cf413a 243442",
    "f2ebd4 157a72 1c3341 cf6944",
    "1d182f e95e37 ff9948 f8df8e",
    "133b2a 90b573 fdd25e fff6d6",
    "46194f f28d7f d3a5ff fde198",
    "362424 c77958 d6b391 feeac8",
    "7b1b42 f88388 ffa89a fce4c2",
    "112c3d 71c9ad fac279 ff7352",
    "efdbbb d63423 8e1030 111a24",
    "0c625a 8ddfc4 f5dc71 fc7139",
    "171c38 4d62ab 90b8cc f7e2ca",
    "f2c69b 902e3b ec784b 3b3341",
)


def palette(notes):
    # Total pitch weighted by time, in quarter-beats. Keep the same record label.
    weight = round(sum(4 * p * d for _, d, p, *_ in notes))
    return PALETTES[weight % len(PALETTES)].split()


def sleeve(notes):
    """The original ring drawing for a new tune awaiting a print."""
    line = sorted((start, length, pitch) for start, length, pitch, *_ in notes)
    first = line[0][0]
    span = max(t + d for t, d, _ in line) - first
    lengths = {d for _, d, _ in line}
    longest = max(lengths)
    low = min(p for _, _, p in line)
    height = max(p for _, _, p in line) - low

    paper, *inks = palette(line)
    turn = tau * (line[0][2] % 12) / 12
    rings = []
    for start, length, pitch in line:
        # One turn for the tune. A smaller orbit adds one lobe for each note value.
        a = tau * (start - first) / span
        b = (1 + len(lengths)) * a
        x = 50 + 25 * cos(a + turn) + 12 * cos(b + turn)
        y = 50 + 25 * sin(a + turn) + 12 * sin(b + turn)
        h = (pitch - low) / height if height else 0.5
        r = 6.2 + 15.6 * h
        ink = inks[(pitch - low) % len(inks)]
        centre = inks[round(2 * h)]
        rings.append(f'<g transform="translate({x:.3f} {y:.3f})">'
                     f'<circle r="{r:.3f}" fill="#{ink}" stroke="#{paper}" stroke-width=".65"/>'
                     f'<circle r="{r * .62:.3f}" fill="#{paper}"/>'
                     f'<circle r="{r * .59 * length / longest:.3f}" fill="#{centre}"/></g>')
    return {"paper": "#" + paper, "label": "#" + inks[1], "rings": "".join(rings),
            "count": len(line), "lobes": len(lengths)}


if __name__ == "__main__":  # input for covers.cjs
    print(json.dumps([{"file": file, "score": score}
                      for _, score, file in catalogue(Path(__file__).resolve().parents[1])]))
