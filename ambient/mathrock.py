"""Math rock: a tune in bars that it was never counted in, for two clean electric guitars, a bass and drums (ambient/genres.py).

The metre is what this genre is about, so a tune that nobody has chosen one for does not keep its own. It loses a little of what it is counted in, or gets
some more (`bars`): a reel an eighth from every bar, a song that goes in quarters a beat from every other one, a waltz two beats more.

A guitar has the tune, and taps it: each of its notes rings, and under it the other hand hammers two notes of the chord in the sixteenths that are left
until the next one (`TwoGuitars.tapped`). The second guitar stands across the stage. It holds a chord and picks figures out of it (`shape`), and where the tune is
only picked, those fill its gaps, so that neither of them has the run that is heard. The drums are played like a third one: what the tune leans on in a
bar (`leans_on`) is where the kick is, and the bass with it, and between the strokes that count there are others that are hardly heard.

Three times through are a piece (`MIXES`): the tune, clean, up to a stop; the tune in pieces, with a straight beat laid across the odd bars which
comes out right in the end, then everybody on the same notes and one guitar alone by turns, then hardly anybody, and a climb; and the tune loud, for as long
as that lasts.
"""

import itertools
import random
from collections import defaultdict
from dataclasses import replace
from functools import lru_cache
from typing import NamedTuple

from . import breaks, harmony, music
from .genres import EPS, Amp, Band, Desk, Genre, Play, add, divided, play, struck, written_once
from .tunes import Tune

NAME = "math rock"
SLOWEST, FASTEST = 126, 150  # beats a minute: a hand taps four notes in each, and under the one they would be single notes


# The tune, its bars and its chords

def bars(t: Tune, metre: int | None = None) -> tuple[float, ...]:
    """How long each bar of a tune is to be. A tune in four goes in seven and one in three in five, unless somebody has chosen; in seven a tune loses, or gets,
    a piece of what it goes in. Most of what runs in eighths falls between the beats: each of its bars is an eighth shorter than four, 7/8. What goes in quarters
    does not: every other bar is a beat shorter. And a bar that lasts more than two seconds as it is has room for all seven."""
    metre = metre or {3: 5, 4: 7}.get(t.metre, t.metre)
    if metre != 7 or t.metre not in (3, 4):
        return (metre,)
    if 60 * t.metre / ((50 + 100 * t.tempo) * t.k) > 2:
        return (7,)
    its = t.melody.melody
    return (3.5, 3.5) if sum(EPS < n.t % 1 < 1 - EPS for n in its) > len(its) / 8 else (4, 3)


def measures(m: breaks.Tune) -> list[tuple[float, float]]:
    """The tune's own bars: the beat that each begins on, and its beats. A bar of seven can have two of them."""
    cycle, out, at = m.cycle or (m.bar,), [], 0.0
    while at < m.beats - EPS:
        out.append((at, cycle[len(out) % len(cycle)]))
        at += out[-1][1]
    return out


KINDS = {"maj7": (0, 4, 7, 11), "maj": (0, 4, 7), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10), "min": (0, 3, 7), "dim": (0, 3, 6), "m7♭5": (0, 3, 6, 10)}  # semitones over the root


def goes_with(there: dict[int, float], chord: set[int], scale: list[int]) -> float:
    """How well a chord does under what a tune has there (semitone above the key -> for how long): 1, if it is all in the chord. Worst is what stands a half
    step over a note of it, and the root over a major seventh is that too."""
    def one(x: int) -> float:
        over, under = (x - 1) % 12 in chord, (x + 1) % 12 in chord
        if x in chord:
            return -0.6 if over else 1
        return -1.2 if over else -0.8 if under and x not in scale else 0.4
    return sum(w * one(x) for x, w in there.items()) / (sum(there.values()) or 1)


def chart(t: Tune) -> list[dict]:
    """The tune's chords, where they are, with sevenths: a major seventh where the tune does not sit on the root, and a minor one on a minor chord. A dominant of
    another chord than the first is a minor seventh too, unless the tune has its third; so is that of a minor key, but it leads home as it was. And when the tune comes back to
    something, in its second and in its last quarter, what stood on the first chord for two bars or more stands on others that have the same notes, and
    falls home at the end of the line."""
    slots, m, out = music.preset_slots(t.scale), t.melody, []
    minor, own = 3 in slots and 4 not in slots, m.beats / len(measures(m))
    lines, begins = [b * m.bar for b in divided(m, 4)], [a for a, _ in measures(m)]
    spans, at = [], 0.0  # [from, to, root above the key, "maj", "min" or "dim", whether it is written with a seventh]
    for e in t.loop:
        item = harmony.chord_of(e)
        pcs = harmony.build("C", slots, item, 3, True, random.Random(0))
        over = {(p - pcs[0]) % 12 for p in pcs}
        its = [harmony.item_slot(slots, item), "maj" if 3 not in over else "min" if 6 not in over else "dim", 10 in over]
        if spans and spans[-1][2:] == its:
            spans[-1][1] = at + e["beats"] * t.k
        else:
            spans.append([at, at + e["beats"] * t.k, *its])
        at += e["beats"] * t.k
    last = None
    for a, b, root, quality, seventh in spans:
        line = lambda x: max(y for y in lines if y < x + EPS)
        cut = [x for x in begins if a + EPS < x < b - EPS and sum(line(x) - EPS < y < x - EPS for y in begins) % 2 == 0]  # in twos, from where its quarter begins
        for c, d in zip([a, *cut], [*cut, b]):
            q = lines.index(line(c))
            there: dict[int, float] = defaultdict(float)
            for n in m.melody:
                if n.t > c - EPS and n.t < d - EPS:
                    there[(n.midi - m.key) % 12] += (min(n.end, d) - n.t) * (1.5 if n.dur > 1 - EPS else 1)
            again = q % 2 == 1 and d - c > 1.5 * own and d < lines[q + 1] - 2 * own + EPS
            if quality == "dim":
                ways = [(root, "m7♭5" if seventh else "dim")]
            elif quality == "min":
                ways = [(8, "maj7"), (3, "maj7")] if again and minor and root == 0 else [(5, "maj7")] if again and not minor and root == 9 else []
                ways += [(root, "m7"), (root, "min")]
            elif root == 7:
                ways = [(root, "m7")] if minor and 11 not in there and not seventh else [(root, "maj")]
            elif seventh and (root + 4) % 12 not in slots:
                ways = [(root, "7" if (root + 4) % 12 in there else "m7")]
            else:
                ways = [] if not again or minor else [(5, "maj7"), (9, "m7")] if root == 0 else [(2, "m7")] if root == 5 else []
                ways += [(root, "maj")] if seventh else [(root, "maj7"), (root, "maj")]
            fits = lambda way: goes_with(there, {(way[0] + x) % 12 for x in KINDS[way[1]]}, slots) > 0.55 and (way[0] == root or way != last)
            last = next((way for way in ways[:-1] if fits(way)), ways[-1])
            out.append({"chord": harmony.any_chord(*last), "beats": round(d - c, 3)})
    return written_once(out)


