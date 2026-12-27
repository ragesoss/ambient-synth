"""What changes while a single note sounds, as web/notes.js has it (`check`).

A note's frequency, gain and brightness are each a number, or a curve: [[seconds, number], ...], the seconds from the note's
start. Between two points it changes evenly (the frequency by equal intervals), before the first and after the last it stays,
and with two points at one time it jumps. On top of its frequency a note can have a `vibrato`, or a list of them: up and
down by `depth` half steps, `rate` times a second, from `from` seconds after its start on, growing for `over` seconds, and
ending, as it goes through the pitch itself, at the last such moment before `until`.
"""

import math

MOST = 1800  # numbers to a note: two for each point of its curves, five for each vibrato
ENDLESS = 1e6


def points(note: dict, key: str, usual: float | None = None) -> list[list[float]]:
    """One of a note's values as a curve that begins at its start: one point, if it does not change."""
    x = note.get(key, usual)
    if not isinstance(x, (list, tuple)):
        return [[0, x]]
    first = max((i for i, (at, _) in enumerate(x) if at == 0), default=0)  # of several at its start the last
    out = [list(p) for p in x[first:]]
    return out[:1] if all(y == out[0][1] for _, y in out) else out


def value(curve: list, seconds: float, just_before: bool = False) -> float:
    """What a curve is at a time; or just before it, if it jumps then."""
    after = next((i for i, (at, _) in enumerate(curve) if (at >= seconds if just_before else at > seconds)), len(curve))
    if after in (0, len(curve)):
        return curve[max(after - 1, 0)][1]
    (a, x), (b, y) = curve[after - 1:after + 1]
    return x + (y - x) * (seconds - a) / (b - a)


def vibratos(note: dict) -> list[list[float]]:
    """A note's: depth, rate, from, over, and when it ends."""
    given = note.get("vibrato") or []
    out = []
    for v in given if isinstance(given, (list, tuple)) else [given]:
        begins, twice = v.get("from", 0), 2 * v["rate"]
        ends = begins + math.floor((v["until"] - begins) * twice + 1e-9) / twice if v.get("until") is not None and twice else ENDLESS
        out.append([v["depth"], v["rate"], begins, v.get("over", 0), round(ends, 9)])
    return out


def bend(note: dict, seconds: float) -> float:
    """How far a note's vibratos take it from its pitch at a time, in half steps."""
    return sum(depth * (late / over if late < over else 1) * math.sin(2 * math.pi * rate * late)
               for depth, rate, begins, over, ends in vibratos(note) if (late := seconds - begins) > 0 and seconds < ends)


def steps(curve: list) -> list[list[float]]:
    """A curve of frequencies, in half steps from its first."""
    return [[at, round(12 * math.log2(hz / curve[0][1]), 9)] for at, hz in curve]


def note_at(note: dict, seconds: float) -> dict:
    """A note's frequency, gain and brightness at a time after its start, as it was asked to sound."""
    hz = points(note, "frequency", 440)
    return {"frequency": hz[0][1] * 2 ** ((value(steps(hz), seconds) + bend(note, seconds)) / 12),
            "gain": value(points(note, "gain", 1), seconds), "brightness": value(points(note, "brightness", 0.5), seconds)}


def values(note: dict) -> list[float]:
    """What the note's instrument is told of it, from p17 on (tools/notes.py)."""
    hz, gain, bright = steps(points(note, "frequency", 440)), points(note, "gain", 1), points(note, "brightness", 0.5)
    curves, shaken = [c if len(c) > 1 else [] for c in (hz, gain, bright)], vibratos(note)
    return [*map(len, curves), len(shaken), *(x for c in (*curves, shaken) for p in c for x in p)]
