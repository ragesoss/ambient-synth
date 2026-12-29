"""New Orleans jazz: a tune as a small band of the early kind plays it, everybody at once (ambient/genres.py).

A trumpet has the tune. A clarinet weaves above it and a trombone slides about under it, a banjo strikes all four beats, a tuba blows in two, and
there is a drummer who had no hi-hat yet: press rolls, a woodblock, the rim, a cymbal choked by hand. The three horns talk at once and do not get in
each other's way, for each has its own register and its own work, and they speak in each other's gaps. So the trumpet's line is written first, and the
other two are written against it: the clarinet is busy where the trumpet holds a note, and holds one where that is busy (`weave`); the trombone answers
where there is room, and slides into the next chord on its first beat (`tailgate`).

A waltz goes into four. Those bands played waltzes as waltzes for people who danced them, and later took the old ones into four, as "Over the
Waves" was. All that this band does hangs on four beats.

Nobody here is a machine. A horn's line is made of breaths, each with a shape (`blow`): it grows to its top and lets go; quick notes are tongued off the
beat and slurred onto it; long ones are scooped into, and shake at the end. Everybody has a place of their own around the beat and stays there
(`PLAYERS`): the trumpet lies back on the beat and meets the drums between the beats, the clarinet is a little ahead, the trombone behind, and the tuba on
top. The drums play no table twice, and mark what the trumpet leans on.

Four times through are a performance, about as long as one side of a record was (`MIXES`): the tune, plain at first; solos; stop-time, in which the
band strikes one beat in each bar and is gone; and the last chorus, louder and freer, with a drum tag before its last bars.
"""

import itertools
import math
import random
from collections import defaultdict
from dataclasses import dataclass, replace

from . import breaks, harmony, music
from .genres import EPS, Band, Breath, Genre, Play, add, divided, in_four, play, spans
from .gypsy import read
from .tunes import Tune

NAME = "New Orleans jazz"
SLOWEST, FASTEST = 126, 176  # beats a minute: people danced to this


# The tune and its chords

def pace(t: Tune) -> float:
    """How fast a tune goes here, in beats a minute: its bars last as long as they did, within what people danced to."""
    return max(SLOWEST, min(FASTEST, (50 + 100 * t.tempo) * t.k * 4 / t.metre))


def uneven(bpm: float) -> float:
    """The swing: how many times as long as the second half of a beat the first one is, for the drums. The faster, the less. The Swing control has it as a
    part of a triplet."""
    ratio = 2 - 0.25 * (bpm - SLOWEST) / (FASTEST - SLOWEST)
    return 3 * (ratio - 1) / (ratio + 1)


def rubs(pcs, notes: list[breaks.Note], a: float, b: float, key: int) -> float:
    """How much a chord would be in the way of the tune from beat a to beat b: the beats that its notes lie a half step off one of the chord's, and a little
    for those that are only not in it."""
    out = 0.0
    for n in notes:
        long, pc = min(b, n.end) - max(a, n.t), (n.midi - key) % 12
        if long > EPS and pc not in pcs:
            out += long * (1.0 if {(pc + 1) % 12, (pc - 1) % 12} & set(pcs) else 0.25)
    return out


def chart(t: Tune, m: breaks.Tune) -> list[dict]:
    """The tune's chords as this music has them, over the tune in four: each dominant has its seventh, and where a chord lasts, what leads into the next one
    comes before it, by fifths (VI7 II7 before V7) or by a diminished chord that passes between. But only where the tune bears it (`rubs`)."""
    its, minor = spans(t, halves=True), harmony.minorish(music.preset_slots(t.scale))
    pcs = lambda name: harmony.build("C", music.preset_slots(t.scale), name, 3, False, random.Random(0))
    name, out, at = harmony.any_chord, [], 0.0

    def bears(names: list[tuple[str, float]], a: float, own: str, much: float = 0.15) -> bool:
        b = a + 4 * sum(n for _, n in names)
        there, x = rubs(pcs(own), m.melody, a, b, m.key), 0.0
        for chord, n in names:
            x += rubs(pcs(chord), m.melody, a, a + 4 * n, m.key)
            a += 4 * n
        return x <= there + much * 4 * sum(n for _, n in names)

    for i, (root, low, bars) in enumerate(its):
        nxt, last, a, b = its[(i + 1) % len(its)][0], i == len(its) - 1, at, at + 4 * bars
        plain = name(root, "min" if low else "maj")
        own = plain
        if not low and (root == 7 or (nxt - root) % 12 == 5 and root != 0 or root not in (0, 3, 5, 10)) and bears([(name(root, "7"), bars)], a, plain, 0.5 if root == 7 else 0.15):
            own = name(root, "7")
        n, ways = 1.0 if bars >= 4 else 0.5, []  # how long what leads on is, and what that can be, the best first
        if bars >= 2 and nxt != root and not last:
            fifth = (nxt + 7) % 12
            if root == 7 and nxt == 0:  # a dominant that lasts: its own one goes before it
                if bears([("II7", bars / 2)], a, plain):
                    out += [("II7", bars / 2), (own, bars / 2)]
                    at = b
                    continue
            if root == 0 and nxt == 7:
                ways += [[("♭VI7", 2 * n)], [("II7", n)]] if minor else [[("VI7", n), ("II7", n)], [("II7", 2 * n)], [("♭iii°", n)]]
            if root == 0 and nxt == 2:
                ways += [[("VI7", 2 * n)], [("♭ii°", n)]]
            if root == 5 and nxt in (0, 7):
                ways += [[("♯iv°", 2 * n)], [("♯iv°", n)]]
            if fifth != root:
                ways += [[(name(fifth, "7"), 2 * n)], [(name(fifth, "7"), n)]]
        for lead in ways:
            long = sum(x for _, x in lead)
            if long <= bars / 2 and bears(lead, b - 4 * long, own):
                out += [(own, bars - long), *lead]
                break
        else:
            out.append((own, bars))
        at = b
    return [{"chord": c, "beats": 4 * n / 2} for c, n in out]


def undotted(m: breaks.Tune) -> breaks.Tune:
    """A dotted note and the short one that fills its beat are two eighths to somebody who swings: the band makes them long and short, as it does all others."""
    notes = list(m.notes)
    for i, (n, nxt) in enumerate(zip(notes, notes[1:])):
        if n.t % 1 < EPS and abs(n.dur - 0.75) < EPS and abs(nxt.t - n.end) < EPS and abs(nxt.dur - 0.25) < EPS:
            notes[i], notes[i + 1] = replace(n, dur=0.5), replace(nxt, t=n.t + 0.5, dur=0.5)
    return replace(m, notes=notes)


def arrange(t: Tune) -> Tune:
    m = in_four(undotted(t.melody))
    lo, hi = m.range()
    m = replace(m, notes=[replace(n, midi=n.midi + 12 * round((67 - (lo + hi) / 2) / 12)) for n in m.notes])  # the middle of the trumpet
    return replace(t, name=f"{t.name}, {NAME}", metre=4, k=2, tempo=(pace(t) / 2 - 50) / 100, swing=uneven(pace(t)), loop=chart(t, m), melody=m,
                   credit=f"{t.credit}; arranged here", genre=NAME)


# Who does what: a sign for each quarter of the tune (`divided` says where they are)
#   trumpet   t the tune as it is   k every note of it, turned round a little   r ragged   h the same, and higher   b a riff behind who has a solo   . nothing
#   clarinet  o weaving above   w the same, wilder   f only where the trumpet leaves room   S a solo   b along with the riff   . nothing
#   trombone  g tailgate   G the same, with more slides   l long notes   S a solo   . nothing
#   banjo     4 on all four   s the same, softer   1 stop-time
#   tuba      2 in two   4 in four   1 stop-time
#   drums     p press rolls   w the woodblock   r the rim   c the cymbal, choked   f everything   1 stop-time
MIXES = {
    "the tune": {"trumpet": "tttk", "clarinet": "foof", "trombone": "lggg", "banjo": "ss44", "tuba": "2222", "drums": "ppwp"},
    "solos": {"trumpet": "..bb", "clarinet": "SSfb", "trombone": "l.SS", "banjo": "ss44", "tuba": "2222", "drums": "ccrr"},
    "stop-time": {"trumpet": "r.rr", "clarinet": ".Soo", "trombone": "..gg", "banjo": "1144", "tuba": "1122", "drums": "11wp"},
    "the last one": {"trumpet": "rhhh", "clarinet": "owww", "trombone": "gGGG", "banjo": "4444", "tuba": "2244", "drums": "ffff"},
}
LOUD = {"the tune": (0.56, 0.62, 0.66, 0.7), "solos": (0.64, 0.7, 0.72, 0.78), "stop-time": (0.8, 0.8, 0.84, 0.9),
        "the last one": (0.98, 1.04, 1.1, 1.18)}  # how loud each quarter begins; it grows on the way to the next
