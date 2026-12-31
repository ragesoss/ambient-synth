"""Ambient: a slow tune over a held chord, which a system takes apart and puts together again, on a felt piano and a dobro in a long room (ambient/genres.py).

A tune is still known when it is played at a third of its speed, if one has all of it. So it is slow (`pace`), and nothing is left out at first. What there
is in place of that is light and shade: of the notes in every two beats one is lit and rings (`lit`), and those between are far away and hardly there.

Under it is a bed (`Duo.bedded`): the key's own first and fifth notes, held for as long as the tune bears them, and a few soft voices over them, which come in one after
another. There is about one chord in ten seconds (`chart`), and it leaves out what would rub against the tune.

Four times through are a round (`Duo.ROUND`): the tune; its bones, which are the lit notes, on the other instrument; then it comes apart, and three pieces of it go round by themselves,
each in a time of its own, so that they never meet in the same way again (`LOOPS`); then hardly anything, a note where a line of the tune began and one where it ended. And then the tune is
back, with the two players changed about.

There is no beat to be heard and nobody keeps one, so a tune stays in its own metre, and any other will do.
"""

import itertools
import math
import random
from collections import defaultdict
from dataclasses import replace

from . import breaks, harmony, music
from .genres import EPS, Band, Desk, Genre, Play, add, divided, play, struck, written_once
from .tunes import Tune

NAME = "ambient"
SLOWEST, FASTEST = 55, 72  # beats a minute
NOTES = 54  # of the tune in a minute: as near to that as those two let it. People know a tune down to one in two and a half seconds, and no slower
CHORD = 6.5  # s: for so long at least does a chord last, but for the tune's own if they are nearly that (`LASTS`)
LASTS = 4.5
SHORTEST = 3.0
CELLS = {3: (0,), 4: (0, 2), 5: (0, 3), 7: (0, 2, 4)}  # the beats of a bar from which on one note is lit, up to the next of them
LOOPS = (19, 23, 29)  # beats: after so many each of the three pieces comes again, the lowest most seldom. They are all together again after 12,673


# The tune: how fast it is, its light and its chords

def pace(m: breaks.Tune, own: float = FASTEST) -> float:
    """Its beats a minute: the more notes it has to a beat, the slower. `own`: what it is played at elsewhere; it is no quicker than that, if that is not too slow for here."""
    return max(SLOWEST, min(FASTEST, own, NOTES * m.beats / max(1, len(m.melody))))


def cells(m: breaks.Tune) -> list[tuple[int, int]]:
    """The stretches of the tune in each of which one note is lit: two beats, or in three a bar."""
    begins = [m.line(b) + x for b in range(m.bars) for x in CELLS[m.bar]]
    return list(zip(begins, [*begins[1:], m.beats]))


def lit(m: breaks.Tune, chord_at) -> list[breaks.Note]:
    """The notes that are lit: of those that begin in a cell the longest and strongest, which the chord likes to have too. Not the same one three times running, if there is
    another as good."""
    out: list[breaks.Note] = []
    for a, b in cells(m):
        def worth(n: breaks.Note) -> float:
            again = len(out) > 1 and out[-1].midi == out[-2].midi == n.midi
            return min(n.dur, 2) + 0.6 * (n.t < a + EPS) + 0.25 * (n.t % 1 < EPS) + 0.7 * (n.midi % 12 in chord_at(n.t)) - 0.8 * again
        its = m.between(a, b)
        if its:
            out.append(max(its, key=lambda n: (round(worth(n), 6), -n.t)))
    return out


def rubs(x: int, others) -> bool:
    """Whether a pitch class is a half step from one of the others."""
    return any((x - y) % 12 in (1, 11) for y in others)


