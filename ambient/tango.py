"""Tango: a tune as a quartet plays it that has the old orchestras in its ears (ambient/genres.py).

A fiddle, a bandoneon, a guitar and a bass. (There is no bandoneon here. A harmonica stands in for it: a free reed as well, played in
octaves and without a tremolo, as a bandoneon is tuned.) Nobody drums. The bass and the guitar are the beat, *marcato*: four quarters to
a bar, short, the first and the third leant on. Now and then they have another rhythm, both the same one (`FEELS`), and into a bar that
matters they drag, from just before it (`Quartet.drags`).

The tune is sung and danced by turns, as it is long notes and runs by turns. What is long is sung, some of it after its beat, while the beat goes
on without waiting (`sung`). What runs is short and dry, and leant on where three, three and two fall (`dry`): a waltz's figure of three
notes says that by itself once its bar has eight (`into_four`).

Three times through make one tango, of three minutes: the fiddle has the tune; the bandoneon has it, and then the fiddle on its low strings;
everyone, with the bandoneon's *variación* in sixteenths over the second part, the two strokes that end every tango, *chan-chan*, and a bar of nothing.
"""

import math
import random
from dataclasses import replace

from . import breaks, harmony, music
from .genres import EPS, Band, Genre, Play, add, closed_shape, figure, play, spans, stretches, strum
from .tunes import Tune

NAME = "tango"
BPM = 126  # 63 steps a minute for who walks on the first beat and the third
BEAT = 60 / BPM  # s


# The tune, in four

