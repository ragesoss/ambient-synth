"""Acid techno: a tune on two 303s and a drum machine, with a hand on their filters all the way through (ambient/genres.py).

A 303 is a machine with one voice, sixteen steps and a filter that whistles. It was made to stand in for a bass player. This music is what became of it when
somebody let it repeat one line and turned its knobs instead. So a line hardly changes its notes, and never stops changing its sound: some of its
steps are leant on, which opens the filter for a moment, and further each time if they come close together (`charged`); some are held, and the
next note slides on from them; and over all of it the filter is opened by hand, for minutes on end (`HANDS`).

The chords. This music does without them: it stands on one note. A tune that has nine chords in 32 bars can do that if they are in it already, and in this
one they are, since each begins with a long note in the tune that is its root. Over a bass that stays at home that note is enough to tell them apart.
The bass moves once, where the tune has the note under the home one, which a pedal cannot bear: for those four bars it has its line on another
step, as the machine does it (`chart`).

The waltz. What is long in it is two beats longer here, for every two bars. A run in threes goes round and round in sixteenths: twelve steps, over a
drum that counts in four (`into_four`).

The two machines share one stream of sixteenths. While the tune holds a note the bass is busy, and when the tune runs the bass is between the
beats. In four minutes there are an introduction and four times through, and every eight bars one thing comes in or goes out (`MIXES`): the
tune, as the drum machine fills up around it; the bass has it, as the upper notes of its own line; the tune alone, without the drum, while its filter
opens from the first bar to the last; and everything, until little is left.
"""

import math
import random
from collections import defaultdict
from dataclasses import replace

from . import breaks, harmony, music
from .genres import EPS, Band, Desk, Genre, Play, Turn, add, divided, figure, in_threes, play, some, spans, stretches
from .sounds import HELD, instr, kind
from .tunes import Tune

NAME = "acid techno"
BPM = 138
STEPS = 16  # a bar's sixteenths
FOUR = 16  # the beats of four bars, which is how long the chart's chords are


# The tune, in four