def arrange(t: Tune) -> Tune:
    m, top = t.melody, breaks.IDIOMS["Electric guitar"].hi
    m = replace(m, notes=[replace(n, midi=n.midi + 12 * ((top - m.range()[1]) // 12)) for n in m.notes])  # as high as that goes (and see TwoGuitars)
    bpm = max(SLOWEST, min(FASTEST, (50 + 100 * t.tempo) * t.k))
    return replace(t, name=f"{t.name}, {NAME}", k=1, tempo=(bpm - 50) / 100, swing=0.0, loop=chart(t), melody=m, credit=f"{t.credit}; arranged here", genre=NAME)


# Who does what: a sign for every quarter of the tune (`divided` says where they are)
#   tune    p picked, and left to ring   t tapped   u two bars with everybody, on the same notes, and two alone   q its bones, touched   L loud, in octaves   H loud
#   second  h under the tune, in the chord   H the same, loud   . nothing
#   guitar  i figures in what the tune leaves of the sixteenths   f figures in eighths   o the same, in the drums' bars   r threes in eighths, over the bar lines
#           c short chords, where the tune leans, and a hand on the strings between   u with the tune   q soft and slow   g a hand on the strings, harder and harder
#           B big chords   . nothing
#   bass    x with the kick   m a line of its own   o with the beat that is laid across   u with the tune   l long notes   g the fifth, on and on   e eighths
#   drums   (BEATS) a hats   b hats open, busier   r a, on the ride cymbal   o a beat of another length laid across the bars   u with the tune   q hardly there   g harder and harder   d loud
MIXES = {
    "the tune": {"tune": "ptpt", "second": "..h.", "guitar": "ic.f", "bass": "xxmx", "drums": "abrb"},
    "in pieces": {"tune": "tuqt", "second": "....", "guitar": "ouqg", "bass": "oulg", "drums": "ouqg"},
    "loud": {"tune": "LHpt", "second": ".H..", "guitar": "BBir", "bass": "eemx", "drums": "ddrb"},
}
KEEPS = 0.9  # who wants more of the tune than this (`pull`) has every note of it each time

# The drums, two bars or one of seven, a digit to a sixteenth (how hard, in tenths). More kicks come where the tune leans. By how the bar is counted: 3.5 is two of 7/8.
# The first of each has the hats open on its last eighth, for as long as that lasts: so one hears where an odd bar ends
BEATS = {
    3: {"a": {"kick": "9.....7.....9..7........", "snare": "....2...9..2....2.2.9.2.", "hat": "8.5.8.5.8.5.8.5.8.5.8...", "ohat": "......................7."},
        "b": {"kick": "9.....7.8.....7.7.....7.", "snare": "..2.9..2.2..9..2....9.22", "ohat": "7...7...7...7...7...7...", "hat": "..5...5...5...5...5...55"}},
    4: {"a": {"kick": "9.....7...8.....9..7......7.....", "snare": "....9..2.2..9..2....9..2.2..9.2.", "hat": "8.5.8.5.8.5.8.5.8.5.8.5.8.5.8...", "ohat": "..............................7."},
        "b": {"kick": "9..7..8...7...7.9..7..8...7.....", "snare": "..2.9..22.2.9.2...2.9..22..29.22", "ohat": "7...7...7...7...7...7...7...7...", "hat": "..5...5...5...5...5...5...5...55"}},
    5: {"a": {"kick": "9.....7...8.....7.7.9..7......8.....7...", "snare": "....9..2.2..9..2..2.....9..2.2..9..2.22.", "hat": "8.5.8.5.8.5.8.5.8.5.8.5.8.5.8.5.8.5.8...", "ohat": "......................................7."},
        "b": {"kick": "9.....8...7...8.7...9..7..8...7...8.....", "snare": "..2.9..22...9.2...9.....9..22.2.9.2...9.", "ohat": "7.....7.....7...7...7.....7.....7...7...", "hat": "..5.5...5.5...5...5...5.5...5.5...5...55"}},
    3.5: {"a": {"kick": "9.....7.8.....9..7..8...7...", "snare": "....9..2.2..9...2.9..2....92", "hat": "8.5.8.5.8.5.8.8.5.8.5.8.5...", "ohat": "..........................7."},
          "b": {"kick": "9.....8...7...9..7..8...7..7", "snare": "..2.9..22.2.9..2..9.2..2..9.", "ohat": "7...7...7...7...7...7...7...", "hat": "..5...5...5...5...5...5...55"}},
    7: {"a": {"kick": "9.....7...8.....9..7......7.", "snare": "....9..2.2..9..2....9..2..2.", "hat": "8.5.8.5.8.5.8.5.8.5.8.5.8...", "ohat": "..........................7."},
        "b": {"kick": "9..7..8...7...7.9.....8.....", "snare": "..2.9..22.2.9.2...2.9..22.9.", "ohat": "7...7...7...7...7...7...7...", "hat": "..5...5...5...5...5...5...55"}},
}
TOMS = (165.0, 125.0, 92.0)  # Hz: a kick tuned up
# Fills, a sign to a sixteenth, up to the end of a bar: s the snare, g hardly, k the kick, 1 to 3 the toms. In threes and in fives, whatever the bar is
SMALL = ("sgs1", "s123", "gs12", "s1s3")
LARGE = ("s11s22s33s", "sg1k2sg2k3", "s12s13s23k", "ssk11ssk33")
ACROSS = {3: 4, 4: 3.5, 5: 4, 7: 4}  # what the drums count in while the others count in the tune's metre
SPLASH, CRASH = Desk(1.2, 0.5), Desk(1.0, 0.35)


# A guitarist's hand

STRINGS = (50, 57, 61, 65, 69)  # where the notes of a chord are, about, on five strings


@lru_cache(None)
def offered(pcs: tuple[int, ...], scale: frozenset, home: int) -> frozenset:
    """What can be picked over a chord: its own notes; a ninth, if the scale has one and it is not a half step over the root; and the key's own first and fifth notes, as strings
    that nobody holds down, over any chord that has no note a half step from them."""
    near = lambda x: any((x - p) % 12 in (1, 11) for p in pcs)
    ninth = (pcs[0] + 2) % 12
    return frozenset({*pcs, *({ninth} if ninth in scale else ()), *(x for x in (home, (home + 7) % 12) if not near(x))})


@lru_cache(None)
def shape(pcs: tuple[int, ...], scale: frozenset, home: int) -> tuple[int, ...]:
    """A chord as the second guitar holds it, on five strings, far apart below and close above: its third, its seventh and a ninth are in it."""
    has_to, ninth = offered(pcs, scale, home), (pcs[0] + 2) % 12
    third, above = pcs[1] if len(pcs) > 1 else pcs[0], pcs[3] if len(pcs) > 3 else ninth
    best = None
    for hand in itertools.combinations([n for n in range(47, 73) if n % 12 in has_to], 5):
        gaps = [b - a for a, b in zip(hand, hand[1:])]
        if not 4 <= gaps[0] <= 10 or not all(2 <= g <= 8 for g in gaps[1:]) or any(b - a == 13 for a, b in itertools.combinations(hand, 2)):
            continue
        has = {n % 12 for n in hand}
        cost = sum(abs(n - s) for n, s in zip(hand, STRINGS)) + 8 * (third not in has) + 6 * (above in has_to and above not in has) + 3 * (ninth in has_to and ninth not in has)
        cost += 3 * (hand[0] % 12 not in (pcs[0], pcs[2 % len(pcs)])) + 1.5 * (5 - len(has))
        if best is None or cost < best[0]:
            best = (cost, hand)
    return best[1] if best else tuple(sorted(50 + 12 * (i // 3) + (pcs[i % len(pcs)] - 50) % 12 for i in range(5)))


# Figures, a string to an eighth of a bar (or to a sixteenth, CELLS, which go round without a thought for the bar)
CELLS = ((0, 2, 1), (4, 2, 3), (0, 3, 1, 4, 2), (0, 2, 4, 3, 1), (1, 3, 2, 4))
FIGURES = {6: ("031423", "0.2413", "03.241"), 7: ("0314.32", "0.24134", "03241.3"), 8: ("0314.324", "0.24.132", "03.24.31"),
           10: ("0314.324.1", "0.24.13.24", "03.24.3142"), 14: ("0314.3240.2413", "0.24.132031.42", "03.24.310314.2")}
SLOW = "0.3.1.4."  # when hardly anybody plays


class Stroke(NamedTuple):
    """What a player has on a sixteenth, for the patterns to play."""
    midi: int
    long: float  # beats
    vel: float
    amp: Amp | None = None
    quick: float = 0.0
    desk: Desk | None = None
    late: float = 0.0  # s


def low(pc: int) -> int:
    """The bass's root, on its two low strings."""
    return 28 + (pc - 28) % 12


def wavers(rng: random.Random) -> float:
    """How late a finger is, s."""
    return max(0.0, rng.gauss(0.004, 0.003))


def groups(many: int) -> list[int]:
    """So many sixteenths in threes, and what is left over in twos."""
    if many < 5:
        return [many]
    threes = many // 3 - (many % 3 == 1)
    return [3] * threes + [2] * ((many - 3 * threes) // 2)


LOWEST, HIGHEST = 40, 88  # MIDI numbers: an electric guitar's lowest string, and the 24th fret of its highest
CLEAN, UP, LOUD = 0.12, 0.3, 0.5  # how far the amplifiers are turned up
LEAD, SECOND = Amp(place=0.2, drive=CLEAN), Amp(place=0.86, drive=CLEAN, other=True)  # where they stand: far enough apart that one hears who has which note
RING = Desk(0.85, 0.45, 0.5)  # who is nearly alone, into the echo


class TwoGuitars(Band):
    rings = True  # on six strings
    grain = 2  # a bar of 7/8 ends on a half
    ROUND = tuple(MIXES)

    def __init__(self, tune: breaks.Tune, *others):
        """The tune is in the octave where a hand taps, over the other guitar."""
        its = [n.midi for n in tune.melody]
        up = min((-12, 0, 12, 24), key=lambda x: (max(0, max(its) + x - HIGHEST), abs(sum(its) / len(its) + x - 72)))
        super().__init__(replace(tune, notes=[replace(n, midi=n.midi + up) for n in tune.notes]), *others)

    def reset(self) -> None:
        super().reset()
        self.rest: dict[int, dict[str, dict[int, list]]] = {}  # which time through -> part -> sixteenth of it -> what it plays there
        self.measures = measures(self.tune)
        self.quarters = [b * self.tune.bar for b in divided(self.tune, 4)]  # the beats that they begin on, and the end
        self.riff = self.tune.bar if self.tune.bar in (5, 7) else 2 * self.tune.bar  # beats: what goes round in the introduction
        self.intro = {3: 8, 4: 6, 5: 4, 7: 3}[self.tune.bar]
        self.leans = [self.leans_on(a, long) for a, long in self.measures]

    # The form

    def who(self, pass_i: int) -> str:
        return self.ROUND[pass_i % len(self.ROUND)]

    def quarter(self, t: float) -> int:
        return sum(x < t + EPS for x in self.quarters[1:4])

    def sign(self, part: str, pass_i: int, t: float) -> str:
        return MIXES[self.who(pass_i)][part][self.quarter(t)]

    def of(self, q: int) -> list[int]:
        """Which of the tune's bars are in a quarter of it."""
        return [i for i, (a, _) in enumerate(self.measures) if self.quarters[q] - EPS < a < self.quarters[q + 1] - EPS]

    def last(self, pass_i: int, i: int) -> int:
        """1 in the last bar but one of a time through that ends with a stop, when everybody only strikes with the tune, and 2 in the last, of which they strike the first beat."""
        return 0 if self.who(pass_i) == "in pieces" else max(0, i - len(self.measures) + 3)

    def hits(self, i: int) -> list[int]:
        """The sixteenths of a bar on which everybody strikes at such an end: where the tune leans, or three apart if it has only a long note there."""
        return self.leans[i] if len(self.leans[i]) > 1 else [k for k in range(0, round(4 * self.measures[i][1]) - 3, 6)]

    def silent(self, pass_i: int, t: float) -> bool:
        return self.last(pass_i, len(self.measures) - 1) > 0 and t > self.measures[-1][0] + 1 - EPS

    # What they go by

    def chord_at(self, t: float) -> tuple[int, ...]:
        return super().chord_at(max(0.0, t))  # (the introduction has the first one)

    def scale_at(self, t: float) -> frozenset:
        return self.scales[int(max(0.0, t) * self.grain + EPS) % len(self.scales)]

    def offered_at(self, t: float) -> frozenset:
        return offered(self.chord_at(t), self.scale_at(t), self.tune.key)

    def shape_at(self, t: float) -> tuple[int, ...]:
        return shape(self.chord_at(t), self.scale_at(t), self.tune.key)

    def leans_on(self, a: float, long: float) -> list[int]:
        """The sixteenths of a bar on which the tune leans: the first, and two others or three, where a note is long, or higher than those beside it, or leapt to, or comes
        between two beats, or has another chord under it."""
        its, worth = self.tune.melody, {}
        for before, n, after in zip([None, *its], its, [*its[1:], None]):
            k = round(4 * (n.t - a))
            if a + 0.5 < n.t < a + long - 0.25:
                worth[k] = 1.0 * (n.dur > 1 - EPS) + 0.3 * (k % 4 == 2) + 0.5 * (self.chord_at(n.t) != self.chord_at(n.t - 0.25))
                worth[k] += 0.4 * (before is not None and abs(n.midi - before.midi) > 4) + 0.6 * (before is not None and before.midi < n.midi and (after is None or after.midi < n.midi))
        out = [0]
        for k in sorted(worth, key=lambda k: (-worth[k], abs(k - 6))):
            if len(out) <= long / 2 + 0.5 and all(abs(k - x) > 3 for x in out) and worth[k] > 0.25:
                out.append(k)
        return sorted(out)

    # A time through

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        for old in [p for p in self.rest if p < pass_i - 1]:
            del self.rest[old]
        self.rest[pass_i] = {part: defaultdict(list) for part in ("guitar", "bass", "drums")}
        lead, second = [], []
        for q in range(4):
            own, other = self.sung(pass_i, q, rng)
            lead += own
            second += other
            kicks = self.drums_in(pass_i, q, rng)
            self.bass_in(pass_i, q, kicks, rng)
            self.guitar_in(pass_i, q, own, rng)
        if pass_i == 0:
            lead = self.introduction(rng) + lead
        return lead, second

    def strokes(self, part: str, pass_i: int, t: float) -> list:
        """What the second guitar, the bass or the drums have on this sixteenth of the tune."""
        self.lines(pass_i)
        return self.rest[pass_i][part].get(round(4 * t), [])

    # The tune

    def sung(self, pass_i: int, q: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        """A quarter of the tune as its sign says, and what the second guitar has beside it."""
        a, b = self.quarters[q], self.quarters[q + 1]
        sign, notes = self.sign("tune", pass_i, a), self.tune.between(a, b)
        if sign == "q" and self.pull < KEEPS:
            notes = self.bones(notes)
        after = next((n.t for n in self.tune.melody if n.t > b - EPS), self.tune.beats)
        pairs = [(n, x.t if x else after) for n, x in zip(notes, [*notes[1:], None])]
        if sign == "p":
            out = self.picked(pairs, LEAD, 0.97, rng)
        elif sign == "t":
            grows = self.sign("drums", pass_i, a) == "g"
            stop = self.measures[-1][0] if self.last(pass_i, len(self.measures) - 1) else self.tune.beats
            out = self.tapped([x for x in pairs if x[0].t < stop - EPS], LEAD, rng, (lambda t: 0.65 + 0.35 * (t - a) / (b - a)) if grows else None)
            out += self.picked([x for x in pairs if x[0].t > stop - EPS], LEAD._replace(drive=UP), 1.0, rng)
        elif sign == "q":
            out = [Play(n.t, min(end - n.t + 0.5, 5), n.midi, 0.95, amp=LEAD._replace(chime=True), desk=RING) for n, end in pairs]
        elif sign == "u":
            all_, alone = [], []
            for n, end in pairs:
                (all_ if self.together(q, n.t) else alone).append((n, end))
            out = self.picked(all_, LEAD._replace(drive=UP), 1.05, rng) + self.tapped(alone, LEAD, rng)
        else:
            out = self.picked(pairs, LEAD._replace(drive=LOUD), 1.0, rng)
            if sign == "L":
                out += [replace(n, midi=n.midi - 12, vel=0.8 * n.vel) for n in out if n.midi - 12 >= 45]
        with_it = self.sign("second", pass_i, a)
        second = [] if with_it == "." else [Play(n.t, max(0.2, 0.95 * (end - n.t)), self.under(n), 0.65, late=wavers(rng), amp=SECOND._replace(drive=CLEAN if with_it == "h" else LOUD)) for n, end in pairs]
        return sorted(out, key=lambda n: (n.t, -n.midi)), second

    def together(self, q: int, t: float) -> bool:
        """Whether a beat is in two bars that everybody has, in a quarter in which they stop and start."""
        return sum(self.quarters[q] + EPS < x < t + EPS for x, _ in self.measures) // 2 % 2 == 0

    def bones(self, notes: list[breaks.Note]) -> list[breaks.Note]:
        """What is left of the tune when hardly anybody plays: what it leans on."""
        where = {round(4 * a) + k for (a, _), its in zip(self.measures, self.leans) for k in its}
        return [n for n in notes if round(4 * n.t) in where or n.dur > 1.5 - EPS] or notes

    def picked(self, pairs: list[tuple], amp: Amp, hard: float, rng: random.Random) -> list[Play]:
        """The tune with a pick, each note until the next one comes. A long one is come at from a step below, now and then, and shakes a little."""
        out = []
        for n, end in pairs:
            long, on = end - n.t, 1.0 if n.t % 1 < EPS else 0.9
            slid = -rng.choice((1, 2)) if long > 1.5 - EPS and rng.random() < 0.35 else 0
            out.append(Play(n.t, long, n.midi, hard * on * rng.uniform(0.96, 1.03), bend=slid, vibrato=9.0 if long > 2 - EPS else 0.0, late=wavers(rng), amp=amp))
        return out

    def tapped(self, pairs: list[tuple], amp: Amp, rng: random.Random, grows=None, over: float | None = None) -> list[Play]:
        """The tune with both hands on the neck. Each of its notes is there on its beat and rings; and the sixteenths up to the next one are the other hand's, which hammers two
        notes of the chord under it. If there is room for more than four, the note is tapped again after every three. `over`: the beat that has the chord, if it is another."""
        out = []
        for n, end in pairs:
            room, hard = 4 * (end - n.t), grows(n.t) if grows else 1.0
            many = round(room) if abs(room - round(room)) < 1e-3 and abs(4 * n.t - round(4 * n.t)) < 1e-3 else 1
            sizes = groups(max(1, many))
            there = self.offered_at(n.t if over is None else over)
            near, far = self.hammered(n, there)
            above = next((m for m in range(n.midi + 3, min(n.midi + 9, HIGHEST + 1)) if m % 12 in there), n.midi)
            k = 0
            for g, size in enumerate(sizes):
                top = above if g % 4 == 3 and len(sizes) > 4 else n.midi
                again = next((sum(sizes[:x]) for x in range(g + 1, len(sizes)) if not (x % 4 == 3 and len(sizes) > 4)), many)
                on = (1.0 if n.t % 1 < EPS else 0.92) if g == 0 else 0.42 - 0.03 * min(g, 5)
                out.append(Play(n.t + k / 4, (again - k) / 4 if top == n.midi else 0.6, top, hard * on * rng.uniform(0.97, 1.03), quick=0.0 if g == 0 else 1.0, late=wavers(rng), amp=amp))
                for j in range(1, size):
                    out.append(Play(n.t + (k + j) / 4, 0.3, far if j == 2 else near, hard * rng.uniform(0.1, 0.18), quick=1.0, late=wavers(rng), amp=amp))
                k += size
        return out

    def hammered(self, n: breaks.Note, there: frozenset) -> tuple[int, int]:
        """The two notes that a hand hammers under one of the tune's. They stay while the chord does and the tune goes about over them; but they are under the note itself, if
        something in its bar is as low as the strings go, and over it, if that is this one."""
        a, long = next(x for x in reversed(self.measures) if x[0] < n.t + EPS)
        lowest = min((x.midi for x in self.tune.between(a, a + long)), default=n.midi)
        for top, bottom in ((lowest, 48), (lowest, LOWEST), (n.midi, 48)):
            its = [m for m in range(bottom, top - 2) if m % 12 in there]
            if its:
                near = min(its, key=lambda m: abs(m - top + 4))
                return near, min([m for m in its if m < near - 1] or [near], key=lambda m: abs(m - near + 5))
        near, far, *_ = (m for m in range(n.midi + 3, n.midi + 18) if m % 12 in there)
        return near, far

    def under(self, n: breaks.Note) -> int:
        """A note under one of the tune's: if that is in the chord, the chord's next one that is a third away or more; else two steps down the scale. If there is no string for it, it is
        an octave higher."""
        chord, scale = self.chord_at(n.t), self.scale_at(n.t)
        if n.midi % 12 in chord:
            its = next((m for m in range(n.midi - 3, n.midi - 12, -1) if m % 12 in chord), n.midi - 12)
        else:
            its = [*(m for m in range(n.midi - 1, n.midi - 12, -1) if m % 12 in scale), n.midi - 12, n.midi - 12][1]
        return its + 12 * (its < LOWEST)

    def introduction(self, rng: random.Random) -> list[Play]:
        """The tune's first bars, tapped, round and round over its first chord: alone, then with the second guitar, then with everybody, who stop before the tune begins. What
        the tune leads in with, at its own end, leads in here too."""
        t0, times, long_ = -self.intro * self.tune.bar, round(self.intro * self.tune.bar / self.riff), self.riff
        begins = next((x * long_ for x in range(4) if len(self.tune.between(x * long_, (x + 1) * long_)) > 3 and self.chord_at(x * long_) == self.chord_at(0)), 0)
        own, out = [replace(n, t=n.t - begins) for n in self.tune.between(begins, begins + long_)], []
        inside = [i for i, (a, _) in enumerate(self.measures) if begins - EPS < a < begins + long_ - EPS]
        ends, late = (self.measures[inside[-1]][0] - begins, self.measures[inside[-1]][1]), self.measures[-1]
        its = self.tune.between(late[0], self.tune.beats)
        lands = max(its, key=lambda n: (n.dur, -n.t)).end if its else self.tune.beats
        ways = rng.sample(FIGURES[round(2 * ends[1])], 2)
        for turn in range(times):
            at, final = t0 + turn * self.riff, turn == times - 1
            notes = [n for n in own if not final or n.t < ends[0] + 1 - EPS]
            pairs = [(n, x.t if x else self.riff if not final else ends[0] + 1.5) for n, x in zip(notes, [*notes[1:], None])]
            shifted = [(replace(n, t=n.t + begins), end + begins) for n, end in pairs]
            out += [replace(n, t=n.t + at - begins) for n in self.tapped(shifted, LEAD, rng, over=0.0)]
            for i in inside:
                a, long = self.measures[i][0] - begins, self.measures[i][1]
                stop = final and i == inside[-1]
                kicks = [k for k in self.leans[i] if not stop or k < 4]
                if turn >= times - 2:
                    self.beat_in(0, at + a, long, "a" if final or times == 4 else "h", i % 2, kicks if stop else None, rng)
                if turn >= times - (1 if times == 3 else 2):
                    self.riffed(0, at + a, long, kicks, rng, stop)
                if turn:
                    if stop:
                        self.strum(0, at + a, 0.9, 0.95, UP)
                    else:
                        self.figure(0, at + a, long, ways[i % 2 if turn % 2 else 0], 0.5, rng)
        return out + self.picked([(replace(n, t=n.t - self.tune.beats), n.end - self.tune.beats) for n in its if n.t > lands - EPS], LEAD, 0.9, rng)

    # The second guitar

    def guitar_in(self, pass_i: int, q: int, lead: list[Play], rng: random.Random) -> None:
        a, b = self.quarters[q], self.quarters[q + 1]
        sign, busy = self.sign("guitar", pass_i, a), {round(4 * n.t) for n in lead}
        cell, order = rng.choice(CELLS), rng.sample(range(3), 3)
        for x, i in enumerate(self.of(q)):
            t0, long = self.measures[i]
            grown = (t0 - a) / (b - a)
            if self.last(pass_i, i):
                for k in self.hits(i) if self.last(pass_i, i) == 1 else (0,):
                    self.strum(pass_i, t0 + k / 4, 0.45 if self.last(pass_i, i) == 1 else 0.9, 0.95, UP)
            elif sign == "i":
                self.between(pass_i, t0, long, cell, busy, rng)
            elif sign == "f":
                ways = FIGURES[round(2 * long)]
                self.figure(pass_i, t0, long, ways[order[x % 4 == 3]], 0.55, rng)
            elif sign == "o":
                many = round(2 * ACROSS[self.tune.bar])
                self.figure(pass_i, t0, long, "".join(FIGURES[many][order[0]][(round(2 * (t0 - a)) + k) % many] for k in range(round(2 * long))), 0.55, rng)
            elif sign == "r":
                self.figure(pass_i, t0, long, "".join("024"[(round(2 * (t0 - a)) + k) % 3] for k in range(round(2 * long))), 0.55, rng, 3)
            elif sign == "c":
                for k in range(0, round(4 * long), 2):
                    if k in self.leans[i]:
                        self.strum(pass_i, t0 + k / 4, 0.45, 0.6, CLEAN)
                    elif (k + 2) % 4 == 0 and k + 2 not in self.leans[i]:
                        self.strum(pass_i, t0 + k / 4, 0.12, 0.2, CLEAN, hand=1.0)
            elif sign == "u" and self.together(q, t0):
                for n in self.tune.between(t0, t0 + long):
                    self.put("guitar", pass_i, n.t, Stroke(n.midi - 12 * (n.midi - 12 >= LOWEST), max(0.2, 0.9 * n.dur), 0.95, SECOND._replace(drive=UP), late=wavers(rng)))
            elif sign == "q":
                self.figure(pass_i, t0, long, "".join(SLOW[k % len(SLOW)] for k in range(round(2 * long))), 0.4, rng, desk=RING)
            elif sign == "g":
                for k in range(0, round(4 * long), 2):
                    if t0 + k / 4 < b - 1 - EPS:
                        self.big(pass_i, t0 + k / 4, 0.4, 0.35 + 0.6 * grown, CLEAN + (LOUD - CLEAN) * grown, hand=1 - 0.8 * grown)
            elif sign == "B":
                its = self.leans[i]
                for k, nxt in zip(its, [*its[1:], round(4 * long)]):
                    self.big(pass_i, t0 + k / 4, (nxt - k) / 4, 1.0 if k == 0 else 0.9, LOUD)

    def put(self, part: str, pass_i: int, t: float, stroke) -> None:
        self.rest[pass_i][part][round(4 * t)].append(stroke)

    def strum(self, pass_i: int, t: float, long: float, vel: float, drive: float, hand: float = 0.0) -> None:
        """The chord's upper strings, short."""
        for i, m in enumerate(m for m in self.shape_at(t)[1:] if not self.rubs(m, t)):
            self.put("guitar", pass_i, t, Stroke(m, long, vel * (1 - 0.06 * i), SECOND._replace(drive=drive, hand=hand), late=0.005 * i))

    def big(self, pass_i: int, t: float, long: float, vel: float, drive: float, hand: float = 0.0) -> None:
        """The root, its fifth and the fifth of that, which is a ninth, or if it does not go with the chord the octave: what an amplifier that is turned up makes one big sound of."""
        pcs = self.chord_at(t)
        root = music.GUITAR[0] + (pcs[0] - music.GUITAR[0]) % 12
        fifth = [7] if (root + 7) % 12 in pcs else []
        top = 14 if fifth and not hand and (root + 2) % 12 in offered(pcs, self.scale_at(t), self.tune.key) and not self.rubs(root + 14, t) else 12
        for i, over in enumerate((0, *fifth, top)):
            self.put("guitar", pass_i, t, Stroke(root + over, long, vel * (1 - 0.1 * i), SECOND._replace(drive=drive, hand=hand), late=0.004 * i))

    def figure(self, pass_i: int, t0: float, long: float, way: str, vel: float, rng: random.Random, lean: int = 0, desk: Desk | None = None) -> None:
        """A figure on the strings of the chord, a sign to an eighth, each string ringing until it is picked again or the hand moves."""
        for k, x in enumerate(way[:round(2 * long)]):
            if x == ".":
                continue
            t = t0 + k / 2
            if self.rubs(self.shape_at(t)[int(x)], t):
                continue
            hand, again = self.shape_at(t), next((j for j in range(k + 1, len(way)) if way[j] == x), len(way))
            until = min(t0 + again / 2, t + 2)
            moves = next((y / 2 for y in range(round(2 * t) + 1, round(2 * until)) if self.shape_at(y / 2) != hand), until)
            on = 1.0 if k == 0 or lean and (round(2 * t) % lean == 0) else 0.8
            self.put("guitar", pass_i, t, Stroke(hand[int(x)], moves - t, vel * on * rng.uniform(0.94, 1.04), SECOND, desk=desk, late=wavers(rng)))

    def between(self, pass_i: int, t0: float, long: float, cell: tuple[int, ...], busy: set[int], rng: random.Random) -> None:
        """What the tune leaves of a bar's sixteenths, or most of it if that is every other one, hammered on the strings of the chord: the more there is of it, the softer, or it would
        cover the long notes that leave so much."""
        k0, many = round(4 * t0), round(4 * long)
        free = [k for k in range(many) if k0 + k not in busy]
        soft = max(0.0, min(1.0, (len(free) / many - 0.5) / 0.4))
        if len(free) <= many / 2 + 1:
            free = [k for k in free if (k // 2) % 3 != 2]
        for k in free:
            t = t0 + k / 4
            midi = self.shape_at(t)[cell[k % len(cell)]]
            if self.rubs(midi, t):
                continue
            first = k - 1 not in free
            self.put("guitar", pass_i, t, Stroke(midi, 0.7, (0.5 - 0.3 * soft if first else 0.36 - 0.25 * soft) * rng.uniform(0.95, 1.05), SECOND, 0.0 if first else 0.8, late=wavers(rng)))

    def rubs(self, midi: int, t: float) -> bool:
        """Whether a note is a half step from the one that the tune has on a beat, in whatever octave."""
        own = next((n.midi for n in reversed(self.tune.melody) if n.t < t + EPS), midi)
        return (midi - own) % 12 in (1, 11)

    # The drums

    def drums_in(self, pass_i: int, q: int, rng: random.Random) -> dict[int, list[int]]:
        """A quarter of the tune's, and where the kick is in each of its bars, for the bass."""
        a, b, its = self.quarters[q], self.quarters[q + 1], self.of(q)
        sign, kicks = self.sign("drums", pass_i, a), {}
        if sign == "o":
            return self.across(pass_i, a, b, its, rng)
        for x, i in enumerate(its):
            t0, long = self.measures[i]
            if self.last(pass_i, i):
                kicks[i] = self.hits(i) if self.last(pass_i, i) == 1 else [0]
                self.beat_in(pass_i, t0, long, "a", x, kicks[i], rng)
                continue
            if sign == "u":
                kicks[i] = self.leans[i]
                if self.together(q, t0):
                    self.with_the_tune(pass_i, t0, long, kicks[i], rng)
                continue
            if sign == "g":
                self.climb(pass_i, t0, long, a, b, rng)
                kicks[i] = list(range(0, round(4 * long), 4))
                continue
            if sign == "q" and 2 * x < len(its):
                kicks[i] = []
                continue
            fill = LARGE if x == len(its) - 1 else SMALL if x % 4 == 3 and rng.random() < 0.7 else ()
            kicks[i] = self.beat_in(pass_i, t0, long, sign, x, None, rng, rng.choice(fill) if fill and sign != "q" else "", first=x == 0)
        return kicks

    def beat_in(self, pass_i: int, t0: float, long: float, sign: str, x: int, only: list[int] | None, rng: random.Random, fill: str = "", first: bool = False) -> list[int]:
        """A bar of the drums: a beat, with more kicks where the tune leans, and a fill at its end; or `only` those strokes, everything at once. Where the kick is."""
        many, k0 = round(4 * long), round(4 * t0)
        hit = lambda k, what, v, desk=None: self.put("drums", pass_i, t0 + k / 4, (what, v * rng.uniform(0.93, 1.0), 0.0, desk))
        if only is not None:
            for k in only:
                hit(k, "kick", 0.95)
                hit(k, "snare", 0.9)
                hit(k, "crash", 0.9, CRASH)
            return only
        kind = 3.5 if long == 3.5 else self.tune.bar
        lines, there = BEATS[kind], round(4 * (t0 % 7)) if self.tune.bar == 7 else x % 2 * many
        line = {what: signs[there:there + many] for what, signs in lines["b" if sign in "bd" else "a"].items()}
        loud = {"h": 0.6, "q": 0.5, "d": 1.05}.get(sign, 1.0)
        ends = many - len(fill)
        its = self.leans[next(i for i, (a, _) in enumerate(self.measures) if a > (t0 % self.riff if t0 < -EPS else t0) - EPS)]
        kicks = [k for k in range(many) if line["kick"][k] != "."]
        if sign in "abdr":
            kicks = sorted({k for k in kicks if k == 0 or all(abs(k - y) > 2 for y in its)} | {k for k in its if line["snare"][k] < "6"})
        for k in kicks if sign not in "q" else ():
            if k < ends:
                hit(k, "kick", loud * (0.92 if k == 0 else 0.8))
        for k in range(ends):
            v = lambda what: int(line.get(what, "." * many)[k].replace(".", "0")) / 10
            if v("snare") > 0.5:
                hit(k, "snare" if sign in "abdr" else "rim", loud * v("snare"))
            elif sign in "abr" and rng.random() < (0.75 if v("snare") else 0.1 * (k % 2)):  # hardly heard, and not in every bar the same
                hit(k, "snare", 0.2 * loud)
            if sign == "d" and k % 4 == 0:
                hit(k, "ohat", 1.0, SPLASH)
            elif sign == "q":
                if k % 4 == 0:
                    hit(k, "ride", 0.4)
            elif v("ohat"):
                hit(k, "ride" if sign == "r" else "ohat", loud * v("ohat"))
            elif v("hat"):
                hit(k, "ride" if sign == "r" else "hat", loud * v("hat") * 0.85)
        self.filled(pass_i, t0 + ends / 4, fill, loud, rng)
        if first and sign in "abdr":
            hit(0, "crash", 0.85, CRASH)
        return kicks

    def filled(self, pass_i: int, t: float, fill: str, loud: float, rng: random.Random) -> None:
        for k, x in enumerate(fill):
            what, hz, v = ("kick", TOMS[int(x) - 1], 0.8) if x in "123" else ({"s": "snare", "g": "snare", "k": "kick"}[x], 0.0, {"s": 0.85, "g": 0.25, "k": 0.85}[x])
            again = k and fill[k - 1] == x  # the second of two is lighter
            self.put("drums", pass_i, t + k / 4, (what, loud * v * (0.7 if again else 1) * rng.uniform(0.94, 1.0), hz, None))

    def across(self, pass_i: int, a: float, b: float, its: list[int], rng: random.Random) -> dict[int, list[int]]:
        """A beat of another length over the tune's bars, as often as there is room for it, and a fill in what is left, or at its end if it comes out."""
        kind = ACROSS[self.tune.bar]
        lines, k0, k1, long = BEATS[kind]["b"], round(4 * a), round(4 * b), round(4 * kind)
        whole = (k1 - k0) // long * long
        fill = rng.choice(LARGE)[-(k1 - k0 - whole):] if k1 - k0 - whole else rng.choice(LARGE)
        hit = lambda k, what, v, desk=None: self.put("drums", pass_i, (k0 + k) / 4, (what, v * rng.uniform(0.93, 1.0), 0.0, desk))
        kicks = []
        for k in range(k1 - k0 - len(fill)):
            for what, signs in lines.items():
                x = signs[k % len(signs)]
                if x != "." and not (what == "kick" and k % long and int(x) < 8):
                    hit(k, what, int(x) / 10)
                    kicks += [k] if what == "kick" else []
        hit(0, "crash", 0.85, CRASH)
        self.filled(pass_i, b - len(fill) / 4, fill, 1.0, rng)
        return {i: [k0 + k - round(4 * t) for k in kicks if -EPS < (k0 + k) / 4 - t < long_ - EPS] for i in its for t, long_ in [self.measures[i]]}

    def with_the_tune(self, pass_i: int, t0: float, long: float, leans: list[int], rng: random.Random) -> None:
        """Every note of the tune on the drums: the kick and a cymbal where it leans, the snare for the others."""
        for n in self.tune.between(t0, t0 + long):
            k = round(4 * (n.t - t0))
            for what, v, desk in (("kick", 0.95, None), ("snare", 0.75, None), ("choke", 0.9, CRASH)) if k in leans else (("snare", 0.55, None),):
                self.put("drums", pass_i, n.t, (what, v * rng.uniform(0.94, 1.0), 0.0, desk))

    def climb(self, pass_i: int, t0: float, long: float, a: float, b: float, rng: random.Random) -> None:
        """Sixteenths in threes on the snare, and then on the toms, from hardly anything to everything; and nothing on the last beat."""
        for k in range(round(4 * long)):
            t = t0 + k / 4
            if t > b - 1 - EPS:
                break
            grown, third = (t - a) / (b - a), round(4 * (t - a)) % 3 == 0
            if k % 4 == 0:
                self.put("drums", pass_i, t, ("kick", 0.5 + 0.45 * grown, 0.0, None))
            if grown < 0.25 and not third:
                continue
            tom = grown > 0.6 and round(4 * (t - a)) // 6 % 2
            v = (0.3 + 0.65 * grown) * (1.0 if third else 0.5)
            self.put("drums", pass_i, t, ("kick" if tom else "snare", v * rng.uniform(0.93, 1.0), TOMS[round(4 * (t - a)) % 3] if tom else 0.0, None))

    # The bass

    def bass_in(self, pass_i: int, q: int, kicks: dict[int, list[int]], rng: random.Random) -> None:
        a, b = self.quarters[q], self.quarters[q + 1]
        sign = self.sign("bass", pass_i, a)
        order = rng.sample(("8", "5", "9", "8", "t"), 5)
        for x, i in enumerate(self.of(q)):
            t0, long = self.measures[i]
            many = round(4 * long)
            if self.last(pass_i, i):
                self.riffed(pass_i, t0, long, self.hits(i) if self.last(pass_i, i) == 1 else [0], rng, True)
            elif sign in "xo":
                self.riffed(pass_i, t0, long, kicks[i], rng, order=order)
            elif sign == "m":
                self.walked(pass_i, t0, long, rng, x)
            elif sign == "e":
                for k in range(0, many, 2):
                    up = k in self.leans[i] and k > 0
                    self.put("bass", pass_i, t0 + k / 4, Stroke(self.degree(t0 + k / 4, "8" if up else "r"), 0.45, 1.0 if k == 0 or up else 0.85))
            elif sign == "g":
                fifth = (self.tune.key + 7) % 12
                for k in range(0, many, 2):
                    t = t0 + k / 4
                    if t < b - 1 - EPS:
                        near = any((fifth - p) % 12 in (1, 11) for p in self.chord_at(t))
                        self.put("bass", pass_i, t, Stroke(self.degree(t, "r") if near else low(fifth), 0.45, 0.5 + 0.5 * (t - a) / (b - a)))
            elif sign == "u" and self.together(q, t0):
                down = 24 if self.tune.range()[1] - 24 <= 55 else 36
                for n in self.tune.between(t0, t0 + long):
                    self.put("bass", pass_i, n.t, Stroke(n.midi - down + 12 * (n.midi - down < 28), max(0.2, 0.9 * n.dur), 1.0))
            elif sign == "l":
                begins = [k for k in range(0, many, 2) if k == 0 and (x % 2 == 0 or self.chord_at(t0) != self.chord_at(t0 - 0.5)) or k and self.chord_at(t0 + k / 4) != self.chord_at(t0 + k / 4 - 0.5)]
                for k in begins:
                    goes = next((y for y in range(k + 2, 2 * many, 2) if self.chord_at(t0 + y / 4) != self.chord_at(t0 + k / 4)), 2 * many)
                    self.put("bass", pass_i, t0 + k / 4, Stroke(self.degree(t0 + k / 4, "r"), min(goes - k, 2 * many - k) / 4, 0.6))

    def degree(self, t: float, which: str) -> int:
        """The bass's note over the chord of a beat: r its root, 5 its fifth, 8 the octave, 9 and t the ninth and the tenth."""
        pcs = self.chord_at(t)
        root, rel = low(pcs[0]), [(p - pcs[0]) % 12 for p in pcs]
        fifth = rel[2] if len(rel) > 2 else 7
        if which == "9" and ((pcs[0] + 2) % 12 not in self.scale_at(t) or self.rubs(root + 14, t)):
            which = "8"
        return root + {"r": 0, "5": fifth, "8": 12, "9": 14, "t": 12 + (rel[1] if len(rel) > 1 else 12)}[which]

    def riffed(self, pass_i: int, t0: float, long: float, kicks: list[int], rng: random.Random, short: bool = False, order: list[str] | tuple = ("8", "5", "9", "8", "t")) -> None:
        """A bar with the kick: the root, and over it what `order` says; and a step into the next chord."""
        many = round(4 * long)
        its = [(k, "r" if j == 0 or self.chord_at(t0 + k / 4) != self.chord_at(t0 + k / 4 - 0.5) else order[(j - 1) % len(order)]) for j, k in enumerate(kicks)]
        if not short and all(k < many - 3 for k, _ in its):
            here, there = self.degree(t0 + long - 0.5, "r"), self.degree(t0 + long, "r")
            its.append((many - 2, "r" if here == there and rng.random() < 0.5 else "5" if here == there else "<" if there > here else ">"))
        for (k, which), nxt in zip(its, [*(k for k, _ in its[1:]), many]):
            t = t0 + k / 4
            midi = self.step_to(t0 + long, which) if which in "<>" else self.degree(t, which)
            self.put("bass", pass_i, t, Stroke(midi, 0.8 if short else min(1.5, (nxt - k) / 4), 1.0 if k == 0 else 0.85))

    def step_to(self, t: float, which: str) -> int:
        """The note of the scale that is next to the root which comes on a beat, on the side that the bass comes from."""
        goal, way = self.degree(t, "r"), -1 if which == "<" else 1
        return next((m for m in (goal + way, goal + 2 * way) if m % 12 in self.scale_at(t - 0.5) and m >= 28), goal)

    def walked(self, pass_i: int, t0: float, long: float, rng: random.Random, x: int) -> None:
        """A line of its own, up over the chord and down again."""
        way = {6: ("r-58t9", "r58-95"), 7: ("r-58t95", "r58-t95"), 8: ("r-58-t95", "r58-t985"), 10: ("r-58t9-858", "r58-t985-5"), 14: ("r-58t95r-58t95", "r58-t95r58-t98")}[round(2 * long)][x % 2]
        for k, which in enumerate(way):
            if which != "-":
                held = 2 if way[k + 1:k + 2] == "-" else 1
                t = t0 + k / 2
                changed = k and self.chord_at(t)[0] != self.chord_at(t - 0.5)[0]
                self.put("bass", pass_i, t, Stroke(self.degree(t, "r" if changed else which), 0.48 * held, 1.0 if k == 0 else 0.8))


# The parts as the conductor asks for them (BAND_CHORDS, BAND_BASS and BAND_DRUMS)

def picking(c, t: float, k: int) -> None:
    """The second guitar: what the band has for this sixteenth; without one, a figure picked out of the chord, which stays while that does."""
    if not c.pcs:
        return
    level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords")
    where = c.place_in_tune(k)
    if isinstance(c.band, TwoGuitars):
        its = c.band.strokes("guitar", *where)
        beat = 4 * c.step_s() / c.laid_in()
    else:
        if k % 2 or c.band and c.band.silent(*where):
            return
        way = FIGURES[c.steps_in_bar() // 2][(max(0, c.bar) // 2) % 2]
        hand = shape(tuple(c.pcs), frozenset((p + music.KEYS.index(c.state["key"])) % 12 for p in c.scale), music.KEYS.index(c.state["key"]))
        its = [Stroke(hand[int(way[k // 2])], 1.0, 0.7 if k else 0.85, SECOND)] if way[k // 2] != "." else []
        beat = 4 * c.step_s()
    for n in its:
        c.written = n.long * beat / c.step_s()
        play(c, "pad", t + n.late, max(0.05, n.long * beat), n.midi, level * struck(n.vel), Play(0, 0, n.midi, n.vel, quick=n.quick, amp=n.amp, desk=n.desk), 0.7)
    if its:
        c.emit(t, "stab", v=round(min(1.0, max(n.vel for n in its)), 2))


def riff(c, k0: int, root: int) -> None:
    """The bass, with the kick."""
    for k in range(k0, c.steps_in_bar()):
        where = c.place_in_tune(k)
        if isinstance(c.band, TwoGuitars):
            for n in c.band.strokes("bass", *where):
                c.bass_plan[k] = (n.midi, n.long * 4 / c.laid_in(), n.vel)
        elif not (c.band and c.band.silent(*where)):
            line = BEATS[c.metre()]["a"]["kick"][:c.steps_in_bar()]
            if line[k] != "." or k == k0:
                pcs, before = c.chord_in_bar(k), sum(x != "." for x in line[:k])
                fifth = (pcs[2] - pcs[0]) % 12 if len(pcs) > 2 else 7
                nxt = next((x for x in range(k + 1, len(line)) if line[x] != "."), len(line))
                c.bass_plan[k] = (low(pcs[0]) + (0, 12, fifth)[before % 3], min(6, nxt - k), 1.0 if k == 0 else 0.85)


def lies(c, what: str, v: float) -> float:
    """How late a drummer's stroke is, s: the backbeat is a little behind the kick, and what is hardly heard is the loosest."""
    on, apart = ((6, 2) if v > 0.5 else (4, 5)) if what == "snare" else (2, 2)
    return max(0.0, c.luck("level", what).gauss(on, apart)) / 1000


def kit(c, t: float, k: int) -> None:
    """The drums: what the band has for this sixteenth; without one, the beat with the hats, and a fill in every eighth bar."""
    if isinstance(c.band, TwoGuitars):
        for what, v, hz, desk in c.band.strokes("drums", *c.place_in_tune(k)):
            c.strike(t + lies(c, what, v), k, what, v, hz, desk)
        return
    if c.band and c.band.silent(*c.place_in_tune(k)):
        return
    many, bar = c.steps_in_bar(), max(0, c.bar)
    fill = LARGE[bar // 8 % len(LARGE)]
    if bar % 8 == 7 and k >= many - len(fill):
        x = fill[k - many + len(fill)]
        c.strike(t, k, "kick" if x in "k123" else "snare", 0.25 if x == "g" else 0.8, TOMS[int(x) - 1] if x in "123" else 0.0)
        return
    for what, line in BEATS[c.metre()]["a"].items():
        x = line[(bar * many + k) % len(line)]
        if x != ".":
            c.strike(t, k, what, int(x) / 10 * c.luck("level", what).uniform(0.94, 1.0))


PRESET = ("The tune in two", "Math rock", "Math rock band", {})
add(Genre(NAME, "two clean electric guitars, a bass and drums, in odd bars", arrange, TwoGuitars, PRESET, metres=(3, 4, 5, 7), bars=bars))
