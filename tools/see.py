#!/usr/bin/python3
"""What the page would play, as text: a line to a bar, with its chord and what every player has in it.

    /usr/bin/python3 tools/see.py "Mode Collapse, gypsy jazz" [--bars 32] [--from 1] [--seed 1] [--change '{"beat": {"bass": "Held"}}']

It is for reading an arrangement (genres.md) before anyone listens to it: who comes in when, which note is against which chord,
where a line leaps, who is left when the band stops. The notes are those that are sent, each on the beat where it is written, 1.5 half
way from the first beat to the second, without what the swing and the hand add. A note of a line that lasts a beat or more says
how long (`3 E5:6.9`), and the notes of a chord are there where they change. A band can say how a note goes through the mixing desk
(genres.Desk): `~` thrown into the echo, `*` into the reverb, `/2k` cut away under 2 kHz; and how a 303 has it (genres.Turn): `!` leant on, `_` held,
so that the next one slides from it. An `x` after a note is a hand that lies on the string (genres.Amp). A horn (genres.Breath): `-` slurred onto from the note
before, `/3` come up to from three semitones below, slowly if it is `//3` (`\\` from above), `>` falls off at its end, `%` growls. Bars are the tune's: a tune that is laid in two has two of them in
one of the synth's. What comes before its first bar counts backwards from 0. Needs what tools/hear.py needs.
"""

import argparse
import json
import random
import sys

import hear
from ambient import genres, music, samples, tunes
from ambient.conductor import KITS, SWUNG, TRAPS, Conductor, bar_seconds
from ambient.engine import Engine
from ambient.genres import OWN, Breath, Desk
from ambient.state import MOODS, merge, whole

PARTS = ("melody", "pulse", "third", "pad", "bass", "drums")
DRUMS = {(i, length): (name, hz) for kit in KITS.values() for name, (i, _, length, _, hz) in kit.items()}
DRUMS |= {(i, length): (name, hz) for name, (i, _, length, _, hz, _) in TRAPS.items()}
ROLL = TRAPS["roll"][0]
CLOSE = 0.03  # s: what begins this near together is one stroke
LOWEST = 35.5  # MIDI number: what is below that among the chords is a recording of a whole one (samples.chop)


