#!/usr/bin/python3
"""What the page would play, as sound files and as numbers, without a browser.

    /usr/bin/python3 tools/hear.py "Mode Collapse" 40 out.wav [--from 38.4] [--seed 1] [--parts] [--change '{"beat": {"bass": "Off"}}']

It runs the page's own conductor on a clock of its own and plays what comes of it with the page's own orchestra, in Csound's
library. Beside out.wav it writes out.json: every note that was sent, as {part, at, beats?, seconds, midi, level}, `desk` for one
that has its own way through the mixing desk (genres.Desk), and `turn` for one that a 303 is told how to play (genres.Turn), and `muted` for
one that a hand lies on (genres.Amp); for an electric guitar `amp`: how hard it is struck, the rest of its Amp, and what is left out of its pick, where it
comes from and its vibrato; and for a horn that is told how it is blown `breath` (genres.Breath) and `speaks`, how much later than it
is sent it is heard, for its recording is slow to begin. With --parts there is a file for each part too
(out.melody.wav, ..., and out.third.wav for a band's third player). It prints how loud each is.

It is for whoever works on an arrangement (ambient/genres.py) and cannot, or need not, listen each time: what is too loud, what
enters when, what rings on into a silence can all be read here. Whether it is any good cannot. Needs Csound 6 with its Python
module (Debian's python3-csound), NumPy and the `flac` program.
"""

import argparse
import json
import math
import random
import subprocess
import sys
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
import notes as single  # noqa: E402
from level_notes import csound  # noqa: E402
from level_parts import loudness  # noqa: E402

from ambient import arrangement, samples  # noqa: E402
from ambient.conductor import Conductor  # noqa: E402
from ambient.engine import Engine, orchestra  # noqa: E402
from ambient.genres import AMPED, JOINT, OWN, TOLD, WIRED, Amp, Breath, Desk  # noqa: E402
from ambient.sounds import instr  # noqa: E402
from ambient.state import MOODS, merge, whole  # noqa: E402

RATE, BLOCK = 48000, 128
DESK, VALUES = OWN + len(Desk()), OWN + len(Desk()) + len(Breath())  # up to where a note carries its way through the desk, and all that it carries, as in web/engine.js
LEAD = 1.0  # s that the clock is behind the notes, as on the page
FIRST = 0.1  # s from the start to the first bar
HAIR = 1e-6  # s
# which part a note is, by what sent it; and, for a genre's band, by whose level it goes
SENDS = {"drums": "drums", "bass_line": "bass", "chords": "pad", "chord": "pad", "pulse": "pulse", "shaped_melody": "melody",
         "melody": "melody"}
WHOSE = ("melody", "pulse", "pad", "bass")


def played(state: dict, seconds: float, seed: int = 1) -> dict:
    """The notes of a performance, as they are sent: {notes: [[at, instrument, length, ...]], parts: each one's, sets: [(at, control,
    value)]}."""
    samples.LOADED.update(samples.SAMPLES)
    engine = Engine()
    c = Conductor(engine, random.Random(seed))
    c.break_seed = seed  # (the solos' own dice: without it they are the system's, and no two runs have the same)
    now = [None]  # none of these: a band's lead, which the conductor sends itself, or the atmosphere
    for name, part in SENDS.items():
        def sends(*a, _was=getattr(c, name), _part=part, **k):
            before, now[0] = now[0], _part
            try:
                return _was(*a, **k)
            finally:
                now[0] = before
        setattr(c, name, sends)
    out, parts, sets = [], [], []
    plain = engine.note

    def note(at, *p):
        lead = c.band is not None and int(p[0]) == instr("melody", c.voice("melody"))
        said = samples.SAID <= abs(p[0]) < samples.WIRED + 100 or p[0] in (*AMPED.values(), *WIRED.values())
        its = WHOSE[int(p[4])] if said else now[0] or ("melody" if lead else "pad")
        third = its == "pulse" and c.band is not None and c.band.third
        parts.append("third" if third and int(p[0]) % 100 == samples.INDEX.get(samples.sampled("pulse", third), -1) else its)
        plain(at, *p)
    engine.note = note
    live = arrangement.Playback(c, seed)
    live.apply(state)
    engine.start()
    c.reset()
    live.apply(state)
    engine.set("fade_s", 0.5)
    engine.set("fade", 1.0)
    t = 0.0
    while t < seconds:
        engine.clock(t)
        c.tick()
        if c.error:
            raise SystemExit(f"the conductor, at {t:.1f} s: {c.error}")
        batch = engine.take()
        if batch:
            sets += [(t, k, v) for k, v in batch["set"].items()]
            out += batch["notes"]
        t += 0.2
    return {"notes": out, "parts": parts, "sets": sets}


