"""Techno punk: a tune as four people play it who have one amplifier each and no time (ambient/genres.py).

Overdriven guitars, a bass and drums. One guitar has the tune, for nobody here can sing it, and a second one helps it out. The third has the chords, all strokes down, eight to a
bar, and so has the bass, on the roots. Nothing swings and hardly anything is off the beat. There is little to tell the parts of a tune apart but
how much of the band is there, and how hard it plays (`MIXES`).

The chords have no third. Through an overdriven amplifier a third is a growl, and a root with its fifth is one big note (`power`). So a chord is neither
major nor minor until the tune says so, and where the tune does not, the second guitar and the gang do (`FourPiece.under`, `shouts`).

A tune in three stays in three. The other bands lay it in four. A punk band that takes up an old waltz plays it as it is, only much too fast: a kick on the
first beat and the snare on the two others, and where the tune runs in threes the drums gallop along with it (`BEATS`). Everybody still strikes eighths, six to
a bar. And no tune is slowed down: one that is quick already goes at its own pace (`pace`).

Three times through are a song, of a minute and a half or two: the tune, with a hand on the strings at first; the break, in which the band stops, comes back
without the guitars, falls to half the speed and builds up again; and everyone, twice as fast on the drums. Two bars before the end they stop dead. The
tune ends alone, over the sticks that count the next one in.
"""

import random
from collections import defaultdict
from dataclasses import replace

from . import breaks, harmony, music
from .genres import AMPED, EPS, Amp, Band, Desk, Genre, Play, add, divided, in_threes, play, some, stretches, written_once
from .tunes import Tune

NAME = "techno punk"
PACE = {4: 184, 3: 200}  # beats a minute, at least: in four about as fast as the Ramones' first single, and in three a little faster, or it would seem slow
FASTEST = 208
HIGHEST = 88  # MIDI number: an electric guitar's 24th fret


# The tune and its chords

def pace(t: Tune) -> float:
    """How fast a tune goes here, in its own beats a minute: as fast as it did, if that is fast enough, and not beyond what a wrist can do."""
    return max(PACE[t.metre], min(FASTEST, (50 + 100 * t.tempo) * t.k))


def chart(t: Tune) -> list[dict]:
    """The tune's chords where they are, every one a plain major or minor one (or a diminished one): a seventh would be lost in the noise. There is one to a
    bar in three, and to half a bar in four, for two would go by too fast: the one that has more of the tune's notes there, or else the one that leads on."""
    slots, chords, at = music.preset_slots(t.scale), [], 0.0  # (from which beat on, its notes, its name)
    for e in t.loop:
        item = harmony.chord_of(e)
        pcs = harmony.build("C", slots, item, 3, True, random.Random(0))[:3]
        kind = {(3, 7): "min", (3, 6): "dim"}.get(tuple((pc - pcs[0]) % 12 for pc in pcs[1:]), "maj")
        chords.append((at, pcs, harmony.any_chord(harmony.item_slot(slots, item), kind)))
        at += e["beats"] * t.k
    ends, out, long = [c[0] for c in chords[1:]] + [at], [], 3 if t.metre == 3 else 2

    def fits(pcs, a: float, b: float) -> float:
        return round(sum(max(0.0, min(b, n.end) - max(a, n.t)) for n in t.melody.melody if (n.midi - t.melody.key) % 12 in pcs), 3)

    for a in range(0, t.melody.beats, long):
        here = [c for c, end in zip(chords, ends) if c[0] < a + long - EPS and end > a + EPS]
        name = max(enumerate(here), key=lambda x: (fits(x[1][1], a, a + long), x[0]))[1][2]
        out.append({"chord": name, "beats": long / 2})
    return written_once(out)