def written(x: float, metre: int, swing: float, per: int) -> float:
    """Where a note stands that sounds x sixteenths after the first bar: on a sixteenth, which the swing may have made late, or on a third of
    a beat; as it is, if it is near none of them."""
    i = int(x // 1)
    there = [(abs(x - j - SWUNG[metre][j % 4] * swing / 3), j) for j in (i - 1, i, i + 1)]
    there += [(abs(x - j / 3 * per) + 0.02, j / 3 * per) for j in (int(3 * x / per), int(3 * x / per) + 1)]
    off, place = min(there)
    return place if off < 0.25 else x


def way(desk: list) -> str:
    """What the mixing desk does to a note that is out of the ordinary."""
    d = Desk(*desk)
    return "~" * (d.echo >= 0.5) + "*" * (d.hall >= 0.5) + (f"/{d.cut / 1000:g}k" if d.cut >= 500 else "")


def step(turn: list) -> str:
    """How a 303 plays a note."""
    return ("!" if turn[2] >= 0.5 else "") + ("_" if turn[3] else "") if turn else ""


def blown(breath: list) -> str:
    """How a horn has a note."""
    if not breath:
        return ""
    (_, bend, _), b = breath[:3], Breath(*breath[3:])
    return "-" * bool(b.slur) + (("/" if bend < 0 else "\\") * (1 + (b.slide > 0)) + f"{abs(bend):g}" if bend else "") + ">" * (b.fall > 0) + "%" * (b.growl > 0)


def drum(instrument: int, length: float, *p: float) -> str:
    """Which of the kit's a stroke is (a kick at another pitch is a tom), and how it goes through the desk; and how long a roll is, s."""
    if instrument == ROLL:
        return f"roll:{p[1]:.1f}" + way(p[OWN:])
    if instrument // 100 == samples.KIT // 100:
        name = samples.PARTS[list(samples.SAMPLES)[int(instrument) - samples.KIT]][int(p[1])]["stroke"][0]
        name = "boom" if name == "kick" and p[2] == samples.BIG else f"roll:{length:.1f}" if name == "roll" else name
        return name.replace("high ", "").replace("low ", "") + way(p[OWN:])
    name, hz = DRUMS[instrument, length]
    return ("tom" if hz != p[2] else name) + way(p[OWN:])


def bars_of(state: dict, first: int, bars: int, seed: int) -> tuple[list[str], list[dict]]:
    """The parts that play, and for each bar {bar, chords, and part: what it plays}."""
    tune, h, shape = tunes.playing(state), state["harmony"], state["shape"]
    metre, k = h["metre"], tune.k if tune else 1
    asked = Conductor(Engine(), random.Random(seed))
    asked.apply(state)
    bar_s, per, before = bar_seconds(shape["tempo"], metre) / k, 4 // k, asked.band.intro * k if asked.band else 0  # (it can depend on the metre)
    step_s, start = bar_s / metre / per, hear.FIRST + before * bar_s
    names = music.spell(state["key"], music.slots_of(state["tones"]))
    chords = [music.chord_symbol(list(c), names) for c in tunes.by_beat(state, tune)[0]] if tune else []
    did = hear.played(state, start + (first - 1 + bars) * bar_s, seed)
    how = lambda n: "x" * bool(n.get("muted")) + step(n.get("turn")) + way(n.get("desk", [])) + blown(n.get("breath"))
    called = lambda n: (lambda name: f"{name.rstrip('-0123456789')} chop" if n["part"] == "pad" and n["midi"] < LOWEST else name)(music.note_name(round(n["midi"]), names))
    notes = [(n["part"], n["at"] + n.get("speaks", 0), n["seconds"], called(n) + how(n)) for n in hear.listed(did) if "midi" in n]
    notes += [("drums", n[0], 0, drum(*n[1:])) for n, part in zip(did["notes"], did["parts"]) if part == "drums"]
    strokes: dict[str, list[list]] = {}  # part -> [[at, seconds, what] of the notes that begin together]
    for part, at, seconds, what in sorted(notes, key=lambda n: n[1]):
        there = strokes.setdefault(part, [])
        if there and at - there[-1][0] < CLOSE:
            there[-1][2].append(what)
        else:
            there.append([at, seconds, [what]])
    rows = {b: {"bar": b, "chords": ""} for b in range(first, first + bars)}
    for b, row in rows.items():
        if b >= 1 and chords:
            beats = [chords[((b - 1) * metre + x) % len(chords)] for x in range(metre)]
            row["chords"] = " ".join(c for i, c in enumerate(beats) if not i or c != beats[i - 1])
    for part, its in strokes.items():
        held: set = set()  # the chord that the hand has
        for at, seconds, what in its:
            beat = written((at - start) / step_s, metre, shape["swing"], per) / per
            row, long = rows.get(int(beat // metre) + 1), seconds / (bar_s / metre)
            same, held = part == "pad" and set(what) <= held, held if set(what) <= held else set(what)
            said = "" if same else f"[{' '.join(what)}]" if part == "pad" else "+".join(what)
            if row is not None:
                row.setdefault(part, []).append(f"{round(beat % metre + 1, 2):g} {said}".strip() + (f":{long:.1f}" if long >= 1 and part in PARTS[:3] else ""))
    return [p for p in PARTS if any(p in r for r in rows.values())], list(rows.values())


def main() -> int:
    ask = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ask.add_argument("preset")
    ask.add_argument("--from", dest="first", type=int, default=1, help="the first bar to show")
    ask.add_argument("--bars", type=int, default=32)
    ask.add_argument("--seed", type=int, default=1, help="another number, other solos")
    ask.add_argument("--change", type=json.loads, default={}, help="settings that differ from the preset's, as JSON")
    given = ask.parse_args()
    if whole(given.preset) is None:
        raise SystemExit(f"No preset is called {given.preset!r}. There are: {', '.join(MOODS)}; and any tune \"in three\", \"in four\", \"in five\" or \"in seven\"")
    state = merge(whole(given.preset), given.change)
    parts, rows = bars_of(state, given.first, given.bars, given.seed)
    voices, tune = state["layers"], tunes.playing(state)
    voices = voices | {"third": {"voice": genres.of(tune).band.third if genres.of(tune) else None}}
    table = [["bar", "chords", *(f"{p}: {voices[p]['voice']}" for p in parts)]]
    table += [[str(r["bar"]), r["chords"], *("  ".join(r.get(p, [])) for p in parts)] for r in rows]
    wide = [max(len(r[i]) for r in table) for i in range(len(table[0]))]
    for r in table:
        print(" | ".join(x.ljust(w) for x, w in zip(r, wide)).rstrip())
    return 0


if __name__ == "__main__":
    sys.exit(main())
