"""Gypsy jazz: a tune as a string band of the Hot Club's kind plays it (ambient/genres.py).

Two guitars, a fiddle and a bass, no drums: the rhythm guitar is the drum (`pompe`). A waltz goes into four, as that music took
in the old waltzes. Its chords take a sixth or a seventh, and where one lasts, what leads into the next comes before it (`chart`).
The fiddle has the tune, the guitar answers it, then each has a chorus of its own, with the band stopping under the two bars that
lead into it.

A chorus is made of what every player of this music has in the hands: arpeggios with a sixth in them, the half step below
a note before the note, runs down the harmonic minor, diminished chords climbing in triplets. `CELLS` are bars of these, over a
chord, and a chorus is a way through them that goes by step from each to the next and breathes every few bars (`solo`).
"""

import math
import random
from dataclasses import dataclass, replace

from . import breaks, harmony, music
from .genres import EPS, Band, Genre, Play, add, closed_shape, in_four, in_threes, spans, strum
from .tunes import Tune

NAME = "gypsy jazz"
BPM = 200  # a bar of four in the time that the waltz at 150 has for three


# The chart

def chart(t: Tune, bars: int) -> list[dict]:
    """A tune's chords as this music has them, a bar of four to each of its bars: the home chord and other minor ones with a sixth,
    the dominant with a seventh, and in the last bar of a chord what leads into the next."""
    minor, its = harmony.minorish(music.preset_slots(t.scale)), spans(t, halves=True)
    name = lambda root, kind: harmony.any_chord(root, "min" if kind[0] == "m" else "maj") + kind.lstrip("m")
    out = []
    for i, (root, low, n) in enumerate(its):
        nxt, _, _ = its[(i + 1) % len(its)]
        own = name(root, "m6" if low else "7" if root == 7 or (nxt - root) % 12 == 5 else "6")
        last = i == len(its) - 1
        lead = None  # what leads into the next chord, and for how many bars
        if n >= 4 and nxt != root and not last:
            if nxt == 7:
                lead = ("iiø" if minor else "ii7", 1) if root in (5, 2) else ("♭VI7", 0.5)
            elif root != 7 or nxt != 0:
                lead = (name((nxt + 7) % 12, "7") + ("♭9" if nxt == 0 and minor else ""), 1)
        if lead:
            out += [(own, n - lead[1]), lead]
        elif root == 7 and n == 4 and not last:
            out += [(own, 2), ("iiø" if minor else "ii7", 1), (own, 1)]
        else:
            out.append((own, n))
    assert sum(n for _, n in out) == bars
    return [{"chord": c, "beats": n * 4 / 2} for c, n in out]


def arrange(t: Tune) -> Tune:
    m = in_four(t.melody)
    lo, hi = m.range()
    m = replace(m, notes=[replace(n, midi=n.midi + 12 * round((75 - (lo + hi) / 2) / 12)) for n in m.notes])  # over the guitars
    return replace(t, name=f"{t.name}, {NAME}", metre=4, k=2, tempo=(BPM / 2 - 50) / 100, swing=0.55, loop=chart(t, m.bars),
                   melody=m, credit=f"{t.credit}; arranged here", genre=NAME)