def into_four(tune: breaks.Tune) -> breaks.Tune:
    """A tune in three, in four: a long note is a beat longer, as in `genres.in_four`. A run stays in its bar: the figure goes on for the two
    eighths more that there are, and begins again at the next bar line, so that a figure of three makes three, three and two. The
    last two notes of a run lead on to what comes after it. In a bar that it does not fill, a run goes where any other notes would."""
    if tune.bar == 4:
        return tune
    place = lambda t: 4 * (t // 3) + (2 * (t % 3) if t % 3 < 1 else t % 3 + 1)
    out = []
    for stretch, runs in stretches(tune.notes, tune.bar):
        if not runs:
            out += [replace(n, t=place(n.t), dur=place(n.end) - place(n.t)) for n in stretch]
            continue
        end, k = stretch[-1].end, figure([n.midi for n in stretch])
        nxt = next((n.midi for n in tune.melody if n.t >= end - EPS), tune.melody[0].midi)
        for bar in sorted({int(n.t // 3) for n in stretch}):
            own = [n for n in stretch if int(n.t // 3) == bar]
            if own[0].t > 3 * bar + EPS or own[-1].end < 3 * bar + 3 - EPS:
                out += [replace(n, t=place(n.t), dur=place(n.end) - place(n.t)) for n in own]
                continue
            out += [replace(n, t=4 * bar + n.t - 3 * bar) for n in own]
            more = leading(own[-1].midi, nxt) if own[-1].end > end - EPS else [own[(len(own) + i) % k % len(own)].midi for i in (0, 1)]
            out += [replace(own[-1], t=4 * bar + 3 + i / 2, dur=0.5, midi=m) for i, m in enumerate(more)]
    return replace(tune, bar=4, notes=out)


def leading(a: int, b: int) -> list[int]:
    """Two notes that go from a to b, the last of them next to it."""
    if a - b > 2:
        return [b + 3, b + 2]
    return [a - 1, b - 1] if 0 < b - a <= 2 else [b - 2, b - 1]


# The chart

def chart(t: Tune, m: breaks.Tune) -> list[dict]:
    """A tune's chords as this music has them: plain triads, and a seventh on what leads somewhere. The last bar of a chord that lasts leads into
    the next one by that one's own dominant, unless the tune has a note there that rubs against it; and a dominant at the end of
    the tune comes home for a bar, so that there is a cadence to end on, before it leads back to the beginning."""
    minor, home = harmony.minorish(music.preset_slots(t.scale)), music.KEYS.index(t.key)
    name = lambda root, kind: harmony.any_chord(root, "min" if kind[:1] == "m" else "maj") + kind.lstrip("m")
    its, out, bar = spans(t), [], 0
    for i, (root, low, n) in enumerate(its):
        nxt, nxt_low, _ = its[(i + 1) % len(its)]
        own = name(root, "m" if low else "7" if root == 7 else "")
        if i == len(its) - 1 and root == 7 and n >= 4:
            out += [(own, n - 2), (name(nxt, "m" if nxt_low else ""), 1), (own, 1)]
        else:
            has = {(x.midi - home - nxt) % 12 for x in m.melody if 0 <= x.t - 4 * (bar + n - 1) < 3 - EPS}  # above the next root
            lead = None
            if n >= 4 and nxt != root and (root, nxt) != (7, 0):
                lead = name((nxt + 7) % 12, "7") + ("♭9" if 8 in has else "") if 10 not in has else "iiø" if nxt == 7 and minor else None
            out += [(own, n - 1), (lead, 1)] if lead else [(own, n)]
        bar += n
    return [{"chord": c, "beats": 4 * n} for c, n in out]


def arrange(t: Tune) -> Tune:
    m = into_four(t.melody)
    lo, hi = m.range()
    m = replace(m, notes=[replace(n, midi=n.midi + 12 * round((75 - (lo + hi) / 2) / 12)) for n in m.notes])  # over the bandoneon
    return replace(t, name=f"{t.name}, {NAME}", metre=4, k=1, tempo=(BPM - 50) / 100, swing=0.0, loop=chart(t, m), melody=m,
                   credit=f"{t.credit}; arranged here", genre=NAME)


# The beat: what the bass and the guitar have in a bar, together: (on which beat, for how many, how hard, whether the guitar's strings are dead)
FEELS = {
    "marcato": ((0, 0.8, 1.0, False), (1, 0.4, 0.3, True), (2, 0.75, 0.9, False), (3, 0.4, 0.38, True)),
    "síncopa": ((0, 0.4, 0.65, False), (0.5, 1.2, 1.0, False), (2, 0.75, 0.85, False), (3, 0.4, 0.45, True)),
    "three, three, two": ((0, 1.1, 1.0, False), (1.5, 1.1, 0.95, False), (3, 0.75, 1.0, False)),
    "half notes": ((0, 1.9, 0.62, False), (2, 1.8, 0.5, False)),
    "bordoneo": ((0, 1.9, 0.6, False), (2, 1.8, 0.48, False)),  # the bass's; the guitar has STRINGS
    "chan-chan": ((0, 0.5, 0.95, False), (1, 0.5, 1.15, False), (3, 0.9, 0.2, False)),
}
STRINGS = (0, 2, 3, 1, 2, 3, 0, 2)  # the bordoneo: the string of the chord on each eighth, a low one on every third
LEANT = (0, 1.5, 3)  # where three, three and two eighths begin

# What the bandoneon puts in while the fiddle holds a note: five beats of eighths, two notes with a comma between them share one, as half steps
# above the chord's root ("r" a rest, "-" the note goes on). And four beats that lead into the next time through
FILLS = {
    "7": ["r 7 8,10 12,13 16 - 13 12 10 r", "r 16 13 12 10 8 7 5 4 r", "r 12,11 12 8 r 10,8 10 7 4 r", "r r 4,5 7,8 10 13 12 10 7 r"],
    "m": ["r 7 8,7 5,3 7 - 3 2 0 r", "r 12,11 12 7 r 8,7 8 3 0 r", "r r 0,2 3,5 7 12 8 7 3 r"],
    "": ["r 7 9,7 5,4 7 - 4 2 0 r", "r 12,11 12 7 r 9,7 9 4 0 r", "r r 0,2 4,5 7 12 9 7 4 r"],
}
INTO = {"bandoneon": "r 13 12 10 8 7 5 4", "everyone": "r r 4 5 7 8 10,12 14,16"}

# A bar of the variación, a figure of four sixteenths to a beat; and the figures, in steps of the scale from the beat's own note (None: the half
# step under it), or ("chord") in steps of the chord
BARS = (("turn", "up", "turn", "down"), ("up", "down", "up", "turn"), ("chord", "down", "chord", "turn"), ("turn", "turn", "up", "up"),
        ("down", "chord", "down", "chord"))
FIGURES = {"turn": (0, 1, 0, None), "up": (0, 1, 2, 3), "down": (0, -1, -2, -3), "chord": (0, 1, 2, 1)}


def kind_of(pcs: tuple[int, ...]) -> str:
    rel = {(p - pcs[0]) % 12 for p in pcs}
    return "m" if 3 in rel else "7" if 10 in rel else ""


LOWEST = 55  # the fiddle's lowest string; the bandoneon goes no lower either
HIGHEST = 88  # and it goes no higher than this


class Quartet(Band):
    intro = 4
    over_the_end = True  # the introduction is the tune's last four bars, over their chords
    ROUND = ("fiddle", "bandoneon", "everyone")

    def reset(self) -> None:
        super().reset()
        self.parts = self.tune.part_bars()
        whole = stretches(self.tune.melody, self.tune.bar)
        self.pieces = [(own, runs) for s, runs in whole for a, b in self.parts if (own := [n for n in s if 4 * a - EPS <= n.t < 4 * b - EPS])]
        self.runs = {int(n.t // 4) for s, runs in self.pieces if runs for n in s}  # the bars that run
        # Where the tune is sung without a rest, two bars at a time. An odd last bar belongs to this part alone.
        self.restless = []
        for p, (a, b) in enumerate(self.parts):
            for bar in range(a, b, 2):
                stop = min(bar + 2, b)
                if self.runs.isdisjoint(range(bar, stop)) and not any(
                        n.dur >= 5 and n.t < 4 * stop - EPS and n.end > 4 * bar + EPS for n in self.tune.melody):
                    self.restless.append((4 * bar, 4 * stop, p, bar - a))
        self.hand: list[int] = [60, 64]  # what the bandoneon held last
        self.deep = min(n.midi for n in self.tune.melody) - 12 >= LOWEST  # whether this key has room for the tune an octave lower
        root, last = self.tune.key % 12, self.tune.beats - 4
        chord = lambda pc, otherwise: min((c for c in self.chords if c[0] == pc), key=len, default=otherwise)
        third = 3 if any(c[0] == root and (c[1] - root) % 12 == 3 for c in self.chords) else 4
        self.home = chord(root, tuple((root + i) % 12 for i in (0, third, 7)))  # what the last strokes are on
        self.away = min((c for c in self.chords if c[0] == (root + 7) % 12 and len(c) > 3), key=len, default=tuple((root + i) % 12 for i in (7, 11, 2, 5)))
        self.comes_home = any(self.chord_at(t)[0] == root for t in (last, last + 2))  # in its last bar; if not, it does so in the one before, for the strokes
        self.waits = self.chord_at(last) == self.away and not any(n.t > last - EPS for n in self.tune.melody)  # or it stands still there, for someone to lead on

    # The form

    def who(self, pass_i: int) -> str:
        return self.ROUND[pass_i % len(self.ROUND)]

    def end(self) -> float:
        """The beat on which the last bar that is played begins, the one with the two strokes. If there is a bar after it, that is nobody's."""
        return self.tune.beats - (4 if self.comes_home else 8)

    def silent(self, pass_i: int, t: float) -> bool:
        return self.who(pass_i) == "everyone" and t > self.end() + 4 - EPS

    def where(self, t: float) -> tuple[int, int, int]:
        """(which part, which of its bars, how many it has)"""
        bar = math.floor((t + EPS) / 4)
        p, (a, b) = next((p, x) for p, x in enumerate(self.parts) if bar < x[1])
        return p, bar - a, b - a

    def feel(self, pass_i: int, t: float) -> str:
        """The rhythm that the bass and the guitar have in the bar of this beat."""
        if t < -EPS:
            return "half notes" if t < -4 - EPS else "marcato"
        (p, at, n), who = self.where(t), self.who(pass_i)
        last, runs = p == len(self.parts) - 1, math.floor((t + EPS) / 4) in self.runs
        if who == "everyone" and t > self.end() - EPS:
            return "chan-chan"
        if who == "bandoneon" and last and at < n / 2:
            return "bordoneo"
        if who == "everyone" and (n - 6 <= at if last else runs and at >= n / 2):
            return "three, three, two"
        if not last and not runs and at % 8 >= 6 and (who == "everyone" or (at >= 8) == (who == "fiddle")):
            return "síncopa"
        return "marcato"

    def drags(self, pass_i: int, t: float) -> bool:
        """Whether they drag into the bar after this beat's: where four bars begin, and into some of the other new chords."""
        t = 4 * math.floor((t + EPS) / 4) + 4
        if self.silent(pass_i, t - 1):
            return False
        if t > self.tune.beats - EPS:
            pass_i, t = pass_i + 1, 0
        if self.feel(pass_i, t) in ("bordoneo", "half notes", "chan-chan"):
            return False
        return t % 16 < EPS or (self.chord_at(t) != self.chord_at(t - 1) and random.Random(f"{self.seed} drag {pass_i} {t}").random() < 0.5)

    def goes_down(self, pass_i: int, t: float) -> tuple[int, ...] | None:
        """The bass's four quarters where it goes down the strings, two bars long, under a minor chord and a held note: once in each part."""
        if t < 0:
            return None
        (p, at, _), top = self.where(t), 8 * math.floor((t + EPS) / 8)
        there = 4 if p == len(self.parts) - 1 else 0 if self.who(pass_i) == "bandoneon" else 8
        pcs = self.chord_at(top)
        if at // 2 * 2 != there or runs_at(self.runs, t) or pcs != self.chord_at(top + 7) or kind_of(pcs) != "m":
            return None
        root = 33 + (pcs[0] - 33) % 12
        return (root, root, root - 2, root - 2) if t < top + 4 - EPS else (root - 4, root - 4, root - 5, root - 5)

    def struck(self, pass_i: int, t: float) -> tuple[int, ...]:
        """The chord of a stroke: the chart's; and the last three are home, the dominant, and home."""
        if self.feel(pass_i, t) != "chan-chan":
            return self.chord_at(t)
        return self.away if 1 - EPS < t % 4 < 2 else self.home

    def loud(self, pass_i: int, t: float) -> float:
        """How hard the beat is: the second time through is quieter, and grows into the third."""
        if t < 0 or self.who(pass_i) == "fiddle":
            return 0.92
        if self.who(pass_i) == "everyone":
            return 1.05
        return 0.85 if t < self.end() - 24 else 0.85 + 0.2 * (t - self.end() + 24) / 32

    # The lines

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        lead, second = {"fiddle": self.first, "bandoneon": self.then, "everyone": self.last}[self.who(pass_i)](pass_i, rng)
        if pass_i == 0:
            second += self.before(rng)
        return sorted(lead, key=lambda n: n.t), sorted(second, key=lambda n: n.t)

    def far(self, pass_i: int) -> float:
        """How freely the tune is sung: more, the less of it the listener wants to keep, and each time round."""
        return min(1.0, (1 - self.pull) * (1 + 0.6 * (pass_i // 3)))

    def first(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        """The fiddle has the tune. The bandoneon runs along with it an octave lower, and under the notes that it holds it is silent, or holds
        two notes of the chord, or puts something in. Where the tune goes on and on it is silent at first, holds its two notes, and ends every
        eight bars with the fiddle."""
        lead, second, had = [], [], []
        for s, runs in self.pieces:
            if runs:
                lead += self.dry(s, rng)
                second += self.dry(s, rng, 0.8, (-12,))
                continue
            lead += self.sung(s, rng, pass_i)
            for n in s:
                p, at, _ = self.where(n.t)
                if n.dur < 5 or (p == 0 and at % 8 == 0):
                    continue
                if self.waits and n.t > self.end() - EPS:  # it is the bandoneon's turn
                    lead[-1] = replace(lead[-1], dur=5.0)
                    second += self.said(INTO["bandoneon"], self.end() + 4, rng, 0.9, (0, 12))
                elif at % 8 in (4, 6) and (p > 0) == (at % 8 == 4) and self.one_chord(n.t + 2, n.t + 7):
                    second += self.fill(n.t + 2, n.midi, had, rng, 0.85)
                else:
                    second += self.held(n.t, n.end, rng)
        for t, end, p, at in self.restless:
            if at % 8 == 6:
                second += self.along(lead, t, end, 0.8, (-12,))
            elif p > 0 or at % 8 == 4:
                second += self.held(t, end, rng)
        return lead, second

    def then(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        """The bandoneon has the tune, in octaves, and the fiddle a line of its own above it. In the last part the fiddle takes it, an
        octave down, and does not break off its runs; the others are quiet at first."""
        turn = 4 * self.parts[-1][0]
        # Leave the fiddle the first half of a short final strain. On a
        # four-bar strain, waiting four bars would miss the whole return.
        join = min(4, self.tune.parts[-1] // 2)
        lead, second = self.above(0, turn, rng), []
        for s, runs in self.pieces:
            if s[0].t < turn - EPS:
                second += self.dry(s, rng, 0.95, (0, -12)) if runs else self.sung(s, rng, pass_i, (0, -12), 0.95)
                continue
            if runs:
                lead += self.flowing(s, rng)
                late = [n for n in s if (at := self.where(n.t))[1] >= at[2] / 2]
                second += self.dry(late, rng, 0.7) if late else []
                continue
            lead += self.sung(s, rng, pass_i, (-12,), 1.0, low=True)
            for n in s:
                if self.waits and n.t > self.end() - EPS:
                    lead[-1] = replace(lead[-1], dur=6.0)
                    second += self.held(n.t, n.t + 4, rng, 12) + self.said(INTO["everyone"], self.end() + 4, rng, 1.0, (0, 12))
                elif n.dur >= 5 and self.where(n.t)[1] >= join:
                    second += self.held(n.t, n.end, rng, 12)
        for t, end, p, at in self.restless:
            if p == len(self.parts) - 1 and at >= join:
                second += self.held(t, end, rng, 12)
        return lead, second

    def last(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        """Everyone. The bandoneon marks the beat with the others where the fiddle sings, and in the last part it has the variación. Where the tune goes on
        and on it marks four bars, and sings the next four with the fiddle."""
        turn, lead, second, had = 4 * self.parts[-1][0], [], [], []
        for s, runs in self.pieces:
            s = [replace(n, dur=min(n.dur, self.end() - n.t)) for n in s if n.t < self.end() - EPS]  # (what is held is let go for the strokes)
            if not s:
                continue
            if runs:
                lead += self.dry(s, rng, 1.05)
                if s[0].t < turn - EPS:
                    second += self.dry(s, rng, 0.85, (0, -12))
                continue
            lead += self.sung(s, rng, pass_i, loud=1.1, turned=s[0].t < turn - EPS)
            for n in s:
                if n.dur >= 5 and n.t < turn - EPS:
                    if self.where(n.t)[1] % 8 == 6 and self.one_chord(n.t + 2, n.t + 7):
                        second += self.fill(n.t + 2, n.midi, had, rng, 0.95)
                    else:
                        second += self.marked(n.t, n.end, rng)
        for t, end, p, at in self.restless:
            if p < len(self.parts) - 1:
                second += self.marked(t, end, rng) if at % 8 < 4 else self.along(lead, t, end, 0.85, (0, -12))
        ends = self.strokes()
        return lead + ends[0], second + self.variation(turn, self.end(), rng) + ends[1]

    def before(self, rng: random.Random) -> list[Play]:
        """The introduction: the bandoneon says how the tune will end, and goes down to where it begins."""
        end = self.tune.beats
        notes = [n for n in self.tune.melody if n.t > end - 16 - EPS and n.dur >= 1 - EPS]
        out = [replace(n, t=n.t - end) for n in self.sung(notes, rng, 0, (0, -12), 0.9) if n.t < end - 3 + EPS]
        out = [replace(n, dur=min(n.dur, -2.5 - n.t)) for n in out]
        goal, scale = self.tune.melody[0].midi, self.scales[-1]
        down = [m for m in range(goal + 1, goal + 12) if m % 12 in scale][:4][::-1]
        down = [m - 12 * (down[0] > HIGHEST) for m in down]
        return out + [Play(-2 + i / 2, 0.46, m + o, 0.8 + 0.08 * i, quick=0.8) for i, m in enumerate(down) for o in self.room((0, -12))]

    # The tune, sung and danced

    def room(self, octaves) -> tuple[int, ...]:
        """These octaves of the tune, without the lower one in a key that has no room for it."""
        return octaves if self.deep else tuple(o for o in octaves if o >= 0) or (0,)

    def sung(self, notes, rng: random.Random, pass_i: int, octaves=(0,), loud: float = 1.0, low: bool = False, turned: bool = False) -> list[Play]:
        """Notes as a singer has them. What begins a bar is there with the beat, or a hair after it; what comes in between waits, and the next
        one catches up. A note that is held is slid into, and before a run it ends in time to breathe. `turned`: a very long one is turned
        round on the way, each note of the turn to be heard."""
        far, late, octaves = self.far(pass_i) + 0.3 * (self.who(pass_i) != "fiddle"), [], self.room(octaves)
        for n in notes:
            x = n.t % 4
            late.append(rng.uniform(0.0, 0.02) if x < EPS else (rng.uniform(0.08, 0.15) if abs(x - 2) < EPS else rng.uniform(0.03, 0.08)) * (0.8 + far))
        out = []
        for i, n in enumerate(notes):
            nxt = notes[i + 1] if i + 1 < len(notes) else None
            d = max(0.3 * n.dur, nxt.t - n.t + (late[i + 1] - late[i]) / BEAT) if nxt else n.dur - (min(0.45, 0.3 * n.dur) if runs_at(self.runs, n.end) else 0.05)
            up = n.midi - notes[i - 1].midi if i else 12
            slid = 0.95 if low else 0.7
            bend = -rng.choice([2, 3] if low else [1, 2]) if (n.dur >= 3 or up >= 3) and rng.random() < slid else 0
            v = loud * (1.0 if n.dur >= 3 else 0.84 if n.t % 4 < 2 + EPS else 0.92)
            quick = 0.75 if n.dur >= 2 else 0.85 if n.dur >= 1 else 0.9
            held = [Play(n.t, d, n.midi, v, bend=bend, quick=quick, late=late[i])]
            if turned and n.dur >= 6 - EPS and n.t % 32 < EPS:
                scale = self.scales[int(n.t + 4) % len(self.scales)]
                over = next(m for m in range(n.midi + 1, n.midi + 13) if m % 12 in scale)
                held = [replace(held[0], dur=4.0)]
                held += [Play(n.t + 4 + j / 4, 0.25, m, v * 0.85, quick=1.0) for j, m in enumerate((n.midi, over, n.midi, n.midi - 1))]
                held.append(Play(n.t + 5, d - 5, n.midi, v, quick=0.6))
            out += [replace(h, midi=h.midi + o, vel=h.vel * (1.0 if j == 0 else 0.8)) for h in held for j, o in enumerate(octaves)]
        return out

    def dry(self, notes, rng: random.Random, loud: float = 1.0, octaves=(0,)) -> list[Play]:
        """A run, short and dry, leant on hard where three, three and two begin; its last two notes lead on, and are joined."""
        out, end, octaves = [], notes[-1].t, self.room(octaves)
        for n in notes:
            lean, on = any(abs(n.t % 4 - x) < EPS for x in LEANT), n.t > end - 0.5 - EPS
            v, d = (0.95, 0.5) if on else (1.2, 0.42) if lean else (0.45, 0.27)
            out += [Play(n.t, d, n.midi + o, loud * v * (1.0 if j == 0 else 0.8), quick=1.0, late=rng.gauss(0.003, 0.002))
                    for j, o in enumerate(octaves)]
        return out

    def flowing(self, notes, rng: random.Random) -> list[Play]:
        """A run on the low strings, in one bow."""
        return [Play(n.t, 0.54, n.midi - 12 * self.deep, 0.95 if any(abs(n.t % 4 - x) < EPS for x in LEANT) else 0.74, quick=0.9,
                     late=max(0.0, rng.gauss(0.012, 0.006))) for n in notes]

    # The others meanwhile

    def along(self, line: list[Play], t: float, end: float, loud: float, octaves) -> list[Play]:
        """The bandoneon with the fiddle for this stretch of the tune, in these octaves of it."""
        return [replace(n, midi=n.midi + o, vel=loud * n.vel * (1.0 if j == 0 else 0.8), bend=0, late=n.late + 0.008)
                for n in line if t - EPS <= n.t < end - EPS for j, o in enumerate(self.room(octaves))]

    def one_chord(self, a: float, b: float) -> bool:
        return len({self.chord_at(a + x / 2) for x in range(int(2 * (b - a)))}) == 1

    def fill(self, t: float, tune: int, had: list[str], rng: random.Random, loud: float) -> list[Play]:
        """Something put in under a note of the tune's: under it, and not what was put in just now (`had`)."""
        ways = [(text, self.said(text, t, rng, loud)) for text in FILLS[kind_of(self.chord_at(t))]]
        ways = [w for w in ways if max(n.midi for n in w[1]) < tune - 2] or ways
        text, notes = min(ways, key=lambda w: (w[0] in had, rng.random()))
        had.append(text)
        return notes

    def said(self, text: str, t0: float, rng: random.Random, loud: float, octaves=(0,)) -> list[Play]:
        """Something written out, over the chord at t0, in the bandoneon's low octave."""
        root = 52 + (self.chord_at(t0)[0] - 52) % 12
        root -= 12 * (root > 57)
        notes = []
        for i, word in enumerate(text.split()):
            if word == "-":
                notes[-1][1] += 0.5
            elif word != "r":
                both = word.split(",")
                notes += [[t0 + i / 2 + j / 4, 0.5 / len(both), root + int(x)] for j, x in enumerate(both)]
        while min(m for *_, m in notes) < 55:
            notes = [[t, d, m + 12] for t, d, m in notes]
        out = []
        for i, (t, d, m) in enumerate(notes):
            peak = m == max(x for *_, x in notes)
            joined = i + 1 < len(notes) and notes[i + 1][0] - t - d < EPS
            v = loud * (1.0 if peak or t % 1 < EPS else 0.78) + rng.uniform(-0.04, 0.04)
            out += [Play(t, d * (0.98 if joined else 0.8), m + o, v * (1.0 if j == 0 else 0.8), quick=1.0 if d < 0.5 else 0.7, late=max(0.0, rng.gauss(0.01, 0.006)))
                    for j, o in enumerate(octaves) if m + o <= 88]
        return out

    def near(self, pcs, n: int, middle: float, under: int = 88) -> list[int]:
        """n notes of a chord, close together: its third and its seventh first, then its root, and near to a height."""
        want = sorted(pcs, key=lambda p: {3: 0, 4: 0, 10: 1, 0: 2, 7: 3}.get((p - pcs[0]) % 12, 4))[:n]
        return sorted(min((m for m in range(55, under) if m % 12 == p), key=lambda m: abs(m - middle)) for p in want)

    def two(self, pcs) -> list[int]:
        """Two notes of a chord, its third and what says most beside it, as near as can be to the two before."""
        third, other = pcs[1], pcs[3] if len(pcs) > 3 else pcs[0]
        pairs = [sorted((a, b)) for a in range(56, 70) if a % 12 == third for b in range(56, 70) if b % 12 == other]
        return min(pairs, key=lambda p: abs(p[0] - self.hand[0]) + abs(p[1] - self.hand[1]) + 3 * (p[1] - p[0] < 3))

    def held(self, a: float, b: float, rng: random.Random, up: int = 0) -> list[Play]:
        """Two notes of each chord, held under the tune, or an octave `up`, over it."""
        out, t = [], a
        while t < b - EPS:
            end = next((x for x in range(int(t) + 1, math.ceil(b)) if self.chord_at(x) != self.chord_at(t)), b)
            self.hand = self.two(self.chord_at(t))
            out += [Play(t, max(0.6 * (end - t), end - t - (0.15 if end < b else 0.6)), m + up, 0.42 + rng.uniform(-0.03, 0.03), quick=0.3, late=0.02) for m in self.hand]
            t = end
        return out

    def marked(self, a: float, b: float, rng: random.Random) -> list[Play]:
        """The chords with the beat, short, as a row of bandoneons marks it."""
        out = []
        for i in range(int(b - a)):
            t = a + i
            for at, _, hard, _ in FEELS["marcato"]:
                if abs(t % 4 - at) < EPS:
                    out += [Play(t, 0.42 if hard > 0.5 else 0.25, m, 0.2 + 0.5 * hard, quick=1.0) for m in self.near(self.chord_at(t), 3, 62, 72)]
        return out

    def above(self, a: float, b: float, rng: random.Random) -> list[Play]:
        """The fiddle's own line while the bandoneon has the tune: it moves in half notes where the tune stands still, and stands still where that
        runs. Notes of the chord, and between them, in the middle of a bar, one that goes by step; never a half step from what the tune has."""
        tune = lambda t: next((n.midi for n in self.tune.melody if n.t - EPS <= t < n.end - EPS), None)
        slots = []
        for bar in range(int(a // 4), int(b // 4)):
            t = 4 * bar
            fresh = any(abs(n.t - t) < EPS and n.dur >= 5 for n in self.tune.melody)
            slots += [(t, 4)] if bar in self.runs else [(t + 2, 2)] if fresh else [(t, 2), (t + 2, 2)]
        ways = [(0.0, False, [])]
        for i, (t, d) in enumerate(slots):
            middle, pcs, found = 80 + 3 * math.sin(math.pi * i / len(slots)), self.chord_at(t), []
            rub = {(tune(t + x) or 0) % 12 for x in (0, d / 2) if tune(t + x) and not runs_at(self.runs, t)}
            passing = t % 4 == 2 and i > 0 and slots[i - 1][0] == t - 2
            for m in range(74, 89):
                through = m % 12 not in pcs  # a note on the way from one of the chord's to another
                if through and not (passing and m % 12 in self.scales[t]):
                    continue
                own = abs(m - middle) / 5 + 0.6 * (m % 12 in rub) + 4 * any((m - r) % 12 in (1, 11) for r in rub) - 0.5 * ((m - pcs[0]) % 12 in (3, 4, 10))
                own += rng.uniform(0, 0.7)
                for cost, was, line in ways:
                    step = abs(m - line[-1]) if line else 1
                    move = 4 * (not 1 <= step <= 2) if through or was else 0 if 1 <= step <= 2 else 1.1 if step == 0 else 0.6 if step <= 4 else 0.25 * step
                    found.append((cost + own + move, through, line + [m]))
            ways = sorted(found, key=lambda w: w[0])[:24]
        ends = lambda t: 0.5 if t > b - EPS or runs_at(self.runs, t) and not runs_at(self.runs, t - 1) else 0.06
        return [Play(t, d - ends(t + d), m, rng.uniform(0.38, 0.46), bend=-1 if rng.random() < 0.4 else 0, quick=0.25, late=rng.uniform(0.0, 0.03))
                for (t, d), m in zip(slots, ways[0][2])]

    def variation(self, a: float, b: float, rng: random.Random) -> list[Play]:
        """The variación: sixteenths from a to b, by step and by half step, each beat beginning on a note of its chord, and each bar if it can on
        the tune's; under the tune, for that to be heard. A figure lasts a beat; what a bar is made of comes twice before it changes. A search that keeps the
        best few ways through."""
        tune = lambda t: next((n.midi for n in self.tune.melody if n.t - EPS <= t < n.end - EPS), None)
        words, bars = [], int((b - a) // 4)
        while len(words) < bars:
            words += [rng.choice([w for w in BARS if not words or w != words[-1]])] * 2
        ways = [(0.0, None, [])]
        for beat in range(int(b - a)):
            t, found = a + beat, []
            pcs, scale = self.chord_at(t), self.scales[int(t) % len(self.scales)]
            over, wish = tune(t) or 88, (tune(t) or 0) % 12 if beat % 4 == 0 else None
            low = min((n.midi for n in self.tune.melody if t // 16 == n.t // 16), default=over if tune(t) else 72)  # (nothing, where the tune is silent for four bars)
            middle = low - 7 + 4 * beat / (b - a) + 3 * math.sin(beat * math.pi / 8)
            for p in range(57, 80):
                if p % 12 not in pcs:
                    continue
                for name, steps in FIGURES.items():
                    of = pcs if name == "chord" else scale
                    ladder = [m for m in range(p - 13, p + 14) if m % 12 in of or m == p]
                    four = [p - 1 if x is None else ladder[ladder.index(p) + x] for x in steps]
                    if min(four) < 55 or max(four) > 81:
                        continue
                    own = abs(sum(four) / 4 - middle) / 4 + 1.6 * (name != words[beat // 4][beat % 4]) + rng.uniform(0, 0.9) + 1.5 * (max(four) > over + 1)
                    own += 0 if wish is None or p % 12 == wish else 1.2
                    for cost, last, line in ways:
                        step = 0 if last is None else abs(p - last)
                        own_step = 0 if last is None or 1 <= step <= 2 else 2.5 if step == 0 else 0.8 if step <= 4 else 0.45 * step
                        own_step += sum(x for x, back in ((1.5, 4), (0.8, 8), (1.0, 16)) if line[-back:][:4] == four)  # said just now
                        found.append((cost + own + own_step, four[-1], line + four))
            found.sort(key=lambda w: w[0])
            ways = found[:24]
        out = []
        for i, m in enumerate(ways[0][2]):
            v = (0.85 if i % 8 == 0 else 0.72 if i % 4 == 0 else 0.45) * (0.9 + 0.2 * i / (4 * (b - a)))
            out.append(Play(a + i / 4, 0.24, m, v, quick=1.0, late=max(0.0, rng.gauss(0.004, 0.003))))
        return out

    def strokes(self) -> tuple[list[Play], list[Play]]:
        """Chan-chan: home with the note that the tune comes to rest on, the dominant, loud; nothing; and home once more, quietly, with a sixth."""
        t, home, away = self.end(), self.home, self.away
        top = max((n for n in self.tune.melody if n.midi % 12 in home and n.t > self.tune.beats - 16 - EPS), key=lambda n: (n.dur, n.t),
                  default=self.tune.melody[-1]).midi  # what the tune comes to rest on
        near = lambda pc: min((m for m in range(74, 89) if m % 12 == pc), key=lambda m: abs(m - 80))
        lead = [Play(t, 0.5, top, 1.15, quick=0.8), Play(t + 1, 0.5, near(away[1]), 1.2, quick=1.0), Play(t + 3, 0.9, near(home[0]), 0.5, quick=0.5)]
        second = [Play(t + at, d, m, v, quick=1.0) for at, d, v, pcs in ((0, 0.45, 0.9, home), (1, 0.5, 1.05, away), (3, 0.85, 0.35, (*home, (home[0] + 9) % 12)))
                  for m in sorted({min((m for m in range(57, 73) if m % 12 == p), key=lambda m: abs(m - 65)) for p in pcs[1:]})]
        return lead, second


def runs_at(runs: set, t: float) -> bool:
    return int(t // 4) in runs


# The guitar and the bass: patterns that go over any chords

def feel_of(c, pass_i: int, t: float) -> str:
    """The rhythm of a bar. A tune that has no band of this music gets its beat, and the syncopation in every eighth bar."""
    return c.band.feel(pass_i, t) if isinstance(c.band, Quartet) else "síncopa" if c.bar % 8 == 7 else "marcato"


def drags(c, pass_i: int, t: float) -> bool:
    return c.band.drags(pass_i, t) if isinstance(c.band, Quartet) else c.bar % 4 == 3


def marcato(c, t: float, k: int) -> None:
    """The guitar's marcato: on 1 and 3 the chord, leant on and let ring for most of the beat; on 2 and 4 the strings are dead, and only the stroke is
    heard. And whatever else the bar has (FEELS)."""
    per = 4 // c.laid_in()
    where, beat = c.place_in_tune(k), 4 * c.step_s() / c.laid_in()
    x, own = (k / per) % c.metre(), isinstance(c.band, Quartet)
    if c.band and c.band.silent(*where):
        return
    feel, dice = feel_of(c, where[0], where[1] - x), c.luck("level", "marcato")
    pcs = tuple(c.band.struck(*where) if own else c.pcs)
    level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords") * (c.band.loud(*where) if own else 0.95)
    if per == 4 and abs(x - c.metre() + 0.25) < EPS and drags(c, where[0], where[1]):  # into the next bar, on its low string
        its = tuple(c.next_bar_chord() or pcs)
        low = closed_shape(its, c.shape)[0]
        play(c, "pad", t, beat / 4, low, 0.75 * level, Play(0, 0, low, bend=-2, over=its), 0.4)
        return
    stroke = next((s for s in FEELS[feel] if abs(s[0] - x) < EPS), None)
    strings = feel == "bordoneo" and x % 0.5 < EPS
    if not stroke and not strings:
        return
    c.shape = shape = c.shape if c.shaped_for == pcs else closed_shape(pcs, c.shape)
    c.shaped_for, c.written = pcs, per
    t += dice.uniform(-0.004, 0.004)
    if strings:
        i = int(2 * x) % 8
        low = STRINGS[i] == 0
        play(c, "pad", t, (1.4 if low else 0.9) * beat, shape[STRINGS[i]], level * (0.8 if low else 0.5) * dice.uniform(0.9, 1.05), None, 0.4)
    elif stroke[3]:
        strum(c, t, shape[1:], [0.8, 0.9, 1.0], 0.002, 0.035, level * (0.35 + 0.6 * stroke[2]))
    else:
        _, long, hard, _ = stroke
        strum(c, t, shape, [1.0, 0.85, 0.8, 0.75], 0.02 if feel == "half notes" else 0.006, long * beat * 0.97, level * hard * dice.uniform(0.94, 1.04))
    c.emit(t, "stab", v=0.4 if strings else round(min(1, stroke[2]), 2))


def marcato_bass(c, k0: int, root: int) -> None:
    """Four short quarters, the first and the third leant on: the root and the fifth, a note that leads where a new chord comes, and once in a while down
    the strings under a chord that lasts. And whatever else the bar has (FEELS)."""
    laid, n = c.laid_in(), c.metre()
    per, rng = 4 // laid, random.Random(f"{c.bass_seed} {c.bar}")
    pass_i, t0 = c.place_in_tune(0)
    near = lambda pc, ref: min((x for x in range(28, 48) if x % 12 == pc % 12), key=lambda x: (abs(x - ref) + abs(x - 36) / 2, x))  # and rather low
    chord = lambda k: c.chord_in_bar(k) if k < c.steps_in_bar() else None
    own, last = isinstance(c.band, Quartet), c.bass_last if c.bass_last is not None else 33
    for bar in range(laid):
        top, t = bar * n * per, t0 + bar * n
        if c.band and c.band.silent(pass_i, t):
            break
        now = chord(top)
        coming, feel = chord(top + n * per) or c.next_bar_chord() or now, feel_of(c, pass_i, t)
        first = near(now[0], last)
        fifth, goal = near(now[2] if len(now) > 2 else now[0] + 7, first - 2), near(coming[0], first)
        lead = goal + (rng.choice([-1, -1, 1]) if goal > 28 else 1) if coming[0] != now[0] else fifth
        third = near(now[1], first + 3) if len(now) > 1 else fifth
        notes = rng.choice([(first, first, fifth), (first, first, fifth), (first, fifth, first), (first, third, fifth)]) + (lead,)
        down = c.band.goes_down(pass_i, t) if own else None
        if down is not None:
            notes = down
        for at, long, hard, _ in FEELS[feel]:
            if at >= n:
                continue
            note = near(c.band.struck(pass_i, t + at)[0], first) if feel == "chan-chan" else notes[min(3, int(at + 0.5))]
            if feel == "síncopa" and at == 0.5:
                note = first
            k = top + round(at * per)
            if k >= k0:
                short = 0.7 if feel in ("marcato", "síncopa") else 0.97
                c.bass_plan[k] = (note, long * short * per, hard * (c.band.loud(pass_i, t) if own else 0.95))
        if per == 4 and drags(c, pass_i, t) and top + n * per - 1 >= k0:
            c.bass_plan[top + n * per - 1] = (goal, 1.0, 0.7, Play(0, 0, goal, bend=-3, over=tuple(coming)))
        last = first
    c.bass_last = last


PRESET = ("The tune in two", "Tango", "Tango quartet", {})
add(Genre(NAME, "a fiddle, a harmonica in a bandoneon's place, a guitar and a bass", arrange, Quartet, PRESET))