KEEPS = 0.9  # who wants more of the tune than this (`pull`) has every note of it, wherever the trumpet has it


@dataclass(frozen=True)
class Player:
    """How somebody plays: where on the beat, and off it, ms from where the drums are; how far that wavers; how much of the horn's slow beginning is left out
    by the tongue; how wide the vibrato is at most, cents; how loud."""
    on: float
    off: float
    wavers: float
    tongue: float
    shakes: float
    loud: float = 1.0


PLAYERS = {"trumpet": Player(17, 2, 4, 0.3, 46), "clarinet": Player(-7, -5, 5, 0.6, 52, 0.94), "trombone": Player(15, 10, 6, 0.35, 34, 0.98),
           "tuba": Player(-5, -3, 3, 0.45, 0), "banjo": Player(2, 1, 2.5, 0, 0)}
RANGE = {"clarinet": (55, 90), "trombone": (41, 67)}  # MIDI numbers (the trumpet's is in breaks.IDIOMS)


@dataclass(frozen=True)
class Note:
    """A note of a horn's, before anyone has blown it: in the tune's beats, and what is particular about it."""
    t: float
    d: float
    m: int
    slur: bool = False  # on from the one before
    bend: float = 0.0  # comes from so many semitones away,
    slide: float = 0.0  # in so many beats (0: at once)
    fall: float = 0.0  # falls off so many at its end
    lean: float = 0.0  # louder
    growl: float = 0.0
    three: bool = False  # one of three to a beat
    short: bool = False

    @property
    def end(self) -> float:
        return self.t + self.d


def in_line(notes: list[Note]) -> list[Note]:
    """One note at a time: each ends where the next one begins, or before. Of two that begin together the later one in the list is kept."""
    its = {round(n.t, 3): n for n in notes}
    line = [its[t] for t in sorted(its)]
    out = [replace(n, d=min(n.d, nxt.t - n.t)) for n, nxt in zip(line, line[1:])] + line[-1:]
    return [n for n in out if n.d > 0.05]


def breaths(line: list[Note], most: float = 14) -> list[list[Note]]:
    """A line in the phrases that one breath takes: to a rest, to the end of a long note, or until there is no air left."""
    out: list[list[Note]] = [[]]
    for n, nxt in zip(line, [*line[1:], None]):
        out[-1].append(n)
        so_far = n.end - out[-1][0].t
        if nxt and not nxt.slur and (nxt.t - n.end >= 0.4 or n.d >= 2 - EPS and so_far >= 4 or n.d >= 1 - EPS and so_far >= most or so_far >= 1.8 * most):
            out.append([])
    return [b for b in out if b]


# What a clarinet has in the hands: bars of eighths over a major chord, as semitones above its root ("r" a rest, "-" the note goes on, three in brackets a
# beat of triplets; gypsy.py reads them). Chords broken up and down, with the half step under a note now and then
MAJOR = {
    "run": ["0 4 7 9 12 9 7 4", "12 9 7 4 7 9 12 16", "7 9 12 16 19 16 12 9", "16 12 9 7 4 7 9 12", "12 16 19 21 19 16 12 9", "19 18 19 16 12 9 7 4",
            "12 11 12 14 16 14 12 9", "7 12 16 19 16 12 7 4", "4 3 4 7 9 12 9 7", "15 16 19 16 12 9 7 9", "(12 16 19) 21 19 16 12 9", "24 21 19 16 12 9 7 4",
            "7 6 7 9 12 14 16 12", "16 14 12 9 7 9 12 14", "19 16 19 16 19 16 12 9", "16 12 16 12 9 7 9 12", "0 4 7 12 16 12 7 4", "9 12 16 21 19 16 14 12"],
    "open": ["r 7 9 12 16 12 9 7", "r r 12 16 19 16 12 9", "r 4 7 9 12 16 19 16", "r r r 7 9 12 16 19", "r 19 - 16 12 9 7 9", "r r (12 16 19) 21 19 16 12",
             "r 12 11 12 16 12 9 7", "r 16 - 12 16 - 12 9"],
    "close": ["16 12 9 7 12 - - r", "9 7 4 7 9 - - r", "12 9 7 9 12 - r r", "19 16 12 14 16 - - r", "4 7 9 12 - - r r", "21 19 16 12 - - - r", "16 - 12 9 7 - - r"],
    "long": ["12 - - - - - - r", "16 - - - - - - r", "19 - - - - - r r", "7 - - - 9 - - r", "16 - - - 14 - 12 -", "12 - - 9 7 - - r"],
    "fill": ["r r r r 7 9 12 16", "r r r 4 7 9 12 r", "r r (12 16 19) 16 12 9 r", "r r r r 19 16 12 9", "r r 16 - 12 9 7 r", "r r r 12 11 12 16 -", "r r 7 9 12 16 19 -"],
    "half": ["0 4 7 9", "12 9 7 4", "7 9 12 16", "16 12 9 7", "4 7 12 9", "19 16 12 9", "12 11 12 16", "9 7 4 7", "12 16 19 16"],
    "half open": ["r 7 9 12", "r 16 12 9", "r r 7 12", "r 12 16 12"], "half close": ["12 - r r", "9 7 - r", "16 - - r", "7 - r r"],
    "half long": ["12 - - -", "7 - - -", "16 - - -", "19 - - -"], "half rest": ["r r r r"],
}
# The same over the others: what the thirds, the fifths and the sixths are there
TURNED = {"minor": {4: 3, 3: 2, 16: 15, 15: 14}, "dominant": {9: 10, 21: 22}, "diminished": {4: 3, 7: 6, 16: 15, 19: 18, 14: 12, 11: 9, 3: 2, 15: 14, 18: 17, 6: 5}, "major": {}}


def over(text: str, turned: dict) -> str:
    return " ".join("(" * (w[0] == "(") + (str(turned.get(int(x), int(x))) if (x := w.strip("()")).isdigit() else x) + ")" * (w[-1] == ")") for w in text.split())


CELLS = {fam: {kind: [read(over(x, turned)) for x in those] for kind, those in MAJOR.items()} for fam, turned in TURNED.items()}


def family(pcs: tuple[int, ...]) -> str:
    rel = {(p - pcs[0]) % 12 for p in pcs}
    return "diminished" if {3, 6} <= rel else "minor" if 3 in rel else "dominant" if 10 in rel else "major"


# How four bars of a solo go, quieter first; and of what is woven
SOLOS = [["open run close long", "open close open close", "long open run close"], ["open run run close", "open run close open", "run close open run"],
         ["run run run close", "open run run run", "run run close run"]]
# What two horns have behind a third: when, for how long, in two bars
RIFFS = (((0, 0.5), (1.5, 1.6), (4, 0.5), (5.5, 1.6)), ((1, 0.5), (1.5, 0.5), (3, 0.7), (5, 0.5), (5.5, 0.5), (7, 0.7)), ((2, 0.5), (2.5, 1.4), (6, 0.5), (6.5, 1.4)),
         ((0, 3), (4, 3)), ((0, 0.5), (0.5, 1), (3.5, 0.5), (4, 0.5), (4.5, 1.5)))
# What a trombone puts where there is room for it: when, for how long, from the second beat of a bar on
ANSWERS = (((1.5, 0.5), (2, 0.9), (3, 0.5), (3.5, 0.5)), ((2, 0.5), (2.5, 0.5), (3, 0.9)), ((1, 0.5), (1.5, 1), (2.5, 0.5), (3, 0.9)), ((2, 0.9), (3, 0.9)),
           ((1.5, 1.4), (3, 0.5), (3.5, 0.5)))

# The drums. A bar on the woodblock or the rim, a digit to an eighth (how hard, in tenths): no two in a row are the same
BLOCKS = ("8.5.8.55", "8.58.58.", "8.55.85.", "8.8.8555", "8558.55.", "8.5.85.8", "855.855.", ".58.58.5")
TOMS = (158.0, 118.0)  # Hz: the kick, tuned up
# Into the next bar: (beat, what, how hard, how long if it is a roll, one of three to a beat)
SMALL = (((2, "roll", 0.8, 1.9), (3, "boom", 0.5)), ((2, "snare", 0.5), (2.5, "snare", 0.4), (3, "roll", 0.8, 0.9)), ((3, "choke", 0.8), (3, "boom", 0.8)),
         ((2, "rim", 0.8), (2.5, "rim", 0.55), (3, "rim", 0.8), (3.5, "rim", 0.6)), ((2, "block", 0.7), (2.5, "block", 0.9), (3.5, "block", 0.9)),
         ((3, "snare", 0.5), (3 + 1 / 3, "snare", 0.45), (3 + 2 / 3, "snare", 0.6)))