def chart(t: Tune, beat: float) -> list[dict]:
    """A tune's chords, few enough to float: one to so many bars as last long enough (`CHORD`), a `beat` being that many seconds. Of those that the tune has there it is the one with
    the most of what is lit in it; at the end of a part, the one that this ends on. What comes from outside the scale has to have a lit note that needs it. Where the tune's own chords
    last nearly as long already, they are left alone: they are what it is known by."""
    m, slots, home = t.melody, music.preset_slots(t.scale), music.KEYS.index(t.key)
    its, at = [], 0.0  # [from, to, entry, its pitch classes]
    for e in t.loop:
        its.append((at, at + e["beats"] * t.k, e, tuple((home + x) % 12 for x in harmony.item_tones(slots, e))))
        at += e["beats"] * t.k
    under = lambda x: next((pcs for a, b, _, pcs in its if a - EPS <= x < b - EPS), its[-1][3])
    light, bars = lit(m, under), next((n for n in (1, 2, 4) if n * m.bar * beat >= CHORD), 4)
    out: list[dict] = []
    for b0, b1 in m.part_bars():
        lines = [*range(b0, b1 - bars + 1, bars)] or [b0]
        for c, d in zip(lines, [*lines[1:], b1]):  # (what is left over at the end of a part belongs to the last)
            a, b = m.line(c), m.line(d)
            whole = [x for x in its if x[0] < b - EPS and x[1] > a + EPS]
            there = [(max(a, x), min(b, y), e, pcs) for x, y, e, pcs in whole]
            if all((y - x) * beat > LASTS - EPS for x, y, *_ in whole):
                out += [{**e, "beats": round(y - x, 3)} for x, y, e, _ in there]
                continue
            shine = [n for n in light if a - EPS <= n.t < b - EPS]
            has = lambda pcs: sum(n.dur for n in shine if n.midi % 12 in pcs)
            strange = lambda pcs: {p for p in pcs if (p - home) % 12 not in slots}
            may = [x for x in there if strange(x[3]) <= {n.midi % 12 for n in shine}] or there
            last = there[-1] if b1 == d and there[-1] in may else None  # the one that a part comes home on
            e, pcs = (last or max(may, key=lambda x: (has(x[3]) + 0.3 * (x[1] - x[0]), -x[0])))[2:]
            needs = [y - x for x, y, _, its_own in there if any(rubs(n.midi % 12, pcs) and n.midi % 12 in strange(its_own) for n in shine)]
            if needs and all((y - x) * beat > SHORTEST for x, y, *_ in there):  # a lit note from outside the scale has its own chord, and those beside it have theirs
                out += [{**e, "beats": round(y - x, 3)} for x, y, e, _ in there]
            else:
                out.append({**e, "beats": b - a})
    return written_once(out, limit=32)  # a merged chord must still be reachable by Evolve


def arrange(t: Tune) -> Tune:
    bpm = pace(t.melody, (50 + 100 * t.tempo) * t.k)
    return replace(t, name=f"{t.name}, {NAME}", k=1, tempo=round((bpm - 50) / 100, 4), swing=0.0, loop=chart(t, 60 / bpm), credit=f"{t.credit}; arranged here", genre=NAME)


# How far away a note is: how much of it is heard as it is, how much of it only as the room and the echo have it

LIT = Desk(0.55, 1.0, 0.3)
HALF, SHADE = (Desk(0.35, 0.75, 0.25), Desk(0.25, 0.52, 0.17)), (Desk(0.18, 0.45, 0.15), Desk(0.13, 0.31, 0.1))  # the lead's, and the second player's
AWAY = Desk(0.25, 0.85, 0.35)  # in the loops, and where hardly anything is left
FARTHEST = Desk(0.1, 0.8, 0.2)  # who answers
UNDER = Desk(1.2, 0.04)  # the bass. A low note that is held rings in the room, and on some pitches much more than on others: C and A were 12 and 9 dB louder than the softest
LEVEL = {"tune": 0.9, "bones": 1.0, "apart": 0.9, "far": 1.1}  # how loud the bed is in each
LOWEST = 43  # MIDI number: a dobro's lowest string


