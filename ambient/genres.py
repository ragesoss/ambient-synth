"""A tune in another genre: what every genre's band shares (ambient/gypsy.py is one).

A genre takes a tune (ambient/tunes.py) and gives another: its metre, its rhythm, its register, its chart and its tempo
are the genre's; what it says is still the tune's. That tune is played by the genre's band, which knows the form as a
pattern of one bar cannot: which time through it is, who has the lead, where the melody holds a note that someone can
answer, and where everyone stops.

A band writes two lines a pass at a time, the lead (the melody part) and the second (the rhythm part, pattern "Second
line"), as notes that say how they are played (`Play`). One that has a third player says who that is (`Band.third`) and writes a third
line, which goes by the rhythm part's level. The rest of the band are patterns like any others (ambient/sounds.py), which ask it about the form.
"""

import itertools
import math
import random
from dataclasses import dataclass, field, replace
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


class Amp(NamedTuple):
    """How a guitar is played that has an amplifier to itself, if a voice that can be told that has it (AMPED, and WIRED, which alone takes the last three)."""
    chord: bool = False  # the fifth over the note and its octave are struck with it, and go through the same amplifier
    hand: float = 0.0  # how much of a hand lies on the strings, 0 to 1
    place: float = 0.5  # where it stands, 0 on the left to 1
    drive: float = 0.7  # how far the amplifier is turned up: 0 is clean, unless it is struck hard, and 1 is as far as it goes
    chime: bool = False  # the string is only touched, over half of its length: a harmonic
    other: bool = False  # it is the band's other guitar, on an amplifier of another make


class Breath(NamedTuple):
    """How a horn is blown, if it is a recorded one (samples.Horn). With this the values of its vibrato are for where that is widest: at the end."""
    hard: float = 0.5  # 0 to 1: the harder, the brighter
    slur: bool = False  # on from the note before with no tongue
    slide: float = 0.0  # how many of the tune's beats it takes to come from `bend`; 0: it is quick about it
    fall: float = 0.0  # the semitones that it falls off at its end
    growl: float = 0.0  # 0 to 1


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
    amp: Amp | None = field(default=None, repr=False)  # how a guitar with an amplifier of its own has it, which takes `bend` too (not in what a Play is printed
    # as, so that the lines of the genres that were there before are printed as they were, and can be compared)
    breath: Breath | None = field(default=None, repr=False)  # how a horn has it (nor is this)
    swell: tuple[float, float] | None = field(default=None, repr=False)  # and how slowly a held voice, of the chords or the bass, comes and goes, s; none: at once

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


def bars_of(t: tunes.Tune, halves: bool = False) -> list[float]:
    """How many of the tune's bars each entry of its chart lasts, as bars of four beats: a chord that a waltz has on its third beat comes on the fourth.
    `halves`: or on the third, where a beat goes by too quickly for a chord of its own."""
    ends, at = [0], 0.0  # in beats
    for e in t.loop:
        at += e["beats"] * t.k / t.metre
        ends.append(round(4 * at))
    if halves:
        ends = [x - 1 if x % 2 and x - 1 not in ends else x for x in ends]
    return [(b - a) / 4 for a, b in zip(ends, ends[1:])]


def spans(t: tunes.Tune, halves: bool = False) -> list[list]:
    """A tune's chords, each for as long as it lasts: [root above the key, whether it is minor, how many of the tune's bars]."""
    slots, out = music.preset_slots(t.scale), []
    for e, n in zip(t.loop, bars_of(t, halves)):
        item = harmony.chord_of(e)
        root, pcs = harmony.item_slot(slots, item), harmony.build("C", slots, item, 3, True, random.Random(0))
        low = (pcs[1] - pcs[0]) % 12 == 3
        if out and out[-1][:2] == [root, low]:
            out[-1][2] += n
        else:
            out.append([root, low, n])
    return out