def between(did: dict, a: float, b: float, only: str | None = None) -> dict:
    """What begins from a to b, counted from a, with the controls as they are by then; of one part, if you like. A note's time is a
    sum of steps, so one that is due at a or at b can miss it by a hair: either way it counts as there."""
    keep = [i for i, n in enumerate(did["notes"]) if a - HAIR <= n[0] < b - HAIR and (only is None or did["parts"][i] == only)]
    return {"notes": [[max(0.0, did["notes"][i][0] - a), *did["notes"][i][1:]] for i in keep], "parts": [did["parts"][i] for i in keep],
            "sets": [(max(0.0, t - a), k, v) for t, k, v in did["sets"] if t < b]}


def recordings(notes: list) -> list[str]:
    known = list(samples.SAMPLES)
    return sorted({known[int(abs(n[1])) % 100] for n in notes if any(
        x <= abs(n[1]) < x + 100 for x in (samples.STRUCK, samples.BASS, samples.STRUNG, samples.SAID, samples.BREATH, samples.WIRED, samples.KIT))})


def render(did: dict, seconds: float) -> np.ndarray:
    """What was sent, as sound: stereo, at 48000 a second."""
    notes, sets = did["notes"], sorted(did["sets"])
    used = recordings(notes)
    cs = csound(orchestra() + "".join(single.tables(r) for r in used))
    for r in used:
        raw = subprocess.run(["flac", "-sdc", "--force-raw-format", "--endian=little", "--sign=signed",
                              str(ROOT / "recordings" / f"{r}.flac")], capture_output=True, check=True)
        sound = np.frombuffer(raw.stdout, "<i2") / 32768
        for table, at, length in samples.parts(r):
            cs.tableCopyIn(table, sound[at:at + length].copy())
    first: dict = {}
    for _, k, v in sets:
        first.setdefault(k, v)
    for k, v in first.items():
        cs.setControlChannel(k, v)
    order, sent, out = sorted(notes, key=lambda n: n[0]), 0, []
    for block in range(int((seconds + LEAD) * RATE / BLOCK)):
        t = block * BLOCK / RATE
        while sets and sets[0][0] <= t - LEAD:
            _, k, v = sets.pop(0)
            cs.setControlChannel(k, v)
        lines = []
        while sent < len(order) and order[sent][0] + LEAD < t + 0.5:
            at, instrument, length, *p = order[sent]
            lines.append(" ".join(map(str, ["i", 3, 0, 0.01, instrument, f"{at + LEAD:.5f}", length, *p, *[0] * (VALUES - len(p))])))
            sent += 1
        if lines:
            cs.inputMessage("\n".join(lines) + "\n")
        cs.performKsmps()
        out.append(cs.spout().reshape(-1, cs.nchnls())[:, :2].copy())  # (the others are for a picture)
    cs.cleanup()
    return np.concatenate(out)[int(LEAD * RATE):]


def _render(job) -> np.ndarray:
    return render(*job)