class Duo(Band):
    """The lead and a second player, who have the same to do by turns: who has the tune this time leaves it to the other one after that."""
    ROUND = ("tune", "bones", "apart", "far")
    rings = True  # its notes ring on into those that follow

    def __init__(self, *its):
        self.made_for = None
        super().__init__(*its)

    def reset(self) -> None:
        super().reset()
        m = self.tune
        self.beat = 60 / pace(m)  # s, about: somebody may have chosen another tempo
        self.intro = 2 if m.bar < 5 else 1  # five to nine seconds
        self.light = lit(m, self.chord_at)
        self.shining = {n.t for n in self.light}
        self.lower = -12 if m.range()[0] - 12 >= LOWEST else 0  # the second player has the tune where that lies, and moves it as a whole
        self.rest: dict[int, dict[str, dict[int, list[Play]]]] = {}  # which time through -> chords or bass -> sixteenth of it -> what begins there

    # The form

    def names(self) -> tuple[str, ...]:
        """What the times through are, over and over: who wants the tune (`pull`) has it, whole or its bones, and who wants little of it has mostly what is left of it."""
        return self.ROUND[:2] if self.pull > 0.9 else ("bones", "apart", "far", "apart") if self.pull < 0.25 else self.ROUND

    def stages(self, pass_i: int) -> list[tuple[str, int, int]]:
        """What happens in a time through: what it is, from which beat to which. If a tune is so long that four times through it would be a quarter of an hour or more, two
        are a round, and the second has everything but the tune itself."""
        names, m = self.names(), self.tune
        if names is self.ROUND and m.beats * self.beat > 240:
            cuts = [m.line(b) for b in divided(m, 3)]
            return [("tune", 0, m.beats)] if pass_i % 2 == 0 else list(zip(self.ROUND[1:], cuts, cuts[1:]))
        return [(names[pass_i % len(names)], 0, m.beats)]

    def changed_about(self, pass_i: int) -> bool:
        """Whether the second player has what the lead had the first time: in every other round."""
        before = [name for p in range(pass_i + 1) for name, *_ in self.stages(p)]
        return max(0, before.count(self.names()[0]) - 1) % 2 == 1

    def lines(self, pass_i: int) -> tuple[list[Play], ...]:
        self.heed()
        return super().lines(pass_i)

    def heed(self) -> None:
        """A time through takes minutes, so what the listener wants of the tune and of its shade is there from the next bar on, and not only from the next time through."""
        if self.made_for != (self.names(), self.shaded()):
            if self.made_for and self.made_for[0] != self.names():
                self.rest.clear()
            self.made_for = (self.names(), self.shaded())
            self.passes.clear()

    def shaded(self) -> float:
        """How much there is of the notes that are not lit, from none to nearly as much as of the others: the listener's "Note density"."""
        d = self.density
        return round(max(0.0, (d - 0.25) / 0.75) if d <= 1 else 1 + 0.8 * (d - 1), 3)

    # A time through

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        out: tuple[list[Play], list[Play]] = ([], [])
        turned = self.changed_about(pass_i)
        for name, a, b in self.stages(pass_i):
            first, other = out[turned], out[not turned]
            {"tune": self.whole, "bones": self.bones, "apart": self.apart, "far": self.far}[name](pass_i, a, b, first, other, (self.lower * turned, self.lower * (not turned)), rng)
        if pass_i == 0:  # the room is empty: one note, far away, and the bed comes in
            out[1].append(Play(-self.intro * self.tune.bar, 8, self.near(self.tune.key, 50), 0.6, desk=FARTHEST))
        return tuple(sorted(line, key=lambda n: n.t) for line in out)

    def near(self, pc: int, midi: int) -> int:
        return midi - 6 + (pc - midi + 6) % 12

    def late(self, t: float, rng: random.Random) -> float:
        """How far behind the beat a hand is, s: it takes its time in the middle of a phrase, and is there again when the next one begins."""
        a, b = self.tune.span(self.tune.phrase_of(t))
        return 0.07 * math.sin(math.pi * (t - a) / (b - a)) + rng.triangular(0, 0.03, 0.01)

    def arc(self, t: float) -> float:
        """How a line grows and falls over eight bars, 0 to 1."""
        long = 8 * self.tune.bar
        return math.sin(math.pi * (t % long) / long)

    def bright(self, n: breaks.Note, up: int, rng: random.Random, vel: float = 0.72, desk: Desk = LIT) -> Play:
        """A lit note: it rings on over the next one."""
        after = next((x.t for x in self.light if x.t > n.t + EPS), self.tune.beats)
        long = max(1.7 * (after - n.t), n.dur, 2.6 / self.beat)
        return Play(n.t, min(long, 7 / self.beat), n.midi + up, vel + 0.14 * self.arc(n.t) - 0.008 * (n.midi - 66) + rng.uniform(-0.03, 0.03), late=self.late(n.t, rng), desk=desk)

    def dim(self, n: breaks.Note, up: int, rng: random.Random, pass_i: int) -> Play:
        """One that is not. Of those that are held for a beat the tune's own rhythm is made, so there is more light on them. A dobro's stay as loud as they begin, so they have less."""
        held = n.dur > 1 - EPS
        vel = ((0.42 if held else 0.16) + 0.08 * self.arc(n.t) + rng.uniform(0, 0.08)) * self.shaded()
        return Play(n.t, max(1.3 * n.dur, 1.6 / self.beat), n.midi + up, min(0.8, max(0.01, vel)), late=self.late(n.t, rng), desk=(HALF if held else SHADE)[self.changed_about(pass_i)])

    def whole(self, pass_i, a, b, first, other, ups, rng) -> None:
        """The tune, every note of it. Where it holds one for four beats or more, or rests as long, the other player answers with a note of the chord, from far away; and
        the end of every second line has the same note under it."""
        its = self.tune.between(a, b)
        first += [self.bright(n, ups[0], rng) if n.t in self.shining else self.dim(n, ups[0], rng, pass_i) for n in its if n.t in self.shining or self.shaded() > 0.02]
        for n, after in zip(its, [*its[1:], None]):
            if (after.t if after else b) - n.t > 4 - EPS:
                may = [p for p in self.chord_at(n.t + 2) if not rubs(p, {n.midi % 12}) and p != n.midi % 12] or [n.midi % 12]
                other.append(Play(n.t + 2, 6 / self.beat, self.near(rng.choice(may), 64 + ups[1] // 2), 0.6, late=rng.uniform(0, 0.06), desk=FARTHEST))
        for j, (b0, b1) in enumerate(self.tune.phrases()):
            last = next((n for n in reversed(self.light) if self.tune.line(b0) - EPS <= n.t < self.tune.line(b1) - EPS), None)
            if j % 2 and last and all(abs(x.t - last.t) > 2 for x in other):
                other.append(Play(last.t, 6 / self.beat, last.midi + ups[1], 0.55, late=self.late(last.t, rng) + 0.05, desk=FARTHEST))

    def bones(self, pass_i, a, b, first, other, ups, rng) -> None:
        """What is lit, on the other instrument. The one that had the tune keeps the last few notes of each line that are not."""
        other += [self.bright(n, ups[1], rng, 0.7) for n in self.light if a - EPS <= n.t < b - EPS]
        for j in range(len(self.tune.phrases())):
            x, y = self.tune.span(j)
            left = [n for n in self.tune.between(x, y) if n.t not in self.shining and n.t >= y - self.tune.bar - EPS][-3:]
            first += [self.dim(n, ups[0], rng, pass_i) for n in left if self.shaded() > 0.02 and a - EPS <= n.t < b - EPS]

    def far(self, pass_i, a, b, first, other, ups, rng) -> None:
        """The note that a line of the tune begins with, and the one that it ends with, each in its place."""
        for j in range(len(self.tune.phrases())):
            x, y = self.tune.span(j)
            its = [n for n in self.light if x - EPS <= n.t < y - EPS and a - EPS <= n.t < b - EPS]
            if its:
                first.append(replace(self.bright(its[0], ups[0], rng, 0.55, AWAY), dur=7 / self.beat))
            if len(its) > 1:
                other.append(replace(self.bright(its[-1], ups[1], rng, 0.55, AWAY), dur=7 / self.beat))

    # Apart

    def calm(self) -> frozenset:
        """The pitch classes of the lit notes that have no half step among them, those that there are most of first: whatever of them meets, nothing rubs."""
        much: dict[int, float] = defaultdict(float)
        for n in self.light:
            much[n.midi % 12] += n.dur
        out: set[int] = set()
        for p in sorted(much, key=lambda p: (-much[p] - 1000 * (p == self.tune.key), p)):
            if not rubs(p, out):
                out.add(p)
        return frozenset(out)

    def pieces(self, rng: random.Random) -> list[list[breaks.Note]]:
        """Three pieces of the tune, of two or three lit notes that follow each other in one of its lines: a high one, one that a part begins with, and a low one. If it has too few
        such, a single note will do."""
        calm, m = self.calm(), self.tune
        def runs(many: int) -> list[list[breaks.Note]]:
            ways = [self.light[i:i + many] for i in range(len(self.light) - many + 1)]
            return [w for w in ways if all(n.midi % 12 in calm for n in w) and all(x.midi != y.midi for x, y in zip(w, w[1:])) and m.phrase_of(w[0].t) == m.phrase_of(w[-1].t)]
        mean = lambda w: sum(n.midi for n in w) / len(w)
        alone = [[n] for n in self.light if n.midi % 12 in calm] or [[n] for n in self.light]
        threes, twos = runs(3) or runs(2) or alone, runs(2) or alone
        begins = [m.line(b) for b, _ in m.part_bars()]
        middle = rng.choice(sorted(threes, key=lambda w: min((w[0].t - x) % m.beats for x in begins))[:2])
        def other(those, *kinds):  # one that sounds different, of the first kind that has such
            said = [[n.midi for n in w] for w in those]
            return next((found for ws in kinds if (found := [w for w in ws if [n.midi for n in w] not in said])), kinds[0])
        high = rng.choice(sorted(other([middle], threes, twos, alone), key=lambda w: (-mean(w), w[0].t))[:3])
        low = rng.choice(sorted(other([middle, high], twos, alone), key=lambda w: (mean(w), w[0].t))[:3])
        return [high, middle, low]

    def apart(self, pass_i, a, b, first, other, ups, rng) -> None:
        """Three pieces of the tune, each coming again after a time of its own. They are counted from the beginning of the music, so no time through has them as another had.
        As they go round they wear off: what is weakest in them goes first."""
        begun = pass_i * self.tune.beats
        for i, (long, its) in enumerate(zip(LOOPS, self.pieces(rng))):
            line, up, gap = (other, ups[1], 4) if i == 2 else (first, ups[0], 2)
            strong = max(its, key=lambda n: (n.dur, -n.t))
            for m in range(math.ceil((begun + a) / long), math.ceil((begun + b) / long)):
                worn = (m * long - begun - a) / (b - a)
                for j, n in enumerate(its):
                    t, vel = m * long + gap * j - begun, 0.62 if n is strong else 0.58 - 0.4 * worn
                    if t < b - EPS and vel > 0.25:
                        line.append(Play(t, min(7, 3.5 * gap * self.beat) / self.beat, n.midi + up, vel + rng.uniform(-0.04, 0.04), late=rng.uniform(0, 0.12), desk=AWAY))

    # The bed

    def strokes(self, part: str, pass_i: int) -> dict[int, list[Play]]:
        """What the chords or the bass begin in a time through, by the sixteenth."""
        self.heed()
        if pass_i not in self.rest:
            for old in [p for p in self.rest if p < pass_i - 1]:
                del self.rest[old]
            self.rest[pass_i] = self.bedded(pass_i, random.Random(f"{self.seed} bed {pass_i}"))
        return self.rest[pass_i][part]

    def spans(self, a: int, b: int) -> list[tuple[int, int]]:
        """The stretches of a time through in which the bed stays as it is: a chord, or if one lasts long some bars of it."""
        cuts = [a, *(x for x in range(a + 1, b) if x > 0 and self.chord_at(x) != self.chord_at(x - 1)), b]
        out = []
        for x, y in zip(cuts, cuts[1:]):
            many = max(1, round((y - x) * self.beat / 9)) if (y - x) * self.beat > 13 else 1
            lines = sorted({x, y, *(self.tune.bar * round((x + (y - x) * i / many) / self.tune.bar) for i in range(1, many))})
            out += [(p, q) for p, q in zip(lines, lines[1:]) if x <= p < q <= y]
        return out

    def heard(self, a: float, b: float) -> dict[int, float]:
        """The pitch classes that stand out in the tune between two beats, and for how long: what is lit, or held for a beat."""
        out: dict[int, float] = defaultdict(float)
        for n in self.tune.between(a, b):
            if n.t in self.shining or n.dur > 1 - EPS:
                out[n.midi % 12] += min(n.end, b) - n.t
        return out

    def root(self, a: float, there: dict[int, float]) -> int:
        """The pitch class that the bass holds, with the fifth over it: the key's own. Where the tune or the chord's root leans against one of those two, the chord's root; and if that
        has no such fifth, or rubs itself, another note of the chord."""
        pcs, key = self.chord_at(a), self.tune.key
        bears = lambda r: sum(x for p, x in there.items() if rubs(p, (r, r + 7))) <= sum(there.values()) / 3 and not rubs(pcs[0], (r, r + 7))
        its = [p for p in pcs if (p + 7) % 12 in pcs or (p + 7) % 12 in self.scale_at(a) and not rubs(p + 7, pcs)]
        return key if bears(key) else next((p for p in (*its, *pcs) if bears(p)), pcs[0])

    def scale_at(self, t: float) -> frozenset:
        return self.scales[int(max(0.0, t) + EPS) % len(self.scales)]

    def chord_at(self, t: float) -> tuple[int, ...]:
        return super().chord_at(max(0.0, t))  # (the introduction has the first one)

    def floats(self, a: float, there, low: int, many: int) -> list[int]:
        """The pitch classes of the bed over a bass: the chord's, without those that rub against the tune or lie a half step over the bass's; and if too few are left, a ninth, a sixth or
        whatever else of the scale is in nobody's way."""
        pcs, bass = self.chord_at(a), (low, (low + 7) % 12)
        fits = lambda p, others: not rubs(p, there) and not rubs(p, others) and not any((p - x) % 12 == 1 for x in bass)
        out = [p for p in pcs if fits(p, ())]
        for x in (2, 9, 7, 0, 5, 10, 4, 3):
            p = (pcs[0] + x) % 12
            if len(out) < many and p in self.scale_at(a) and p not in out and fits(p, out):
                out.append(p)
        return out or [low]

    def voiced(self, pcs: list[int], many: int, last: list[int], rng: random.Random) -> list[int]:
        """So many notes for them, none closer than a third to another, near to the last ones and yet not the same."""
        lo, hi = 50, 67 if many < 4 else 74
        middle = 58 if many < 4 else 60
        ways = [w for w in itertools.combinations([n for n in range(lo, hi + 1) if n % 12 in pcs], min(many, len(pcs) * (1 + (hi - lo) // 13)))
                if all(y - x > 2 for x, y in zip(w, w[1:]))] or [(self.near(pcs[0], middle),)]
        def cost(w) -> float:
            moved = sum(min(abs(x - y) for y in last) for x in w) if last else 0
            return 0.5 * moved + 4 * (list(w) == last) + 0.3 * abs(sum(w) / len(w) - middle) + 3 * (min(len(w), len(pcs)) - len({n % 12 for n in w})) + 0.15 * max(0, w[-1] - w[0] - 14)
        ways.sort(key=lambda w: (cost(w), w))
        return list(ways[0] if len(ways) < 2 or rng.random() < 0.7 else ways[1])

    def bedded(self, pass_i: int, rng: random.Random) -> dict[str, dict[int, list[Play]]]:
        """The chords and the bass, one time through. The voices of a chord come in one after another, swell, and are still there when those of the next one come."""
        out: dict[str, dict[int, list[Play]]] = {"chords": defaultdict(list), "bass": defaultdict(list)}
        calm, last, lows, s = dict.fromkeys(self.calm(), 1.0), [], [], self.beat
        intro = [("tune", -self.intro * self.tune.bar, 0)] if pass_i == 0 else []
        for name, first, end in intro + self.stages(pass_i):
            many = 5 if name == "far" else 3
            for a, b in self.spans(first, end) if first >= 0 else [(first, end)]:
                there, long = calm if name == "apart" else self.heard(max(0, a), max(self.tune.bar, b)), (b - a) * s
                low = self.root(a, there)
                notes = last = self.voiced(self.floats(a, there, low, min(many, 4)), many, last, rng)
                order = rng.sample(range(len(notes)), len(notes))
                up, down = min(3.5, 0.35 * long), min(5.5, 0.6 * long)
                for i, m in zip(order, notes):
                    at = (0.0 if a == first < 0 and not i else 0.9 * i + rng.uniform(0, 0.3)) * min(1, long / 6)
                    vel = LEVEL[name] * rng.uniform(0.85, 1.0) * (3 / len(notes)) ** 0.5
                    out["chords"][4 * a].append(Play(a, (long - at + 0.7 * down) / s, m, vel, late=at, swell=(1.2 if first < 0 and not i else up, down)))
                if lows and lows[-1][2] == low and lows[-1][1] == a and (b - lows[-1][0]) * s < 22:
                    lows[-1][1] = b
                else:
                    lows.append([a, b, low])
        for a, b, low in lows:
            up, down = min(4, 0.3 * (b - a) * s), min(5, 0.4 * (b - a) * s)
            out["bass"][4 * a].append(Play(a, b - a + 0.6 * down / s, 36 + low % 12, 0.8, desk=UNDER, swell=(up, down)))
        return out


# The parts as the conductor asks for them (BAND_CHORDS and BAND_BASS)

def due(c, part: str, k: int) -> list[Play]:
    """What the chords or the bass begin on this sixteenth. If the chord that sounded has just been let go of, for a new key or another voice, what should still be there of it too."""
    anew, c.swelling[part] = c.swelling.get(part) != c.gen, c.gen
    beat = c.step_s() * 4
    if not isinstance(c.band, Duo):
        if c.band and c.band.silent(*c.place_in_tune(k)) or not (anew or c.chord_due(k)):
            return []
        long = c.now["hold"] / beat
        its = c.voicing if part == "chords" else [music.bass_note(c.pcs[0])]
        up, down = min(3.5, 0.35 * long * beat), min(5.5, 0.6 * long * beat)
        return [Play(0, long, m, 0.9, late=0.9 * i * min(1, long * beat / 6), desk=UNDER if part == "bass" else None, swell=(up, down)) for i, m in enumerate(its)]
    pass_i, t = c.place_in_tune(k)
    there = c.band.strokes(part, pass_i)
    out = list(there.get(round(4 * t), []))
    if anew:
        left = [n for its in there.values() for n in its if n.t < t - EPS and n.end - n.swell[1] / beat > t]
        out += [replace(n, dur=n.end - t, late=0.3 * i, swell=(min(n.swell[0], 2), n.swell[1])) for i, n in enumerate(left)]
    much = min(1, beat / c.band.beat)  # somebody may have it quicker than it is meant to be
    return out if much > 1 - EPS else [replace(n, late=n.late * much, swell=(n.swell[0] * much, n.swell[1] * much)) for n in out]


def bed(c, t: float, k: int) -> None:
    """The chords: soft voices that come in one after another, and stay until the next ones are there. Without this band, the chord that there is."""
    if not c.pcs:
        return
    level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords")
    for n in due(c, "chords", k):
        c.written = 4 * n.dur
        play(c, "pad", t + n.late, max(0.5, n.dur * 4 * c.step_s()), n.midi, level * struck(n.vel), n, 0.5)


def drone(c, k0: int, root: int) -> None:
    """The bass: the key's own note, held and held again, and where the tune does not bear that, the chord's. Without this band, always the chord's."""
    for k in range(k0, c.steps_in_bar()) if isinstance(c.band, Duo) else (k0,):
        for n in due(c, "bass", k):
            c.bass_plan[k] = (n.midi, 4 * n.dur, n.vel, n)


PRESET = ("The tune at rest", "Ambient", "Felt and dobro", {})
add(Genre(NAME, "a felt piano and a dobro, slowly, in a long room", arrange, Duo, PRESET, metres=(3, 4, 5, 7), tempo=(SLOWEST, FASTEST), sparse=0.2))