def divided(tune: breaks.Tune, many: int) -> list[int]:
    """The bars at which a tune is divided into so many stretches, about as long as each other, with 0 and its end: where a part of it begins if that
    is near enough, else after eight bars of a part, or four, or in a short tune two."""
    bars, even = tune.bars, [round(tune.bars * i / many) for i in range(many + 1)]
    near = 2 if bars < 40 else 4 if bars < 128 else 8
    far = {x: 0 if x == a else 2 if (x - a) % 8 == 0 else 5 if (x - a) % 4 == 0 else 9 for a, b in tune.part_bars() for x in range(a, b, near) if x}
    ways = [(0, *way, bars) for way in itertools.combinations(sorted(far), many - 1)]
    ways = [w for w in ways if min(b - a for a, b in zip(w, w[1:])) >= bars / many / 2]  # none of them much too short
    return list(min(ways, key=lambda w: sum(abs(x - bars * i / many) + far.get(x, 0) for i, x in enumerate(w)), default=even))


def figure(midis: list[int]) -> int:
    """After how many notes a run begins again (its own length, if it never does)."""
    return next((k for k in range(1, len(midis)) if all(a == b for a, b in zip(midis, midis[k:]))), len(midis))


def in_threes(tune: breaks.Tune) -> bool:
    """Whether what runs in a tune goes round in threes, up to its last note, which may lead on."""
    return any(figure([n.midi for n in s[:-1]]) == 3 for s, runs in stretches(tune.melody, tune.bar) if runs)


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
    third: str | None = None  # who has the third line, if there is one: a voice of the rhythm part (another than the one that is chosen there)
    rings = False  # whether its notes ring on into those that follow them. (Else a line has one breath, or one bow)
    grain = 1  # how many times in a beat of the tune it is told which chord there is: 2, if one can come on a half (`tunes.by_beat`)
    echo_right = 1.5  # how many times as long the echo takes on the right as on the left, where that is three quarters of a beat

    def __init__(self, tune: breaks.Tune, chords: list[tuple[int, ...]], scales: list[frozenset], pull: float, seed, k: int):
        self.tune, self.chords, self.scales, self.pull, self.seed, self.k = tune, chords, scales, pull, seed, k
        self.density = 1.0
        self.first_pass = 0
        self.reset()

    def reset(self) -> None:
        self.passes: dict[int, tuple[list[Play], ...]] = {}
        self.plan: dict[int, list] = {}  # the synth's sixteenth -> what the lead plays in it
        self.second: dict[int, list] = {}
        self.thirds: dict[int, list] = {}  # and the third

    # What a genre says

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], ...]:
        """The lead and the second line, one time through, and the third if the band has one."""
        raise NotImplementedError

    def silent(self, pass_i: int, t: float) -> bool:
        """Whether the band stops on this beat of the tune."""
        return False

    # As the conductor asks

    def lines(self, pass_i: int) -> tuple[list[Play], ...]:
        if pass_i not in self.passes:
            for old in [p for p in self.passes if p < pass_i - 1]:
                del self.passes[old]
            its = self.write(pass_i, random.Random(f"{self.seed} {pass_i}"))
            self.passes[pass_i] = tuple([n for n in line if n.t < self.tune.beats - EPS] for line in its)
        return self.passes[pass_i]

    def plan_bar(self, pass_i: int, a: int, step0: int, free=None) -> None:
        """The synth's bar `a` of the tune (its sixteenths from `step0`)."""
        span = self.tune.bar * self.k
        t0 = a * span
        for line, plan in zip(self.lines(pass_i), (self.plan, self.second, self.thirds)):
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
        return self.chords[int(math.floor(t * self.grain + EPS)) % len(self.chords)]


def besides(state: dict) -> tuple:
    """Who else plays in the band of the tune that is playing than the voices that are chosen: a part and a voice each."""
    genre = of(tunes.playing(state))
    return (("pulse", genre.band.third),) if genre and genre.band.third and state["beat"]["pulse"] == "Second line" else ()