# What a chorus is made of: bars of eighths over a chord, as semitones above its root. "r" a rest, "-" the note goes on, three in
# brackets a beat of triplets. An opening begins after a rest, a close ends with one.
MINOR = {
    "open": ["r 7 9 11 12 14 15 19", "r r 12 14 15 14 12 9", "r 15 14 12 11 12 15 19", "r r r 7 12 15 14 12",
             "r 19 18 19 15 12 9 7", "r r (12 14 15) 14 12 9 7", "r 12 11 12 14 12 15 12", "r r 19 21 19 15 14 12",
             "r 3 7 9 12 9 14 12"],
    "run": ["15 14 12 9 7 3 7 9", "12 15 19 21 19 15 12 9", "11 12 14 15 14 12 9 7", "19 18 19 15 12 15 14 12",
            "(12 14 12) 11 12 15 12 9", "24 21 19 15 14 12 9 7", "7 8 9 10 11 12 14 15", "19 18 17 16 15 14 12 11",
            "3 7 9 12 14 15 14 12", "15 12 14 11 12 9 11 7", "(15 19 15) (14 17 14) (12 15 12) 11 12", "12 19 15 12 14 12 9 7",
            "9 12 15 14 12 9 7 3", "(7 9 12) 15 19 18 19 15", "14 12 11 12 15 19 24 21"],
    "close": ["14 11 12 - - - r r", "15 14 12 r r r r r", "9 7 9 - - - r r", "18 19 - - - - r r", "15 12 14 - - - r r",
              "11 12 r 12 r r r r", "12 - r 7 12 - r r", "19 15 12 9 7 - r r", "(12 14 12) 11 12 - - r r"],
    "answer": ["r 7 9 12 15 14 12 r", "r r (12 14 15) 12 9 7 r", "r 12 15 19 18 19 r r", "(7 9 12) 15 12 9 7 r r"],
    "half": ["12 15 14 12", "7 9 12 15", "15 12 9 7", "19 15 12 9", "(12 14 12) 11 12", "14 12 9 7"],
}
DOMINANT = {
    "open": ["r 4 7 10 13 12 10 7", "r r 12 13 12 10 8 7", "r 16 13 10 7 10 13 12", "r r (7 10 13) 16 13 12 10",
             "r 11 12 16 19 16 13 12", "r r r 7 8 10 12 13"],
    "run": ["13 10 7 4 1 4 7 10", "12 11 10 8 7 5 4 1", "16 13 10 7 8 10 7 4", "(4 7 10) (7 10 13) (10 13 16) 19 16",
            "13 12 11 12 10 8 7 4", "7 10 13 16 19 16 13 10", "8 7 4 5 7 10 8 7", "12 13 16 13 12 10 8 7",
            "19 17 16 13 12 10 8 7", "0 4 7 10 13 10 12 8", "(16 17 16) 13 10 12 10 7", "4 5 7 8 10 12 13 16"],
    "close": ["13 10 12 - - - r r", "5 4 7 - - - r r", "8 7 4 - - r r r", "16 - 13 - 12 - r r", "11 12 r 12 r r r r",
              "10 7 4 - - - r r", "(12 13 12) 11 12 - - r r"],
    "answer": ["r 4 7 10 13 12 10 r", "(4 7 10) 13 12 10 8 7 r", "r 16 13 10 7 8 7 r", "r 11 12 13 12 10 7 r"],
    "half": ["10 7 4 0", "4 7 10 12", "12 10 7 4", "(4 7 10) 12 10", "13 10 7 4", "14 10 7 4"],
}


@dataclass(frozen=True)
class Cell:
    text: str
    notes: tuple  # (beat, beats, semitones, in a triplet)
    beats: float


def read(text: str) -> Cell:
    out, t, three = [], 0.0, 0
    for word in text.replace("(", "( ").replace(")", " )").split():
        if word == "(":
            three = 3
        elif word == ")":
            three = 0
        elif word == "-":
            out[-1][1] += 0.5
            t += 0.5
        else:
            long = 1 / 3 if three else 0.5
            if word != "r":
                out.append([t, long, int(word), bool(three)])
            t = round((t + long) * 6) / 6
    return Cell(text, tuple(map(tuple, out)), t)


def major(text: str) -> str:
    """A bar over a minor chord, over a major one: its thirds a half step up."""
    up = {"3": "4", "15": "16", "8": "9", "18": "19", "-9": "-8"}
    return " ".join("".join(c for c in w if c in "()") and (("(" if w[0] == "(" else "") + up.get(w.strip("()"), w.strip("()"))
                    + (")" if w[-1] == ")" else "")) or up.get(w, w) for w in text.split())


CELLS = {"minor": {k: [read(x) for x in v] for k, v in MINOR.items()},
         "dominant": {k: [read(x) for x in v] for k, v in DOMINANT.items()},
         "major": {k: [read(major(x)) for x in v] for k, v in MINOR.items()}}


