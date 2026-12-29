"""Bossa nova: a tune as it is sung to a guitar by someone who hardly raises their voice (ambient/genres.py).

A nylon-string guitar is the whole beat by itself. Its thumb has two low notes in a bar, as the big drum of a samba has, the second one harder; its
fingers pluck three strings at once, short and dry, between the beats more than on them and never with that second one, and have the next chord half a
beat before it is due (`BATIDA`). Where a bass plays, the thumb is still. The drummer has a brush, or what comes nearest to one here, for every
eighth, and the cross-stick: three, three, four, three and three eighths apart, over two bars (`STICK`). There is no kick drum: that is the thumb,
and the bass.

This is also how a waltz comes to be in four (`into_four`). Two of its bars have six beats. Two bars of this have five strokes of the stick, and in
their middle a bar line that has none: there the six go, and a run in threes has its threes where the stick falls.

A chord that lasts moves inside: one of its notes goes down by half steps, a bar each, while the others stay (`chart`).

There is nobody to sing here. A flute does, and plainly: a long note sinks a little, is let go when the guitar has something to say, and has no
vibrato until the last time, and hardly any then. Three times through, in three minutes: the flute, and the others come in one by one; vibes, with
what the tune cannot do without (`Conjunto.less`); the flute again, before the beat or behind it (`Conjunto.sung`), until everyone stops for its
last run, and it is alone with the guitar, as in the beginning. (A tune that does not run there is stopped for as well, for two of its bars.)
"""

import math
import random
from dataclasses import replace

from . import breaks, harmony, music
from .genres import EPS, Band, Genre, Play, add, closed_shape, figure, play, spans, stretches
from .sounds import OFF
from .tunes import Tune

NAME = "bossa nova"
BPM = 132
PAIR = 8  # the beats of two bars, which is how long the beat takes to come round

STICK = (0, 1.5, 3, 5, 6.5)  # the beats of two bars that the cross-stick falls on
SIX = (0, 1.5, 3, 4, 5, 6.5)  # and those that a waltz's six go to


# The tune, in four