def arrange(t: Tune) -> Tune:
    m, top = t.melody, breaks.IDIOMS["Guitar"].hi
    m = replace(m, notes=[replace(n, midi=n.midi + 12 * ((top - m.range()[1]) // 12)) for n in m.notes])  # as high as that goes (and see FourPiece)
    return replace(t, name=f"{t.name}, {NAME}", k=2, tempo=(pace(t) / 2 - 50) / 100, swing=0.0, loop=chart(t), melody=m,
                   credit=f"{t.credit}; arranged here", genre=NAME)


# Who does what: a sign for every quarter of the tune (`divided` says where they are)
#   tune    t as it is   s what is long struck again and again, and what is quick simpler, on the beats   b its bones, held. (`KEEPS`: or it is as it is)
#   second  o the tune, an octave under it   h under it, in the chord   . nothing
#   guitar  m a hand on the strings   x open   g from the one to the other   r a stroke to a bar, left to ring   1 a stroke to two bars, and stop   . nothing
#   bass    x the root   w the root, its octave and its fifth   r and 1 with the guitar
#   drums   (BEATS)   1 with the stop, and the foot on the hats
MIXES = {
    "the tune": {"tune": "tttt", "second": "..oo", "guitar": "mmxx", "bass": "xxxx", "drums": "vvcc"},
    "the break": {"tune": "tsbt", "second": ".oo.", "guitar": "1.rg", "bass": "1wrx", "drums": "1thg"},
    "everyone": {"tune": "tsts", "second": "hoho", "guitar": "xxxx", "bass": "xwxw", "drums": "dcdd"},
}
KEEPS = 0.9  # who wants more of the tune than this (`pull`) has every note of it each time
SOLO = 0.5  # and who wants less than this has a solo in the break. It has two notes

# The drums, two bars, a digit to an eighth (how hard, in tenths).
#   v the straight beat   c the same with the hats open   d twice as fast: a kick on the beat and a snare after it   h half as fast   t on the toms
#   g kick and snare on everything, louder and louder   * in three, where the tune goes round in threes
BEATS = {
    4: {"v": {"kick": "9...97..9..7.7..", "snare": "..9...9...9...9.", "hat": "7575757575757575"},
        "c": {"kick": "9...97..9..7.7..", "snare": "..9...9...9...9.", "ohat": "8.8.8.8.8.8.8.8."},
        "d": {"kick": "9.9.9.9.9.9.9.9.", "snare": ".9.9.9.9.9.9.9.9", "ohat": "7.7.7.7.7.7.7.7."},
        "h": {"kick": "9..7....9....77.", "snare": "....9.......9...", "ohat": "8.6.7.6.8.6.7.6."},
        "t": {"kick": "8.......8.......", "tom": "8686868686868686", "snare": "......9.......9."},
        "g": {"kick": "8.8.8.8.8.8.8.8.", "snare": "7575757575757575"}},
    3: {"v": {"kick": "9.....9....7", "snare": "..8.9...8.9.", "hat": "756565756565"},
        "c": {"kick": "9.....9....7", "snare": "..8.9...8.9.", "ohat": "8.7.7.8.7.7."},
        "d": {"kick": "9.9.9.9.9.9.", "snare": ".9.9.9.9.9.9", "ohat": "7.7.7.7.7.7."},
        "h": {"kick": "9....7......", "snare": "......9.....", "ohat": "8.6.6.7.6.6."},
        "t": {"kick": "8.....8.....", "tom": "866686866686", "snare": "....9.....9."},
        "g": {"kick": "8.8.8.8.8.8.", "snare": "757575757575"},
        "*": {"kick": "9..8..9..8..", "snare": "..9..9..9..9", "hat": "7.67.67.67.6"}},
}
for _m, (_a, _b) in {5: (3, 4), 7: (4, 3)}.items():  # and for whoever picks the drums without the band, in five and in seven: each bar one of the one and what fits of the other
    BEATS[_m] = {"v": {what: "".join(BEATS[_a]["v"][what][2 * _a * i:2 * _a * (i + 1)] + BEATS[_b]["v"][what][2 * _b * i:2 * _b * i + 2 * (_m - _a)] for i in (0, 1))
                       for what in BEATS[4]["v"]}}
TOMS = (165.0, 125.0, 92.0)  # Hz: a kick tuned up
# Fills, (how many eighths before the end, what, how hard): in two beats, and in three
SMALL = (((4, "snare", 0.8), (3, "snare", 0.6), (2, "snare", 0.8), (1.5, "snare", 0.55), (1, "snare", 0.75), (0.5, "snare", 0.6)),
         ((4, "snare", 0.85), (3, 0, 0.8), (2, 1, 0.85), (1, 2, 0.9)),
         ((3, "snare", 0.8), (2, "snare", 0.85), (1, "snare", 0.9)))
LARGE = (tuple((6 - i / 2, "snare" if i < 4 else i // 4 - 1, 0.85 if i % 2 == 0 else 0.6) for i in range(12)),
         tuple((6 - i / 2, "snare", 0.45 + 0.04 * i) for i in range(12)),
         ((6, "snare", 0.85), (5, "snare", 0.85), (4, 0, 0.85), (3, 0, 0.8), (2, 2, 0.9), (1.5, 2, 0.7), (1, 2, 0.85), (0.5, 2, 0.7)))
SPLASH = Desk(1.6, 0.9, 0.0)  # an open hat, into the reverb: there is no crash cymbal
# What everybody shouts in the last bar of a line: which eighths of it
SHOUTS = {4: ("x.x.x.x.", "x..x..x.", "x.xx.xx.", "x...x.x."), 3: ("x.x.x.", "x..x..", "x.xx..")}


def power(pcs: tuple[int, ...]) -> list[int]:
    """A chord as a punk holds it: its root, on the E or the A string, the fifth and the octave. If its fifth is not a clean one, without it."""
    root = music.GUITAR[0] + (pcs[0] - music.GUITAR[0]) % 12
    return [root, *([root + 7] if (root + 7) % 12 in {p % 12 for p in pcs} else []), root + 12]


def low(pc: int) -> int:
    """The bass's note, on its two low strings."""
    return 28 + (pc - 28) % 12


LEAD, SECOND, RHYTHM = Amp(), Amp(place=0.8), Amp(chord=True, place=0.18)  # where the amplifiers stand: the tune in the middle, the others on either side


class FourPiece(Band):
    intro = 2
    over_the_end = True  # they count to three or four, and come in on the last two bars
    ROUND = tuple(MIXES)

    def __init__(self, tune: breaks.Tune, *others):
        """The tune is another octave higher, if that is still on the guitar: in between the other one's strokes nobody would hear it."""
        up = 12 * max(0, (HIGHEST - tune.range()[1]) // 12)
        super().__init__(replace(tune, notes=[replace(n, midi=n.midi + up) for n in tune.notes]), *others)

    def reset(self) -> None:
        super().reset()
        self.rest: dict[int, dict[str, dict[int, list]]] = {}  # which time through -> part -> eighth of it -> what it plays there
        self.bar = self.tune.bar  # its beats
        self.quarters = divided(self.tune, 4)  # from which of its bars on each quarter of the tune is, and its end
        self.gallops = [(s[0].t, s[-1].end) for s, runs in stretches(self.tune.melody, self.bar) if runs] if self.bar == 3 and in_threes(self.tune) else []

    # The form

    def who(self, pass_i: int) -> str:
        return self.ROUND[pass_i % len(self.ROUND)]

    def quarter(self, t: float) -> int:
        return sum(self.bar * b < t + EPS for b in self.quarters[1:4])

    def sign(self, part: str, pass_i: int, t: float) -> str:
        """What a part does on a beat (MIXES); before the tune, two bars of nobody and two of everybody."""
        if t < -EPS:
            return "." if t < -2 * self.bar - EPS or part not in ("guitar", "bass", "drums") else {"drums": "c"}.get(part, "x")
        sign = MIXES[self.who(pass_i)][part][self.quarter(t)]
        if part == "tune" and sign != "t":
            return "t" if self.pull > KEEPS else "2" if sign == "s" and self.pull < SOLO and self.who(pass_i) == "the break" else sign
        return sign

    def end(self, pass_i: int) -> float:
        """The beat of the last stroke of a song."""
        return self.tune.beats - 2 * self.bar if self.who(pass_i) == "everyone" else self.tune.beats

    def into(self, t: float) -> float:
        """How many beats a beat is from the last stroke of a stop: every two bars, from where its quarter begins, there is one."""
        return (t - self.bar * self.quarters[self.quarter(t)]) % (2 * self.bar)

    def silent(self, pass_i: int, t: float) -> bool:
        if t < 0:
            return t < -2 * self.bar - EPS
        return t > self.end(pass_i) + 1 - EPS or self.sign("guitar", pass_i, t) == "1" and self.into(t) > 2 - EPS

    def gang(self, pass_i: int, bar: int) -> bool:
        """Whether everybody shouts in a bar: the last one of a quarter in which the guitar is open."""
        return 0 <= bar < self.tune.bars - 1 and bar + 1 in self.quarters and self.sign("guitar", pass_i, self.bar * bar) == "x"

    def strokes(self, part: str, pass_i: int, t: float) -> list:
        """What the guitar, the bass or the drums have on this beat of the tune, half a beat long."""
        self.lines(pass_i)
        return self.rest[pass_i][part].get(round(2 * t), [])

    # The parts

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        for old in [p for p in self.rest if p < pass_i - 1]:
            del self.rest[old]
        self.rest[pass_i] = {part: defaultdict(list) for part in ("guitar", "bass", "drums")}
        shout = rng.choice(SHOUTS[self.bar])
        for bar in range(-2 * self.intro if pass_i == 0 else 0, self.tune.bars):
            self.strings_in(pass_i, bar, shout, rng)
            self.drums_in(pass_i, bar, shout, rng)
        lead = self.sung(pass_i, rng)
        return lead, self.beside(pass_i, lead, shout, rng)

    # The tune

    def sung(self, pass_i: int, rng: random.Random) -> list[Play]:
        """The tune, on the beat and hard, and each of its notes as the sign of its quarter has it."""
        its, out = self.tune.melody, []
        bones = self.bones()
        for q, (a, b) in enumerate(zip(self.quarters, self.quarters[1:])):
            a, b = self.bar * a, self.bar * b
            notes, sign = self.tune.between(a, b), self.sign("tune", pass_i, a)
            if sign == "2":
                out += self.two_notes(a, b, rng)
                continue
            if sign == "b":
                notes = [n for n in notes if n in bones]
            simple = {bar for bar in range(self.quarters[q], self.quarters[q + 1]) if sign == "s" and rng.random() < 0.75 - 0.5 * self.pull}
            for n, nxt in zip(notes, [*notes[1:], None]):
                until = nxt.t if nxt else min((x.t for x in its if x.t > n.end - EPS), default=self.tune.beats)
                bar = int((n.t + EPS) // self.bar)
                if sign == "b":
                    n = replace(n, dur=min(until - n.t, 2 * self.bar))
                if bar in simple and n.dur < 1 - EPS:  # what is quick: the note on the beat, twice
                    if n.t % 1 < EPS:  # until one comes in that is not quick
                        stop = min((m.t for m in notes if m.t > n.t + EPS and m.dur >= 1 - EPS), default=b)
                        out += [Play(n.t + x, min(0.42, stop - n.t - x), n.midi, v) for x, v in ((0, 1.1), (0.5, 0.95)) if n.t + x < stop - 0.1]
                    continue
                if sign == "s" and n.dur >= 2 - EPS and rng.random() < 1.3 - 0.8 * self.pull:
                    out += self.struck(n, rng)
                    continue
                slid = -rng.choice((1, 2)) if pass_i and n.dur >= 2 - EPS and rng.random() < 1.6 * (1 - self.pull) else 0
                on = 1.15 if n.t % self.bar < EPS else 1.05 if n.t % 1 < EPS else 0.95
                out.append(Play(n.t, some(n.dur - (0.08 if n.dur < 1 else 0.12 if n.dur < 3 else 0.5), n.dur), n.midi, on * rng.uniform(0.96, 1.04), bend=slid))
        return [replace(n, amp=LEAD) for n in sorted(out, key=lambda n: n.t)]

    def bones(self) -> list[breaks.Note]:
        """What is left of the tune when the band goes at half the speed: what is on the strong beats, or long. Two bars that have nothing like that keep all."""
        out = []
        for a in range(0, self.tune.beats, 2 * self.bar):
            its = self.tune.between(a, a + 2 * self.bar)
            out += [n for n in its if breaks.strong(n.t, self.bar) or n.dur >= 1.5 - EPS] or its
        return out

    def struck(self, n: breaks.Note, rng: random.Random) -> list[Play]:
        """A long note, struck again on every eighth or on every beat."""
        gap = rng.choice((0.5, 0.5, 1))
        many = max(1, int(n.dur / gap + EPS))
        hard = lambda i: 1.15 if i == 0 else 0.98 if (gap * i) % 1 < EPS else 0.85
        return [Play(n.t + gap * i, gap * 0.86 if i < many - 1 else some(n.dur - gap * i - 0.1, gap), n.midi, hard(i)) for i in range(many)]

    def two_notes(self, a: float, b: float, rng: random.Random) -> list[Play]:
        """A solo, of the home chord's fifth and its root over that, over whatever the chords are, for as long as it takes. The last one is wrong."""
        root, top = self.chord_at(0)[0], 76
        high = top - (top - root) % 12
        out = [Play(a + i / 2, 0.42, high - 5 * (i % 2 == 0), 1.1 if i % 2 == 0 else 0.95) for i in range(round(2 * (b - a)) - 2)]
        return [*out, Play(b - 1, 0.9, high + 1, 1.2)]

    # Beside the tune

    def beside(self, pass_i: int, lead: list[Play], shout: str, rng: random.Random) -> list[Play]:
        """The second guitar: along under the tune, and in the gang's bars it is the gang."""
        out = []
        for n in lead:
            sign = self.sign("second", pass_i, n.t)
            if sign == "." or self.gang(pass_i, int((n.t + EPS) // self.bar)) or n.t > self.end(pass_i) - EPS:
                continue
            midi = n.midi - 12 if sign == "o" else self.under(n)
            if midi >= breaks.IDIOMS["Guitar"].lo:
                out.append(replace(n, midi=midi, vel=min(1.0, 0.8 * n.vel)))
        for bar in range(self.tune.bars):
            if self.gang(pass_i, bar):
                out += self.shouts(self.bar * bar, shout, rng)
        return [replace(n, amp=SECOND) for n in sorted(out, key=lambda n: (n.t, n.midi))]

    def under(self, n: Play) -> int:
        """A note under one of the tune's: if that is in the chord, the chord's next one that is a third away or more; else two steps down the scale."""
        chord, scale = self.chord_at(n.t), self.scales[int(n.t + EPS) % len(self.scales)]
        if n.midi % 12 in chord:
            return next((m for m in range(n.midi - 3, n.midi - 12, -1) if m % 12 in chord), n.midi - 12)
        steps = [m for m in range(n.midi - 1, n.midi - 12, -1) if m % 12 in scale]
        return steps[1] if len(steps) > 1 else n.midi - 12

    def shouts(self, t0: float, shout: str, rng: random.Random) -> list[Play]:
        """The gang: the whole chord, with its third."""
        out = []
        for k in [k for k, x in enumerate(shout) if x == "x"]:
            pcs = self.chord_at(t0 + k / 2)[:3]
            for i, m in enumerate(m for m in range(59, 71) if m % 12 in pcs):
                out.append(Play(t0 + k / 2, 0.45, m, rng.uniform(0.8, 0.95), late=0.003 * i))
        return out

    # The guitar and the bass

    def strings_in(self, pass_i: int, bar: int, shout: str, rng: random.Random) -> None:
        """A bar of both: [(which, how many eighths long, how hard)]. The guitar's is a chord, and the bass has its own note."""
        t0, eighths, end = self.bar * bar, 2 * self.bar, self.end(pass_i)
        guitar, bass = self.sign("guitar", pass_i, t0), self.sign("bass", pass_i, t0)
        out, gang = self.rest[pass_i], self.gang(pass_i, bar)
        if bass == ".":
            return

        def both(k: int, long: float, hard: float) -> None:
            t = t0 + k / 2
            if guitar != ".":
                out["guitar"][round(2 * t)].append(("x", long, hard))
            out["bass"][round(2 * t)].append((low(self.chord_at(t)[0]), long, hard))

        if t0 > end - EPS:
            if t0 < end + EPS:
                both(0, 1.6, 1.1)
        elif gang:
            for k in [k for k, x in enumerate(shout) if x == "x"]:
                both(k, 0.9, 1.1)
        elif guitar == "1":
            into = self.into(t0)
            for k, hard in ((0, 1.1), *(((3, 1.0),) if (t0 - self.bar * self.quarters[self.quarter(t0)]) % (4 * self.bar) >= 2 * self.bar else ())):
                if into < EPS:
                    both(k, 1.0, hard)
        elif guitar == "r":
            begins = [k for k in range(eighths) if k == 0 or k % 2 == 0 and self.chord_at(t0 + k / 2) != self.chord_at(t0 + k / 2 - 1)]
            for k, nxt in zip(begins, [*begins[1:], eighths]):
                both(k, nxt - k, 1.05)
        else:
            grown = self.grown(t0) if guitar == "g" else 0.0
            for k in range(eighths):
                t, on = t0 + k / 2, k % 2 == 0
                if guitar in "mg":
                    lean = k == 0 and guitar == "m"  # the hand comes off for the first stroke of a bar
                    out["guitar"][round(2 * t)].append(("m" if not lean and grown < 0.75 else "x", 0.95, (0.95 if on else 0.8) * (0.75 + 0.35 * grown)))
                elif guitar == "x":
                    out["guitar"][round(2 * t)].append(("x", 1.0, (1.0 if on else 0.88) * rng.uniform(0.96, 1.02)))
            self.roots(out["bass"], t0, bass, rng)

    def grown(self, t: float) -> float:
        """How far through its quarter a beat is, 0 to 1."""
        a, b = (self.bar * x for x in self.quarters[self.quarter(t):][:2])
        return (t - a) / (b - a)

    def roots(self, out: dict, t0: float, sign: str, rng: random.Random) -> None:
        """The bass's bar: the root on every eighth. Now and then two notes lead into another chord."""
        eighths = 2 * self.bar
        goal = low(self.chord_at(t0 + self.bar)[0])
        for k in range(eighths):
            now = self.chord_at(t0 + k / 2)
            root = low(now[0])
            midi = root + (12 if eighths - 4 <= k < eighths - 2 else 7 if k >= eighths - 2 and (root + 7) % 12 in now else 0) * (sign == "w")
            out[round(2 * t0) + k] = [(midi, 0.95, 1.0 if k % 2 == 0 else 0.86)]
        root = low(self.chord_at(t0 + self.bar - 1)[0])
        if goal != root and t0 >= 0 and self.chord_at(t0) == self.chord_at(t0 + self.bar - 1) and rng.random() < 0.45:
            way, scale = (1 if goal > root else -1), self.scales[int(t0 + self.bar - 1) % len(self.scales)]
            between = [m for m in range(goal - way, root, -way) if m % 12 in scale][:2][::-1]
            for k, midi in zip(range(eighths - len(between), eighths), between):
                out[round(2 * t0) + k] = [(midi, 0.95, 0.95)]

    # The drums

    def drums_in(self, pass_i: int, bar: int, shout: str, rng: random.Random) -> None:
        t0, eighths, out, end = self.bar * bar, 2 * self.bar, self.rest[pass_i]["drums"], self.end(pass_i)
        sign = self.sign("drums", pass_i, t0)

        def hit(k: float, what, v: float, desk: Desk | None = None) -> None:
            name, hz = (what, 0.0) if isinstance(what, str) else ("kick", TOMS[what])
            if name == "tom":
                name, hz = "kick", TOMS[2]
            step = int(k + EPS)
            out[round(2 * t0) + step].append((name, v * rng.uniform(0.94, 1.0), hz, k - step, desk))

        def crash(k: float = 0) -> None:
            hit(k, "kick", 0.95)
            hit(k, "ohat", 1.0, SPLASH)

        if t0 < -2 * self.bar - EPS or t0 > end + EPS:  # the count: one, and two, and one two three four
            slow = bar == -2 * self.intro
            for k in range(0, eighths, 2):
                if t0 > 0 or not slow or k % 4 == 0 and (self.bar == 4 or k == 0):
                    hit(k, "rim", 1.0)
            return
        if abs(t0 - end) < EPS:
            crash()
            hit(0, "snare", 1.0)
            return
        last = bar + 1 in self.quarters  # of its quarter
        if sign == "1":
            for k in range(0, eighths, 2):
                hit(k, "hat", 0.6)
            for k in [round(2 * t) for t in (0, 1.5)]:
                if any(x[0] == "x" for x in self.rest[pass_i]["guitar"].get(round(2 * t0) + k, [])):
                    crash(k)
                    hit(k, "snare", 0.9)
            if last or self.into(t0) > EPS and rng.random() < 0.4:
                for before, what, v in rng.choice(LARGE if last else SMALL):
                    hit(eighths - before, what, v)
            return
        if self.gang(pass_i, bar):
            for k in [k for k, x in enumerate(shout) if x == "x"]:
                hit(k, "kick", 0.95)
                hit(k, "snare", 0.95)
                hit(k, "ohat", 0.7)
            return
        fill = rng.choice(LARGE) if last or bar == -1 else SMALL[rng.randrange(len(SMALL))] if (bar + 1) % 4 == 0 and rng.random() < 0.6 else ()
        if sign == "g" and not last:
            fill = ()
        ends = eighths - max((before for before, *_ in fill), default=0)
        first = bar - (self.quarters[self.quarter(t0)] if bar >= 0 else -2)  # which of its quarter's
        if any(a - EPS <= t0 and t0 + self.bar <= b + EPS for a, b in self.gallops) and sign in "vc":
            sign = "*"
        grown = 0.45 + 0.55 * self.grown(t0) if sign == "g" else 1.0
        for what, line in BEATS[self.bar][sign].items():
            for k in range(int(ends)):
                x = line[(first % 2) * eighths + k]
                if x != "." and not (first == 0 and k == 0 and what in ("kick", "hat", "ohat")):
                    hit(k, what, int(x) / 10 * grown)
        if first == 0:
            crash()
        for before, what, v in fill:
            hit(eighths - before, what, v)


# The parts as the conductor asks for them (BAND_CHORDS, BAND_BASS and BAND_DRUMS)

MUTED = 0.13  # s that a stroke sounds with a hand on the strings


def eighth(c, k: int) -> int | None:
    """Which eighth of two bars a step is on, for whoever has no band of this kind; none: it is between two."""
    per = 1 if c.laid_in() == 2 else 2
    n = c.steps_in_bar() // per
    return (c.bar % 2 * n + k // per) % (4 * c.metre()) if k % per == 0 else None


def downstrokes(c, t: float, k: int) -> None:
    """The guitar: the root, the fifth and the octave, struck down on every eighth, as the band has it."""
    if not c.pcs:
        return
    where = c.place_in_tune(k)
    if isinstance(c.band, FourPiece):
        its, pcs = c.band.strokes("guitar", *where), c.band.chord_at(where[1])
    else:
        its = [("x", 1.0, 0.88 if eighth(c, k) % 2 else 1.0)] if eighth(c, k) is not None and not (c.band and c.band.silent(*where)) else []
        pcs = tuple(c.pcs)
    a_step = c.step_s() * (2 if c.laid_in() == 1 else 1)  # an eighth, s
    level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords")
    for how, long, hard in its:
        c.written = long * a_step / c.step_s()
        seconds, notes = MUTED if how == "m" else long * a_step + 0.02, power(pcs)
        if c.bands and c.voice("pad") in AMPED and len(notes) == 3:  # all three in one amplifier
            play(c, "pad", t, seconds, notes[0], level * hard, Play(0, 0, notes[0], amp=RHYTHM._replace(hand=1.0 if how == "m" else 0.0)))
        else:
            for i, m in enumerate(notes):
                play(c, "pad", t + 0.002 * i, seconds, m, level * hard * (1.0, 0.9, 0.8)[i], None, 0.4)
        c.emit(t, "stab", v=round(min(1.0, hard) * (0.6 if how == "m" else 1.0), 2))


def roots(c, k0: int, root: int) -> None:
    """The bass, on every eighth with the guitar."""
    for k in range(k0, c.steps_in_bar()):
        where = c.place_in_tune(k)
        if isinstance(c.band, FourPiece):
            for midi, long, hard in c.band.strokes("bass", *where):
                c.bass_plan[k] = (midi, long, hard)
        elif eighth(c, k) is not None and not (c.band and c.band.silent(*where)):
            c.bass_plan[k] = (low(c.chord_in_bar(k)[0]), 1.9 if c.laid_in() == 1 else 0.95, 0.86 if eighth(c, k) % 2 else 1.0)


def bash(c, t: float, k: int) -> None:
    """The drums: what the band has for this eighth; without one, the straight beat, and a fill in every eighth bar."""
    if isinstance(c.band, FourPiece):
        for what, v, hz, late, desk in c.band.strokes("drums", *c.place_in_tune(k)):
            c.strike(t + late * c.step_s(), k, what, v, hz, desk)
        return
    i = eighth(c, k)
    if i is None or c.band and c.band.silent(*c.place_in_tune(k)):
        return
    for what, line in BEATS[c.metre()]["v"].items():
        if line[i] != ".":
            c.strike(t, k, what, int(line[i]) / 10 * c.luck("level", what).uniform(0.94, 1.0))


PRESET = ("The tune in two", "Techno punk", "Techno punk band", {})
add(Genre(NAME, "three overdriven guitars, a bass and drums, fast", arrange, FourPiece, PRESET, metres=(3, 4)))