def into_four(tune: breaks.Tune) -> breaks.Tune:
    """A tune in three, in four, two bars at a time: six beats there are eight here. What is long is two beats longer, and what leads on from it
    stays at the end. A run goes round in sixteenths until its two bars are nearly over, and holds its last note into what comes next."""
    if tune.bar == 4:
        return tune
    place = lambda t: 8 * (t // 6) + (t % 6 if t % 6 < 1 else t % 6 + 2)
    out = []
    for stretch, runs in stretches(tune.notes, tune.bar):
        if not runs:
            out += [replace(n, t=place(n.t), dur=place(n.end) - place(n.t)) for n in stretch]
            continue
        a, b = place(stretch[0].t), place(stretch[-1].end)
        k = figure([n.midi for n in stretch])
        there = k * max(1, int(4 * (b - a) / k + EPS))  # as many sixteenths as there are whole figures
        out += [replace(stretch[i % k], t=a + i / 4, dur=0.25 if i < there - 1 else b - a - i / 4) for i in range(there)]
    return replace(tune, bar=4, notes=out)


def chart(t: Tune, m: breaks.Tune) -> list[dict]:
    """The chord that the tune begins with, four bars at a time. Where the tune has the note a half step under its root, for a beat in all or more, the one
    that it had there. If the tune holds the note under that one's root too, which a pedal cannot bear, these four bars have a chord for every two."""
    its, home, out = spans(t), music.KEYS.index(t.key), []
    had = [(r, x) for r, x, n in its for _ in range(round(4 * n))]  # beat by beat
    under = lambda root, a, b: [n for n in m.between(a, b) if (n.midi - home - root) % 12 == 11]
    for a in range(0, m.beats, FOUR):
        b = min(a + FOUR, m.beats)
        chord = had[a] if sum(n.dur for n in under(its[0][0], a, b)) > 1 - EPS else tuple(its[0][:2])
        held = any(n.dur >= 1 - EPS for n in under(chord[0], a, b))
        for a_ in range(a, b, FOUR // 2) if held else (a,):
            b_ = min(a_ + FOUR // 2, b) if held else b
            r, x = had[a_] if held and under(chord[0], a_, b_) else chord
            out.append({"chord": harmony.any_chord(r, "min" if x else "maj"), "beats": b_ - a_})
    return out


def arrange(t: Tune) -> Tune:
    m = into_four(t.melody)
    # The bass machine can only attack on sixteenths. For a jig in plain
    # eighths give both machines the same three slots per beat (0, 1, 3).
    # Leave a finer subdivision alone so two attacks never become one.
    if t.jig and all(abs(x * 3 - round(x * 3)) < 4 * EPS for n in m.notes for x in (n.t, n.end)):
        slot = lambda x: round(4 * x) / 4
        m = replace(m, notes=[replace(n, t=slot(n.t), dur=slot(n.end) - slot(n.t)) for n in m.notes])
    lo, hi = m.range()
    m = replace(m, notes=[replace(n, midi=n.midi + 12 * round((66.5 - (lo + hi) / 2) / 12)) for n in m.notes])  # an octave and more over the bass
    return replace(t, name=f"{t.name}, {NAME}", metre=4, k=1, tempo=(BPM - 50) / 100, swing=0.0, melody=m, loop=chart(t, m),
                   credit=f"{t.credit}; arranged here", genre=NAME)


# Who plays: a sign for every quarter of the tune, which is eight bars of this one (`divided` says where they are in another).
#   tune   h its long notes held   s held on into each other, and nothing but the hand   p struck again in threes   r only its runs (`has`)   . nothing
#   bass   a its line; between the beats while the tune runs   t the same with the tune on top of it   u its line, and the runs with the tune
#   the others  x   . nothing;  clap  b a roll that gets thicker
MIXES = {
    "the tune": {"kick": "xxxx", "hat": "xxxx", "ohat": ".xxx", "clap": "..xx", "rim": "...x", "bass": "aaaa", "tune": "hhhh", "pad": "...."},
    "the bass has it": {"kick": "xxxx", "hat": "xxxx", "ohat": "xxxx", "clap": "xxxx", "rim": "x..x", "bass": "tttt", "tune": "..rr", "pad": "...."},
    "without the drum": {"kick": "....", "hat": "x.xx", "ohat": "....", "clap": "...b", "rim": "....", "bass": "....", "tune": "ssss", "pad": "xxxx"},
    "everything": {"kick": "xxxx", "hat": "xxxx", "ohat": "xxx.", "clap": "xx..", "rim": ".xxx", "bass": "uuuu", "tune": "pppp", "pad": "...."},
}
# How far each filter is open, 0 to 1, at the beginning of each of those quarters, and at the end of the last; and in the introduction
HANDS = {
    "the tune": {"bass": (0.12, 0.2, 0.28, 0.36, 0.42), "tune": (0.2, 0.3, 0.38, 0.46, 0.54)},
    "the bass has it": {"bass": (0.42, 0.5, 0.6, 0.74, 0.88), "tune": (0.2, 0.2, 0.3, 0.48, 0.66)},
    "without the drum": {"bass": (0.1, 0.1, 0.1, 0.1, 0.1), "tune": (0.05, 0.14, 0.32, 0.58, 0.88)},
    "everything": {"bass": (0.6, 0.7, 0.62, 0.42, 0.12), "tune": (0.72, 0.78, 0.68, 0.5, 0.24)},
}
SHUT = 0.02


# The bass's line, two bars, a word to a sixteenth: "1" the home note, "8" the one over it, "2" and "3" the scale's next two; "." nothing;
# "!" leant on; "~" held, so that the next one slides from it
RIFFS = (
    "1 . 1 8!~ 1 . 1! 1  . 8! 1 . 1 8~ 1! .   1 . 1 8!~ 1 . 1! 1  . 8! 1 3~ 2 . 8!~ 1",
    "1 1 . 8! . 1 8~ 1  1! . 1 . 8! . 1 1   1 1 . 8! . 1 8~ 1  1! . 2~ 3 . 8! 1 .",
    "1 . 8~ 1 . 1! . 1  8! . 1 1 . 8~ 1! .   1 . 8~ 1 . 1! . 1  3~ 2 . 1 8! . 1 1",
)
BETWEEN = ". . 1 . . . 1 . . . 1! . . . 1 ."  # a bar, while the tune runs
LEANT = (0, 1.5, 3)  # the beats of a bar that a run in eighths leans on, if it does not go round in threes by itself
LOWEST = 31  # MIDI number: the line's home note is this or up to eleven half steps higher
WIDE = 0.26  # how much further the filter is open at the end of a long note of the tune than the hand has it, over all of the note: an octave
HIGHEST = 80  # and nothing jumps up over this
KEEPS = 0.7  # how much of the tune the listener has to want (`pull`) for the bass to have every note of it, when it is the bass's
LOUD = 1.15  # how hard the tune is played: it is one of two alike, and the one to hear
SHORT, LONG = 0.6, 1.2  # how much of its sixteenth a step sounds that is not held; and one between the beats

# The drum machine, a bar, a digit to a sixteenth (how hard, in tenths)
KICK, CLAP, OPEN = "9...9...9...9...", "....8.......8...", "..8...8...8...8."
HAT, RIM = "4384438443844384", "...6..5....6..5."
LINES = {"kick": KICK, "hat": HAT, "ohat": OPEN, "clap": CLAP, "rim": RIM}
MUCH = {"hat": 2.0, "ohat": 1.6, "clap": 1.5, "rim": 1.5}  # how much harder than that: the kit is soft here, and these are what moves
# What a line of eight bars ends with: from which sixteenth of its last bar on, and (sixteenth, what, how hard). After sixteen bars it is larger
SMALL = ((12, ((12, "ohat", 0.9), (14, "clap", 0.6))),
         (12, ((12, "snare", 0.45), (14, "snare", 0.6), (15, "snare", 0.75))),
         (12, ((12, "kick", 0.9), (14, "kick", 0.8), (15, "rim", 0.7))))
LARGE = ((8, ((8, "snare", 0.4), (10, "snare", 0.5), (12, "snare", 0.6), (13, "snare", 0.5), (14, "snare", 0.7), (15, "snare", 0.8))),
         (8, ((8, "clap", 0.6), (11, "clap", 0.5), (14, "clap", 0.7))))
SPLASH = Desk(0.9, 1.4, 0.0)  # the stroke that everyone comes back in on, into the reverb


def charged(notes: list[tuple[float, float]]) -> list[float]:
    """How far the filter really goes at each accent, of [(beat, how much it is leant on)]. The machine's accents go through a capacitor, which has not
    emptied yet when the next one comes soon: that one goes further, and the one after it further still."""
    out, left, last = [], 0.0, None
    for t, a in notes:
        left *= math.exp((last - t) / 0.35) if last is not None else 0.0
        out.append(a * (1 + 0.45 * left) if a else 0.0)
        left, last = min(1.6, left + a), t
    return out


def low(pc: int) -> int:
    return LOWEST + (pc - LOWEST) % 12


def words(line: str) -> list[tuple[int, str, float, bool]]:
    """A line's notes: (sixteenth, which, how much it is leant on, whether it is held)."""
    return [(k, w[0], 1.0 if "!" in w else 0.0, "~" in w) for k, w in enumerate(line.split()) if w[0] != "."]


def steps_of(line: str, pcs: tuple[int, ...], scale) -> list[tuple[int, int, float, bool]]:
    """A line over a chord: (sixteenth, MIDI number, how much it is leant on, whether it is held)."""
    root, scale = low(pcs[0]), set(scale) | set(pcs)
    second = next(m for m in range(root + 1, root + 13) if m % 12 in scale)
    says = {"1": root, "8": root + 12, "2": second, "3": root + (pcs[1] - pcs[0]) % 12}
    return [(k, says[w], a, on) for k, w, a, on in words(line)]


class Machines(Band):
    intro = 8
    echo_right = 2.0  # three sixteenths on the left and six on the right: a run in threes stays in step with itself on both sides
    ROUND = tuple(MIXES)

    def reset(self) -> None:
        super().reset()
        self.rest: dict[int, dict[str, dict[int, list]]] = {}  # which time through -> part -> sixteenth of it -> what it plays there
        self.quarters = divided(self.tune, 4)  # from which of its bars on each quarter of the tune is, and its end
        self.runs = [(s[0].t, s[-1].end) for s, runs in stretches(self.tune.melody, self.tune.bar) if runs]
        self.threes = in_threes(self.tune)
        self.still = set(range(4)) - {self.quarter(n.t) for n in self.tune.melody if self.runs_at(n.t)}  # the quarters of the tune in which nothing runs

    # The form

    def who(self, pass_i: int) -> str:
        return self.ROUND[pass_i % len(self.ROUND)]

    def quarter(self, t: float) -> int:
        return sum(4 * bar < t + EPS for bar in self.quarters[1:4])

    def into_it(self, t: float) -> float:
        """How far through its quarter of the tune a beat is, 0 to 1."""
        a, b = (4 * bar for bar in self.quarters[self.quarter(t):][:2])
        return (t - a) / (b - a)

    def line(self, bar: int) -> tuple[int, int]:
        """The bars of the line that a bar is in: eight of its quarter's, or what is left of that if it is four or more."""
        a, b = self.quarters[self.quarter(4 * bar):][:2] if bar >= 0 else (-self.intro, 0)
        first = a + 8 * ((bar - a) // 8)
        if b - first < 4 and first > a:
            first -= 8
        return first, b if b - first < 12 else first + 8

    def sign(self, part: str, pass_i: int, t: float) -> str:
        """What a part does on a beat (MIXES); before the tune, the kick and the bass, and halfway through the hat."""
        if t < -EPS:
            return {"kick": "x", "bass": "a", "hat": "x" if t >= -self.intro * 2 - EPS else "."}.get(part, ".")
        return MIXES[self.who(pass_i)][part][self.quarter(t)]

    def hand(self, part: str, pass_i: int, t: float) -> float:
        """How far a machine's filter is open on a beat."""
        if t < 0:
            return SHUT + (HANDS[self.ROUND[0]][part][0] - SHUT) * (1 + t / (4 * self.intro))
        at, t = HANDS[self.who(pass_i)][part], min(t, self.tune.beats)
        i = self.quarter(t)
        return at[i] + (at[i + 1] - at[i]) * self.into_it(t)

    def silent(self, pass_i: int, t: float) -> bool:
        """Half a bar of nothing, before everything comes in."""
        return self.who(pass_i) == "without the drum" and t >= self.tune.beats - 2 - EPS

    def strokes(self, part: str, pass_i: int, t: float) -> list:
        """What the drums or the bass have on this beat of the tune, a sixteenth long."""
        self.lines(pass_i)
        return self.rest[pass_i][part].get(round(4 * t), [])

    # The parts

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        for old in [p for p in self.rest if p < pass_i - 1]:
            del self.rest[old]
        self.rest[pass_i] = {"drums": defaultdict(list), "bass": defaultdict(list)}
        riff = rng.choice(RIFFS)
        for bar in range(-self.intro if pass_i == 0 else 0, self.tune.bars):
            self.drums_in(pass_i, bar, rng)
        for pair in range(-self.intro // 2 if pass_i == 0 else 0, -(-self.tune.bars // 2)):
            self.bass_in(pass_i, 8 * pair, riff, rng)
        self.lean(self.rest[pass_i]["bass"])
        return self.sung(pass_i, rng), []

    def lean(self, line: dict[int, list]) -> None:
        """The bass's accents, one after another."""
        at = sorted(line)
        for k, a in zip(at, charged([(k / 4, line[k][0][3].accent) for k in at])):
            midi, long, hard, turn = line[k][0]
            line[k] = [(midi, long, hard, turn._replace(accent=a))]

    def runs_at(self, t: float) -> bool:
        return any(a - EPS <= t < b - EPS for a, b in self.runs)

    # The tune

    def has(self, pass_i: int, t: float) -> bool:
        """Whether the tune's 303 has the note that begins on a beat: any, or only what runs. Where nothing does it has every other two bars, as if they ran."""
        sign, q = self.sign("tune", pass_i, t), self.quarter(t)
        if sign == "r" and not self.runs_at(t):
            return q in self.still and int((t + EPS) // 4 - self.quarters[q]) % 4 > 1
        return sign != "."

    def sung(self, pass_i: int, rng: random.Random) -> list[Play]:
        """The tune's 303, as much of it as it has."""
        its, out = self.tune.melody, []
        far = its[0].t + self.tune.beats
        for i, n in enumerate(its):
            sign, nxt = self.sign("tune", pass_i, n.t), its[i + 1] if i + 1 < len(its) else its[0]
            until = nxt.t if i + 1 < len(its) else far
            if self.silent(pass_i, until - EPS):
                until = min(until, self.tune.beats - 2)
            if not self.has(pass_i, n.t) or n.t >= until - EPS or self.silent(pass_i, n.t):
                continue
            if self.runs_at(n.t):
                out.append((self.step if self.threes else self.eighth)(pass_i, n, sign, until, rng))
            elif sign == "p" and n.dur >= 4:
                out += self.struck(pass_i, n, until, rng)
            else:
                out.append(self.long(pass_i, n, nxt, sign, until, rng))
        for i, a in enumerate(charged([(n.t, n.turn.accent) for n in out])):
            out[i] = replace(out[i], turn=out[i].turn._replace(accent=a))
        return out

    def step(self, pass_i: int, n: breaks.Note, sign: str, until: float, rng: random.Random) -> Play:
        """A note of a run. Every three begin with one that is leant on. Towards the end the others are too, and the filter goes up with them."""
        a, b = next(r for r in self.runs if r[0] - EPS <= n.t < r[1] - EPS)
        at = round(4 * (n.t - a))
        k, x = figure([m.midi for m in self.tune.between(a, b)]), (n.t - a) / (b - a)
        first, last = at % k == 0, n.dur > 0.25 + EPS
        accent = 0.65 + 0.35 * x if first else 0.6 * (x > 0.62) if at % k == k - 1 else 0.45 * (x > 0.8)
        held = at % k == k - 2 and (at // k) % 2 == 1 and self.runs_at(n.end)  # every other time the half step up is a slide
        turn = self.hand("tune", pass_i, n.t) + rng.uniform(-0.015, 0.015)
        if last:
            return Play(n.t, until - n.t - 0.1, n.midi, self.loud(sign, n.t), turn=Turn(turn, turn + 0.12, accent), desk=self.desk(sign))
        return Play(n.t, 0.25 if held else 0.25 * SHORT, n.midi, self.loud(sign, n.t), turn=Turn(turn, turn, accent, held), desk=self.desk(sign))

    def eighth(self, pass_i: int, n: breaks.Note, sign: str, until: float, rng: random.Random) -> Play:
        """A note of a run that has no figure of three. It leans on where three, three and two begin, and in every other bar it slides into that. The filter goes up too."""
        a, b = next(r for r in self.runs if r[0] - EPS <= n.t < r[1] - EPS)
        x, held = (n.t - a) / (b - a), self.slides(n) and not self.silent(pass_i, n.end)
        accent = 0.65 + 0.35 * x if n.t % 4 in LEANT else 0.45 * (x > 0.8)
        turn = self.hand("tune", pass_i, n.t) + 0.08 * x + rng.uniform(-0.015, 0.015)
        return Play(n.t, n.dur if held else some(min(until - n.t, 1.0) - 0.4 * n.dur, min(until - n.t, n.dur)), n.midi, self.loud(sign, n.t), turn=Turn(turn, turn, accent, held), desk=self.desk(sign))

    def slides(self, n: breaks.Note) -> bool:
        """Whether a note of such a run is held until the next one, which is leant on."""
        nxt = next(iter(self.tune.between(n.end, n.end + 0.1)), None)
        return nxt is not None and nxt.midi != n.midi and self.runs_at(nxt.t) and nxt.t % 4 in LEANT and int(n.t // 4) % 2 == 1

    def long(self, pass_i: int, n: breaks.Note, nxt: breaks.Note, sign: str, until: float, rng: random.Random) -> Play:
        """A long note, and what leads on from it, in one breath: it opens while it lasts, and slides."""
        now, then = self.hand("tune", pass_i, n.t), self.hand("tune", pass_i, until)
        leads, wide = n.dur < 4 - EPS, WIDE + rng.uniform(-0.03, 0.03)  # what is not long itself goes on from what is
        if sign == "s":
            turn = Turn(now, then, 0.0 if leads else 0.35)
        else:
            turn = Turn(now + wide if leads else max(SHUT, now - 0.08), then + wide, 0.0 if leads else 0.6)
        on = (nxt.midi != n.midi and (nxt.dur < 4 - EPS or sign == "s") and until == nxt.t
              and self.has(pass_i, until) and not self.runs_at(until) and not self.silent(pass_i, until))
        return Play(n.t, some(until - n.t - (0.0 if on else 0.12), until - n.t), n.midi, self.loud(sign, n.t), turn=turn._replace(held=on), desk=self.desk(sign))

    def struck(self, pass_i: int, n: breaks.Note, until: float, rng: random.Random) -> list[Play]:
        """A long note struck again every three sixteenths, across the beat. Whoever does not hold on to the tune hears it jump an octave now and then."""
        out, count = [], int((until - n.t) / 0.75 + EPS)
        for i in range(count):
            t = n.t + 0.75 * i
            end = until if i == count - 1 else t + 0.75
            up = 12 if i and rng.random() < 0.6 * (1 - self.pull) and n.midi + 12 <= HIGHEST else 0
            turn, leaves = self.hand("tune", pass_i, t) + 0.1 * (i / count), self.into_it(t) if self.quarter(t) == 3 else 0.0  # it goes in the last quarter
            out.append(Play(t, end - t - 0.1, n.midi + up, LOUD + 0.15 - 0.6 * leaves, turn=Turn(turn, turn, (1.0, 0.45, 0.7)[i % 3])))
        return out

    def loud(self, sign: str, t: float) -> float:
        """How hard the tune is played: without the drum it grows all the way."""
        return 1.0 + 0.3 * t / self.tune.beats if sign == "s" else LOUD

    def desk(self, sign: str) -> Desk | None:
        """And there is room for the echo."""
        return Desk(0.95, 0.4, 0.75) if sign == "s" else None

    # The bass

    def bass_in(self, pass_i: int, t0: float, riff: str, rng: random.Random) -> None:
        """Two bars of it, from beat `t0`: its line, and for as long as the tune runs, what it has while that does."""
        sign, out = self.sign("bass", pass_i, t0), self.rest[pass_i]["bass"]
        if sign == ".":
            return
        beat0, under = int(max(0, t0)), {k for k in range(2 * STEPS) if t0 >= 0 and self.runs_at(t0 + k / 4)}
        pcs, scale = self.chord_at(beat0), self.scales[beat0]
        line = steps_of(riff, pcs, scale)
        if sign == "t" and len(under) < 2 * STEPS:
            line = self.with_the_tune(t0, line, low(pcs[0]), rng.random() < self.pull / KEEPS)
        if under:
            its = self.with_the_run(t0) if sign in "tu" else [(k + bar, *x) for bar in (0, STEPS) for k, *x in steps_of(BETWEEN, pcs, scale)]
            line = sorted([x for x in line if x[0] not in under] + [x for x in its if x[0] in under])
        for (k, midi, accent, held), nxt in zip(line, [*line[1:], None]):
            t, along = t0 + k / 4, k in under and sign in "tu"
            if t > self.tune.beats - EPS:
                break
            open_, many = self.hand("bass", pass_i, t), 1  # how many sixteenths it has: two if it goes along with an eighth of the tune
            if along and not self.threes and any(n.dur > 0.5 - EPS for n in self.tune.between(t, t + 0.1)):
                many = 2
            held = held and nxt is not None and nxt[0] == k + many and nxt[1] != midi
            soon = nxt is not None and nxt[0] == k + 1
            long = 1.0 * many if held else LONG if k in under and sign == "a" and not soon else SHORT * many
            hard = 0.8 if sign == "t" else min(0.5, 1 - t / self.tune.beats) if sign == "u" else 0.5  # with the tune, harder; at the end it goes
            out[round(4 * t)] = [(midi, long, hard, Turn(open_, open_, accent, held))]

    def with_the_run(self, t0: float) -> list[tuple[int, int, float, bool]]:
        """The tune's run, an octave under it."""
        its = [n for n in self.tune.between(t0, t0 + 8) if self.runs_at(n.t)]
        if not self.threes:
            return [(round(4 * (n.t - t0)), n.midi - 12, 1.0 if n.t % 4 in LEANT else 0.0, self.slides(n)) for n in its]
        k = figure([n.midi for n in its])
        return [(round(4 * (n.t - t0)), n.midi - 12, 1.0 if i % k == 0 else 0.0, i % k == k - 2 and (i // k) % 2 == 1) for i, n in enumerate(its)]

    def with_the_tune(self, t0: float, line: list, home: int, follows: bool) -> list[tuple[int, int, float, bool]]:
        """Its own line, whose upper note is now the tune's, an octave under it; and where the tune has a note begin, that is there."""
        its = {round(4 * (n.t - t0)): n.midi - 12 for n in self.tune.between(t0, t0 + 8)}
        if not follows:
            return line
        steps, now = {k: (m, a, on) for k, m, a, on in line}, home + 12
        for k in range(2 * STEPS):
            now = its.get(k, now)
            if k in its:
                steps[k] = (now, 1.0, False)
            elif k in steps:
                m, a, on = steps[k]
                steps[k] = (now if m == home + 12 else home, a, on)
        slides = lambda k: k + 1 in steps and steps[k + 1][0] != steps[k][0]
        return [(k, m, a, on and slides(k)) for k, (m, a, on) in sorted(steps.items())]

    def stands(self, beat: float) -> int:
        """For how many beats the drone has the note that it begins here: four bars, or less if another chord comes or the tune ends. 0: it begins none."""
        begins = lambda t: t % FOUR == 0 or self.chord_at(t) != self.chord_at(t - 1)
        beat = round(beat)
        return next((n for n in range(4, FOUR, 4) if beat + n >= self.tune.beats or begins(beat + n)), FOUR) if begins(beat) else 0

    # The drum machine

    def drums_in(self, pass_i: int, bar: int, rng: random.Random) -> None:
        t0, out = 4 * bar, self.rest[pass_i]["drums"]
        has = {part: self.sign(part, pass_i, t0) for part in ("kick", "hat", "ohat", "clap", "rim")}
        last, floor = bar + 1 == self.line(bar)[1], has["kick"] == "x"
        ends, fill = STEPS, ()
        if last and floor:
            if self.who(pass_i) == "the bass has it" and bar == self.tune.bars - 1:
                has["kick"] = "."  # the floor is gone a bar before the rest
            else:
                ends, fill = rng.choice(LARGE if bar + 1 in self.quarters[::2] and self.who(pass_i) != "everything" else SMALL)

        def hit(k: int, part: str, v: float, desk: Desk | None = None) -> None:
            if not self.silent(pass_i, t0 + k / 4):
                out[STEPS * bar + k].append((part, v * MUCH.get(part, 1.0) * rng.uniform(0.94, 1.0), desk))

        for part, line in LINES.items():
            for k in range(ends):
                if has[part] == "x" and line[k] != "." and not (part == "hat" and has["ohat"] == "x" and OPEN[k] != "."):
                    hit(k, part, int(line[k]) / 10 * (1 if floor or part != "hat" else 0.7))
        for k, part, v in fill:
            hit(k, part, v)
        if has["clap"] == "b":  # on every beat, on every half, on every sixteenth, and louder all the time
            x = self.into_it(t0)
            every = 4 if x < 0.5 else 2 if x < 0.75 else 1
            for k in range(0, STEPS, every):
                hit(k, "snare", 0.18 + 0.6 * self.into_it(t0 + k / 4) ** 1.5)
        if bar == 0 and self.who(pass_i) == "everything":
            hit(0, "clap", 0.9, SPLASH)


# The parts as the conductor asks for them (BAND_DRUMS, BAND_BASS and BAND_CHORDS)

def machine(c, t: float, k: int) -> None:
    """The drum machine: what the band has for this sixteenth; without one, all of it but the rim, and a fill in every eighth bar."""
    if isinstance(c.band, Machines):
        for part, v, desk in c.band.strokes("drums", *c.place_in_tune(k)):
            c.strike(t, k, part, v, desk=desk)
        return
    more, i = max(0, c.steps_in_bar() - STEPS), k % STEPS  # in a bar of five or seven the fill is at its end, too
    ends, fill = SMALL[1] if c.bar % 8 == 7 else (STEPS, ())
    its = [(part, int(line[i]) / 10) for part, line in LINES.items() if part != "rim" and line[i] != "." and not (part == "hat" and OPEN[i] != ".")]
    for part, v in its if k < ends + more else [(part, v) for at, part, v in fill if at + more == k]:
        c.strike(t, k, part, v * MUCH.get(part, 1.0) * c.luck("level", part).uniform(0.94, 1.0))


def line(c, k0: int, root: int) -> None:
    """The bass's bar: what the band has; without one, its line over whatever the chords are, and the filter opens and shuts in 32 bars."""
    n = c.steps_in_bar()
    if isinstance(c.band, Machines):
        for k in range(k0, n):
            for midi, long, hard, turn in c.band.strokes("bass", *c.place_in_tune(k)):
                c.bass_plan[k] = (midi, long, hard, Play(0, 0, midi, turn=turn))
        return
    pcs = tuple(c.chord_in_bar(k0))
    if len(pcs) < 2:
        return
    open_ = 0.45 - 0.3 * math.cos(2 * math.pi * c.bar / 32)
    its = [(k - STEPS * (c.bar % 2), *x) for k, *x in steps_of(RIFFS[0], pcs, {m % 12 for m in c.scale_notes(48, 60)})]
    its = [x for x in its if k0 <= x[0] < n]
    for (k, midi, _, held), a in zip(its, charged([(k / 4, a) for k, _, a, _ in its])):
        held = held and any(x[0] == k + 1 for x in its)
        c.bass_plan[k] = (midi, 1.0 if held else SHORT, 0.8, Play(0, 0, midi, turn=Turn(open_, open_, a, held)))


def drone(c, t: float, k: int) -> None:
    """The home note and its fifth, held, for as long as the bass is out: it keeps the bass's place, louder every four bars. Without this band,
    those two of whatever chord it is, a bar at a time."""
    if k or c.pcs is None:
        return
    beats, last, level = c.metre(), 0.0, 0.11 * c.trim_of("pad") * c.pattern_gain("chords")
    if isinstance(c.band, Machines):
        pass_i, beat = c.place_in_tune(0)
        beats = c.band.stands(beat) if beat >= 0 and c.band.sign("pad", pass_i, beat) != "." else 0
        if not beats:
            return
        beats, last = (beats - 2, 0.0) if c.band.silent(pass_i, beat + beats - EPS) else (beats, 0.5)  # s that it melts into the next one
        level *= 0.45 + 0.55 * beat / c.band.tune.beats
    root, seconds, voice = 45 + (c.pcs[0] - 45) % 12, beats * c.beat(), c.voice("pad")
    for midi, much in ((root, 1.0), (root + 7, 0.8), (root + 12, 0.7)):
        c.written = 4 * beats
        if kind("pad", voice) == HELD:
            c.engine.note(t, instr("pad", voice), seconds + last, c.hz(midi), level * much, min(0.8, seconds / 3), max(0.05, last), c.gen)
        else:
            play(c, "pad", t, seconds, midi, level * much, None, 0.4)
    c.emit(t, "stab", v=round(beats / FOUR, 2))


PRESET = ("The tune in two", "Acid techno", "Two 303s", {})
add(Genre(NAME, "two 303s and a drum machine", arrange, Machines, PRESET))