# models that can be told how to play a note, too: how slow they are to speak, and how long one takes to end, s
BLOWN = {"Flute": (0.12, 0.07), "Trumpet": (0.03, 0.05), "Clarinet": (0.035, 0.05), "Trombone": (0.045, 0.06)}
ON, JOINT = 0.03, 0.012  # s: so much longer than it is written does a horn's note take to end, and so much sooner does one begin that has no tongue: between them they are one
TOLD = {"Acid": 19}  # and one that takes a Turn, by an instrument of its own: whoever does not say how gets the one that there was
AMPED = {"Guitar": 20}  # and one that takes an Amp, in the same way
WIRED = {"Electric guitar": 90}  # and one that does, and has one amplifier for all that its part plays, until its recording is in; then that does


def struck(vel: float) -> float:
    """How hard a note of a line is struck, 0.3 to 1, by its `vel`: and as loud is it."""
    return 0.3 + 0.7 * vel


def play(c, layer: str, at: float, seconds: float, midi: int, level: float, n: Play | None = None, place: float = 0.0, voice: str | None = None) -> None:
    """A note of a part, played as it says: by its recording if that is in, else as any other note is. (The bass's only if it is in.) `voice`: another
    than the part's own."""
    voice = voice or c.voice(layer)
    name, who, desk = samples.sampled(layer, voice), LEVEL[layer], n.desk if n else None
    hz = c.hz(midi, n.over if n else None)
    if name and c.bands and n and n.breath and samples.SAMPLES[name].horn:  # a horn: heard when it is meant to be, so it begins to speak before that
        b, early = n.breath, JOINT if n.breath.slur else samples.slow(name, midi) * (1 - n.quick)
        c.engine.note(at - early, samples.BREATH + samples.INDEX[name], seconds + early + ON,
                      *through(desk or Desk(0), hz, level, who + place, n.quick, n.bend, n.vibrato), *b._replace(slur=int(b.slur), slide=b.slide * 4 * c.step_s() / c.laid_in()))
    elif n and n.amp and c.bands and voice in WIRED:  # how hard it is struck goes into the amplifier, and how loud the part is comes after it
        a, hard, which = n.amp, struck(n.vel), samples.WIRED + samples.INDEX[name] if name else WIRED[voice]
        level *= 10 ** (samples.trim_db(layer, voice) / 20) / trim(layer, voice)  # (its model is as loud in there as it is)
        for m, v in ((midi, 1.0), (midi + 7, 0.9), (midi + 12, 0.8)) if a.chord else ((midi, 1.0),):
            c.engine.note(at, which, seconds, *through(desk or Desk(0.9, 0.2), c.hz(m, n.over), level / hard, who + min(0.99, max(0.01, a.place)), n.quick, n.bend, n.vibrato),
                          hard * v, a.hand, a.drive, int(a.chime), int(a.other))
    elif name and c.bands:
        how = (n.quick, n.bend, n.vibrato) if n else (0, 0, 0)
        c.engine.note(at, samples.SAID + samples.INDEX[name], seconds, *through(desk, hz, level, who + place, *how))
    elif layer == "pad" and kind("pad", voice) == HELD:  # told how soon it is there and gone, as a chord that is struck is
        up, down = n.swell if n and n.swell else (0.004, 0.06)
        c.engine.note(at, instr("pad", voice), seconds + 0.06, *through(desk, hz, level, up, down, c.gen))
    elif n and n.turn and voice in TOLD:  # a machine with one voice, for the melody and for the bass each: what is held is held on that
        c.engine.note(at, TOLD[voice] + (who + 1) / 10, -seconds if n.turn.held else seconds,
                      *through(desk, hz, level, who + place, max(0.01, n.turn.opens), max(0.01, n.turn.to), n.turn.accent))
    elif n and n.amp and voice in AMPED and c.bands:
        fifth = c.hz(midi + 7, n.over) if n.amp.chord else 0
        c.engine.note(at, AMPED[voice], seconds, *through(desk, hz, level, who + min(0.99, max(0.01, n.amp.place)), fifth, n.amp.hand, abs(n.bend)))
    elif n and voice in BLOWN:
        slow, ends = BLOWN[voice]
        c.engine.note(at, instr(layer, voice), seconds + ends, *through(desk, hz, level, who, slow * (1 - 0.8 * n.quick), n.vibrato, place))
    else:
        c.engine.note(at, instr(layer, voice), seconds, *through(desk, hz, level, who, *([0.5 * seconds] if layer == "pad" else [])))


