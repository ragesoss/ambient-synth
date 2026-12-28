"""A tune in another genre: what every genre's band shares (ambient/gypsy.py is one).

A genre takes a tune (ambient/tunes.py) and gives another: its metre, its rhythm, its register, its chart and its tempo
are the genre's; what it says is still the tune's. That tune is played by the genre's band, which knows the form as a
pattern of one bar cannot: which time through it is, who has the lead, where the melody holds a note that someone can
answer, and where everyone stops.

A band writes two lines a pass at a time, the lead (the melody part) and the second (the rhythm part, pattern "Second
line"), as notes that say how they are played (`Play`). The rest of the band are patterns like any others
(ambient/sounds.py), which ask it about the form.
"""

import math
import random
from dataclasses import dataclass, replace
from typing import NamedTuple

from . import breaks, harmony, music, samples, tunes
from .sounds import HELD, LEVEL, OFF, instr, kind, trim

EPS = 1e-6
OWN = 6  # how many values a note can have for its instrument


class Desk(NamedTuple):
    """A note's own way through the mixing desk, in place of its instrument's (the opcode Desk in orc/ambient.orc)."""
    dry: float = 1.0  # how much of it is heard as it is
    hall: float = 0.0  # how much goes to the reverb
    echo: float = 0.0  # and to the echo
    cut: float = 0.0  # the frequency under which it is cut away, Hz; 0: nowhere


def through(desk: Desk | None, *values: float) -> tuple:
    """A note's values for the engine: its instrument's, and its way through the desk after them, if it has one of its own."""
    return (*values, *[0] * (OWN - len(values)), *desk) if desk else values


class Turn(NamedTuple):
    """How a 303 plays a note, if a voice that can be told that has it (TOLD): what its knobs and its steps say."""
    opens: float  # how far its filter is open as the note begins, 0 to 1
    to: float  # and as it ends
    accent: float = 0.0  # how much it leans on it, 1 for once; more if it has just done so (ambient/acid.py, `charged`)
    held: bool = False  # it does not let go of it: the next note slides on from there, with no beginning of its own


@dataclass(frozen=True)
class Play:
    """A note of a band's line, in the tune's beats from the top of the pass, and how it is played."""
    t: float
    dur: float
    midi: int
    vel: float = 0.8  # 0 to 1
    bend: float = 0.0  # the semitones that it comes from
    quick: float = 0.0  # how much of a slow beginning is left out, 0 to 1
    vibrato: float = 0.0  # cents, on top of what its recording has
    late: float = 0.0  # s
    straight: bool = False  # one of three to a beat: the swing leaves it where it is
    desk: Desk | None = None  # its own way through the mixing desk; none: its instrument's
    over: tuple | None = None  # the chord that it belongs to, if it comes before that one does: it is tuned as that has it
    turn: Turn | None = None  # how a 303 has it

    @property
    def end(self) -> float:
        return self.t + self.dur


# From one metre to another

