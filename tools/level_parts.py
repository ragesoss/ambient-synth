#!/usr/bin/env python3
"""Measure how loud each part's voices are in the synth, and write ambient/balance.json, by which a phrase given to another
page as single notes (ambient/score.py) keeps the synth's balance.

    /usr/bin/python3 tools/level_parts.py

Two phrases of a tune are played by one part alone, twice: through the synth's own orchestra, with its reverb and echo, at its
usual volume; and as the single notes that ambient/score.py makes of them. What is written is how much louder the first is, in
dB (ITU-R BS.1770, gated). Run it again when an instrument, a trim or tools/levels.json changes. Needs what
tools/level_notes.py does.
"""

import collections
import copy
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import notes  # noqa: E402
from ambient import samples, score, sounds  # noqa: E402
from ambient.conductor import TRAPS  # noqa: E402
from ambient.engine import GAIN_DB, orchestra  # noqa: E402
from ambient.state import DEFAULT, MOODS  # noqa: E402
from level_notes import BLOCK, RATE, UNCHANGING, csound, powers, sound_of  # noqa: E402

OUT, PHRASES = ROOT / "ambient" / "balance.json", (0, 1)
LEAD, TAIL = 8.0, 2.0  # s: for the synth's controls to glide to where they are set; and for the reverb
WEATHER = 300.0  # s of an atmosphere
SHAPE = {"bright": 0.5, "motion": 0.3, "space": 0.45, "echo": 0.15, "notes": 0.5, "tempo": 0.5, "swing": 0.0, "pump": 0.0,
         "drive": 0.1}  # the presets' middle
PATTERNS = {"pad": {sounds.HELD: ("Held", "Eighths"), sounds.STRUCK: ("Strum", "Offbeat")}, "bass": ("Root–fifth", "Eighths"),
            "drums": ("Rock", "Techno"), "pulse": ("Arp",)}


class Band(score.Band):
    """Keeps what it sends as it sends it, too."""
    raw: list = []

    def write(self, at, instrument, length, *p):
        if self.playing:
            Band.raw.append((at - score.START, instrument, length, *p))
        super().write(at, instrument, length, *p)


def phrases(part: str, voice: str, pattern: str | None, recordings: bool) -> tuple[dict, list, list, float]:
    """(the state, what the synth plays, the same as single notes, how long it is)"""
    s = copy.deepcopy(MOODS["Solventless Hop"])
    s["volume"], s["shape"] = DEFAULT["volume"], {**s["shape"], **SHAPE}
    s["layers"] = {k: {"voice": sounds.OFF if k != "drums" else "Acoustic", "level": 1.0} for k in s["layers"]}
    s["layers"][part]["voice"] = voice
    s["beat"] = {**s["beat"], "drums": sounds.OFF, "pulse": sounds.OFF, **({part if part != "pad" else "chords": pattern} if pattern else {})}
    raw, single, t = [], [], 0.0
    score.Band, score.BALANCE = Band, {p: collections.defaultdict(float) for p in score.PARTS}
    for i in PHRASES:
        Band.raw = []
        found = score.phrase(s, "1", i, (part,), recordings)
        raw += [(at + t, *n) for at, *n in Band.raw]
        single += [{**e, "start": e["start"] + t} for e in found["events"]]
        t += found["duration"]
    if part == "texture":  # gusts and bubbles, slow and by chance: only a long stretch says how loud it is
        t = WEATHER
        raw, single = [(0.0, sounds.instr(part, voice), t)], [{**single[0], "duration": t}]
    return s, raw, single, t


def in_the_synth(s: dict, raw: list, seconds: float, recording: str | None) -> np.ndarray:
    code = orchestra() + (notes.tables(recording) if recording else "")
    cs = csound(code, recording)
    for name, value in {"volume": s["volume"], "fade": 1, "fade_s": 0.1, "gain_db": GAIN_DB, "beat": 0.6, "echo_s": 0.45, "gen": 0,
                        **{k: v for k, v in s["shape"].items() if k in ("bright", "motion", "space", "echo", "pump", "drive")},
                        **{k: v["level"] for k, v in s["layers"].items()}}.items():
        cs.setControlChannel(name, value)
    for at, instrument, length, *p in raw:
        cs.inputMessage(" ".join(map(str, ["i", 3, 0, 0.01, instrument, at + LEAD, length, *p, *[0] * (6 - len(p))])) + "\n")
    return sound_of(cs, LEAD + seconds + TAIL)[int(LEAD * RATE):, :2]