def renders(jobs: list[tuple[dict, float]], at_once: int = 4) -> list[np.ndarray]:
    """Several, each in a process of its own (Csound keeps one orchestra to a process)."""
    with ProcessPoolExecutor(min(at_once, len(jobs))) as pool:
        return list(pool.map(_render, jobs))


def save(path: Path, x: np.ndarray) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())


def listed(did: dict) -> list[dict]:
    """The notes in words: for what has a pitch, the nearest MIDI number to the frequency that it was sent with."""
    out = []
    for (at, instrument, length, *p), part in zip(did["notes"], did["parts"]):
        told = int(instrument) in TOLD.values() and len(p) >= OWN  # (it has its length even if it is held)
        n = {"part": part, "at": round(at, 4), "seconds": round(abs(length) if told else length, 3)}
        if part != "drums" and p and p[0] > 15:
            n |= {"midi": round(69 + 12 * math.log2(p[0] / 440), 2), "level": round(p[1], 4) if len(p) > 1 else None}
        if any(p[OWN:DESK]):
            n["desk"] = p[OWN:DESK]
        if instrument in WIRED.values() or instrument // 100 == samples.WIRED // 100:  # a string of a guitar that has an amplifier to itself: how it is played, and an Amp but for its chord
            hard, hand, drive, chime, other = p[DESK:]
            n["amp"] = [round(hard, 3), Amp(False, round(hand, 2), round(p[2] % 1, 2), round(drive, 2), bool(chime), bool(other))[1:], p[3:OWN]]
            if hand:
                n["muted"] = round(hand, 2)
        elif len(p) > DESK:
            n["breath"] = [round(float(x), 3) for x in p[3:OWN] + p[DESK:]]  # what is left out of its beginning, where it comes from, its vibrato; and a Breath
            n["speaks"] = round(JOINT if n["breath"][4] else samples.slow(list(samples.SAMPLES)[int(instrument) - samples.BREATH], round(n["midi"])) * (1 - p[3]), 4)
        if instrument in AMPED.values() and len(p) >= OWN:  # one stroke of a hand, and what is in it are three notes
            if p[4]:
                n["muted"] = round(p[4], 2)
            out += [{**n, "midi": round(69 + 12 * math.log2(hz / 440), 2)} for hz in (p[3], 2 * p[0]) if p[3]]
        if told:
            n["turn"] = [*(round(x, 3) for x in p[3:OWN]), length < 0]
        out.append(n)
    return sorted(out, key=lambda n: n["at"])


def main() -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("preset")
    ask.add_argument("seconds", type=float)
    ask.add_argument("out", type=Path)
    ask.add_argument("--from", dest="start", type=float, default=0.0, help="leave out what is before this many seconds")
    ask.add_argument("--seed", type=int, default=1, help="another number, other solos")
    ask.add_argument("--parts", action="store_true", help="a file for each part, too")
    ask.add_argument("--change", type=json.loads, default={}, help="settings that differ from the preset's, as JSON")
    given = ask.parse_args()
    if whole(given.preset) is None:
        raise SystemExit(f"No preset is called {given.preset!r}. There are: {', '.join(MOODS)}; and any tune \"in three\", \"in four\", \"in five\" or \"in seven\"")
    end = given.start + given.seconds
    did = between(played(merge(whole(given.preset), given.change), end, given.seed), given.start, end)
    jobs = {"all": did}
    if given.parts:
        jobs |= {part: between(did, 0, math.inf, part) for part in sorted(set(did["parts"]))}
    for name, x in zip(jobs, renders([(d, given.seconds) for d in jobs.values()])):
        save(given.out if name == "all" else given.out.with_name(f"{given.out.stem}.{name}.wav"), x)
        print(f"{name:8} {loudness(x):6.1f} LUFS, peak {20 * np.log10(np.abs(x).max() + 1e-9):5.1f} dBFS")
    given.out.with_suffix(".json").write_text(json.dumps(listed(did)))
    print(f"{len(did['notes'])} notes in {given.seconds:g} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
