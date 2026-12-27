"""Which chord others play, if that is not the one that a musician expects who hears them (ambient/musician.py).

It knows which chord is to come when, and hears one note after another. For every chord that can be there instead there is a price, as
for every place in ambient/listening.py: for being another than expected, and one that is seldom heard in this key; for each note
that is not in it; for each of its own that is missing when a chord is struck. If the cheapest is another than the one that the
musician takes them to play, and by so much that it is sure enough, it goes along. What a tune has to have there anyway says nothing:
that is not even considered.

The others can have changed at any time: all along it was that other chord, or until then what the musician has taken it for, and only
what came since has to fit.
"""

import math

from . import form, harmony, music
from .form import EPS

# The price of another chord than expected; ... that is not all of the scale; ... of a kind that is seldom heard; ... that comes in the
# middle of one; and of having been another all along than the one that the musician went along with
NEW, STRANGE, SELDOM, WITHIN, AGAIN = 3.0, 1.0, 1.0, 1.0, 1.0
KINDS = {"maj": ("", 0), "min": ("m", 0), "7": ("7", 0), "m7": ("m7", SELDOM / 2), "maj7": ("maj7", SELDOM / 2), "dim": ("dim", SELDOM),
         "half": ("m7b5", SELDOM), "aug": ("aug", 2 * SELDOM)}  # as in a chart
# That a note is not in it, by who plays it: a soloist plays others as well
OUT, SOLO = 2.5, 1.0
UNHEARD = 0.3  # one of its own that is not heard; and each time that a chord is struck without it
NOT_ROOT = 0.7  # the first note of a bass under it is not its root
BACK = 6  # at so many of the last places where something was heard it can have changed


def key(pitches) -> tuple:
    """What a chord is: its root, and all that is in it."""
    return pitches[0], frozenset(pitches)


class Chords:
    """All that can be there: what a chart can say, and what the scale has, as a state's players play it."""

    def __init__(self, state: dict, c: dict):
        slots, voices = music.slots_of(state["tones"]), max(x["voices"] for x in c["chords"])
        scale, own = {(music.KEYS.index(state["key"]) + s) % 12 for s in slots}, {frozenset(x["pitches"]) for x in c["chords"]}
        self.each: dict[tuple, dict] = {}
        there = [(degree, 0) for degree in range(1, 8)] + [(root + kind, seldom) for kind, seldom in KINDS.values() for root in music.KEYS]
        for name, seldom in [*there, *((x, 0) for x in harmony.BORROWED), *((harmony.any_chord(s, kind), KINDS[kind][1]) for kind in harmony.KINDS if kind in KINDS for s in range(12))]:
            x = form.chord(state, name, voices)
            pitches = frozenset(x["pitches"])
            price = NEW + (0 if pitches in own or pitches <= scale else STRANGE) + seldom
            if pitches and price < self.each.get(key(x["pitches"]), {"price": math.inf})["price"]:
                self.each[key(x["pitches"])] = {"price": price, "pitches": x["pitches"], "item": name, "name": x["name"]}

    def other(self, expected: dict, theirs: list[list], heard: list[tuple], kinds: dict[str, str]) -> tuple[dict, float, float] | None:
        """What else they play than a musician takes them to: which chord, since which beat, and how sure that is rather than what it thought,
        0 to 1. None: that is what they play. `expected`: the chord that was to be there. `theirs`: what it has taken them to play instead until
        now, [since which beat, its pitches] each. `heard`: [beat, who, pitch] each. `kinds`: whether that is a "bass", a "solo" or something else."""
        chart = {"price": 0.0, **{k: expected[k] for k in ("pitches", "item", "name")}}
        entry = lambda pitches: chart if key(pitches) == key(expected["pitches"]) else self.each.get(key(pitches), {**chart, "price": NEW + STRANGE, "pitches": pitches})
        parts = [[-math.inf, chart]] * (not theirs or theirs[0][0] > expected["beat"] + EPS) + [[beat, entry(pitches)] for beat, pitches in theirs]
        parts[0] = [-math.inf, parts[0][1]]
        now, places = parts[-1][1], sorted({b for b, *_ in heard})

        def until(b: float) -> tuple[float, dict]:
            """The price of all before a beat, if they played what it has taken them to; and what that was at last."""
            out, last = 0.0, chart
            for i, (since, last_) in enumerate(parts):
                if since < b:
                    last, ends = last_, min(b, parts[i + 1][0] if i + 1 < len(parts) else math.inf)
                    out += last["price"] + WITHIN * (i > 0) + price([x for x in heard if since <= x[0] < ends], last, kinds)
            return out, last

        before = [(b, *until(b), [x for x in heard if x[0] >= b]) for b in places[1:][-BACK:]]
        can = {key(now["pitches"]): (until(math.inf)[0], expected["beat"], now)}
        for x in [chart, *(x for k, x in self.each.items() if k != key(expected["pitches"]))]:
            all_along = x["price"] + AGAIN * (bool(theirs) and x is not chart and x is not now) + price(heard, x, kinds), expected["beat"], x
            since = [(was + WITHIN + x["price"] + price(rest, x, kinds), b, x) for b, was, last, rest in before if last is not x]
            can[key(x["pitches"])] = min([all_along, *since, *([can[key(x["pitches"])]] if x is now else [])], key=lambda y: y[:2])
        best = min(can.values(), key=lambda y: (y[0], y[2]["pitches"][0], sorted(y[2]["pitches"])))
        mine = can[key(now["pitches"])]
        return None if best is mine else (best[2], best[1], 1 / (1 + math.exp(min(700, best[0] - mine[0]))))


def price(heard: list[tuple], x: dict, kinds: dict[str, str]) -> float:
    """How badly what is heard fits a chord."""
    if not heard:
        return 0
    first, struck, its = min((b for b, who, _ in heard if kinds[who] == "bass"), default=None), {}, {*x["pitches"]}
    out = sum((SOLO if kinds[who] == "solo" else OUT) for _, who, pitch in heard if pitch not in its)
    out += NOT_ROOT * any(b == first and kinds[who] == "bass" and pitch != x["pitches"][0] for b, who, pitch in heard)
    for b, who, pitch in heard:
        if kinds[who] == "chords":
            struck.setdefault((b, who), set()).add(pitch)
    missing = [{pitch for *_, pitch in heard}, *(one for one in struck.values() if len(one) > 1)]
    return out + UNHEARD * sum(len(its - one) for one in missing)