def family(pcs: tuple[int, ...]) -> tuple[str, int]:
    """Which bars go over a chord, and from which note they are counted: a half-diminished chord is a minor sixth on its third."""
    rel = {(p - pcs[0]) % 12 for p in pcs}
    if {3, 6} <= rel and 7 not in rel:
        return "minor", (pcs[0] + 3) % 12
    return "minor" if 3 in rel else "dominant" if 10 in rel else "major", pcs[0]


# How a chorus goes: what each bar of four does ("." it rests), quieter and shorter first
SHAPES = [["open run close .", "open close open close", ". open run close"],
          ["open run run close", "open close open run", "open run close open"],
          ["open run run run", "run run close open", "open run run close"]]
GUITAR, FIDDLE = (52, 84), (57, 91)  # how low and how high a solo goes


def solo(rng: random.Random, chords, bars: range, shapes: list[str], who: tuple[int, int], middle, last: int | None = None,
         heard: list[str] | None = None) -> list[list]:
    """A line over these bars, a shape to every four of them: [beat, beats, MIDI, triplet, opens a phrase]. Each bar's cell, and its
    octave, is chosen for how it goes on from the one before, for where the line should be by then (`middle`: a bar -> a note),
    and for not having been heard just now: a search that keeps the best dozen ways through."""
    words = [w for s in shapes for w in s.split()][:len(bars)]
    ways = [(0.0, last, tuple(heard or ()), [])]  # (cost, the last note, the cells so far, the line)
    for bar, word in zip(bars, words):
        if word == ".":
            ways = [(c, None, used, line) for c, _, used, line in ways]
            continue
        t0 = 4 * bar
        whole = chords(t0) == chords(t0 + 2)
        pieces = [(0, word)] if whole else [(0, "half"), (2, "half")]
        for at, kind in pieces:
            fam, root = family(chords(t0 + at))
            found = []
            for cell in CELLS[fam][kind]:
                again = rng.random() * 2.2
                for base in range(root + 24, who[1], 12):
                    ms = [base + x for _, _, x, _ in cell.notes]
                    if min(ms) < who[0] or max(ms) > who[1]:
                        continue
                    off = abs(sum(ms) / len(ms) - middle(bar)) / 4
                    for cost, prev, used, line in ways:
                        c = cost + again + max(0, off - 0.75)
                        if prev is not None:
                            d = abs(ms[0] - prev)
                            step = 1.5 if d == 0 else 0 if d < 3 else 0.6 if d < 5 else 1.2 if d < 8 else d / 3
                            c += step * (0.35 if word == "open" else 1)
                        c += 3.0 * (cell.text in used[-6:]) + 1.2 * (cell.text in used[-24:])
                        found.append((c, ms, cell, used, line))
            if not found:
                continue
            found.sort(key=lambda x: x[0])
            ways = []
            for c, ms, cell, used, line in found[:12]:
                new = [[t0 + at + t, d, m, three, i == 0 and (word == "open" or not line)]
                       for i, ((t, d, _, three), m) in enumerate(zip(cell.notes, ms))]
                ways.append((c, None if word == "close" else ms[-1], (*used, cell.text), line + new))
    best = min(ways, key=lambda w: w[0])
    if heard is not None:
        heard[:] = best[2][-24:]
    return best[3]