def in_swing(c, n: Play) -> float:
    """How much longer a horn's note is than it is written, s, since the swing moves its end and its beginning: or it would run into the next one, or stop short of it.
    (The other bands' notes ring on, and are as long as they always were.)"""
    def late(t: float) -> float:
        k, part = divmod(t * 4 / c.laid_in() + EPS, 1)
        return (1 - part) * c.swung(int(k)) + part * c.swung(int(k) + 1)
    return late(n.end) - late(n.t)


def play_line(c, layer: str, items: list[tuple], t: float, level: float, place: float, swung: float, voice: str | None = None) -> None:
    """What a band's line has in this sixteenth, which begins at t, `swung` late. `voice`: whose it is, if not the part's."""
    voice = voice or c.voice(layer)
    if c.voice(layer) == OFF:
        return
    for item in items:
        midi, length, vel, frac, _, n = item
        c.written = length
        at = t + frac * c.step_s() + n.late + (-swung if n.straight else 0.0)
        seconds = max(0.05, length * c.step_s() + (in_swing(c, n) if n.breath and not n.straight else 0.0))
        play(c, layer, at, seconds, midi, level * trim(layer, voice) * struck(vel), n, place, voice)
        c.emit(at, "melody" if layer == "melody" else "arp", lead=item if layer == "melody" else None,
               dur=round(seconds, 3), **c.pitch_of(midi, n.over))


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
    metres: tuple = ()  # those that its band can play in, whatever the tune's own is; none: it has one of its own for them all (or the tune's)
    bars: object = None  # (Tune, the metre that somebody chose or None) -> how long each of its bars is to be, over and over, as `metres.CYCLES` has them; none: as those are, and in the tune's own metre if nobody chose
    tempo: tuple = ()  # from how many beats a minute to how many it is still this music: Evolve keeps to that. None: as far as Evolve goes with any
    sparse: float = 1.0  # how many notes it has beside the other genres: what the tests ask of a band goes by that


GENRES: dict[str, Genre] = {}


def add(genre: Genre, *names: str) -> None:
    """A genre, and the tunes to have in it: these, or else every one that says under what terms it is, or why it can be changed without (tunes/*.json).
    Whoever made one that says neither has not said that it may be, so it is played as it was written."""
    GENRES[genre.name] = genre
    for name in names or [t.name for t in tunes.TUNES.values() if t.terms or t.open]:
        put(genre, tunes.TUNES[name])


def put(genre: Genre, tune: tunes.Tune, metre: int | None = None) -> None:
    """A tune in a genre, among the others that are; or in a metre that somebody chose for it too, among those."""
    its = tune
    if metre or genre.bars:
        from . import metres
        its = metres.for_band(tune, genre, metre)
    t = arranged(genre, its) if its is tune and tune.name not in tunes.OWN else brought(genre, its)
    (tunes.PUT if metre else tunes.ARRANGED)[t.name] = t


LEAST = 16  # bars: a tune of somebody's own that is shorter goes round until it has as many, for a band to have something to do with it


def brought(genre: Genre, tune: tunes.Tune) -> tunes.Tune:
    """A tune of somebody's own in a genre: whatever it is like, there is a chart for it, and the chart says whose it is."""
    tune = replace(tune, loop=[{k: v for k, v in e.items() if k != "tune"} for e in tune.loop], melody=one_at_a_time(tune.melody))
    while tune.melody.bars < LEAST or tune.melody.bars % 2:
        tune = twice(tune)
    t = genre.arrange(tune)
    return tunes.signed(replace(t, loop=harmony.fitted(written_once(t.loop)), melody=one_at_a_time(t.melody)))