def into_four(tune: breaks.Tune) -> breaks.Tune:
    """A tune in three, in four, two bars at a time: each beat goes to a stroke of the cross-stick, and the fourth, for which there is none, to the
    bar line. What is between two beats stays as far behind the first. In a run with a figure of three the threes begin on the first four
    strokes: it keeps the notes that it has, and the fifth stroke is there to breathe."""
    if tune.bar == 4:
        return tune
    place = lambda t: PAIR * ((t + EPS) // 6) + SIX[int((t + EPS) % 6)] + (t + EPS) % 1 - EPS
    out = []
    for stretch, runs in stretches(tune.notes, tune.bar):
        threes = runs and figure([n.midi for n in stretch]) == 3 and stretch[0].t % 1.5 < EPS and all(abs(n.dur - 0.5) < EPS for n in stretch)
        for i, n in enumerate(stretch):
            if threes:
                a = stretch[i - i % 3].t
                out.append(replace(n, t=PAIR * (a // 6) + STICK[round(a % 6 / 1.5)] + n.t - a))
            else:
                out.append(replace(n, t=round(place(n.t), 6), dur=round(place(n.end) - place(n.t), 6)))
    return replace(tune, bar=4, notes=out)


# The chart

# What a chord that lasts has in each of its bars, over and over: a minor one, the first time that it comes for four bars or more and any other time;
# a dominant; another major one. None: what leads on, if it is the chord's last bar
INSIDE = {"first": ("", "maj7", "7", "6"), "minor": ("7", "6", "6", None), "dominant": ("9", "7♭9", "7", None), "major": ("maj7", "6", "maj7", None)}


def chart(t: Tune, m: breaks.Tune, moves: bool = True) -> list[dict]:
    """A tune's chords as this music has them, of four notes, one chord to a bar. Where one lasts, a note in it goes down by half steps and the
    others stay: from a minor chord's root to its sixth, or from a dominant's ninth to its root. Its last bar leads into the next. A major chord has
    its seventh and its sixth by turns, but only the sixth while the tune rests on its root, which is a half step from that seventh. If a tune is so long
    that a chart has no room for all that, a chord that lasts stays as it is."""
    home, its, out, seen, at = music.KEYS.index(t.key), spans(t), [], set(), 0
    rests = lambda root, a, b: any((x.midi - home - root) % 12 == 0 and min(x.end, b) - max(x.t, a) > 1 + EPS for x in m.melody)
    for i, (root, low, n) in enumerate(its):
        goal, goal_low, _ = its[(i + 1) % len(its)]
        what = "minor" if low else "major" if root in (0, 3, 5, 8) else "dominant"
        if low and n >= 4 and root not in seen:
            what = "first"
            seen.add(root)
        for j in range(math.ceil(n)):
            kind, beats = INSIDE[what][j % 4 if moves else 0], 4 * min(1, n - j)
            if kind is None and j == n - 1 and goal != root:
                has = {(x.midi - home) % 12 for x in m.melody if x.t < at + beats - EPS and x.end > at + EPS}
                chord = leading(goal, goal_low, has) or named(root, low, INSIDE[what][2])
            else:
                kind = INSIDE[what][2] if kind is None else kind
                chord = named(root, low, "6" if what == "major" and rests(root, at, at + beats) else kind)
            out.append({"chord": chord, "beats": beats})
            at += beats
    return chart(t, m, False) if moves and len(out) > harmony.MAX_LOOP else out


def named(root: int, low: bool, kind: str) -> str:
    return harmony.any_chord(root % 12, "min" if low else "maj") + kind


def leading(goal: int, low: bool, tune: set[int]) -> str | None:
    """The chord that leads to one on `goal`: its dominant; or the one a half step over it, which has the same two notes that matter; or, to a
    dominant, the half-diminished one. The first that the tune's notes do not rub against, and if there is none, None."""
    ways = [named(goal + 7, False, "7♭9" if low or goal == 7 else "9")] * (goal != 0) + [named(goal + 1, False, "9")] + ["iiø"] * (goal == 7)
    return next((w for w in ways if not any(rubs(w, x) for x in tune)), None)


def rubs(chord: str, x: int) -> bool:
    """Whether a note of the tune is a half step over one of a chord's, or under its third. Its fifth does not count: the guitar leaves it out."""
    root, ivs, n = harmony.roman(chord)
    its = {(root + i) % 12 for i in ivs[:n] if i != 7}
    return x not in its and ((x - 1) % 12 in its or (x + 1) % 12 == (root + ivs[1]) % 12)


def arrange(t: Tune) -> Tune:
    m = into_four(t.melody)
    lo, hi = m.range()
    m = replace(m, notes=[replace(n, midi=n.midi + 12 * round((75 - (lo + hi) / 2) / 12)) for n in m.notes])  # over the guitar
    return replace(t, name=f"{t.name}, {NAME}", metre=4, k=1, tempo=(BPM - 50) / 100, swing=0.0, loop=chart(t, m), melody=m,
                   credit=f"{t.credit}; arranged here", genre=NAME)


# The guitar's strokes in two bars, an eighth to a sign. The last of a bar has the chord of the next one already
BATIDA = {
    "begin": "x..x..x.x.x..x.x",
    "plain": ".x.x..x.x.x..x.x",
    "early": ".x.x...x..x..x.x",
    "again": "x.x..x.x..x..x.x",
    "few": "...x...x.....x.x",
    "stop": "x..............x",
}
# The brush, an eighth to a digit, as in ambient/patterns.py; and how hard the bass's two notes and the thumb's are: the second is the big drum's
BRUSH = "32423242"
TWO = (0.55, 0.9)
LOWEST = 28  # MIDI number: the double bass's open E

# What is left of a run on the vibes: on which beat, and which of its notes. The first way has its first notes slowly, the others have theirs in place.
# (These are the notes of a run in threes, twelve in two bars. Of any other it is those that the tune has on these beats.)
LESS = {
    "one to a stroke": ((0, 0), (1.5, 1), (3, 2), (5, 3), (6.5, 5)),
    "one note": ((0, 0), (1.5, 3), (3, 6), (5, 9), (5.5, 10), (6, 11)),
    "every other three": ((1.5, 3), (2, 4), (2.5, 5), (5, 9), (5.5, 10), (6, 11)),
}


class Conjunto(Band):
    intro = 8
    over_the_end = True  # the guitar begins alone, on the chords that the tune ends with
    ROUND = ("flute", "vibes", "free")  # who has the tune. The third time it is the flute again, in its own time

    def reset(self) -> None:
        super().reset()
        beats, runs = self.tune.beats, {int(n.t // PAIR) for s, r in stretches(self.tune.melody, 4) if r for n in s}
        inside = lambda a: [n for n in self.tune.melody if a - EPS <= n.t < a + PAIR - EPS]
        self.phrases = [(a, inside(a), a // PAIR in runs) for a in range(0, beats, PAIR)]  # two bars each: from where, its notes, whether it runs
        self.enters = {"bass": PAIR * round(beats / 4 / PAIR), "brush": PAIR * round(beats / 2 / PAIR)}
        late = [(a, its, r) for a, its, r in self.phrases if a >= 0.75 * beats]
        some = [a for a, its, _ in late if len(its) > 4 and its[0].t < a + EPS and a < beats - PAIR]  # (enough to be alone with, from the beat on)
        # What they stop for: the last run, or where the tune does not run any more, two bars of it, about six before the end
        self.stop = max((a for a, _, r in late if r), default=min(some, key=lambda a: abs(beats - 3 * PAIR - a), default=beats))
        self.guitar: dict[int, dict[int, str]] = {}  # which time through -> from which beat -> the strokes of two bars

    # The form

    def who(self, pass_i: int) -> str:
        return self.ROUND[pass_i % len(self.ROUND)]

    def silent(self, pass_i: int, t: float) -> bool:
        return self.who(pass_i) == "free" and self.stop + 0.5 - EPS < t < self.stop + PAIR - 0.5 - EPS

    def plays(self, what: str, pass_i: int, t: float) -> bool:
        """Whether the bass, the brush or the stick is there on this beat. In the stop the stick has the last word."""
        if self.silent(pass_i, t):
            return what == "stick" and abs(t - self.stop - STICK[-1]) < EPS
        if self.who(pass_i) == "flute":
            return t > self.enters.get(what, math.inf) - EPS
        return self.who(pass_i) == "vibes" or t < self.stop + EPS

    def loud(self, pass_i: int, t: float) -> float:
        """How hard the guitar and the bass play: a little less while the guitar is alone with the flute."""
        return 1.0 if t < 0 or self.plays("brush", pass_i, t) else 0.88

    def sings(self, t: float) -> set[int]:
        """The pitch classes that the tune has in the bar that a beat is in."""
        a = 4 * math.floor((t + EPS) / 4)
        return {n.midi % 12 for n in self.tune.melody if a - EPS <= n.t < a + 4 - EPS}

    def way(self, pass_i: int, t: float) -> str:
        """The guitar's strokes in the two bars that a beat is in: the plain ones, now and then others, never twice running."""
        if pass_i not in self.guitar:
            rng, was, first = random.Random(f"{self.seed} guitar {pass_i}"), "plain", 0 if pass_i else -4 * self.intro
            ways = {}
            for a in range(first, self.tune.beats, PAIR):
                was = "plain" if was != "plain" or rng.random() < 0.5 else rng.choice(("early", "again", "few"))
                ways[a] = BATIDA[was]
            if pass_i == 0:
                ways[first] = BATIDA["begin"]
            if self.who(pass_i) == "free" and self.stop in ways:  # one stroke, on the beat, with everyone; and none until the one that leads back
                ways |= {self.stop - PAIR: ways[self.stop - PAIR][:-1] + ".", self.stop: BATIDA["stop"]}
            self.guitar = {p: w for p, w in self.guitar.items() if p == pass_i - 1} | {pass_i: ways}
        return self.guitar[pass_i].get(PAIR * math.floor((t + EPS) / PAIR), BATIDA["plain"])

    # The lines

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        """Who wants to keep the tune (`pull`) has it as it is written, every time; who wants little of it hears the flute go its own way always."""
        who, as_written = self.who(pass_i), self.pull > 0.9
        if who == "vibes":
            return self.handed_over(), self.less(rng, as_written)
        free = not as_written and (who == "free" or self.pull < 0.5)
        return self.sung(pass_i, rng, free), self.inside() if who == "free" else self.gap(self.tune.beats - 2.5)

    def sung(self, pass_i: int, rng: random.Random, free: bool) -> list[Play]:
        """The flute has the tune, all of it. The first time nearly as it is written: a phrase begins with the guitar's chord, half a beat early, or a
        hair after the bass. When it is `free`, a phrase comes early and waits, or it lets the guitar go ahead and catches up, and no two running do
        the same. The higher a note, the softer."""
        out, by, ran = [], None, None
        for a, notes, runs in self.phrases:
            at = [n.t for n in notes]
            if runs and free and a != self.stop:
                ways = {"straight on": [a + 1 + i / 2 for i in range(len(at))], "late": [t + 0.5 for t in at], "early": [t - 0.5 for t in at]}
                ran = rng.choice([w for w in ways if w != ran and ways[w][0] >= 0 and ways[w][-1] < a + PAIR - 1 + EPS] or [ran])
                at = ways.get(ran, at)
            elif at and not runs and abs(at[0] - a) < EPS:
                by = rng.choice([x for x in ((-0.5, 0.5, 1) if free else (-0.5, 0, 0)) if (x != by or not free) and at[0] + x >= 0])
                at = moved(at, by) if free else [at[0] + by, *at[1:]]
            for t, n in zip(at, notes):
                long, late = n.dur >= 4, rng.uniform(0.005, 0.03) if t % 4 < EPS and not runs else max(0.0, rng.gauss(0.007, 0.005))
                hard = 1.3 if long or runs and n.t - a in STICK else 0.95 if runs else 1.1
                out.append(Play(t, 0, n.midi, min(1.3, hard - 0.02 * (n.midi - 69)), quick=0.8 if runs else 0.5 if long else 0.7,
                                vibrato=8 if free and long else 0, late=late))
        return [replace(n, dur=self.breath(pass_i, n, nxt.t if nxt else self.tune.beats - 1, rng)) for n, nxt in zip(out, [*out[1:], None])]

    def breath(self, pass_i: int, n: Play, end: float, rng: random.Random) -> float:
        """How long the flute has a note: up to the next one, but none for long, and only until a chord comes that has the half step under it."""
        if end - n.t < 0.5 + EPS:
            return 0.42
        end = min(end, n.t + rng.uniform(4, 5))
        for bar in range(math.floor(n.t) // 4 + 1, math.ceil((end + 0.5) / 4)):
            if (n.midi - 1) % 12 in self.chord_at(4 * bar):
                early = self.who(pass_i) == "free" or self.way(pass_i, 4 * bar - 0.5)[8 * (bar % 2) - 1] == "x"
                end = min(end, 4 * bar - 0.5 * early)
        return max(0.42, end - n.t - 0.08)

    def handed_over(self) -> list[Play]:
        """While the vibes have the tune the flute is silent, up to the last note: that one it takes over."""
        last = self.tune.melody[-1]
        return [Play(last.t + 1, min(4.5, last.dur - 1.5), last.midi, 0.5)] if last.dur >= 4 else []

    def less(self, rng: random.Random, whole: bool) -> list[Play]:
        """The vibes have what the tune cannot do without: its long notes, with another under them, and of a run a few notes, as LESS says; or if
        they are to have it whole, all of them. Where it has many notes and no run, they leave out what is short and off the beat, and
        damp each as the next one comes, so as not to blur."""
        out, had = [], []
        for a, notes, runs in self.phrases:
            if runs:
                had.append(min(LESS, key=lambda w: (had.count(w), w == (had or [""])[-1], rng.random())))
                way = [(n.t - a, i) for i, n in enumerate(notes)] if whole else LESS[had[-1]]
                if not whole and (len(notes) != 12 or figure([n.midi for n in notes]) != 3):
                    way = [(t, i) for t, _ in way for i, n in enumerate(notes) if n.t - EPS <= a + t < n.end - EPS]
                out += [Play(a + t, 1 if whole else 2, notes[i].midi, 0.8 if t in STICK else 0.62, late=max(0.0, rng.gauss(0.01, 0.006)))
                        for t, i in way if i < len(notes)]
                continue
            its = notes if whole or len(notes) < 7 else [n for n in notes if n.dur >= 1 - EPS or n.t % 1 < EPS]
            for n, nxt in zip(its, [*its[1:], None]):
                long, soon = n.dur >= 4, nxt.t - n.t if nxt else 2.0
                early = long and a > 0 and rng.random() < 0.6
                rings = 8 if long else min(2.5, soon + 0.5) if len(notes) > 4 else 2.5
                now = Play(n.t - 0.5 * early, rings, n.midi, 0.85 if long else 0.72, late=0.0 if early else rng.uniform(0.01, 0.04))
                out += [now, replace(now, midi=self.under(n), vel=0.5)] if long else [now]
            if not notes or notes[-1].t < a + EPS:  # the tune stands still
                out += [n for t in rng.choice(((3.5,), (3.5, 5.5), (5.5,))) for n in self.gap(a + t)]
        return sorted(out, key=lambda n: n.t)

    def under(self, n: breaks.Note) -> int:
        """A note of the chord under one of the tune's: a sixth under it, or what comes nearest to that and is on the vibes, whose lowest is an F."""
        its = [m for m in range(max(53, n.midi - 12), n.midi - 2) if m % 12 in self.chord_at(n.t)]
        return min(its, key=lambda m: abs(n.midi - m - 8.5), default=n.midi)

    def gap(self, t: float) -> list[Play]:
        """Two notes of the chord on the vibes, soft, half a beat early, where the guitar has a gap: its third and what says most beside it."""
        pcs = self.chord_at(t + 0.5)
        return [Play(t, 1, 59 + (pc - 59) % 12, 0.42, late=0.01) for pc in (pcs[1], pcs[-1 if len(pcs) < 4 else 3])]

    def inside(self) -> list[Play]:
        """The line inside the chords, brought out on the vibes: a note to a bar, half a beat before it, and wherever the chord has one it is a step
        down from the last. From the bottom it begins again above."""
        out, last = [], 68
        for t in range(self.enters["bass"], self.stop, 4):
            may = [m for m in range(59, 68) if m % 12 in self.chord_at(t) and not any((m - x) % 12 in (1, 11) for x in self.sings(t))]
            step = next((d for d in (-1, -2, 0, 1, 2) if last + d in may), None)
            last = last + step if step is not None and (step < 1 or last > 60) else max(may, default=last)
            out.append(Play(t - 0.5, 4.2, last, 0.45, late=0.01))
        return out


def moved(at: list[float], by: float) -> list[float]:
    """The beats of a phrase that begins early or late: its last note is where it was, and what is between goes along by half a beat."""
    half = 0.5 if by > 0 else -0.5
    return [at[0] + by, *(t + half if by < 0 or nxt - t > 1 + EPS else t for t, nxt in zip(at[1:], at[2:])), *at[1:][-1:]]


# What goes over any chords: the guitar, the bass and the kit

def eighth(c, k: int) -> int:
    """Which eighth of two bars a step is in: of the tune's, or if there is none, of the synth's."""
    return (round(2 * c.place_in_tune(k)[1]) if isinstance(c.band, Conjunto) else 8 * (c.bar % 2) + k // 2) % 16


def there(c, what: str, k: int) -> bool:
    """Whether the bass, the brush or the stick plays on a step."""
    where = c.place_in_tune(k)
    return c.band.plays(what, *where) if isinstance(c.band, Conjunto) else not (c.band and c.band.silent(*where))


def batida(c, t: float, k: int) -> None:
    """The guitar: three strings at once, as BATIDA has them. The thumb is on 1 and 3, if no bass is."""
    where, own = c.place_in_tune(k), isinstance(c.band, Conjunto)
    if k % 2 or c.band and c.band.silent(*where):
        return
    i, way, dice = eighth(c, k), c.band.way(*where) if own else BATIDA["plain"], c.luck("level", "batida")
    level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords") * (c.band.loud(*where) if own else 1.0)
    if k in (0, 8) and (c.voice("bass") == OFF or own and not c.band.plays("bass", *where)):
        low = thumb(c, tuple(c.chord_in_bar(k)), k)
        play(c, "pad", t, (1.5 if k else 1.3) * c.beat(), low, level * 1.3 * TWO[k > 0] * dice.uniform(0.95, 1.05), None, 0.4)
    if way[i] != "x":
        return
    ahead = k + 2 >= c.steps_in_bar()
    its = tuple((c.next_bar_chord() or c.pcs) if ahead else c.chord_in_bar(k + 2))
    notes = held(c, its)[1:]
    long = 0.4 if way == BATIDA["stop"] and not ahead else 0.75 if ahead else 0.5 if "x" in way[i + 1:i + 3] else 0.65
    hard, at, c.written = (1.0 if k % 4 else 0.85) * dice.uniform(0.94, 1.04), t + dice.uniform(-0.012, 0.0), 4 * long
    for n, v in zip(notes, (0.95, 0.9, 1.0)):
        play(c, "pad", at + dice.uniform(0, 0.003), long * c.beat(), n, level * hard * v, Play(0, 0, n, over=its), 0.4)
    c.emit(t, "stab", v=round(hard, 2))


def held(c, pcs: tuple[int, ...]) -> list[int]:
    """The chord in the guitarist's hand, with its fifth or without, whichever is nearer to what the hand held before."""
    if c.shaped_for != pcs:
        ways = [closed_shape(these, c.shape) for these in (pcs, tuple(p for p in pcs if (p - pcs[0]) % 12 != 7))]
        ways = [w for w in ways if w[-1] - w[0] >= 12] or ways  # (what cannot be held comes back within one octave)
        c.shape = min(ways, key=lambda w: sum(abs(x - y) for x, y in zip(w[1:], c.shape[1:]))) if c.shape else ways[0]
        c.shaped_for = pcs
    return c.shape


def thumb(c, pcs: tuple[int, ...], k: int) -> int:
    """The thumb's note: on 1 the root, on the low string if that has it open; on 3 the fifth, under the root if the guitar goes down to that."""
    low = held(c, pcs)[0]
    low -= 12 * (low - 12 == music.GUITAR[0])
    second = low + (on_3(c, pcs, k) - pcs[0]) % 12
    return low if k == 0 else second - 12 if second - 12 >= music.GUITAR[0] else second


def on_3(c, pcs: tuple[int, ...], k: int) -> int:
    """The pitch class of the second low note in a bar: the chord's fifth. Where the tune has the half step over that, the root again."""
    fifth = pcs[2] if len(pcs) > 2 else (pcs[0] + 7) % 12
    return pcs[0] if isinstance(c.band, Conjunto) and (fifth + 1) % 12 in c.band.sings(c.place_in_tune(k)[1]) else fifth


def surdo(c, k0: int, root: int) -> None:
    """The bass, in two: the root, and the fifth under it, longer and harder. Now and then an eighth leads into one, never in two bars running."""
    n, own, where = c.steps_in_bar(), isinstance(c.band, Conjunto), c.place_in_tune(0)
    low, roll = lambda pc: 33 + (pc - 33) % 12, lambda bar: random.Random(f"{c.bass_seed} {bar}").random()
    into = roll(c.bar) if roll(c.bar - 1) > 0.35 else 1.0
    leads = 0.1 < into < 0.35 and there(c, "bass", n - 2)
    for k in range(k0, n):
        if not there(c, "bass", k):
            continue
        now = c.chord_in_bar(k)
        second = low(now[0]) - (now[0] - on_3(c, now, k)) % 12
        second += 12 * (second < LOWEST)
        if own and c.band.silent(where[0], where[1] + k / 4 + 0.5):  # the one that they stop on
            note = (low(now[0]), 0.4, 1.0)
        elif k == 0:
            note = (low(now[0]), 1.3, TWO[0])
        elif k == 8:
            note = (second if now == c.chord_in_bar(0) else low(now[0]), (n - k) / 4 - (0.55 if leads else 0.2), TWO[1])
        elif k == 6 and into < 0.1:
            note = (second, 0.42, 0.4)
        elif k == n - 2 and leads:
            now = c.next_bar_chord() or now
            note = (low(now[0]), 0.42, 0.45)
        else:
            continue
        midi, long, hard = note
        c.bass_plan[k] = (midi, 4 * long, hard * (c.band.loud(*where) if own else 1.0), Play(0, 0, midi, over=tuple(now)))


def kit(c, t: float, k: int) -> None:
    """A brush on every eighth, and over it the cross-stick."""
    if k % 2:
        return
    if there(c, "brush", k):
        c.strike(t, k, "snare", int(BRUSH[k // 2 % len(BRUSH)]) / 10 * c.luck("level", "snare").uniform(0.85, 1.0))
    if eighth(c, k) / 2 in STICK and there(c, "stick", k):
        c.strike(t, k, "rim", 0.75 * c.luck("level", "rim").uniform(0.9, 1.0))


PRESET = ("The tune in two", "Bossa nova", "Bossa nova group", {})
add(Genre(NAME, "a guitar, a flute, vibes, a bass and hardly any drums", arrange, Conjunto, PRESET))