class HotClub(Band):
    """The fiddle has the tune first; then a chorus for the guitar, one for the fiddle, and the tune again."""
    intro = 2
    ROUND = ("tune", "guitar", "fiddle")

    def reset(self) -> None:
        super().reset()
        self.heard: list[str] = []  # the bars that the solos were made of, the last two dozen
        self.intos: dict[int, list] = {}
        tune, stop = self.tune.melody, self.stop()
        rests = any(n.t < stop + 1 - EPS and n.end > stop + 4 - EPS for n in tune)  # (what comes after that only leads into its next time through)
        self.ends_it = any(n.t > stop + 1 - EPS for n in tune) and not rests  # whether the tune goes on through the stop, and so has it to itself
        self.threes = in_threes(self.tune)

    def stop(self) -> float:
        """The beat on which the band stops, for the last two bars."""
        return self.tune.beats - 8

    def silent(self, pass_i: int, t: float) -> bool:
        return t > self.stop() + EPS

    def who(self, pass_i: int) -> str:
        return self.ROUND[pass_i % len(self.ROUND)]

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        who, lead, second = self.who(pass_i), [], []
        if who == "tune":
            lead = [n for n in self.head(pass_i, rng) if self.ends_it or n.t < self.stop() + 1 - EPS]
            second = self.guitar(self.answers(pass_i, rng), rng, 0.62)
        elif who == "guitar":
            second = self.guitar(self.chorus(pass_i, rng, GUITAR), rng, 0.86)
        else:
            lead = self.fiddle(self.chorus(pass_i, rng, FIDDLE), rng)
        into = self.into(pass_i + 1)  # the next one's two bars alone
        if who == "tune" and self.ends_it:
            second = [n for n in second if n.t < self.stop() - EPS]
        elif self.who(pass_i + 1) == "guitar":
            second = [n for n in second if n.t < self.stop() - EPS] + self.guitar(into, rng, 0.86)
        else:
            lead = [n for n in lead if n.t < self.stop() - EPS] + self.fiddle(into, rng)
        if pass_i == 0:
            second += self.guitar(self.before(), rng, 0.8)
        return sorted(lead, key=lambda n: n.t), sorted(second, key=lambda n: n.t)

    # The tune

    def head(self, pass_i: int, rng: random.Random) -> list[Play]:
        """The tune on the fiddle: long notes slid into and left in time to breathe, the ones after another long note pushed ahead of the
        beat; and the further from the tune, the more of them turned round."""
        far = min(1.0, (1 - self.pull) * (1 + 0.8 * (pass_i // 3)))
        notes, out = self.tune.melody, []
        for i, n in enumerate(notes):
            before, after = notes[i - 1] if i else None, notes[i + 1] if i + 1 < len(notes) else None
            t, d = n.t, n.dur
            if d >= 3 - EPS:
                if before and 1 - EPS <= before.dur < 3 and rng.random() < 0.35 + 0.6 * far:
                    t, d = t - 0.5, d + 0.5  # pushed
                    out[-1] = replace(out[-1], dur=max(0.45, out[-1].dur - 0.5))
                if after is None or after.dur < 1 - EPS:
                    d -= 1.0  # a breath before a run
                if t + d > self.stop() + 2:  # the band has stopped: it is someone else's now
                    d = max(1.5, self.stop() + 2 - t)
                out.append(Play(t, d - 0.1, n.midi, 1.0, bend=-rng.choice([1, 2]) if rng.random() < 0.7 else 0, quick=0.25))
                if d >= 6 and pass_i and rng.random() < far:  # turned round on its way
                    out[-1] = replace(out[-1], dur=3.4)
                    up = self.above(n.midi, t)
                    out += [Play(t + 4 + x, y, m, 0.74, quick=1.0, straight=z) for x, y, m, z in
                            ((0, 1 / 3, n.midi, True), (1 / 3, 1 / 3, up, True), (2 / 3, 1 / 3, n.midi, True), (1, 0.5, max(n.midi - 1, breaks.IDIOMS["Fiddle"].lo), False),
                             (1.5, d - 5.6, n.midi, False))]
            elif d >= 1 - EPS:
                out.append(Play(t, d * 0.92, n.midi, 0.92, quick=0.6))
            else:
                k = i - next((j for j in range(i, -1, -1) if notes[j].dur >= 1 - EPS), -1) - 1  # its place in its run
                leant = k % 3 == 0 if self.threes else t % 1 < EPS  # on each time round of three, or on the beat
                out.append(Play(t, d, n.midi, 1.0 if leant else 0.84, quick=1.0))
        return out

    def above(self, m: int, t: float) -> int:
        scale = self.scales[int(math.floor(t + EPS)) % len(self.scales)]
        return next(x for x in range(m + 1, m + 13) if x % 12 in scale)

    def answers(self, pass_i: int, rng: random.Random) -> list[list]:
        """The guitar under the tune: in the second bar of a note held for almost two, an answer; along with the figure that runs,
        when it comes again, a third above. A tune that has neither is answered in two beats, at the end of a note that lasts three or more."""
        out, quiet, last, heard = [], bool(pass_i % 2), None, set()
        notes, bar = self.tune.melody, self.tune.bar
        for i, n in enumerate(notes):
            second = bar * (int(n.t // bar) + 1)
            if n.dur >= 2 * bar - 1 - EPS and n.t < self.stop() - EPS:
                if not quiet:
                    fam, root = family(self.chord_at(second))
                    cell = rng.choice([c for c in CELLS[fam]["answer"] if c.text != last])
                    last = cell.text
                    base = min(range(root + 36, 90, 12), key=lambda x: abs(x + 11 - 68))
                    out += [[second + t, d, base + x, three, j == 0] for j, (t, d, x, three) in enumerate(cell.notes) if t < bar - EPS]
                quiet = not quiet and rng.random() < 0.75
        runs, i = [], 0
        while i < len(notes):
            j = i
            while j < len(notes) and notes[j].dur < 1 - EPS and (j == i or abs(notes[j - 1].end - notes[j].t) < EPS):
                j += 1
            if j - i >= 8:
                runs.append((i, j))
            i = max(j, i + 1)
        # A repeated run may return only in the stop, when the fiddle is alone.
        last_run = max((i for i, _ in runs if notes[i].t < self.stop() - EPS), default=None)
        for i, j in runs:
            part = next(p for p, (x, y) in enumerate(self.tune.part_bars()) if bar * x <= notes[i].t < bar * y)
            if part in heard or pass_i or (not out and i == last_run):
                goal, at = (notes[j].midi, notes[j].t) if j < len(notes) else (notes[0].midi, 0.0)
                third = lambda m, t: self.above(self.above(m, t), t)
                land = third(goal, at) - 12
                scale_at = lambda t: notes[i].t + 8 * ((t - notes[i].t) // 8)  # two bars at a time
                out += [[n.t, n.dur, land - 1 if x == j - 1 else third(n.midi, scale_at(n.t)) - 12, False, x == i]
                        for x, n in enumerate(notes[i:j], i)]
                if j < len(notes):
                    out.append([at, 1.0, land, False, False])
            heard.add(part)
        for n in notes if not out else ():
            at = n.end - 2
            if n.dur >= 3 - EPS and n.end < self.stop() + EPS and self.chord_at(at) == self.chord_at(n.end - 1):
                if not quiet:
                    fam, root = family(self.chord_at(at))
                    cell = rng.choice([c for c in CELLS[fam]["half"] if c.text != last])
                    last = cell.text
                    base = min(range(root + 36, 90, 12), key=lambda x: abs(x + 11 - 68))
                    out += [[at + t, d, base + x, three, j == 0] for j, (t, d, x, three) in enumerate(cell.notes)]
                quiet = not quiet and rng.random() < 0.75
        return sorted(out)

    # The solos

    def chorus(self, pass_i: int, rng: random.Random, who: tuple[int, int]) -> list[list]:
        """A chorus over the tune's chords, to where the band stops: it begins with little and climbs."""
        bars = self.tune.bars - 2
        lo, hi = who
        rise = lambda b: lo + (hi - lo) * (0.42 + 0.3 * min(1, b / bars) + 0.06 * math.sin(b))
        shapes = [rng.choice(SHAPES[min(2, 3 * 4 * i // bars)]) for i in range(math.ceil(bars / 4))]
        into = self.into(pass_i)
        line = solo(rng, self.chord_at, range(bars), shapes, who, rise, into[-1][2] if into else None, self.heard)
        return [n for n in line if n[0] < self.stop() - EPS]

    def into(self, pass_i: int) -> list[list]:
        """The two bars alone that lead into a pass."""
        if pass_i in self.intos:
            return self.intos[pass_i]
        rng = random.Random(f"{self.seed} into {pass_i}")
        lo, hi = FIDDLE if self.who(pass_i) != "guitar" else GUITAR
        bars = range(self.tune.bars - 2, self.tune.bars)
        line = solo(rng, self.chord_at, bars, ["open run"], (lo, hi), lambda b: lo + 0.55 * (hi - lo), None, self.heard)
        if self.who(pass_i) == "tune" and line:  # it ends the half step under the tune's first note
            goal = self.tune.melody[0].midi
            line[-1][2] = goal - 1 if goal > breaks.IDIOMS["Fiddle"].lo else goal + 1
            for n in line[-8:-1]:
                while n[2] - goal > 9 and n[2] - 12 >= breaks.IDIOMS["Fiddle"].lo:
                    n[2] -= 12
                while goal - n[2] > 7:
                    n[2] += 12
        self.intos[pass_i] = line
        return line

    def before(self) -> list[list]:
        """The guitar's two bars into the first time through, over the home chord."""
        rng = random.Random(f"{self.seed} before")
        home = self.chord_at(0)
        line = solo(rng, lambda t: home, range(0, 2), ["open run"], GUITAR, lambda b: 68)
        return [[t - 8, *n] for t, *n in line]

    # Their hands

    def guitar(self, line: list[list], rng: random.Random, loud: float) -> list[Play]:
        out = []
        for i, (t, d, m, three, opens) in enumerate(line):
            peak = 0 < i < len(line) - 1 and m > max(line[i - 1][2], line[i + 1][2])
            v = loud * (0.86 + 0.14 * peak + 0.1 * opens - 0.1 * (t % 1 > 0 and not three) + rng.uniform(-0.05, 0.05))
            out.append(Play(t, d * (0.98 if d < 1 else 0.9), m, min(1.0, v), late=rng.gauss(0.004, 0.004), straight=three,
                            bend=-rng.choice([1, 2]) if (opens or d >= 1.5) and rng.random() < 0.55 else 0,
                            vibrato=rng.uniform(26, 40) if d >= 1.5 else 0))
        return out

    def fiddle(self, line: list[list], rng: random.Random) -> list[Play]:
        out = []
        for i, (t, d, m, three, opens) in enumerate(line):
            peak = 0 < i < len(line) - 1 and m > max(line[i - 1][2], line[i + 1][2])
            v = 1.0 + 0.14 * peak + 0.06 * opens - 0.1 * (t % 1 > 0 and not three) + rng.uniform(-0.05, 0.05)
            out.append(Play(t, d if d < 1 else d * 0.94, m, v, late=rng.gauss(0.008, 0.005), straight=three,
                            quick=1.0 if d < 1 - EPS else 0.6 if d < 1.5 else 0.3,
                            bend=-rng.choice([1, 2]) if (opens or d >= 1.5) and rng.random() < 0.5 else 0))
        return out


# The rhythm guitar and the bass: patterns that go over any chords

def pompe(c, t: float, k: int) -> None:
    """La pompe, the pump: on 1 and 3 a stroke down that sounds for half the beat, a quick light one up just before it; on 2 and 4 a
    hard one, damped at once."""
    per = 4 // c.laid_in()
    if k % per:
        return
    where, beat = c.place_in_tune(k), 4 * c.step_s() / c.laid_in()
    b = (k // per) % c.metre()
    c.shape = shape = c.shape if c.shaped_for == c.pcs else closed_shape(tuple(c.pcs), c.shape)
    c.shaped_for = c.pcs
    dice = c.luck("level", "pompe")
    t += dice.uniform(-0.004, 0.004)
    level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords") * dice.uniform(0.9, 1.06)
    if c.band and c.band.silent(*where):
        return
    c.written = per
    if isinstance(c.band, HotClub) and where[1] >= 0 and abs(where[1] - c.band.stop()) < EPS:  # the last one before they stop
        strum(c, t, shape, [1.0, 1.0, 1.0, 0.95], 0.004, 0.16, level * 1.15)
    elif b % 2 == 0 and not (c.metre() % 2 and b == c.metre() - 1):
        if beat > 0.2:
            strum(c, t - min(0.06, 0.2 * beat), shape[1:], [0.3, 0.36, 0.42], 0.004, 0.045, level, up=True)
        strum(c, t, shape, [0.95, 0.78, 0.66, 0.58], 0.005, dice.uniform(0.5, 0.6) * beat, level)
        if b and where[1] % 32 >= 28 and c.metre() == 4:  # into the next eight bars: one more on the way up
            strum(c, t + beat / 2 + c.swung(1 if per == 2 else 2), shape[1:], [0.6, 0.7, 0.75], 0.005, 0.3 * beat, level, up=True)
    else:
        strum(c, t, shape, [0.72, 0.95, 1.0, 0.98], 0.0035, min(0.1, 0.34 * beat), level * 1.12)
    c.emit(t, "stab", v=0.9 if b % 2 else 0.65)


def swing_bass(c, k0: int, root: int) -> None:
    """In two under the tune, root and fifth, with a quarter into each new chord; under the solos it walks in four."""
    laid, per = c.laid_in(), 4 // c.laid_in()
    n = c.metre()
    rng = random.Random(f"{c.bass_seed} {c.bar}")
    where, own = c.place_in_tune(0), isinstance(c.band, HotClub)
    if own and where[1] < -4 * laid - EPS:  # the guitar begins alone
        return
    lo, hi = 28, 47
    near = lambda pc, ref: min((x for x in range(lo, hi + 1) if x % 12 == pc % 12), key=lambda x: (abs(x - ref), x))
    chord = lambda k: c.chord_in_bar(k) if k < c.steps_in_bar() else None
    last = c.bass_last if c.bass_last is not None else 36
    for bar in range(laid):
        top = bar * n * per
        now = chord(top)
        half = chord(top + 2 * per) if n == 4 else now
        coming = chord(top + n * per) or c.next_bar_chord() or now
        pass_i, t = where[0], where[1] + bar * n
        if c.band and c.band.silent(pass_i, t):
            break
        first = near(now[0], last if abs(last - 38) < 9 else 38)
        fifth = near(now[2] if len(now) > 2 else now[0] + 7, first - 3)
        goal = near(coming[0], first)
        lead = goal + rng.choice([-1, 1, -1]) if goal != first else near(now[0] + 7, goal)
        stop = own and t >= 0 and abs(t - c.band.stop()) < EPS
        walks = own and c.band.who(pass_i) != "tune" and t >= 32 and t >= 0
        if stop:
            line = [(0, first, 1.0, 1.0)]
        elif walks and n == 4:
            up = goal >= first
            tones = sorted({x for x in range(lo, hi + 1) if x % 12 in {p % 12 for p in now}})
            on = [x for x in tones if (x > first) == up and x != first] or [x for x in tones if x != first]
            on = sorted(on, key=lambda x: abs(x - first))
            third = near(half[0], first) if half != now else on[min(1, len(on) - 1)]
            line = [(0, first, 0.95, 1.0), (1, on[0], 0.95, 0.78), (2, third, 0.95, 0.9), (3, lead, 0.95, 0.8)]
        elif n == 4:
            line = [(0, first, 1.7, 1.0), (2, near(half[0], first) if half != now else fifth, 1.7, 0.86)]
            if coming[0] % 12 != half[0] % 12 or rng.random() < 0.18:
                line = [line[0], (2, line[1][1], 0.95, 0.86), (3, lead, 0.95, 0.76)]
        else:
            line = [(0, first, 1.8, 1.0)]
        for beat, note, beats, v in line:
            k = top + beat * per
            if k >= k0:
                c.bass_plan[k] = (note, beats * per, v)
        last = line[-1][1]
    c.bass_last = last


PRESET = ("The tune in two", "Gypsy jazz", "Hot club", {})
add(Genre(NAME, "a fiddle, two guitars and a bass, swinging", arrange, HotClub, PRESET))