LARGE = (((0, "roll", 0.55, 1.9), (2, "roll", 0.9, 1.9), (3, "boom", 0.6)), tuple((i / 3 + 1, ("snare", 0, 1)[i // 3], 0.55 + 0.03 * i) for i in range(9)),
         ((0, "rim", 0.8), (0.5, "rim", 0.5), (1.5, "rim", 0.8), (2, "rim", 0.5), (3, "rim", 0.9), (3.5, "snare", 0.6)),
         ((0, "snare", 0.6), (1, "roll", 0.7, 0.9), (2, "snare", 0.6), (2.5, "snare", 0.5), (3, "choke", 0.9), (3, "boom", 0.9)),
         ((0, 0, 0.7), (0.5, 0, 0.5), (1, 0, 0.7), (1.5, 1, 0.7), (2.5, 1, 0.6), (3, "roll", 0.9, 0.95)))
TAG = (((0, "snare", 0.8), (0.5, "snare", 0.5), (1, "roll", 0.8, 0.9), (2, "snare", 0.8), (2.5, "snare", 0.5), (3, "choke", 1.0), (3, "boom", 0.8)),
       ((0, "rim", 0.9), (0.5, "rim", 0.6), (1.5, "rim", 0.9), (2, "rim", 0.6), (3, "rim", 0.9), (3.5, "rim", 0.6)),
       ((0, 0, 0.9), (0.5, 0, 0.6), (1.5, 0, 0.8), (2, 1, 0.9), (2.5, 1, 0.6), (3, "boom", 1.0), (3, "choke", 0.8)),
       ((0, "block", 1.0), (0.5, "block", 0.7), (1, "block", 0.9), (2, "rim", 0.9), (2 + 1 / 3, "rim", 0.6), (2 + 2 / 3, "rim", 0.7), (3, "snare", 0.9)),
       ((0, "boom", 0.9), (1, "snare", 0.8), (1 + 1 / 3, "snare", 0.6), (1 + 2 / 3, "snare", 0.7), (2, 0, 0.9), (3, 1, 0.9)))
ROLL_OFF = ((0, "roll", 0.7, 1.9), (0, "boom", 0.8), (2, "roll", 1.0, 1.9), (3, "boom", 0.9))


# The banjo's hand: a tenor's four strings, tuned in fifths
BANJO = (48, 55, 62, 69)


def closed(pcs: tuple[int, ...], last: list[int] | None, elsewhere: bool = False) -> list[int]:
    """A chord on all four strings, near where the hand was (`elsewhere`: another way to hold the same one), low to high."""
    rel = lambda n: (n - pcs[0]) % 12
    needed = {r for r in map(rel, pcs[:4]) if r in (3, 4, 10, 6, 9)} or {0}
    best = None
    for frets in itertools.product(*[[f for f in range(0, 13) if (s + f) % 12 in pcs[:4]] for s in BANJO]):
        up = [f for f in frets if f]
        if up and max(up) - min(up) > 3:
            continue
        notes = [s + f for s, f in zip(BANJO, frets)]
        got = {rel(n) for n in notes}
        cost = 3 * len(needed - got) + 1.2 * (0 not in got) + 0.8 * (4 - len(set(notes))) + abs(sum(frets) / 4 - 5) / 5
        if last:
            cost += sum(abs(a - b) for a, b in zip(notes, last)) / 7 + 4 * (elsewhere and notes == last)
        if best is None or cost < best[0]:
            best = (cost, notes)
    return best[1] if best else [s + min((p - s) % 12 for p in pcs) for s in BANJO]


def near(pcs, ref: float, lo: int, hi: int) -> int:
    """The note of these that is nearest to `ref`, within reach."""
    return min((m for m in range(lo, hi + 1) if m % 12 in {p % 12 for p in pcs}), key=lambda m: (abs(m - ref), m))


class Ensemble(Band):
    intro = 2
    over_the_end = True  # they begin with the tune's last four bars
    third = "Trombone"
    ROUND = tuple(MIXES)

    def reset(self) -> None:
        super().reset()
        self.rest: dict[int, dict[str, dict[int, list]]] = {}  # which time through -> part -> eighth of it -> what it plays there
        self.heard: list[str] = []  # the bars that the clarinet has had, the last two dozen
        self.quarters = [4 * b for b in divided(self.tune, 4)]  # from which beat on each quarter of the tune is, and its end
        end, tune = self.tune.beats, self.tune.melody
        self.stop = end - 8
        rests = any(n.t < self.stop + 1 - EPS and n.end > self.stop + 4 - EPS for n in tune)  # (what comes after that only leads into its next time through)
        self.goes_on = any(n.t > self.stop + 1 - EPS for n in tune) and not rests  # whether the tune has something to say in its last two bars
        long = end - self.quarters[3]
        own = 16 if long >= 32 else 8  # the band's own last bars, after the drums'
        self.tag = (end - own - min(16, long - own), end - own) if long >= 16 else (end, end)

    # The form

    def who(self, pass_i: int) -> str:
        return self.ROUND[pass_i % len(self.ROUND)]

    def quarter(self, t: float) -> int:
        return sum(q < t + EPS for q in self.quarters[1:4])

    def sign(self, part: str, pass_i: int, t: float) -> str:
        if t < 0:
            return {"trumpet": "t", "clarinet": "o", "trombone": "g", "banjo": "4", "tuba": "2", "drums": "p"}[part]
        sign = MIXES[self.who(pass_i)][part][self.quarter(t)]
        return "t" if part == "trumpet" and self.pull > KEEPS and sign in "krh" else sign

    def loud(self, pass_i: int, t: float) -> float:
        """How loud the band is by now: a little more all the time, until everybody has had enough."""
        if t < 0:
            return 0.78
        its, q = LOUD[self.who(pass_i)], self.quarter(t)
        a, b = self.quarters[q:q + 2]
        to = its[q + 1] if q < 3 else its[3] + 0.04
        return its[q] + (to - its[q]) * 0.7 * (t - a) / (b - a)

    def struck(self, pass_i: int, t: float) -> bool | None:
        """Whether the band strikes here, in stop-time: on the first beat of a bar, and twice in the last one of four. None: it plays on."""
        if t < 0 or self.sign("banjo", pass_i, t) != "1":
            return None
        a, b = self.quarters[self.quarter(t)], self.quarters[self.quarter(t) + 1]
        if b - t <= 4 + EPS:  # the last bar before the next quarter is everybody's
            return None
        bar, beat = divmod(t - a, 4)
        return beat < EPS or bar % 4 == 3 and abs(beat - 1.5) < EPS

    def silent(self, pass_i: int, t: float) -> bool:
        who = self.who(pass_i)
        if t < 0:
            return False
        if who == "the tune":
            return t > self.stop + EPS
        if who == "solos":
            return self.quarters[2] - 8 + EPS < t < self.quarters[2] - EPS and self.quarters[2] - self.quarters[1] >= 16
        if who == "stop-time":
            return self.struck(pass_i, t) is False and not any(self.struck(pass_i, t - x) for x in (0.5,))
        a, b = self.tag
        return a - EPS < t < b - EPS or not self.goes_on and t > self.stop + 3 - EPS and not self.last_word(t)

    def last_word(self, t: float) -> bool:
        """The two strokes after the last note, when everyone has thought that it was over."""
        return not self.goes_on and any(abs(t - self.stop - x) < EPS for x in (5, 6))

    def strokes(self, part: str, pass_i: int, t: float) -> list:
        """What the banjo, the tuba or the drums have on this eighth of the tune: (how much later in it, in beats, ...)."""
        self.lines(pass_i)
        return self.rest[pass_i][part].get(round(2 * t), [])

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], ...]:
        for old in [p for p in self.rest if p < pass_i - 1]:
            del self.rest[old]
        self.rest[pass_i] = {part: defaultdict(list) for part in ("banjo", "tuba", "drums")}
        first = -4 * 2 * self.intro if pass_i == 0 else 0
        trumpet = self.sung(pass_i, first, rng)
        clarinet = self.clarinet(pass_i, first, trumpet, rng)
        trombone = self.trombone(pass_i, first, trumpet, rng)
        for bar in range(first // 4, self.tune.bars):
            self.banjo_in(pass_i, bar, rng)
            self.tuba_in(pass_i, bar, rng)
            self.drums_in(pass_i, bar, trumpet, rng)
        return tuple(self.blow(who, line, pass_i, rng) for who, line in (("trumpet", trumpet), ("clarinet", clarinet), ("trombone", trombone)))

    # How a horn is blown

    def blow(self, who: str, line: list[Note], pass_i: int, rng: random.Random) -> list[Play]:
        """A line as its player blows it, a breath at a time."""
        its, out = PLAYERS[who], []
        for breath in breaths(in_line(line), 11 if who == "trombone" else 14):
            lies, top = rng.uniform(0.75, 1.3), max(n.m for n in breath)
            a, b = breath[0].t, breath[-1].t
            for i, n in enumerate(breath):
                nxt, off = breath[i + 1] if i + 1 < len(breath) else None, n.three or abs(n.t % 1 - 0.5) < 0.1
                sign = self.sign(who, pass_i, n.t)
                v = self.loud(pass_i, n.t) * its.loud * (1.0 if who == "trumpet" or sign == "S" else 0.76 if sign in "wG" else 0.58)  # who has not got the tune plays round it
                v *= 0.9 + 0.15 * math.sin(math.pi * min(1.0, 0.2 + 0.75 * (n.t - a) / max(1.0, b - a)))  # it grows to where it is going, and lets go
                v += n.lean + 0.07 * (n.m == top and len(breath) > 3)
                if n.d < 0.75:
                    v += (0.05 if off else -0.04) - 0.03 * n.slur
                elif off:
                    v += 0.08  # what comes before the beat is leant on
                v = max(0.2, min(1.3, v * rng.uniform(0.97, 1.03)))
                if nxt and nxt.slur:
                    long = nxt.t - n.t
                elif n.short:
                    long = 0.5 * n.d
                elif not nxt:
                    long = max(0.55 * n.d, n.d - 0.45)
                else:
                    long = n.d * (0.68 if n.d < 0.75 else 0.86) if n.d < 1.5 else n.d - 0.2  # (a quick one shorter, or nobody would hear the tongue)
                out.append(Play(n.t, long, n.m, v, bend=n.bend, quick=1.0 if n.slur else its.tongue if n.d >= 0.75 else min(0.9, its.tongue + 0.35),
                                vibrato=its.shakes * min(1.0, 0.4 + 0.22 * long) if long >= 0.85 else 0.0,
                                late=((its.off if off else its.on) * lies + rng.gauss(0, its.wavers)) / 1000, straight=n.three,
                                breath=Breath(max(0.05, min(1.0, 0.16 + 0.66 * (v - 0.3))), n.slur, n.slide, n.fall, n.growl)))
        return out

    # The trumpet

    def sung(self, pass_i: int, first: int, rng: random.Random) -> list[Note]:
        """The trumpet's line: the tune, as the sign of its quarter has it."""
        out, end = [], self.tune.beats
        if first < 0:  # what the tune ends with
            out += self.as_it_is([replace(n, t=n.t - end) for n in self.tune.between(end + first, end)], rng)
        for q, (a, b) in enumerate(zip(self.quarters, self.quarters[1:])):
            sign, heat = self.sign("trumpet", pass_i, a), min(1.0, (1.45 - self.pull) * (0.55 + 0.15 * (pass_i % len(MIXES))))
            if sign == "t":
                out += self.as_it_is(self.tune.between(a, b), rng)
            elif sign in "krh":
                out += self.ragged(a, b, heat, rng, sign)
            elif sign == "b":
                out += self.riff(a, b, pass_i, "trumpet")
        if self.who(pass_i) == "the tune" and not self.goes_on:  # the others lead on from here
            out = [replace(n, d=min(n.d, self.stop + 2 - n.t)) if n.t < self.stop + 1 - EPS else n for n in out if n.t < self.stop + 1 - EPS or pass_i == 0 and n.t < 0]
        if self.who(pass_i) == "the last one":
            a, b = self.tag
            out = [replace(n, t=float(b), d=n.end - b) if a - EPS < n.t < b and n.end >= b + 1 else n for n in out]  # (what would have come before the beat)
            out = [replace(n, d=min(n.d, a - n.t)) if n.t < a else n for n in out if not a - EPS < n.t < b - EPS]
            out = self.ended(out, "trumpet")
        return in_line(out)

    def as_it_is(self, notes: list[breaks.Note], rng: random.Random) -> list[Note]:
        """The tune plain, as somebody plays it who likes it: long notes scooped into, quick ones two and two, and some that come after a long one a little
        before their beat."""
        out: list[Note] = []
        for n in notes:
            before = out[-1] if out else None
            joined = before is not None and abs(before.end - n.t) < 0.1
            t, d, bend = n.t, n.dur, 0.0
            if d >= 1.5 - EPS and t % 1 < EPS and joined and before.d >= 1 - EPS and rng.random() < 0.3:
                t, d = t - 0.5, d + 0.5
                out[-1] = replace(before, d=before.d - 0.5)
            if d >= 1 - EPS and rng.random() < (0.55 if not joined or d >= 2 else 0.2):
                bend = -rng.choice((1, 1, 2))
            slur = joined and before.d < 0.75 and t % 1 < EPS and before.m != n.midi and rng.random() < 0.8  # off the beat with the tongue, onto it without
            out.append(Note(t, d, n.midi, slur, 0.0 if slur else bend))
        return out

    def ragged(self, a: int, b: int, heat: float, rng: random.Random, sign: str) -> list[Note]:
        """The tune turned round, a bar at a time, and never the same way twice running. `sign` k: every note of it is still there; S: without what is quick."""
        out: list[Note] = []
        way, seen = None, ""
        for t0 in range(a, b, 4):
            its = [Note(n.t, n.dur, n.midi) for n in self.tune.between(t0, min(b, t0 + 4))]
            if not its:
                continue
            quick = sum(n.d < 1 - EPS for n in its) >= 5
            ways = {"plain": 1.3 - heat, "early": 1.0, "again": 0.8 + heat, "into": 0.9}
            if sign != "k":
                ways |= {"late": 0.9, "threes": 0.7 + heat, "thin": 1.8 if quick else 0.0, "break": 0.5 * heat if quick else 0.9 * heat}
            if sign == "S" and quick:  # (a slide has no time for all that)
                ways = {"thin": 2.0, "threes": 1.5, "break": 0.4}
            ways.pop(way, None)
            way = rng.choices(list(ways), list(ways.values()))[0]
            seen += way[0]
            new = self.turned(way, its, t0, out[-1] if out else None, rng)
            if new and out and out[-1].end > new[0].t:
                out[-1] = replace(out[-1], d=max(0.25, new[0].t - out[-1].t))
            out += new
        if sign == "h" and out:
            low = sum(n.m * n.d for n in out) / sum(n.d for n in out) < 64 and max(n.m for n in out) + 12 <= 82
            out = [replace(n, m=n.m + 12) for n in out] if low else [self.higher(n, rng) for n in out]  # the whole of it an octave up, if it lies low
        out = in_line(out)
        done = []
        for n, nxt in zip(out, [*out[1:], None]):
            room = (nxt.t if nxt else b) - n.end
            last = nxt is None or room >= 0.5 or n.d >= 2
            fall = rng.choice((3, 4, 5)) if last and n.d >= 1 and room > -EPS and rng.random() < 0.5 * heat and sign != "k" else 0
            scooped = n.d >= 1 - EPS and not n.slur and not n.bend and rng.random() < 0.3 + 0.4 * heat
            growl = 0.5 if sign == "h" and n.d >= 1.5 and rng.random() < 0.3 else 0.0
            done.append(replace(n, fall=fall, bend=-rng.choice((1, 2, 2, 3)) if scooped else n.bend, growl=growl))
        return done

    def turned(self, way: str, its: list[Note], t0: float, before: Note | None, rng: random.Random) -> list[Note]:
        """A bar of the tune in one of these ways."""
        slurs = lambda line: [replace(n, slur=i > 0 and line[i - 1].d < 0.75 and n.t % 1 < EPS and abs(line[i - 1].end - n.t) < EPS and line[i - 1].m != n.m)
                              for i, n in enumerate(line)]
        sounds = lambda t: next((n for n in reversed(its) if n.t < t + EPS), its[0]).m  # what the tune has by then
        if way == "early":  # what is on the beat comes before it, if there is room
            out = []
            for i, n in enumerate(its):
                last = out[-1] if out else before
                if n.d >= 1 - EPS and n.t % 1 < EPS and (last is None or last.t < n.t - 0.75) and (i or before) and n.t % 2 < EPS:
                    if out and out[-1].end > n.t - 0.5:
                        out[-1] = replace(out[-1], d=n.t - 0.5 - out[-1].t)
                    n = replace(n, t=n.t - 0.5, d=n.d + 0.5, lean=0.06)
                out.append(n)
            return slurs(out)
        if way == "late" and its[0].t < t0 + EPS and its[0].d >= 1 - EPS:  # everyone waits for the first one
            n = its[0]
            return slurs([replace(n, t=n.t + 0.5, d=n.d - 0.5, lean=0.08), *its[1:]])
        if way == "again":  # a long note is struck again
            out = []
            for n in its:
                if n.d >= 3 - EPS:
                    out += [replace(n, d=1.0), replace(n, t=n.t + 1, d=0.5), replace(n, t=n.t + 1.5, d=n.d - 1.5, lean=0.08)]
                elif n.d >= 2 - EPS:
                    out += [replace(n, d=0.5), replace(n, t=n.t + 0.5, d=n.d - 0.5, lean=0.06)]
                else:
                    out.append(n)
            return slurs(out)
        if way == "into":  # what is under or over a note goes before it
            out = []
            for n in its:
                last = out[-1] if out else before
                if n.d >= 1 - EPS and n.t % 1 < EPS and last is not None and last.t < n.t - 0.75 and last.m != n.m:
                    under = n.m - 1 if last.m < n.m else self.above(n.m, n.t)
                    if out and out[-1].end > n.t - 0.5:
                        out[-1] = replace(out[-1], d=n.t - 0.5 - out[-1].t)
                    if breaks.IDIOMS["Trumpet"].lo <= under <= breaks.IDIOMS["Trumpet"].hi:
                        out.append(Note(n.t - 0.5, 0.5, under))
                out.append(n)
            return slurs(out)
        if way == "threes":  # three, three and two
            when = ((0, 1.5), (1.5, 1.5), (3, 1)) if rng.random() < 0.6 else ((0, 0.5), (0.5, 1), (1.5, 1.5), (3, 0.5), (3.5, 0.5))
            return slurs([Note(t0 + t, d, sounds(t0 + t), lean=0.07 if t % 1 else 0.0) for t, d in when])
        if way == "thin":  # what is quick, with holes in it
            when = rng.choice((((0, 0.5), (0.5, 1), (1.5, 0.5), (2, 1), (3, 0.5), (3.5, 0.5)), ((0, 1), (1, 0.5), (1.5, 1), (2.5, 0.5), (3, 1)),
                               ((0.5, 0.5), (1, 0.5), (1.5, 1), (2.5, 0.5), (3, 0.5), (3.5, 0.5))))
            return slurs([Note(t0 + t, d, sounds(t0 + t), lean=0.06 if d >= 1 and t % 1 else 0.0) for t, d in when])
        if way == "break":  # its chord, broken, and back to it
            pcs, start = self.chord_at(t0), its[0].m
            up = [m for m in range(start - 9, start + 13) if m % 12 in pcs[:4] and 57 <= m <= 80]
            if len(up) >= 4:
                i = min(range(len(up)), key=lambda i: abs(up[i] - start))
                steps = rng.choice(((0, 1, 2, 1, 0, -1), (0, -1, 0, 1, 2, 1), (0, 1, 2, 3, 2, 1)))
                line = [up[max(0, min(len(up) - 1, i + s))] for s in steps]
                when = ((0, 1), (1, 0.5), (1.5, 0.5), (2, 0.5), (2.5, 0.5), (3, 1))
                return slurs([Note(t0 + t, d, m) for (t, d), m in zip(when, line)])
        return slurs(its)

    def above(self, m: int, t: float) -> int:
        scale = self.scales[int(math.floor(t + EPS)) % len(self.scales)]
        return next((x for x in range(m + 1, m + 13) if x % 12 in scale), m + 2)

    def higher(self, n: Note, rng: random.Random) -> Note:
        """A long note, on the chord's next one up, or the one after that."""
        if n.d < 1.5 - EPS or rng.random() < 0.3:
            return n
        up = [m for m in range(n.m + 3, 82) if m % 12 in self.chord_at(n.t + 0.5)[:4]]
        return replace(n, m=up[min(len(up) - 1, rng.choice((0, 0, 1)))], lean=0.05) if up else n

    def ended(self, line: list[Note], who: str) -> list[Note]:
        """How the last chorus ends: with the tune's last note and, when that is over, two strokes. A tune that goes on until then has its own end."""
        if self.goes_on:
            return line
        pcs, ref = self.chord_at(self.stop + 5), {"trumpet": 74, "clarinet": 81, "trombone": 55}[who]
        out = [replace(n, d=min(n.d, self.stop + 3 - n.t), fall=4 if n.end > self.stop + 2 else n.fall) for n in line if n.t < self.stop + 2]
        lo, hi = RANGE.get(who, (55, 81))
        m = near(pcs[:1] if who == "trombone" else pcs[:3], ref, lo, hi)
        return [*out, Note(self.stop + 5, 0.6, m, lean=0.1, short=True), Note(self.stop + 6, 0.6, m, lean=0.12, short=True)]

    # The clarinet

    def clarinet(self, pass_i: int, first: int, trumpet: list[Note], rng: random.Random) -> list[Note]:
        out, kinds, end = [], {}, self.tune.beats
        for bar in range(first // 4, self.tune.bars):
            t0, sign = 4 * bar, self.sign("clarinet", pass_i, 4 * bar)
            if sign in "ow":
                kinds[bar] = self.room(trumpet, bar, kinds, rng, sign)
            elif sign == "f":
                holds = not any(t0 + 1 < n.t < t0 + 4 - EPS for n in trumpet)
                kinds[bar] = "fill" if holds and kinds.get(bar - 1) != "fill" else "." if holds or kinds.get(bar - 1, ".") != "." else rng.choice(("long", "long", "close"))
            elif sign == "S" and (bar - self.quarters[0] // 4) % 4 == 0 or sign == "S" and bar not in kinds:
                level = 0 if self.quarter(t0) == 0 else 1 + (self.who(pass_i) == "stop-time" or self.quarter(t0 + 16) > 1)
                for i, word in enumerate(rng.choice(SOLOS[min(2, level)]).split()):
                    kinds[bar + i] = word
        kinds = {bar: word for bar, word in kinds.items() if bar < self.tune.bars and self.sign("clarinet", pass_i, 4 * bar) in "owfS"}
        if self.who(pass_i) == "the tune":  # and the two bars that lead into its solo
            for i in (2, 1):
                kinds[self.tune.bars - i] = "." if self.goes_on else ("open", "run")[2 - i]
        if self.who(pass_i) == "the last one":
            for bar in range(int(self.tag[0]) // 4, int(self.tag[1]) // 4):
                kinds[bar] = "."
        solo = lambda bar: self.sign("clarinet", pass_i, 4 * bar) == "S"

        def middle(bar: int) -> float:
            if solo(bar):  # from its low notes up
                return 66 + 14 * min(1.0, 4 * bar / max(1, self.quarters[2]))
            its = [n.m for n in trumpet if 4 * bar - 2 < n.t < 4 * bar + 5]
            wild = self.sign("clarinet", pass_i, 4 * bar) == "w"
            return min(86.0, max(74.0, (sum(its) / len(its) if its else 68) + 11 + 2 * wild))
        out = self.weave(kinds, middle, trumpet, rng)
        for q, (a, b) in enumerate(zip(self.quarters, self.quarters[1:])):
            if self.sign("clarinet", pass_i, a) == "b":
                out += self.riff(a, b, pass_i, "clarinet")
        if self.who(pass_i) == "the last one":
            out = self.ended(sorted(out, key=lambda n: n.t), "clarinet")
        return in_line(out)

    def room(self, trumpet: list[Note], bar: int, kinds: dict[int, str], rng: random.Random, sign: str) -> str:
        """What the clarinet does in a bar, as the trumpet leaves room: runs where that holds a note, a long note where that runs. And it breathes."""
        many = sum(4 * bar - EPS <= n.t < 4 * bar + 4 - EPS for n in trumpet)
        busy = 0
        while kinds.get(bar - 1 - busy) in ("run", "open"):
            busy += 1
        if busy >= (4 if sign == "w" else 3):
            return "close"
        begins = kinds.get(bar - 1, ".") in (".", "close", "long", "fill")
        go = "open" if begins and rng.random() < 0.6 else "run"
        if many >= 6:
            return rng.choices(("long", go, "."), (0.45, 0.5, 0.05) if sign == "w" else (0.55, 0.35, 0.1))[0]
        return rng.choices((go, "long", "close"), (0.8, 0.12, 0.08) if many <= 3 else (0.6, 0.28, 0.12))[0]

    def weave(self, kinds: dict[int, str], middle, against: list[Note], rng: random.Random) -> list[Note]:
        """A line through these bars, a kind of cell to each: chosen for how each goes on from the one before, for where the line should be by then, for not
        having been heard just now, and for keeping out of the way of whoever has the tune. A search that keeps the best dozen ways through."""
        lo, hi = RANGE["clarinet"]
        ways = [(0.0, None, tuple(self.heard), [])]  # (cost, the last note, the cells so far, the line)
        for bar in sorted(kinds):
            word, t0 = kinds[bar], 4 * bar
            if word == ".":
                ways = [(c, None, used, line) for c, _, used, line in ways]
                continue
            whole = self.chord_at(t0) == self.chord_at(t0 + 2)
            halves = {"open": ("half open", "half"), "close": ("half", "half close"), "long": ("half long", "half long"), "fill": ("half rest", "half")}
            for at, kind in [(0, word)] if whole else zip((0, 2), halves.get(word, ("half", "half"))):
                pcs, found = self.chord_at(t0 + at), []
                theirs = [n for n in against if n.t < t0 + at + 4 and n.end > t0 + at]
                for cell in CELLS[family(pcs)][kind]:
                    luck = rng.random() * 1.8
                    for base in range(pcs[0] + 36, hi, 12):
                        ms = [base + x for _, _, x, _ in cell.notes]
                        if ms and (min(ms) < lo or max(ms) > hi):
                            continue
                        off = max(0.0, abs(sum(ms) / len(ms) - middle(bar)) / 4 - 0.6) if ms else 0.0
                        way = 0.0
                        for (t, d, *_), m in zip(cell.notes, ms):
                            there = next((n.m for n in theirs if n.t <= t0 + at + t + 0.1 < n.end), None)
                            if there is not None and m - there < 3:
                                way += min(d, 2) * (0.9 if m < there else 0.5 if m == there else 1.2)
                        for cost, prev, used, line in ways:
                            c = cost + luck + off + way + 2.6 * (cell.text in used[-7:]) + 0.8 * (cell.text in used[-20:])
                            if prev is not None and ms:
                                step = abs(ms[0] - prev)
                                c += (1.4 if step == 0 else 0 if step < 3 else 0.4 if step < 6 else 1.2 if step < 8 else step / 3) * (0.3 if "open" in kind else 1)
                            found.append((c, ms, cell, used, line))
                if not found:
                    continue
                found.sort(key=lambda x: x[0])
                ways = [(c, None if "close" in kind or not ms else ms[-1], (*used, cell.text),
                         line + [(t0 + at + t, d, m, three) for (t, d, _, three), m in zip(cell.notes, ms)]) for c, ms, cell, used, line in found[:12]]
        best = min(ways, key=lambda w: w[0])
        self.heard = list(best[2][-24:])
        return self.fingered(best[3], rng)

    def fingered(self, line: list[tuple], rng: random.Random) -> list[Note]:
        """The clarinet's tongue and its fingers: most notes are slurred; a long one is come up to, sometimes from far below."""
        out: list[Note] = []
        for t, d, m, three in line:
            joined = bool(out) and abs(out[-1].end - t) < EPS
            slur = joined and out[-1].m != m and rng.random() < (0.95 if t % 1 < EPS else 0.85 if three else 0.6)
            bend = slide = 0.0
            if not slur and (d >= 1 - EPS or not joined) and rng.random() < 0.6:
                bend = -rng.choice((1, 2, 2))
                if d >= 2 and rng.random() < 0.4:
                    bend, slide = -rng.choice((4, 5, 7)), 0.7
            out.append(Note(t, d, m, slur, bend, slide, three=three))
        return out

    def riff(self, a: int, b: int, pass_i: int, who: str) -> list[Note]:
        """What the trumpet and the clarinet have together behind a solo: one rhythm for a quarter of the tune, on whatever chord there is."""
        rng = random.Random(f"{self.seed} riff {pass_i} {a}")
        rhythm, out, ref = rng.choice(RIFFS), [], 64
        lo, hi = 57, 71
        for t0 in range(a, b, 8):
            for t, d in rhythm:
                if t0 + t >= b - 4:  # the last bar is left to whoever has the solo
                    break
                pcs = self.chord_at(t0 + t + min(0.5, d / 2))
                ref = near(pcs[1:4], 0.5 * (ref + 64), lo, hi)
                m = ref if who == "trumpet" else next((x for x in range(ref + 3, ref + 13) if x % 12 in pcs[:4]), ref + 12)
                out.append(Note(t0 + t, d, m, lean=-0.14, short=d < 0.6))
        return out

    # The trombone

    def trombone(self, pass_i: int, first: int, trumpet: list[Note], rng: random.Random) -> list[Note]:
        out: list[Note] = []
        until, last = float(first), 53  # when its last note is over; and that
        for bar in range(first // 4, self.tune.bars):
            t0 = 4 * bar
            sign = self.sign("trombone", pass_i, t0)
            if sign == "S":
                if t0 in self.quarters:
                    out += self.told(t0, self.quarters[self.quarter(t0) + 1], rng)
                until, last = t0 + 4, 53
                continue
            if sign == "." or self.silent(pass_i, t0 + 1.5) or self.silent(pass_i, t0):
                until = max(until, t0)
                if sign == "." and self.quarter(t0 + 4) != self.quarter(t0) and t0 + 4 < self.tune.beats and self.sign("trombone", pass_i, t0 + 4) in "SgG":
                    goal = near(self.chord_at(t0 + 4)[:3], 53, 46, 60)  # here it comes
                    out.append(Note(t0 + 3, 2.4, goal, bend=-5, slide=0.95, lean=0.1))
                    until, last = t0 + 5.5, goal
                continue
            new = self.tailgate(t0, sign, trumpet, until, last, pass_i, rng)
            if new:
                out += new
                until, last = new[-1].end, new[-1].m
        if self.who(pass_i) == "the tune":
            out = [replace(n, d=min(n.d, self.stop + 1 - n.t)) for n in out if n.t < self.stop + EPS]
        if self.who(pass_i) == "the last one":
            a, b = self.tag
            out = [replace(n, d=min(n.d, a - n.t)) if n.t < a else n for n in out if not a - EPS < n.t < b - 1.5]
            if a < b:
                goal = near(self.chord_at(b)[:3], 55, 46, 62)
                out.append(Note(b - 1, 2.6, goal, bend=-5, slide=0.95, lean=0.12))
                out = [n for n in out if not b - 1 + EPS < n.t < b + 1.5]
            out = self.ended(sorted(out, key=lambda n: n.t), "trombone")
        return in_line(out)

    def tailgate(self, t0: float, sign: str, trumpet: list[Note], until: float, last: int, pass_i: int, rng: random.Random) -> list[Note]:
        """A bar of the trombone's, from where its last note is over: roots and fifths and thirds under the tune; an answer, where the trumpet holds a note or has
        none; and on the fourth beat, often, a slide into the next chord that arrives with it."""
        lo, hi = RANGE["trombone"]
        now, half, nxt = self.chord_at(t0), self.chord_at(t0 + 2), self.chord_at(t0 + 4)
        under = lambda a, b: min((n.m for n in trumpet if n.t < b and n.end > a), default=hi + 4) - 4
        tone = lambda pcs, ref, a, b: near(pcs[:3], ref, lo + 2, max(lo + 13, min(hi - 3, under(a, b))))
        onsets = [n.t - t0 for n in trumpet if t0 - EPS <= n.t < t0 + 4 - EPS]
        room = not any(1 < x < 3.75 for x in onsets)
        ahead = t0 + 4 < self.tune.beats and not self.silent(pass_i, t0 + 4) and self.sign("trombone", pass_i, t0 + 4) in "gGl" and t0 + 4 != 0
        slides = ahead and rng.random() < ({"l": 0.25, "g": 0.5, "G": 0.8}[sign] + 0.2 * (nxt != half)) * (0.5 if self.slid == t0 else 1.0)
        out: list[Note] = []
        free = max(0.0, until - t0)  # from which beat of the bar on
        wander = 54 + 5 * math.sin(t0 / 11) + (2 if sign == "G" else 0)
        ref = 0.6 * last + 0.4 * wander
        if sign != "l" and room and free < 2.1 and rng.random() < 0.8:
            when = rng.choice(ANSWERS)
            if free < EPS and when[0][0] > 1:
                out.append(Note(t0, 1.0, tone(now, ref, t0, t0 + 1)))
            up = rng.choice((1, 1, -1))
            m = out[-1].m if out else round(ref)
            for t, d in when:
                if t < free - EPS or slides and t >= 3 - EPS:
                    continue
                pcs, top = (now if t < 2 else half), min(hi, under(t0 + t, t0 + t + d))
                tones = [x for x in range(lo, max(lo + 13, top) + 1) if x % 12 in pcs[:4]]
                there = [x for x in tones if (x > m if up > 0 else x < m)] or tones
                m = min(there, key=lambda x: abs(x - m))
                out.append(Note(t0 + t, d, m, lean=0.05, bend=-2 if d >= 0.9 and rng.random() < 0.4 else 0))
        elif sign != "l" and nxt != now and free < EPS and rng.random() < 0.3:  # marching up to it
            goal = tone(nxt, ref, t0 + 4, t0 + 5)
            way = -1 if goal > last else 1
            line = [tone(now, goal + 5 * way, t0, t0 + 1), tone(now, goal + 4 * way, t0 + 1, t0 + 2), tone(half, goal + 3 * way, t0 + 2, t0 + 3)]
            out += [Note(t0 + i, 0.9, m, short=True, lean=0.04) for i, m in enumerate(line) if t0 + i >= until - EPS]
            slides = slides or ahead
        else:
            whole = now == half and (sign == "l" or len(onsets) >= 5 or rng.random() < 0.35)
            if free < EPS:
                m = tone(now, ref, t0, t0 + 2)
                out.append(Note(t0, 2.8 if whole else 1.8, m, bend=-rng.choice((1, 2)) if rng.random() < 0.35 else 0))
                last = m
            if not whole or free > EPS:
                start = max(2.0, math.ceil(free))
                if start < 3 - EPS or not slides and start < 4 - EPS:
                    out.append(Note(t0 + start, 0.9 if slides else 3.8 - start, tone(half, last + rng.choice((-5, -4, 3, 5)), t0 + start, t0 + start + 1)))
        if slides:
            goal = tone(nxt, (out[-1].m if out else ref) + rng.choice((-2, 2, 4)), t0 + 4, t0 + 5.5)
            far = max(-rng.choice((3, 4, 5, 5)) - (sign == "G"), lo - 3 - goal)
            hold = rng.choice((0.9, 1.4, 1.8, 2.8) if sign != "l" else (2.8, 3.5))
            self.slid = t0 + 4
            out = [replace(n, d=min(n.d, t0 + 3 - n.t)) for n in out if n.t < t0 + 3 - EPS]
            out.append(Note(t0 + 3, 1 + hold, goal, bend=far, slide=0.95, lean=0.06 + 0.05 * (sign == "G"), growl=0.4 if sign == "G" and rng.random() < 0.25 else 0))
        return out

    def told(self, a: int, b: int, rng: random.Random) -> list[Note]:
        """The trombone's solo: the tune, low, without what is quick in it, and with a slide wherever there is time for one."""
        lo, hi = RANGE["trombone"]
        its = self.ragged(a, b, 0.75, rng, "S")
        if not its:
            return []
        mean = sum(n.m * n.d for n in its) / sum(n.d for n in its)
        down, out = 12 * round((mean - 56) / 12), []
        for n in its:
            m = n.m - down
            while m > hi:
                m -= 12
            while m < lo:
                m += 12
            joined = bool(out) and abs(out[-1].end - n.t) < EPS
            if n.d >= 1 - EPS and rng.random() < 0.65:
                n = replace(n, slur=False, bend=-rng.choice((2, 3, 4)), slide=rng.choice((0.3, 0.4, 0.6)), growl=0.45 if rng.random() < 0.2 else 0)
            elif joined and n.d < 0.75 and out[-1].m != m and rng.random() < 0.4:
                n = replace(n, slur=True)
            out.append(replace(n, m=m, fall=0 if n.fall and rng.random() < 0.5 else n.fall))
        return out

    slid = None  # the beat that its last slide led to

    # The banjo, the tuba

    def put(self, pass_i: int, part: str, t: float, *what) -> None:
        eighth = math.floor(2 * t + EPS)
        self.rest[pass_i][part][eighth].append((t - eighth / 2, *what))

    def banjo_in(self, pass_i: int, bar: int, rng: random.Random) -> None:
        """A bar of the banjo's: (how hard, how much of a beat it sounds, up, another way to hold the chord)."""
        t0, sign, loud = 4 * bar, self.sign("banjo", pass_i, 4 * bar), self.loud(pass_i, 4 * bar)
        loud = (0.55 + 0.45 * loud) * (0.86 if sign == "s" else 1.0)
        ends = (bar + 1) % 4 == 0
        for x in (y / 2 for y in range(8)):
            t = t0 + x
            if self.silent(pass_i, t):
                continue
            struck = self.struck(pass_i, t)
            if struck or self.who(pass_i) == "the last one" and self.last_word(t):
                self.put(pass_i, "banjo", t, loud * 1.1, 0.5, False, False)
            elif struck is None and x % 1 == 0:
                hard = (0.94, 1.0, 0.9, 1.03)[int(x)] * rng.uniform(0.95, 1.04)
                self.put(pass_i, "banjo", t, loud * hard, rng.uniform(0.62, 0.74) if x % 2 else rng.uniform(0.78, 0.9), False, x == 2 and rng.random() < 0.4)
                if ends and x == 3 and sign == "4" and rng.random() < 0.35:
                    self.put(pass_i, "banjo", t + 0.5, 0.6 * loud, 0.3, True, False)
                elif x in (1, 2) and sign == "4" and ends and rng.random() < 0.2:  # a beat of three
                    for i in (1, 2):
                        self.put(pass_i, "banjo", t + i / 3, 0.62 * loud, 0.25, i == 1, False)

    def tuba_in(self, pass_i: int, bar: int, rng: random.Random) -> None:
        """A bar of the tuba's: (the note, beats, how hard)."""
        t0, sign, lo, hi = 4 * bar, self.sign("tuba", pass_i, 4 * bar), 28, 48
        loud, last = 0.62 + 0.38 * self.loud(pass_i, t0), self.blew if bar > (-2 * self.intro if pass_i == 0 else 0) else 36
        now, half, nxt = self.chord_at(t0), self.chord_at(t0 + 2), self.chord_at(t0 + 4)
        root = near(now[:1], last if abs(last - 38) < 8 else 38, lo, hi)
        fifth = near([now[2] if len(now) > 2 else now[0] + 7], root - 4, lo, hi)
        there = near(half[:1], root, lo, hi) if half != now else fifth
        goal = near(nxt[:1], there if abs(there - 38) < 8 else 38, lo, hi)
        if self.who(pass_i) == "the last one" and self.last_word(t0 + 1):
            line = [(x, near(now[:1], 36, lo, hi), 0.45, 1.15) for x in (1, 2)]
        elif self.struck(pass_i, t0) is not None or self.silent(pass_i, t0 + 0.5):
            line = [(t - t0, root, 0.5, 1.05) for t in (t0 + x / 2 for x in range(8)) if self.struck(pass_i, t) or not self.silent(pass_i, t) and t == t0]
        elif sign == "4":
            third = near([now[1]], root + 3, lo, hi)
            step = goal + rng.choice((-1, 1, 2 if nxt[0] % 12 != half[0] % 12 else 1))
            line = [(0, root, 0.78, 1.0), (1, third if rng.random() < 0.6 else root, 0.7, 0.8), (2, there, 0.78, 0.94), (3, step if lo <= step <= hi else there, 0.72, 0.84)]
        else:
            line = [(0, root, 0.95, 1.0), (2, there, 0.85, 0.88)]
            roll = rng.random()
            if nxt[0] != half[0] and roll < 0.55:  # a step or two into another chord
                way = 1 if goal > there else -1
                scale = self.scales[int(t0 + 3) % len(self.scales)]
                line.append((3, next((m for m in range(goal - way, goal - 4 * way, -way) if m % 12 in scale and m != there and lo <= m <= hi), goal), 0.75, 0.8))
            elif (bar + 1) % 8 == 0 and roll < 0.7:
                line = [(0, root, 0.9, 1.0)]  # it needs some air, too
            elif (bar + 1) % 4 == 0 and roll < 0.4:
                line += [(3, there, 0.45, 0.75), (3.5, near([now[1]], there, lo, hi), 0.4, 0.75)]
        for t, m, d, hard in line:
            if self.silent(pass_i, t0 + t):
                continue
            self.put(pass_i, "tuba", t0 + t, m, d, loud * hard * rng.uniform(0.96, 1.03))
            self.blew = m

    blew = 36  # the tuba's last note

    # The drums

    def drums_in(self, pass_i: int, bar: int, trumpet: list[Note], rng: random.Random) -> None:
        """A bar of the drummer's, whose ears are on the trumpet: (what, how hard, how long, Hz, one of three)."""
        t0, who, sign = 4 * bar, self.who(pass_i), self.sign("drums", pass_i, 4 * bar)
        loud = 0.35 + 0.65 * self.loud(pass_i, t0)

        def hit(x: float, what, v: float, seconds: float = 0.0) -> None:
            name, hz = (what, 0.0) if isinstance(what, str) else ("kick", TOMS[what])
            self.put(pass_i, "drums", t0 + x, name, loud * v * rng.uniform(0.93, 1.05), seconds, hz, abs(x % 0.5) > 0.05)

        def fill(those, soft: float = 1.0) -> None:
            for x, what, v, *long in those:
                hit(x, what, soft * v, *long)

        a, b = self.tag
        if who == "the last one" and a - EPS < t0 < b - EPS:  # the drums alone
            if t0 == b - 4:
                fill(ROLL_OFF, 1.05)
            else:
                order = random.Random(f"{self.seed} tag {pass_i}").sample(TAG, len(TAG))
                fill(order[(t0 - int(a)) // 4 % len(TAG)], 0.95 + 0.05 * (t0 - a) / 4)
            return
        if who == "the last one" and not self.goes_on and t0 >= self.stop - EPS:
            if t0 < self.stop + 4:
                fill(((0, "crash", 0.9), (0, "boom", 1.0), (0, "roll", 0.8, 2.8)))
            else:
                for x in (1, 2):
                    fill(((x, "choke", 1.0), (x, "boom", 1.0), (x, "snare", 0.7)))
            return
        if self.silent(pass_i, t0 + 0.5) and who != "stop-time":  # someone has this alone; and then they all come back
            if t0 >= self.stop and who == "the tune" or t0 >= self.quarters[2] - 8 and who == "solos":
                if t0 % 8 == self.stop % 8:
                    fill(((0, "choke", 0.8), (0, "boom", 0.8)))
                else:
                    fill(((2, "roll", 0.5, 1.9),))
            return
        ends, last = (bar + 1) % 4 == 0, t0 + 4 in self.quarters
        if sign == "1" and self.struck(pass_i, t0) is not None:
            for x in (0, 1.5):
                if self.struck(pass_i, t0 + x):
                    fill(((x, "choke", 0.85), (x, "boom", 0.85), (x, "snare", 0.4)))
            return
        filled = rng.choice(LARGE) if last or bar == -1 else rng.choice(SMALL) if ends and rng.random() < 0.75 or rng.random() < 0.08 else ()
        until = min((x for x, *_ in filled), default=4)
        self.foot(hit, sign, bar, until, rng)
        its = [x for x in BLOCKS if x != self.tapped]
        if sign == "p" or sign == "f":
            self.rolls(hit, sign, bar, until, rng)
        elif sign in "wr":
            self.tapped = rng.choice(its)
            what = "block" if sign == "w" else "rim"
            for i, x in enumerate(self.tapped):
                if x != "." and i / 2 < until - EPS:
                    hit(i / 2, what, int(x) / 10 * (0.8 if sign == "w" else 0.85))
            if bar % 2 and until > 3:
                hit(3, "roll", 0.42, 0.9)
        elif sign == "c":
            for x in (1, 3):
                if x < until - EPS:
                    hit(x, "choke", 0.5 if x == 1 else 0.56)
            for x in rng.choice(((0.5, 2.5), (2.5,), (0, 2, 3.5), (0, 2.5))):
                if x < until - EPS:
                    hit(x, "snare", 0.16)
        if self.sign("drums", pass_i, t0) == "f" and t0 in self.quarters:
            hit(0, "crash", 0.75)
        for n in trumpet:  # what the trumpet leans on before the beat
            x = n.t - t0
            if 0 <= x < until - EPS and abs(x % 1 - 0.5) < 0.1 and n.d >= 1.4 and rng.random() < {"p": 0.3, "f": 0.6}.get(sign, 0.15):
                hit(x, "choke" if sign == "f" and rng.random() < 0.6 else "snare", 0.55)
        fill(filled, 0.85 if sign == "p" else 1.0)

    tapped = rolled = ""  # what the drummer's hands had in the bar before

    def foot(self, hit, sign: str, bar: int, until: float, rng: random.Random) -> None:
        """The big drum: on one and three, or on all four, softly; and hard on the last beat of every second bar, the big four."""
        four = sign in "pf"
        for x in range(4):
            big = x == 3 and bar % 2 == 1 and sign != "c"
            if x < until - EPS and (four or x % 2 == 0 or big):
                hit(x, "boom", 0.78 if big else (0.5, 0.26, 0.44, 0.26)[x] * (1.2 if sign == "f" else 1.0))

    def rolls(self, hit, sign: str, bar: int, until: float, rng: random.Random) -> None:
        """The snare drum: a tap on one and three, and on two and four a roll that goes on into the next beat. Not always so."""
        hard = 1.25 if sign == "f" else 1.0
        ways = {"both": 5, "one": 2, "taps": 2, "over": 1.2, "lean": 2, "drag": 1.6, "back": 3 if sign == "f" else 0.6}
        ways.pop(self.rolled, None)  # not the same bar twice
        way = self.rolled = rng.choices(list(ways), list(ways.values()))[0]
        its = {"both": [(0, 0.24), (1, 0.46, 1.1), (2, 0.26), (3, 0.5, 1.05)], "one": [(0, 0.26), (1, 0.48, 1.1), (2, 0.24), (2.5, 0.18), (3, 0.4), (3.5, 0.22)],
               "taps": [(0, 0.26), (0.5, 0.16), (1, 0.42), (2, 0.24), (2.5, 0.18), (3, 0.5, 1.05)], "over": [(0, 0.26), (1, 0.5, 1.95), (3, 0.42), (3.5, 0.2)],
               "lean": [(0, 0.26), (1, 0.5, 1.1), (2, 0.22), (3, 0.42, 0.55), (3.5, 0.26)], "drag": [(0, 0.2), (0.5, 0.14), (1, 0.46, 1.1), (2.5, 0.2), (3, 0.5, 1.05)],
               "back": [(0.5, 0.16), (1, 0.62), (1.5, 0.18), (2, 0.24, 0.9), (3, 0.64), (3.5, 0.2)]}[way]
        for x, v, *long in its:
            if x < until - EPS:
                if long:
                    hit(x, "roll", hard * v, min(long[0], until - x))
                else:
                    hit(x, "snare", hard * v)


# The parts as the conductor asks for them (BAND_CHORDS, BAND_BASS and BAND_DRUMS)

def beat_s(c) -> float:
    """A beat of the tune, s."""
    return 4 * c.step_s() / c.laid_in()


def off_beat(c, k: int) -> float:
    """How late the swing makes a half beat of the tune: this step's own way if the tune is laid in two, else as much as that would be."""
    return c.swung(k)


def four_to_the_bar(c, t: float, k: int) -> None:
    """The banjo: a stroke down on every beat, over all four strings."""
    if not c.pcs:
        return
    per, where = 4 // c.laid_in(), c.place_in_tune(k)
    if isinstance(c.band, Ensemble):
        its = c.band.strokes("banjo", *where)
    else:
        its = [(0.0, 1.0 if k // per % 2 else 0.92, 0.75, False, False)] if k % per == 0 and not (c.band and c.band.silent(*where)) else []
    beat, level = beat_s(c), 0.11 * c.trim_of("pad") * c.pattern_gain("chords")
    for later, hard, long, up, elsewhere in its:
        if c.shaped_for != c.pcs or elsewhere:
            c.shape, c.shaped_for = closed(tuple(c.pcs), c.shape if c.shape and len(c.shape) == 4 else None, elsewhere), c.pcs
        at = t + later * beat + (off_beat(c, k) if abs(later) < EPS and k % per else 0.0)
        its_own, gap, notes = c.luck("level", "banjo"), 0.0055, c.shape[::-1] if up else c.shape
        at += (PLAYERS["banjo"].on + its_own.triangular(-2, 2) * PLAYERS["banjo"].wavers) / 1000 - 1.5 * gap  # the middle of the stroke is on the beat
        c.written = long * per
        for i, m in enumerate(notes[1:] if up else notes):
            play(c, "pad", max(0.0, at + i * gap), max(0.05, long * beat), m, level * hard * (0.88, 0.94, 1.0, 1.0)[i if not up else i + 1], None, 0.4)
        c.emit(max(0.0, at), "stab", v=round(min(1.0, 0.8 * hard), 2))


def tuba(c, k0: int, root: int) -> None:
    """The bass line, in two."""
    per, ours = 4 // c.laid_in(), isinstance(c.band, Ensemble)
    for k in range(k0, c.steps_in_bar()):
        where = c.place_in_tune(k)
        if ours:
            for later, m, long, hard in c.band.strokes("tuba", *where):
                its = PLAYERS["tuba"]
                late = (its.on if k % per == 0 else its.off) + c.luck("level", "tuba").triangular(-2, 2) * its.wavers
                c.bass_plan[k] = (m, long * per, hard, Play(where[1], long, m, hard, quick=its.tongue, late=late / 1000, breath=Breath(min(1.0, 0.1 + 0.6 * hard))))
        elif k % per == 0 and not (c.band and c.band.silent(*where)):
            beat, pcs = k // per % c.metre(), c.chord_in_bar(k)
            if beat % 2 == 0 and not (c.metre() % 2 and beat == c.metre() - 1):
                low = near(pcs[:1], 38, 28, 48)
                m = low if beat == 0 else near([pcs[2] if len(pcs) > 2 else pcs[0] + 7], low - 4, 28, 48)
                c.bass_plan[k] = (m, 0.9 * per, 1.0 if beat == 0 else 0.88)


def kit(c, t: float, k: int) -> None:
    """The drums: what the band has for this step; without one, press rolls on two and four, or in three on two and three."""
    beat, per = beat_s(c), 4 // c.laid_in()
    if isinstance(c.band, Ensemble):
        for later, what, v, long, hz, three in c.band.strokes("drums", *c.place_in_tune(k)):
            at = t + later * beat + (off_beat(c, k) if not three else 0.0)
            c.strike(at, k, what, v, hz, seconds=long * beat)
        return
    if k % per or c.band and c.band.silent(*c.place_in_tune(k)):
        return
    x, dice = k // per % c.metre(), c.luck("level", "snare")
    leans = x in breaks.strong_beats(c.metre())
    c.strike(t, k, "boom", 0.5 if x == 0 else 0.44 if leans else 0.3 if x == 3 and c.metre() == 4 else 0.26)
    if leans:
        c.strike(t, k, "snare", 0.25 * dice.uniform(0.9, 1.1))
    else:
        c.strike(t, k, "roll", 0.48 * dice.uniform(0.9, 1.05), seconds=1.05 * beat)


PRESET = ("The tune in two", "New Orleans", "New Orleans band", {})
add(Genre(NAME, "a trumpet, a clarinet and a trombone, all at once, over a banjo, a tuba and drums", arrange, Ensemble, PRESET))
