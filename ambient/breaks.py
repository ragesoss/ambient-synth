"""The Tune line: a tune's melody, played as a bluegrass player takes a break on it.

A tune's melody (ambient/tunes.py) is something to vary, decorate and play with. How far is the control `pull`: 1 is
the tune as written, 0 the free line over the chords (ambient/melody.py), and the interesting parts are between.

The phrase. Four of the tune's bars, within a part (a part's remainder joined to its last phrase). Its arrival is the
longest note in its last bar, where the phrase lands; the notes up to two beats before it are its approach, those after
it lead into the next phrase. A phrase that plays an earlier one again is a repeat.

What a player keeps, at a departure d = 1 - pull: the notes on the strong beats (1 and 3 of four, 1 of three) up to
d 0.3, then fewer; a phrase's first note up to d 0.7; every arrival and its approach. What they play with, each move
landing back on the tune by the phrase's end (`BreakParams` says how likely each is):

- a held note filled in eighths: the chord's notes, a run by step, a neighbour and back, or a roll in triplets;
- a passing note changed for another between its neighbours, or a strong one for another of its chord's;
- a strong note pushed an eighth early, tied over the beat;
- half a phrase moved an octave, back for the arrival;
- a lick at a cadence: the G run's shape on a held home note, or a run of three eighths into an arrival;
- a repeat departing further, and each pass after the first a little more;
- past d 0.55, whole bars taken from the free line.

Decoration is chosen here and played by the instrument (`Idiom`): a slide into the note, a hammer-on, a pull-off, a
double stop, a triplet; and the instrument's range, the whole tune an octave up where it lies too low (`Tune.moved`).

The density: the break's notes against the tune's own, apart from its pull. Below 1 a phrase is held to that share of
the tune's notes, simplified as a player simplifies: its first note, its arrival, the strong beats and the chord changes
kept, runs and passing notes dropped first. Above 1 its held notes are filled until it has that share.
"""

import math
import random
from dataclasses import dataclass, replace

EPS = 1e-6
DECORATED = ("tune", "passing", "substitute", "octave", "anticipate")  # notes a decoration may go on


@dataclass(frozen=True)
class Note:
    """A note of a line, in the tune's beats from bar 1's downbeat."""
    t: float
    dur: float
    midi: int
    how: str = "pick"  # pick; slide-in (picked `bend` semitones below and slid up); slide, hammer, pull (LEGATO:
    # sounded from the note before, with no pick); double (a double stop's added note)
    bend: int = 0
    by: str = "tune"  # the tune's own note, or the move that made it

    @property
    def end(self) -> float:
        return self.t + self.dur


@dataclass(frozen=True)
class FreeSpan:
    """A stretch of a phrase (whole bars of the synth) taken from the free line."""
    t0: float
    t1: float


@dataclass(frozen=True)
class Idiom:
    """What an instrument does with a note: its range, and the ornaments it plays."""
    lo: int
    hi: int
    slide_in: tuple[int, ...] = (1, 2)  # semitones a note is slid into from
    open_strings: tuple[int, ...] = ()
    open_only: bool = False  # hammers on only from an open string and pulls off only to one: a slide's bar does neither
    roll: bool = False  # a held note may be filled with a roll: three of the chord's notes, in triplets
    weights: tuple[tuple[str, float], ...] = (("slide-in", 3), ("hammer", 2), ("pull", 1), ("double", 2), ("triplet", 1))


DOUBLE = (3, 4, 8, 9)  # semitones under a note a double stop may add
LEGATO = {"slide": (-5, 5), "hammer": (1, 4), "pull": (-4, -1)}  # how far from the note before each is played
_GUITAR = Idiom(40, 79, weights=(("slide-in", 2), ("hammer", 3), ("pull", 2), ("double", 1), ("triplet", 1)))
IDIOMS = {  # by the melody's voice
    "Dobro": Idiom(43, 77, (1, 2, 3), (43, 47, 50, 55, 59, 62), True, True,
                   (("slide-in", 3), ("hammer", 2), ("pull", 1), ("double", 2), ("triplet", 1.5))),
    "Fiddle": Idiom(55, 88, weights=(("slide-in", 3), ("hammer", 2), ("pull", 2), ("double", 2), ("triplet", 2))),
    "Mandolin": Idiom(55, 88, (1,), weights=(("slide-in", 1), ("hammer", 2), ("pull", 2), ("double", 2), ("triplet", 2))),
    "Banjo": Idiom(50, 81, roll=True, weights=(("slide-in", 2), ("hammer", 3), ("pull", 3), ("double", 1), ("triplet", 1))),
    "Guitar": _GUITAR, "Acoustic guitar": _GUITAR, "Nylon guitar": _GUITAR,
}
ANY = Idiom(55, 88)  # every other voice


def strong_beats(bar: int) -> tuple[int, ...]:
    """The strong beats of the tune's bar: 1 and 3 of four, 1 of three."""
    return (0, 2) if bar == 4 else (0,)


def strong(t: float, bar: int) -> bool:
    b = t % bar
    return abs(b - bar) < EPS or any(abs(b - x) < EPS for x in strong_beats(bar))


def accent(n: Note, bar: int) -> float:
    """The metre's weight on a note; one sounded without a pick, or a double stop's added note, softer."""
    b = n.t % bar
    if abs(b) < EPS:
        v = 1.0
    elif any(abs(b - x) < EPS for x in strong_beats(bar)):
        v = 0.88
    elif abs(b - round(b)) < EPS:
        v = 0.78
    else:
        v = 0.9 if n.dur >= 1 - EPS else 0.68
    return v * (0.75 if n.how in LEGATO else 0.8 if n.how == "double" else 1.0)


def picked(n: Note) -> str:
    """How a note is played once it is no longer the tune's: it cannot be sounded from the note before."""
    return "pick" if n.how in LEGATO else n.how


def bell(d: float) -> float:
    """1 in the middle of the control, 0 at either end."""
    return 4 * d * (1 - d)