def some(beats: float, there: float) -> float:
    """How long a note is, shortened for a breath or a cut; if that leaves nothing of it, half of the time that there is for it."""
    return beats if beats > 0.02 else 0.5 * there


def one_at_a_time(tune: breaks.Tune) -> breaks.Tune:
    """A melody in which each note ends where the next one begins, or before."""
    then = lambda n: next((m.t for m in tune.melody if m.t > n.t + EPS), math.inf)
    return replace(tune, notes=[replace(n, dur=min(n.dur, then(n) - n.t)) for n in tune.notes])


def within_reach(tune: breaks.Tune, idiom: breaks.Idiom) -> breaks.Tune:
    """The tune, each note that the instrument does not have an octave or two from where it was."""
    def fold(m: int) -> int:
        while m < idiom.lo:
            m += 12
        while m > idiom.hi and m - 12 >= idiom.lo:
            m -= 12
        return m
    if all(idiom.lo <= n.midi <= idiom.hi for n in tune.notes):
        return tune
    return replace(tune, notes=[replace(n, midi=fold(n.midi)) for n in tune.notes])


LONGEST = 64  # beats: no entry of a chart is longer (ambient/state.py)


def written_once(loop: list[dict]) -> list[dict]:
    """A chart in which a chord that follows itself is one entry, as long as both."""
    out: list[dict] = []
    for e in loop:
        if out and {**out[-1], "beats": 0} == {**e, "beats": 0} and out[-1]["beats"] + e["beats"] <= LONGEST:
            out[-1] = {**e, "beats": out[-1]["beats"] + e["beats"]}
        else:
            out.append(e)
    return out


def twice(t: tunes.Tune) -> tunes.Tune:
    """Two times through a tune as one."""
    m = t.melody
    return replace(t, loop=2 * t.loop, melody=replace(m, bars=2 * m.bars, parts=2 * m.parts, notes=[*m.notes, *(replace(n, t=n.t + m.beats) for n in m.notes)]))


def arranged(genre: Genre, tune: tunes.Tune) -> tunes.Tune:
    """A tune in a genre, with a chart of its own. A tune is known by its metre and its chart (tunes.playing). If the genre leaves both as they were, or makes
    the same of two tunes, one of its chords is written as two halves: that is another chart, and sounds as it did. So is a chord that lasts longer than an entry
    can. If a chart would have too many, a chord that goes on is written once. The bands go by two bars, so one time through a tune with an odd number of them
    is two."""
    t, most = genre.arrange(twice(tune) if tune.melody.bars % 2 else tune), harmony.MAX_LOOP
    if len(t.loop) > most:
        t = replace(t, loop=written_once(t.loop))
    while any(e["beats"] > LONGEST for e in t.loop):
        t = replace(t, loop=[x for e in t.loop for x in ([e] if e["beats"] <= LONGEST else 2 * [{**e, "beats": e["beats"] / 2}])])
    if len(t.loop) > most:
        raise ValueError(f"{t.name} has {len(t.loop)} chords, and a chart has room for {most}")
    taken = [x.loop for x in (*tunes.TUNES.values(), *tunes.ARRANGED.values()) if x.metre == t.metre and x.name != t.name]
    halves = ([*t.loop[:i], *2 * [{**e, "beats": e["beats"] / 2}], *t.loop[i + 1:]] for i, e in enumerate(t.loop) if e["beats"] % 0.5 == 0 and len(t.loop) < most)
    loop = next((way for way in itertools.chain([t.loop], halves) if way not in taken), None)
    if loop is None:
        raise ValueError(f"{t.name} has the metre and the chart of another tune, and would be taken for it")
    return replace(t, loop=loop)


def of(tune) -> Genre | None:
    return GENRES.get(tune.genre) if tune is not None and tune.genre else None