def alone(single: list, seconds: float, recording: str | None) -> np.ndarray:
    """As web/notes.js sends them."""
    cs = csound(notes.orchestra() + (notes.tables(recording) if recording else ""), recording)
    levels, table = json.loads((ROOT / "tools" / "levels.json").read_text()), notes.voices()
    for e in single:
        v = table[e["voice"]]
        length = max(1, round(e["duration"] * RATE / BLOCK)) * BLOCK / RATE
        p, level = notes.values(v["kind"], e.get("frequency", 440), length), 10 ** (levels[e["voice"]] / 20)
        p[0 if v["kind"] == "drum" else 1] = level
        if "attack" in e:
            p[2:4] = e["attack"], e["release"]
        block, into = divmod(round(e["start"] * RATE), BLOCK)
        side = e["gain"] * 0.5 ** 0.5
        cs.inputMessage(" ".join(map(str, ["i", 3, 0, 0.01, block + 2, v["instrument"], length, *p, into, side, side, e["brightness"],
                                           e["motion"], max(1, e["seed"]), 0, *UNCHANGING])) + "\n")
    return sound_of(cs, seconds + TAIL)[:, :2]


def loudness(x: np.ndarray) -> float:
    """Over the whole of it, silences left out, LUFS."""
    power = powers(x)[::RATE // 10]
    power = power[power > 10 ** ((-70 + 0.691) / 10)]
    return -0.691 + 10 * np.log10(power[power > power.mean() / 10].mean())


def struck(part: str) -> list[tuple[str, str, float, float]]:
    """The drums that are only heard with a genre's band (conductor.TRAPS), each by itself: four strokes, a second apart."""
    s, found = phrases(part, "Acoustic", "Rock", False)[0], []
    for number, level, length, decay, hz, _ in {i: x for x in TRAPS.values() for i in x[:1]}.values():
        v = score.VOICES[number]
        raw = [(float(i), number, length, level, decay, hz) for i in range(4)]
        single = [{"voice": v["name"], "start": float(i), "duration": decay + 0.01 if decay else length, "gain": level * s["layers"][part]["level"], "pan": 0,
                   "brightness": s["shape"]["bright"], "motion": s["shape"]["motion"], "seed": 1 + i, **({"frequency": hz} if hz else {})} for i in range(4)]
        found.append((part, v["name"], loudness(in_the_synth(s, raw, 4.0, None)) - loudness(alone(single, 4.0, None)), 0.0))
    return found


def measure(job: tuple) -> list[tuple[str, str, float]]:
    part, voice, patterns, recordings = job
    if patterns == TRAPS:
        return struck(part)
    found: dict[str, list] = {}
    for pattern in patterns:
        s, raw, single, seconds = phrases(part, voice, pattern, recordings)
        for name in sorted({e["voice"] for e in single}):
            v = notes.voices()[name]
            own = [n for n in raw if part != "drums" or int(n[1]) == v["instrument"]]
            a = in_the_synth(s, own, seconds, v.get("recording"))
            b = alone([e for e in single if e["voice"] == name], seconds, v.get("recording"))
            found.setdefault(name, []).append(loudness(a) - loudness(b))
    return [(part, name, float(np.mean(x)), float(np.ptp(x))) for name, x in found.items()]


if __name__ == "__main__":
    jobs = []
    for part, voices in sounds.LAYERS.items():
        for voice in voices:
            p = PATTERNS.get(part, (None,))
            p = p[sounds.kind("pad", voice)] if part == "pad" else ("Heartbeat",) if voice == "Thump" else p
            jobs += [(part, voice, p, r) for r in ((False, True) if (part, voice) in samples.VOICES else (False,))]
    jobs.append(("drums", "Traps", TRAPS, False))
    only = sys.argv[1:]
    jobs = [j for j in jobs if not only or j[1] in only]
    levels: dict[str, dict] = {part: {} for part in score.PARTS}
    with ProcessPoolExecutor(4) as pool:
        for found in pool.map(measure, jobs):
            for part, name, dB, spread in found:
                levels[part].setdefault(name, round(dB, 1))
                print(f"{part:8} {name:26} {dB:6.1f}  {spread:.1f} apart", flush=True)
    if not only:
        OUT.write_text(json.dumps(levels, indent=1, ensure_ascii=False) + "\n")