@dataclass
class Tune:
    """One pass of a tune's melody, in its beats from bar 1 (a pickup into bar 1 is in the last bar, leading into the
    next pass): its home note (a pitch class), its bars, the beats in each, and the bars of each part."""
    key: int
    bars: int
    bar: int
    parts: tuple[int, ...]
    notes: list[Note]
    phrase_bars: int = 4

    @property
    def beats(self) -> int:
        return self.bars * self.bar

    @property
    def melody(self) -> list[Note]:
        """Its notes without the double stops' added ones."""
        return [n for n in self.notes if n.how != "double"]

    def range(self) -> tuple[int, int]:
        ms = [n.midi for n in self.melody]
        return min(ms), max(ms)

    def moved(self, semitones: int, idiom: Idiom) -> "Tune":
        """The tune that many semitones away, and as many octaves more as put the most of its notes in the
        instrument's range (the fewest octaves that do)."""
        def missed(octaves: int) -> tuple[int, int]:
            by = semitones + 12 * octaves
            return sum(not idiom.lo <= n.midi + by <= idiom.hi for n in self.melody), abs(octaves)
        by = semitones + 12 * min((0, 1, -1, 2, -2), key=missed)
        return replace(self, key=(self.key + semitones) % 12, notes=[replace(n, midi=n.midi + by) for n in self.notes])

    def phrases(self) -> list[tuple[int, int]]:
        """Bars [start, end) of each phrase."""
        out, b0 = [], 0
        for size in self.parts:
            n = max(1, size // self.phrase_bars)
            ph = [(b0 + i * self.phrase_bars, b0 + (i + 1) * self.phrase_bars) for i in range(n)]
            ph[-1] = (ph[-1][0], b0 + size)
            out += ph
            b0 += size
        return out

    def phrase_of(self, t: float) -> int:
        for j, (b0, b1) in enumerate(self.phrases()):
            if b0 * self.bar - EPS <= t < b1 * self.bar - EPS:
                return j
        return len(self.phrases()) - 1

    def within(self, b0: int, b1: int, notes: list[Note] | None = None) -> list[Note]:
        """The melody's notes starting in these bars, or those of `notes`."""
        return [n for n in (self.melody if notes is None else notes) if b0 * self.bar - EPS <= n.t < b1 * self.bar - EPS]

    def arrival(self, j: int) -> Note:
        """The phrase's arrival: the longest note starting in its last bar (the later of two as long)."""
        b0, b1 = self.phrases()[j]
        last = self.within(b1 - 1, b1) or self.within(b0, b1)[-1:]
        return max(reversed(last), key=lambda n: n.dur)

    def part_bars(self) -> list[tuple[int, int]]:
        """Bars [start, end) of each part."""
        return [(sum(self.parts[:i]), sum(self.parts[:i + 1])) for i in range(len(self.parts))]

    def _shape(self, b0: int, b1: int) -> set:
        return {(round(n.t - b0 * self.bar, 3), n.midi) for n in self.within(b0, b1)}

    def again(self, stretches: list[tuple[int, int]], j: int) -> int | None:
        """The earlier of these stretches of bars that the j-th plays again (three quarters of its notes at the same
        place and pitch)."""
        mine = self._shape(*stretches[j])
        for i in range(j):
            if stretches[i][1] - stretches[i][0] != stretches[j][1] - stretches[j][0]:
                continue
            other = self._shape(*stretches[i])
            if mine and len(mine & other) >= 0.75 * max(len(mine), len(other)):
                return i
        return None

    def repeats(self, j: int) -> int | None:
        """The earlier phrase this one plays again."""
        return self.again(self.phrases(), j)


def arpeggio_step(last: int, tones, direction: int) -> tuple[int, int]:
    """From `last`, the nearest of the chord's tones the way the line is going, turning where none is left that way;
    and the way it then goes."""
    c = sorted(set(tones))
    ahead = [x for x in c if (x - last) * direction > 0]
    if not ahead:
        direction = -direction
        ahead = [x for x in c if (x - last) * direction > 0]
    return (min(ahead, key=lambda x: abs(x - last)) if ahead else last), direction


@dataclass(frozen=True)
class BreakParams:
    """How likely each move is at a departure d (1 - the pull): a chance each time it could be made."""
    keep_from: float = 0.3  # every strong note the tune's up to this departure; past it fewer ...
    keep_floor: float = 0.2  # ... down to this share at d 1
    free_from: float = 0.55  # a bar from the free line past this departure
    anticipate: float = 0.25  # a strong note pushed an eighth early: this x d
    fill: float = 0.7  # a held note filled: this x d ** 0.7 (half as often an arrival)
    passing: float = 0.55  # a weak note changed: this x d (0.3 as often one leading into the next phrase)
    octave: float = 0.25  # half a phrase an octave away: this x bell(d) x min(1, 2 d) ...
    octave_answer: float = 0.15  # ... and this more on a repeat
    decorate: float = 0.18  # a note decorated: this x min(1, 2.5 d) x (1 - 0.6 d)
    lick: float = 0.6  # a run on a held arrival at the home note: this x bell(d)
    approach: float = 0.3  # a run into an arrival: this x bell(d)
    answer: float = 0.2  # a repeat's departure: up by this x bell(d)
    passes: float = 0.1  # each pass after the first: the departure up by this x bell(d), three passes at most
    density_ease: float = 0.25  # how far from 1 the density goes before a phrase is held to it whole


PARAMS = BreakParams()


def density_of(x: float) -> float:
    """The Note density control (0 to 1) as a share of the tune's notes: a quarter of them, at 0.5 the tune's own, at
    1 twice them."""
    x = max(0.0, min(1.0, float(x)))
    return round(0.25 + 1.5 * x if x <= 0.5 else 2 * x, 6)


class Break:
    """A break on a tune, planned a phrase at a time (`phrase`) and played a bar of the synth at a time into its grid
    (`plan_bar`, `at`). Where it takes the free line, it plays the melodist's bars.

    `chords` and `scales`: a beat each over one pass, the chord sounding (pitch classes, root first) and the scale
    under it. `k`: the tune's bars to one of the synth's (2: laid in two). `seed`: the break's own dice, so the band
    under it is the same whatever it plays. `density`: its notes against the tune's (1: as its pull makes it)."""

    def __init__(self, tune: Tune, chords: list[tuple[int, ...]], scales: list[frozenset], pull: float, seed=None,
                 k: int = 1, idiom: Idiom = ANY, density: float = 1.0):
        self.tune, self.chords, self.scales, self.k = tune, chords, scales, k
        self.pull, self.density, self.idiom = pull, density, idiom
        self.rng = random.Random(seed)
        self.dense_seed = seed if seed is not None else random.SystemRandom().getrandbits(32)
        self.first_pass = 0  # passes before it are not counted as later passes
        lo, hi = tune.range()
        self.lo, self.hi = max(idiom.lo, lo - 3), min(idiom.hi, hi + 5)
        self.onsets = {round(n.t, 3) for n in tune.notes}
        self.reset()

    def reset(self) -> None:
        self.done: dict[tuple[int, int], list] = {}  # (pass, phrase) -> its plan as varied
        self.played: dict[tuple[int, int], list] = {}  # ... and as played, at the density
        self.plan: dict[int, list] = {}  # the synth's sixteenth -> [(MIDI, length, velocity, offset, how, the Note)]

    def dense(self) -> bool:
        """The density moved from 1."""
        return abs(self.density - 1.0) > 1e-9

    # Harmony

    def chord_at(self, t: float) -> tuple[int, ...]:
        return self.chords[int(math.floor(t + EPS)) % len(self.chords)]

    def _in_scale(self, m: int, t: float) -> bool:
        return m % 12 in self.scales[int(math.floor(t + EPS)) % len(self.scales)]

    def _step(self, m: int, t: float, d: int) -> int:
        """The next note of the scale from m, up (d 1) or down (-1)."""
        x = m + d
        while not self._in_scale(x, t):
            x += d
        return x

    def _tones_near(self, m: int, t: float, span: int) -> list[int]:
        c = set(self.chord_at(t))
        return [x for x in range(m - span, m + span + 1) if x % 12 in c and self.lo <= x <= self.hi]

    # Planning a phrase

    def departure(self, pass_i: int, j: int) -> float:
        d = 1.0 - self.pull
        if d <= EPS or d >= 1 - EPS:
            return max(0.0, min(1.0, d))
        b = bell(d)
        d += PARAMS.passes * b * min(3, max(0, pass_i - self.first_pass))
        if self.tune.repeats(j) is not None:
            d += PARAMS.answer * b
        return min(d, 0.97)

    def phrase(self, pass_i: int, j: int) -> list:
        """Phrase j's notes on pass `pass_i` as played (beats from the pass's start), and the free stretches in it."""
        key = (pass_i, j)
        if key not in self.played:
            for old in [x for x in self.played if x[0] < pass_i - 1]:  # a pass long gone
                del self.played[old]
            for old in [x for x in self.done if x[0] < pass_i - 1]:
                del self.done[old]
            plan = self.varied(pass_i, j)
            if self.dense() and EPS < self.departure(pass_i, j) < 1 - EPS:
                plan = self._dense(plan, pass_i, j)
            self.played[key] = plan
        return self.played[key]

    def varied(self, pass_i: int, j: int) -> list:
        """Phrase j on pass `pass_i` as its pull varies it."""
        key = (pass_i, j)
        if key not in self.done:
            b0, b1 = self.tune.phrases()[j]
            t0, t1 = b0 * self.tune.bar, b1 * self.tune.bar
            notes = self.written(j)
            d = self.departure(pass_i, j)
            if d <= EPS:
                plan = notes
            elif d >= 1 - EPS:
                plan = [FreeSpan(t0, t1)]
            else:
                rep = self.tune.repeats(j)
                before = self.done.get((pass_i, j - 1) if j else (pass_i - 1, len(self.tune.phrases()) - 1)) or []
                last = [x for x in before if isinstance(x, Note) and x.how != "double"]
                prev_last = last[-1].midi if last and not isinstance(before[-1], FreeSpan) else None
                plan = self._vary(notes, j, d, t0, t1, self.done.get((pass_i, rep)) if rep is not None else None,
                                  prev_last)
            self.done[key] = plan
        return self.done[key]

    def written(self, j: int) -> list[Note]:
        """Phrase j as the tune has it, in the instrument's range."""
        return [self._fit(n) for n in self.tune.within(*self.tune.phrases()[j], self.tune.notes)]

    def alone(self, pass_i: int, j: int, seed) -> None:
        """Phrase j on pass `pass_i` comes next, by itself: its own dice, and those it answers or follows as written."""
        self.reset()
        self.rng, self.dense_seed, self.first_pass = random.Random(seed), seed, 0
        for before in ((pass_i, j - 1) if j else (pass_i - 1, len(self.tune.phrases()) - 1), (pass_i, self.tune.repeats(j))):
            if before[0] >= 0 and before[1] is not None:
                self.done[before] = self.written(before[1])

    def _fit(self, n: Note) -> Note:
        """A note in the instrument's range, an octave at a time."""
        m = n.midi
        while m < self.idiom.lo:
            m += 12
        while m > self.idiom.hi:
            m -= 12
        return n if m == n.midi else replace(n, midi=m)

    def _bar_of(self, t: float) -> int:
        """The synth's bar a time falls in."""
        return int(math.floor((t + EPS) / (self.tune.bar * self.k)))

    def _vary(self, notes: list[Note], j: int, d: float, t0: float, t1: float, earlier: list | None,
              prev_last: int | None) -> list:
        p, rng, tune, bar = PARAMS, self.rng, self.tune, self.tune.bar
        b = bell(d)
        mel = [n for n in notes if n.how != "double"]
        arr = self._fit(tune.arrival(j))
        approach = [n for n in mel if arr.t - 2 - EPS <= n.t < arr.t - EPS][-2:]
        after = [n for n in mel if n.t > arr.t + EPS]
        guard = {arr, *approach}
        head = [n for n in mel if abs(n.t - t0) < EPS]  # the phrase's first note, on its downbeat

        # whole bars of the synth's from the free line (never the one the phrase lands in)
        free, span = set(), bar * self.k
        if d > p.free_from:
            pf = ((d - p.free_from) / (1 - p.free_from)) ** 1.5
            land = {self._bar_of(n.t) for n in [arr, *approach]}
            for a in range(self._bar_of(t0), self._bar_of(t1 - EPS) + 1):
                if a not in land and rng.random() < pf:
                    free.add(a)
        if free:  # the tune's notes there left out, and none ringing into them
            mel = [n for n in mel if self._bar_of(n.t) not in free]
            starts = sorted(a * span for a in free)
            mel = [replace(n, dur=min(n.dur, min([s for s in starts if s > n.t + EPS], default=n.end) - n.t))
                   for n in mel]

        # a strong note substituted by another tone of its chord
        keep = 1.0 if d <= p.keep_from else \
            1 - (1 - p.keep_floor) * ((d - p.keep_from) / (1 - p.keep_from)) ** 1.5
        out = []
        for n in mel:
            if strong(n.t, bar) and n not in guard and (n not in head or d > 0.7) and rng.random() > keep:
                c = [x for x in self._tones_near(n.midi, n.t, 5) if x % 12 != n.midi % 12]
                if c:
                    w = [1 / (1 + abs(x - n.midi)) for x in c]
                    n = replace(n, midi=rng.choices(c, w)[0], how=picked(n), by="substitute")
            out.append(n)
        mel = out

        # a strong note pushed an eighth early, tied over the beat
        out = []
        for n in mel:
            if (strong(n.t, bar) and out and n.t - 0.5 >= t0 - EPS and (n != arr or d >= 0.4)
                    and rng.random() < p.anticipate * d):
                prev, at = out[-1], n.t - 0.5
                if prev.t >= at - EPS:
                    if prev in guard:
                        out.append(n)
                        continue
                    out.pop()
                else:
                    out[-1] = replace(prev, dur=min(prev.dur, at - prev.t))
                pushed = replace(n, t=at, dur=n.dur + 0.5, how=picked(n), by="anticipate")
                if n == arr:
                    arr = pushed
                guard = {arr, *approach}
                out.append(pushed)
            else:
                out.append(n)
        mel = out

        # a held note filled, arriving at the next note by step
        out = []
        for i, n in enumerate(mel):
            nxt = mel[i + 1].midi if i + 1 < len(mel) else self._next_tune_note(t1)
            chance = p.fill * d ** 0.7 * (0.5 if n == arr else 1.0)
            if n.dur >= 1 - EPS and n.by != "anticipate" and rng.random() < chance:
                filled = self._fill(n, nxt, rng)
                if n in guard:  # its attack, the fill's first note, stays as kept as it was
                    guard = (guard - {n}) | {filled[0]}
                    if n == arr:
                        arr = filled[0]
                out += filled
            else:
                out.append(n)
        mel = out

        # a weak note changed
        out = []
        for i, n in enumerate(mel):
            chance = p.passing * d * (0.3 if n in after else 1.0)
            if not strong(n.t, bar) and n.by == "tune" and n not in guard and rng.random() < chance:
                nxt = mel[i + 1].midi if i + 1 < len(mel) else self._next_tune_note(t1)
                nxt_strong = strong(mel[i + 1].t, bar) if i + 1 < len(mel) else True
                m = self._passing(out[-1].midi if out else None, n, nxt, nxt_strong)
                if m is not None:
                    n = replace(n, midi=m, how=picked(n), by="passing")
            out.append(n)
        mel = out

        # half the phrase an octave away, back for the arrival
        if rng.random() < (p.octave + (p.octave_answer if earlier is not None else 0.0)) * b * min(1.0, 2 * d):
            half = t0 + (t1 - t0) / 2
            part = [n for n in mel if n.t < half - EPS and n not in guard]
            if part:
                lo, hi = tune.range()
                ups = all(n.midi + 12 <= min(self.idiom.hi, hi + 7) for n in part)
                downs = all(n.midi - 12 >= max(self.idiom.lo, lo - 2) for n in part)
                ways = [x for x, ok in ((12, ups), (-12, downs)) if ok]
                if prev_last is not None and part[0].t < t0 + 1 - EPS:  # into it from the phrase before: no wider
                    gap = abs(part[0].midi - prev_last)  # than a sixth, or than the tune's own leap there
                    ways = [x for x in ways if abs(part[0].midi + x - prev_last) <= max(9, gap)]
                if earlier is not None and ways:  # an answer: as far from the earlier phrase's register as it can
                    e0 = min(x.t if isinstance(x, Note) else x.t0 for x in earlier)
                    then = [x.midi for x in earlier if isinstance(x, Note) and x.how != "double"
                            and x.t < e0 + (half - t0) - EPS]
                    if then:
                        mine, before = sum(n.midi for n in part) / len(part), sum(then) / len(then)
                        ways = sorted(ways + [0], key=lambda x: -abs(mine + x - before))[:1]
                if ways and ways != [0]:
                    x, moved = rng.choice(ways), set(part)
                    mel = [replace(n, midi=n.midi + x, by="octave") if n in moved else n for n in mel]

        # a lick at the cadence: a run on a held home note, or a run into the arrival
        room = min([n.t for n in mel if n.t > arr.t + EPS], default=t1) - arr.t
        chord = self.chord_at(arr.t)
        home = arr.midi % 12 == tune.key and chord[0] == tune.key
        major = (tune.key + 3) % 12 not in chord  # the run hammers the minor third to the major
        if home and room >= 2 - EPS and bar == 4 and rng.random() < p.lick * b:
            run = self._run(arr, room) if major else []
            if run:
                mel = [n for n in mel if not (arr.t - EPS <= n.t < arr.t + room - EPS)] + run
                arr = run[-1]
        elif arr.t - t0 >= 2 - EPS and rng.random() < p.approach * b:
            before = [n for n in mel if n.t < arr.t - 1.5 - EPS]
            run = self._approach(arr, before[-1].midi if before else None)
            if run:
                start = run[0].t
                mel = [replace(n, dur=min(n.dur, start - n.t)) if n.t < start - EPS else n
                       for n in mel if not (start - EPS <= n.t < arr.t - EPS)] + run
        mel.sort(key=lambda n: n.t)

        # decoration, as the instrument plays it
        pd = p.decorate * min(1.0, 2.5 * d) * (1 - 0.6 * d)
        out, i = [], 0
        while i < len(mel):
            n = mel[i]
            led = out and out[-1].by in ("approach", "lick")
            if n.how == "pick" and n.dur >= 0.5 - EPS and n.by in DECORATED and not led and rng.random() < pd:
                orn = self._ornament(n, mel[i + 1] if i + 1 < len(mel) else None, out[-1] if out else None)
                if orn is not None:
                    out += orn[0]
                    i += 2 if orn[1] else 1
                    continue
            out.append(n)
            i += 1
        # the tune's double stops, where their note stayed
        kept = {(round(n.t, 4), n.midi) for n in out if n.by == "tune"}
        tops = {round(n.t, 4): n.midi for n in notes if n.how != "double"}
        out += [n for n in notes if n.how == "double" and (round(n.t, 4), tops.get(round(n.t, 4))) in kept]
        plan = self._clean(out) + [FreeSpan(a * span, (a + 1) * span) for a in sorted(free)]
        return sorted(plan, key=lambda x: x.t if isinstance(x, Note) else x.t0)

    def _next_tune_note(self, t: float) -> int:
        """The tune's next note from a time on, round to its first."""
        melody = self.tune.melody
        return next((n.midi for n in melody if n.t >= t - EPS), melody[0].midi)

    def _passing(self, prev: int | None, n: Note, nxt: int, nxt_strong: bool) -> int | None:
        """Another weak note between its neighbours: a note of the scale within a fourth of it (or the half step under
        a strong next note), the likelier the more it is a chord tone, a step into the next note, a step from the one
        before; never the note before again, nor a leap of more than a fourth either side."""
        t, chord = n.t, set(self.chord_at(n.t))
        cands = [m for m in range(n.midi - 5, n.midi + 6) if self._in_scale(m, t)]
        if nxt_strong:
            cands.append(nxt - 1)
        weights = {}
        for m in set(cands):
            if m in (n.midi, prev, nxt) or not self.lo <= m <= self.hi:
                continue
            if (prev is not None and abs(m - prev) > 5) or abs(m - nxt) > 5:
                continue
            w = 1.0 + 1.5 * (m % 12 in chord) + 1.5 * (abs(m - nxt) <= 2)
            w += 0.5 * (prev is not None and abs(m - prev) <= 2)
            weights[m] = w if self._in_scale(m, t) else 1.0  # the chromatic step into a strong note
        if not weights:
            return None
        ms = sorted(weights)
        return self.rng.choices(ms, [weights[m] for m in ms])[0]

    def _fill(self, n: Note, nxt: int, rng: random.Random) -> list[Note]:
        """A held note as eighths (or a roll's triplets): its own pitch first, the rest moving on to the next."""
        kinds = [("arpeggio", 3), ("run", 3), ("neighbour", 2)]
        if self.idiom.roll and self.tune.bar == 4:
            kinds.append(("roll", 2))
        kind = rng.choices([k for k, _ in kinds], [w for _, w in kinds])[0]
        step, count = (1 / 3, int(round(n.dur * 3))) if kind == "roll" else (0.5, int(round(n.dur / 0.5)))
        if count < 2:
            return [n]
        ps = [n.midi]
        direction = 1 if nxt > n.midi else -1 if nxt < n.midi else rng.choice([1, -1])
        cell = None
        if kind == "roll":  # the held note and the chord's next two over it (or under), round again
            c = sorted(set(self._tones_near(n.midi, n.t, 9)))
            up = [x for x in c if x > n.midi][:2]
            down = [x for x in c if x < n.midi][-2:][::-1]
            pick = up if len(up) == 2 and (direction > 0 or len(down) < 2) else down
            cell = [n.midi] + pick if len(pick) == 2 else None
            if cell is None:
                kind = "arpeggio"
        for i in range(1, count):
            t, last = n.t + i * step, ps[-1]
            if cell is not None:
                m = cell[i % 3]
            elif kind == "arpeggio":
                m, direction = arpeggio_step(last, self._tones_near(last, t, 9), direction)
            elif kind == "run":  # by step toward the next note, turning back a step past it (or the register)
                m = self._step(last, t, direction)
                past = m >= max(nxt, n.midi) + 3 if direction > 0 else m <= min(nxt, n.midi) - 3
                if past or not self.lo <= m <= self.hi:
                    direction = -direction
                    m = self._step(last, t, direction)
            else:  # a neighbour and back, above then below
                m = n.midi if i % 2 == 0 else self._step(n.midi, t, 1 if (i // 2) % 2 == 0 else -1)
            ps.append(max(self.lo, min(self.hi, m)))
        if abs(ps[-1] - nxt) > 2 and count > 2:  # into the next note by step
            t, side = n.t + (count - 1) * step, 1 if ps[-2] > nxt else -1
            m = self._step(nxt, t, side)
            if m == ps[-2]:
                m = self._step(nxt, t, -side)
            if self.lo <= m <= self.hi and m != ps[-2]:
                ps[-1] = m
        return [replace(n, dur=step)] + [Note(n.t + i * step, step if i < count - 1 else n.end - (n.t + i * step), m,
                                              by="fill") for i, m in enumerate(ps) if i]

    def _run(self, arr: Note, room: float) -> list[Note]:
        """A lick on a held arrival at the home note: the G run's shape, or its short form."""
        if room >= 3 - EPS and arr.midi + 9 <= self.idiom.hi:
            shape = [(0, 0, 0.5, "pick"), (0.5, 3, 0.25, "pick"), (0.75, 4, 0.25, "hammer"), (1.0, 7, 0.5, "pick"),
                     (1.5, 9, 0.5, "pick"), (2.0, 7, 0.5, "pick"), (2.5, 4, 0.5, "pick"), (3.0, 0, room - 3, "pick")]
        elif arr.midi + 4 <= self.idiom.hi:
            shape = [(0, 0, 0.5, "pick"), (0.5, 3, 0.25, "pick"), (0.75, 4, 0.25, "hammer"), (1.0, 2, 0.5, "pick"),
                     (1.5, 0, room - 1.5, "pick")]
        else:
            return []
        out = [Note(arr.t + o, d, arr.midi + x, how, 0, "lick") for o, x, d, how in shape if d > EPS]
        return [replace(out[0], how=arr.how, bend=arr.bend), *out[1:]]  # begun as the tune's own note there is

    def _approach(self, arr: Note, prev: int | None) -> list[Note]:
        """Three eighths into an arrival, from the side the note before it is on: by the scale, or from below by half
        steps."""
        rng, a = self.rng, arr.midi
        if prev is not None and prev > a + 2:
            kind = "above"
        elif prev is not None and prev < a - 2:
            kind = rng.choice(["below", "chromatic"])
        else:
            kind = rng.choice(["above", "below", "chromatic"])
        if kind == "chromatic":
            ps = [a - 3, a - 2, a - 1]
        else:
            ps, m = [], a
            for _ in range(3):
                m = self._step(m, arr.t - 0.5, 1 if kind == "above" else -1)
                ps.insert(0, m)
        if not all(self.lo <= m <= self.hi for m in ps):
            return []
        return [Note(arr.t - 1.5 + 0.5 * i, 0.5, m, by="approach") for i, m in enumerate(ps)]

    def _ornament(self, n: Note, nxt: Note | None, prev: Note | None):
        """A decoration of n as the instrument plays it: (its notes, whether it took the next note in too), or None."""
        rng, idm, t = self.rng, self.idiom, n.t

        def from_below() -> list[int]:
            return [m for m in range(n.midi - 3, n.midi) if m >= idm.lo and (
                m in idm.open_strings if idm.open_only else self._in_scale(m, t))]
        kinds = []
        for name, w in idm.weights:
            if name == "slide-in":
                kinds.append((name, w))
            elif name == "hammer":
                below = from_below()
                if below and n.midi - max(below) <= 2 and (prev is None or prev.midi != max(below)):
                    kinds.append((name, w))
            elif name == "pull":
                up = self._step(n.midi, t, 1)
                if (n.midi in idm.open_strings if idm.open_only else True) and up <= idm.hi and \
                        (prev is None or prev.midi != up):
                    kinds.append((name, w))
            elif name == "double" and n.dur >= 1 - EPS:
                kinds.append((name, w))
            elif (name == "triplet" and nxt is not None and abs(n.dur - 0.5) < EPS and abs(t % 1) < EPS
                  and abs(nxt.t - t - 0.5) < EPS and nxt.how == "pick"):
                kinds.append((name, w))
        kind = rng.choices([k for k, _ in kinds], [w for _, w in kinds])[0]
        if kind == "slide-in":
            return [replace(n, how="slide-in", bend=rng.choice(idm.slide_in), by="slide-in")], False
        if kind in ("hammer", "pull"):
            m = max(from_below()) if kind == "hammer" else self._step(n.midi, t, 1)
            return [Note(t, 0.25, m, by=kind), replace(n, t=t + 0.25, dur=n.dur - 0.25, how=kind, by=kind)], False
        if kind == "double":
            c = set(self.chord_at(t))
            under = [n.midi - x for x in DOUBLE if (n.midi - x) % 12 in c and n.midi - x >= idm.lo]
            if not under:
                return None
            return [replace(n, by="double stop"), Note(t, n.dur, rng.choice(under), "double", 0, "double stop")], False
        # a triplet over the beat: the note, one between, the next note
        a, b = n.midi, nxt.midi
        if abs(b - a) >= 3:
            mid = [m for m in range(min(a, b) + 1, max(a, b)) if self._in_scale(m, t)]
            m = rng.choice(mid) if mid else self._step(a, t, 1)
        else:  # a turn: a neighbour of the first away from the second (above it, the two the same)
            m = self._step(a, t, 1 if b <= a else -1)
        third = 1 / 3
        return [replace(n, dur=third, by="triplet"), Note(t + third, third, m, by="triplet"),
                replace(nxt, t=t + 2 * third, dur=nxt.end - (t + 2 * third), by="triplet")], True

    def _clean(self, mel: list[Note]) -> list[Note]:
        """In the instrument's range, sorted, no note over the next, a slide, a hammer-on or a pull-off only where it
        can be played (`LEGATO`)."""
        out = sorted((self._fit(n) for n in mel), key=lambda n: (n.t, n.how == "double"))
        main = [n for n in out if n.how != "double"]
        res, prev = [], None
        for n in out:
            if n.how == "double":
                res.append(n)
                continue
            later = [x.t for x in main if x.t > n.t + EPS]
            n = replace(n, dur=max(0.05, min(n.dur, (min(later) if later else n.end) - n.t)))
            if n.how in LEGATO and prev is not None:
                lo, hi = LEGATO[n.how]
                if n.midi == prev.midi or not lo <= n.midi - prev.midi <= hi:
                    n = replace(n, how="pick")
            res.append(n)
            prev = n
        return [n for n in res if n.dur > 0.04]

    # The density

    def target(self, own: int, have: int) -> float:
        """The notes a stretch plays at the density: `own` the tune's notes there, `have` the break's as varied. Below
        1, never more than it has; above 1, never fewer."""
        r, ease = self.density, PARAMS.density_ease
        if r < 1:
            give = max(0.0, 1 - (1 - r) / ease)  # the share of its notes over the tune's still played
            return min(float(have), r * own + give * max(0, have - own))
        return have + min(1.0, (r - 1) / ease) * max(0.0, r * own - have)

    @staticmethod
    def _count(x: float, rng: random.Random) -> int:
        """A whole number of notes for a target, rounded up or down by its fraction."""
        n = int(math.floor(x + EPS))
        return n + (1 if rng.random() < x - n - EPS else 0)

    def _dense(self, plan: list, pass_i: int, j: int) -> list:
        """A phrase as varied, at the density: simplified to the target, or its held notes filled up to it."""
        rng = random.Random(f"density {self.dense_seed} {pass_i} {j}")
        b0, b1 = self.tune.phrases()[j]
        t0, t1 = b0 * self.tune.bar, b1 * self.tune.bar
        spans = [x for x in plan if isinstance(x, FreeSpan)]
        notes = [x for x in plan if isinstance(x, Note)]
        mel = [n for n in notes if n.how != "double"]
        doubles = [n for n in notes if n.how == "double"]
        own = [n for n in self.tune.within(b0, b1) if not any(s.t0 - EPS <= n.t < s.t1 - EPS for s in spans)]
        want = self._count(self.target(len(own), len(mel)), rng)
        if want < len(mel):
            mel = self._simplify(mel, want, j, t0, rng, [x.t0 for x in spans])
        elif want > len(mel):
            mel = self._fill_to(mel, want, j, t1, {round(x.t, 4) for x in doubles}, rng)
        else:
            return plan
        tops = {round(n.t, 4) for n in mel}
        out = self._clean(mel + [x for x in doubles if round(x.t, 4) in tops])
        return sorted(out + spans, key=lambda x: x.t if isinstance(x, Note) else x.t0)

    def _weight(self, n: Note, prev: Note | None, nxt: Note | None, rng: random.Random) -> float:
        """How surely a player simplifying keeps a note: the metre's weight; more where the chord changes and where
        the tune strikes a note; less for a fill's, a run's or the free line's notes, a grace note, a repeated note, a
        passing note, a weak note out of its chord; and a little chance. A push weighs as the beat it was pushed from."""
        bar = self.tune.bar
        b = (n.t + (0.5 if n.by == "anticipate" else 0.0)) % bar

        def on(x):
            return abs(x - round(x)) < EPS
        w = (3.0 if abs(b) < EPS or abs(b - bar) < EPS else 2.5 if strong(b, bar) else
             1.5 if on(b) else 1.0 if on(2 * b) else 0.5)
        chord = set(self.chord_at(n.t))
        if prev is not None and set(self.chord_at(prev.t)) != chord:
            w += 1.0
        if round(n.t, 3) in self.onsets:
            w += 0.5
        if n.by in ("fill", "lick", "approach", "free"):
            w -= 1.0
        if n.by in ("hammer", "pull", "triplet") and n.how == "pick" and n.dur < 0.5 - EPS:
            w -= 1.5
        if prev is not None and prev.midi == n.midi:  # held instead, before any other
            w -= 2.0
        elif (not strong(n.t, bar) and prev is not None and nxt is not None and abs(n.midi - prev.midi) <= 2
              and abs(nxt.midi - n.midi) <= 2):
            w -= 0.5
        if not strong(n.t, bar) and n.midi % 12 not in chord:
            w -= 0.5
        w += 0.4 * self.pull * (n.by == "tune") + 0.4 * (1 - self.pull) * (n.midi % 12 in chord)
        return w + 0.3 * rng.random()

    def _landing(self, mel: list[Note], j: int) -> int | None:
        """Where a varied phrase lands: its note nearest the tune's arrival, within an eighth, of its pitch class."""
        arr = self._fit(self.tune.arrival(j))
        land = [i for i, n in enumerate(mel) if abs(n.t - arr.t) <= 0.5 + EPS and n.midi % 12 == arr.midi % 12]
        return min(land, key=lambda i: abs(mel[i].t - arr.t)) if land else None

    def _simplify(self, mel: list[Note], want: int, j: int, t0: float, rng: random.Random,
                  walls: list[float]) -> list[Note]:
        """The phrase with `want` notes: its first and its arrival kept, the approach likelier, the rest by weight,
        none struck again just before the next phrase's first; each note left held to the next, none into a bar of the
        free line's (`walls`)."""
        land_i = self._landing(mel, j)
        must = {i for i, n in enumerate(mel) if abs(n.t - t0) < EPS}
        if land_i is not None:
            must.add(land_i)
        at = mel[land_i].t if land_i is not None else self.tune.arrival(j).t
        score = {}
        for i, n in enumerate(mel):
            w = self._weight(n, mel[i - 1] if i else None, mel[i + 1] if i + 1 < len(mel) else None, rng)
            score[i] = w + (1.0 if at - 2 - EPS <= n.t < at - EPS else 0.0)
        t1 = self.tune.phrases()[j][1] * self.tune.bar
        line = mel + [self._fit(Note(t1, 0.0, self._next_tune_note(t1)))]  # not struck just before the next phrase's
        end = max(n.end for n in mel)
        keep = self._choose(line, want + 1, must | {len(mel)}, score)
        keep = [i for i in self._restrike(line, keep, end, walls) if i < len(mel)]
        return self._hold(mel, keep, end, must, rng, walls)

    @staticmethod
    def _stop(t: float, stop: float, walls) -> float:
        """Where a note held from t stops: at `stop`, or at a wall before it."""
        return min([stop] + [w for w in walls if t + EPS < w < stop])

    def _hold(self, line: list[Note], keep: list[int], end: float, must: set, rng: random.Random,
              walls=()) -> list[Note]:
        """The notes kept, each held to the next. A note sounded from one that is gone is picked, on its grace note's
        time if it had one. A note held well past its own length over other notes, out of its chord, moves to the
        chord's nearest: always a fill's or a run's, the tune's own as often as the pull is low."""
        out = []
        for k, i in enumerate(keep):
            n = line[i]
            if i and i - 1 not in keep and n.how in ("hammer", "pull"):
                g = line[i - 1]
                if g.by == n.by and abs(g.end - n.t) < EPS and g.dur < 0.5 - EPS:
                    n = replace(n, t=g.t, dur=n.dur + g.dur)
                n = replace(n, how="pick")
            nxt = keep[k + 1] if k + 1 < len(keep) else None
            stop = self._stop(n.t, line[nxt].t if nxt is not None else end, walls)
            over = line[i + 1:nxt if nxt is not None else len(line)]
            if (any(x.midi != n.midi for x in over) and stop - n.t > n.dur + 0.5 - EPS and i not in must
                    and n.midi % 12 not in self.chord_at(n.t) and (n.by != "tune" or rng.random() < 1 - self.pull)):
                near = {out[-1].midi if out else None, line[nxt].midi if nxt is not None else None}
                chord = set(self.chord_at(n.t))
                c = [x for x in range(n.midi - 4, n.midi + 5) if x % 12 in chord and x not in near]
                if c:
                    n = replace(n, midi=min(c, key=lambda x: (abs(x - n.midi), x)), by="held")
            out.append(replace(n, dur=max(n.dur, stop - n.t)))
        return out

    @staticmethod
    def _choose(line: list[Note], want: int, must: set, score: dict) -> list[int]:
        """The notes kept: those that must be, then the rest by score, none the same note as the one kept before or
        after it within two beats (a repeated note is held instead)."""
        keep = set(must)
        for i in sorted((i for i in range(len(line)) if i not in must), key=lambda i: -score[i]):
            if len(keep) >= want:
                break
            before = max((k for k in keep if k < i), default=None)
            after = min((k for k in keep if k > i), default=None)
            if any(k is not None and line[k].midi == line[i].midi and abs(line[k].t - line[i].t) < 2 - EPS
                   for k in (before, after)):
                continue
            keep.add(i)
        return sorted(keep)

    def _restrike(self, line: list[Note], keep: list[int], end: float, walls=()) -> list[int]:
        """The notes kept, with a note struck where one left would be held, past its own length, over a chord it is not
        in: a player simplifying still marks the changes."""
        keep = sorted(keep)
        k = 0
        while k < len(keep):
            n = line[keep[k]]
            nxt = keep[k + 1] if k + 1 < len(keep) else len(line)
            stop = self._stop(n.t, line[nxt].t if nxt < len(line) else end, walls)
            b, add = math.ceil(n.end - EPS), None
            while b < stop - EPS and add is None:
                if n.midi % 12 not in self.chord_at(b):
                    gone = [x for x in range(keep[k] + 1, nxt) if line[x].midi != n.midi and (
                        nxt >= len(line) or line[x].midi != line[nxt].midi or line[nxt].t - line[x].t >= 2 - EPS)]
                    on = [x for x in gone if line[x].t <= b + EPS]
                    add = on[-1] if on else next((x for x in gone if line[x].t > b), None)
                    if add is None:
                        break
                b += 1
            if add is not None:
                keep = sorted(keep + [add])
            else:
                k += 1
        return keep

    def _fill_to(self, mel: list[Note], want: int, j: int, t1: float, doubled: set, rng: random.Random) -> list[Note]:
        """The phrase filled to `want` notes or more where it has room: its held notes filled as the pull fills them,
        in a random order, the arrival last."""
        land_i = self._landing(mel, j)
        cands = [i for i, n in enumerate(mel) if n.dur >= 1 - EPS and n.by in DECORATED and round(n.t, 4) not in doubled]
        rng.shuffle(cands)
        cands.sort(key=lambda i: i == land_i)
        filled, have = {}, len(mel)
        for i in cands:
            if have >= want:
                break
            f = self._fill(mel[i], mel[i + 1].midi if i + 1 < len(mel) else self._next_tune_note(t1), rng)
            filled[i] = f
            have += len(f) - 1
        return [x for i, n in enumerate(mel) for x in filled.get(i, [n])]

    # Played a bar of the synth at a time

    def _thin_free(self, notes: list[list], pass_i: int, a: int, t0: float, step0: int) -> list[list]:
        """A bar of the free line ([sixteenth, MIDI, length, velocity] each, in order) at a density under 1: held to
        the target against the tune's notes in the bar, its first note kept, the rest as a phrase's."""
        if not notes or self.density >= 1:
            return notes
        rng = random.Random(f"density {self.dense_seed} free {pass_i} {a}")
        line = [Note(t0 + (x[0] - step0) * self.k / 4, x[2] * self.k / 4, x[1], by="free") for x in notes]
        want = max(1, self._count(self.target(len(self.tune.within(a * self.k, (a + 1) * self.k)), len(line)), rng))
        if want >= len(line):
            return notes
        score = {i: self._weight(n, line[i - 1] if i else None, line[i + 1] if i + 1 < len(line) else None, rng)
                 for i, n in enumerate(line)}
        end = max(n.end for n in line)
        keep = self._restrike(line, self._choose(line, want, {0}, score), end)
        held = self._hold(line, keep, end, {0}, rng)
        return [[notes[i][0], h.midi, h.dur * 4 / self.k, notes[i][3]] for i, h in zip(keep, held)]

    def plan_bar(self, pass_i: int, a: int, step0: int, free: dict[int, list]) -> None:
        """The synth's bar `a` of the chart (its sixteenths from `step0`), on pass `pass_i`: the break's notes into
        `plan`. `free`: the free line's notes for this bar ({sixteenth: [(MIDI, length, velocity, offset)]}), played
        where the break takes the free line (all of them at pull 0)."""
        span = self.tune.bar * self.k
        t0, t1 = a * span, (a + 1) * span
        if self.pull <= EPS and not self.dense():
            for st, items in free.items():
                self.plan.setdefault(st, []).extend(items)
            return
        plan = [] if self.pull <= EPS else self.phrase(pass_i, self.tune.phrase_of(t0))
        whole = self.pull <= EPS
        if whole or any(isinstance(x, FreeSpan) and x.t0 - EPS <= t0 < x.t1 - EPS for x in plan):
            notes = [[st + frac, m, length, vel] for st in sorted(free) for m, length, vel, frac in free[st]]
            if self.dense():
                notes = self._thin_free(notes, pass_i, a, t0, step0)
            if notes and not whole:
                self._bring_in(notes, plan, t1)
            for at, m, length, vel in notes:
                st = int(math.floor(at + EPS))
                self.plan.setdefault(st, []).append((m, length, vel, at - st))
            return
        for n in plan:
            if isinstance(n, Note) and t0 - EPS <= n.t < t1 - EPS:
                at = step0 + (n.t - t0) * 4 / self.k
                st = int(math.floor(at + EPS))
                how = f"slide-in:{n.bend}" if n.how == "slide-in" else n.how
                self.plan.setdefault(st, []).append((n.midi, n.dur * 4 / self.k, accent(n, self.tune.bar), at - st, how, n))

    def _bring_in(self, notes: list[list], plan: list, t1: float) -> None:
        """A bar of the free line inside a break: moved by octaves to the tune's register, and its last note turned to
        step into the tune's next."""
        lo, hi = self.tune.range()
        octaves = 12 * round(((lo + hi) / 2 - sum(x[1] for x in notes) / len(notes)) / 12)
        for x in notes:
            x[1] += octaves
            while x[1] < self.idiom.lo:
                x[1] += 12
            while x[1] > self.idiom.hi:
                x[1] -= 12
        nxt = next((x.midi for x in plan if isinstance(x, Note) and x.t >= t1 - EPS and x.how != "double"), None)
        last = notes[-1]
        if nxt is not None and abs(last[1] - nxt) > 2:
            last[1] = self._step(nxt, t1 - 0.5, 1 if last[1] > nxt else -1)

    def at(self, step: int) -> list[tuple]:
        """What to play in this sixteenth: (MIDI, length in sixteenths, velocity, offset within it[, how, the Note])."""
        return self.plan.pop(step, [])