def in_four(tune: breaks.Tune) -> breaks.Tune:
    """A tune in three, in four: each bar's first beat is twice as long, so a long note is a beat longer and what leads out of the
    bar stays as it is. Notes that run in a figure run on with it, until the bar is full (`run_on`)."""
    if tune.bar == 4:
        return tune
    place = lambda t: 4 * (t // 3) + (2 * (t % 3) if t % 3 < 1 else t % 3 + 1)
    out = []
    for stretch, runs in stretches(tune.notes, tune.bar):
        a, b = stretch[0].t, stretch[-1].end
        if runs:
            nxt = next((n.midi for n in tune.melody if n.t >= b - EPS), tune.melody[0].midi)
            out += run_on([replace(n, t=place(a) + n.t - a) for n in stretch], place(b), nxt)
        else:
            out += [replace(n, t=place(n.t), dur=place(n.end) - place(n.t)) for n in stretch]
    return replace(tune, bar=4, notes=out)


def stretches(notes: list[breaks.Note], bar: int) -> list[tuple[list[breaks.Note], bool]]:
    """The notes in stretches: whether each is a run, of a bar or more of notes shorter than a beat with none between them."""
    out: list[tuple[list, bool]] = []
    for n in notes:
        short = n.dur < 1 - EPS
        if out and out[-1][1] == short and (not short or abs(out[-1][0][-1].end - n.t) < EPS):
            out[-1][0].append(n)
        else:
            out.append(([n], short))
    return [(s, r and s[-1].end - s[0].t >= bar - EPS) for s, r in out]


def spans(t: tunes.Tune) -> list[list]:
    """A tune's chords, each for as long as it lasts: [root above the key, whether it is minor, how many of the tune's bars]."""
    slots, out = music.preset_slots(t.scale), []
    for e in t.loop:
        item, n = harmony.chord_of(e), e["beats"] * t.k / t.metre
        root, pcs = harmony.item_slot(slots, item), harmony.build("C", slots, item, 3, True, random.Random(0))
        low = (pcs[1] - pcs[0]) % 12 == 3
        if out and out[-1][:2] == [root, low]:
            out[-1][2] += n
        else:
            out.append([root, low, n])
    return out


def figure(midis: list[int]) -> int:
    """After how many notes a run begins again (its own length, if it never does)."""
    return next((k for k in range(1, len(midis)) if all(a == b for a, b in zip(midis, midis[k:]))), len(midis))


def run_on(run: list[breaks.Note], end: float, nxt: int) -> list[breaks.Note]:
    """A run going on with its figure to a beat further on, its last note the half step under the note that it goes to."""
    k, out = figure([n.midi for n in run]), []
    t = run[0].t
    while t < end - EPS:
        n = run[len(out) % k]
        out.append(replace(n, t=t))
        t += n.dur
    return out[:-1] + [replace(out[-1], midi=nxt - 1)]


# A band

class Band:
    """The lines of a genre's band on a tune, in the Tune line's place (`breaks.Break`, whose `plan_bar`, `at` and `reset` these
    are): written a pass at a time, played a bar of the synth's at a time."""

    intro = 0  # the synth's bars before the tune begins
    over_the_end = False  # whether these have the chords that the tune ends with (else they have its first one)
    echo_right = 1.5  # how many times as long the echo takes on the right as on the left, where that is three quarters of a beat

    def __init__(self, tune: breaks.Tune, chords: list[tuple[int, ...]], scales: list[frozenset], pull: float, seed, k: int):
        self.tune, self.chords, self.scales, self.pull, self.seed, self.k = tune, chords, scales, pull, seed, k
        self.density = 1.0
        self.first_pass = 0
        self.reset()

    def reset(self) -> None:
        self.passes: dict[int, tuple[list[Play], list[Play]]] = {}
        self.plan: dict[int, list] = {}  # the synth's sixteenth -> what the lead plays in it
        self.second: dict[int, list] = {}

    # What a genre says

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        """The lead and the second line, one time through."""
        raise NotImplementedError

    def silent(self, pass_i: int, t: float) -> bool:
        """Whether the band stops on this beat of the tune."""
        return False

    # As the conductor asks

    def lines(self, pass_i: int) -> tuple[list[Play], list[Play]]:
        if pass_i not in self.passes:
            for old in [p for p in self.passes if p < pass_i - 1]:
                del self.passes[old]
            self.passes[pass_i] = self.write(pass_i, random.Random(f"{self.seed} {pass_i}"))
        return self.passes[pass_i]

    def plan_bar(self, pass_i: int, a: int, step0: int, free=None) -> None:
        """The synth's bar `a` of the tune (its sixteenths from `step0`)."""
        span = self.tune.bar * self.k
        t0 = a * span
        for line, plan in zip(self.lines(pass_i), (self.plan, self.second)):
            for n in line:
                if t0 - EPS <= n.t < t0 + span - EPS:
                    at = step0 + (n.t - t0) * 4 / self.k
                    st = int(math.floor(at + EPS))
                    its = self.chord_at(n.t + n.dur / 2)
                    if its != self.chord_at(n.t) and not n.over:  # it comes before its chord does
                        n = replace(n, over=its)
                    plan.setdefault(st, []).append((n.midi, n.dur * 4 / self.k, n.vel, at - st, None, n))

    def at(self, step: int) -> list[tuple]:
        return self.plan.pop(step, [])

    def chord_at(self, t: float) -> tuple[int, ...]:
        return self.chords[int(math.floor(t + EPS)) % len(self.chords)]


BLOWN = {"Flute": (0.12, 0.07)}  # models that can be told how to play a note, too: how slow they are to speak, and how long one takes to end, s
TOLD = {"Acid": 19}  # and one that takes a Turn, by an instrument of its own: whoever does not say how gets the one that there was


def play(c, layer: str, at: float, seconds: float, midi: int, level: float, n: Play | None = None, place: float = 0.0) -> None:
    """A note of a part, played as it says: by its recording if that is in, else as any other note is. (The bass's only if it is in.)"""
    voice = c.voice(layer)
    name, who, desk = samples.sampled(layer, voice), LEVEL[layer], n.desk if n else None
    hz = c.hz(midi, n.over if n else None)
    if name and c.bands:
        how = (n.quick, n.bend, n.vibrato) if n else (0, 0, 0)
        c.engine.note(at, samples.SAID + samples.INDEX[name], seconds, *through(desk, hz, level, who + place, *how))
    elif layer == "pad" and kind("pad", voice) == HELD:  # told how soon it is there and gone, as a chord that is struck is
        c.engine.note(at, instr("pad", voice), seconds + 0.06, *through(desk, hz, level, 0.004, 0.06, c.gen))
    elif n and n.turn and voice in TOLD:  # a machine with one voice, for the melody and for the bass each: what is held is held on that
        c.engine.note(at, TOLD[voice] + (who + 1) / 10, -seconds if n.turn.held else seconds,
                      *through(desk, hz, level, who + place, max(0.01, n.turn.opens), max(0.01, n.turn.to), n.turn.accent))
    elif n and voice in BLOWN:
        slow, ends = BLOWN[voice]
        c.engine.note(at, instr(layer, voice), seconds + ends, *through(desk, hz, level, who, slow * (1 - 0.8 * n.quick), n.vibrato, place))
    else:
        c.engine.note(at, instr(layer, voice), seconds, *through(desk, hz, level, who, *([0.5 * seconds] if layer == "pad" else [])))


def play_line(c, layer: str, items: list[tuple], t: float, level: float, place: float, swung: float) -> None:
    """What a band's line has in this sixteenth, which begins at t, `swung` late."""
    if c.voice(layer) == OFF:
        return
    for midi, length, vel, frac, _, n in items:
        c.written = length
        at = t + frac * c.step_s() + n.late + (-swung if n.straight else 0.0)
        seconds = max(0.05, length * c.step_s())
        play(c, layer, at, seconds, midi, level * trim(layer, c.voice(layer)) * (0.3 + 0.7 * vel), n, place)
        c.emit(at, "melody" if layer == "melody" else "arp", dur=round(seconds, 3), **c.pitch_of(midi, n.over))


# A guitar's chords, closed

def closed_shape(pcs: tuple[int, ...], last: list[int] | None = None) -> list[int]:
    """A chord as a rhythm guitarist holds it, with no string open to ring on: its root on the E or the A string, and three of its
    notes on the D, G and B strings, its third and what is above its fifth among them, within reach of one hand and near
    where the hand was. Low to high."""
    root, needed = pcs[0], {p for p in pcs[1:] if (p - pcs[0]) % 12 in (3, 4)}
    above = {p for p in pcs if (p - pcs[0]) % 12 in (6, 9, 10, 11)}
    best = None
    for low in music.GUITAR[:2]:
        for f in range(1, 11):
            if (low + f) % 12 != root % 12:
                continue
            frets = [[g for g in range(max(1, f - 2), f + 3) if (s + g) % 12 in pcs] for s in music.GUITAR[2:5]]
            for a in frets[0]:
                for b in frets[1]:
                    for d in frets[2]:
                        hand = (f, a, b, d)
                        notes = [low + f, *(s + g for s, g in zip(music.GUITAR[2:5], (a, b, d)))]
                        got = {n % 12 for n in notes}
                        if max(hand) - min(hand) > 3 or not needed <= got or (above and not above & got):
                            continue
                        moved = abs(notes[0] - last[0]) / 3 + sum(abs(x - y) for x, y in zip(notes[1:], last[1:])) / 6 if last else 0
                        cost = moved + abs(f - 5) / 4 - len(got) + 0.5 * (max(hand) - min(hand))
                        if best is None or cost < best[0]:
                            best = (cost, notes)
    return best[1] if best else sorted(50 + (p - 50) % 12 for p in pcs[:4])


def strum(c, at: float, notes: list[int], vels: list[float], gap: float, seconds: float, level: float, up: bool = False,
          place: float = 0.4) -> None:
    """Strings struck one after another, low to high or (up) high to low, all damped together."""
    order = list(zip(notes, vels))[::-1 if up else 1]
    for i, (n, v) in enumerate(order):
        late = i * gap * (1 - 0.06 * i)  # (the hand speeds up as it goes)
        play(c, "pad", at + late, max(0.03, seconds - late), n, level * v, None, place)


# Genres by name, and tunes in them (tunes.ARRANGED)

@dataclass(frozen=True)
class Genre:
    name: str
    about: str
    arrange: object  # Tune -> Tune
    band: type[Band]
    preset: tuple  # (melody, beat, sound, set apart), as in ambient/presets.py


GENRES: dict[str, Genre] = {}


def add(genre: Genre, *names: str) -> None:
    """A genre, and the tunes to have in it. A tune is known by its metre and its chart (tunes.playing), so it needs a chart of its own."""
    GENRES[genre.name] = genre
    for name in names:
        t = genre.arrange(tunes.TUNES[name])
        same = [x.name for x in (*tunes.TUNES.values(), *tunes.ARRANGED.values()) if (x.metre, x.loop) == (t.metre, t.loop) and x.name != t.name]
        if same:
            raise ValueError(f"{t.name} has the metre and the chart of {same[0]}, and would be taken for it: one other chord is enough")
        tunes.ARRANGED[t.name] = t


def of(tune) -> Genre | None:
    return GENRES.get(tune.genre) if tune is not None and tune.genre else None
