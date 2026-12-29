"""Dub: a tune as its own version, the other side of a reggae single (ambient/genres.py).

A harmonica has the tune. (It stands in for a melodica: a free reed as well, and played like one here, with no note slid into.) The bass
has a line of its own. An organ and a guitar play between the beats, and the kit leaves the first beat of a bar empty: kick and stick fall
together on the third, which is the one drop.

The last player is at the mixing desk. A part is taken out and put back at once, a stroke is thrown into the echo and left to repeat over
the bass and the drums, another splashes in the reverb, and the filter is turned, a click at a time. Every note says for itself how it goes
through the desk (`genres.Desk`), so nothing has to be put back afterwards.

A run in threes is where this tune and this music meet. The echo comes back after three quarters of a beat, which is as long as three
sixteenths: it plays the figure on by itself. So a run is done before its two bars are (`into_four`), and where the tune is taken away three
notes of the run are enough.

Four times through make one version (`MIXES`), of three and a half minutes: the tune; the drums and the bass, with what is left of the tune in
its places; the bass has it; everyone, to one last stroke that rings on by itself. That is how it is with this tune of 32 bars and nine chords. One of
another length has the same version, laid out over its own halves (`laid`), and where its chords change faster the bass changes with them (`riffs`).
"""

import math
import random
from collections import defaultdict
from dataclasses import replace

from . import breaks
from .genres import EPS, Band, Desk, Genre, Play, add, bars_of, divided, in_threes, play, some, stretches, through
from .sounds import HELD, instr, kind
from .tunes import Tune

NAME = "dub"
BPM = 75  # the tune's own beats go by at twice that: two of its bars are one here
PAIR, STEPS = 8, 16  # two bars of the tune: its beats, and the synth's sixteenths, two to a beat


# The tune, in four

def into_four(tune: breaks.Tune) -> breaks.Tune:
    """A tune in three, in four: a long note is a beat longer, and what leads out of a bar stays at its end, as in `genres.in_four`. A run keeps
    the notes that it has, one straight after another, and leaves the beats that are over to the echo."""
    if tune.bar == 4:
        return tune
    place = lambda t: 4 * (t // 3) + (2 * (t % 3) if t % 3 < 1 else t % 3 + 1)
    out = []
    for stretch, runs in stretches(tune.notes, tune.bar):
        a = stretch[0].t
        out += [replace(n, t=place(a) + n.t - a) if runs else replace(n, t=place(n.t), dur=place(n.end) - place(n.t)) for n in stretch]
    return replace(tune, bar=4, notes=out)


def arrange(t: Tune) -> Tune:
    """The chart stays as it is: plain triads are what this music likes, best each for a long time."""
    m = into_four(t.melody)
    lo, hi = m.range()
    m = replace(m, notes=[replace(n, midi=n.midi + 12 * round((78 - (lo + hi) / 2) / 12)) for n in m.notes])  # over the organ and the guitar
    return replace(t, name=f"{t.name}, {NAME}", metre=4, k=2, tempo=(BPM - 50) / 100, swing=0.0, melody=m,
                   loop=[{**e, "beats": n * 4 / 2} for e, n in zip(t.loop, bars_of(t, halves=True))], credit=f"{t.credit}; arranged here", genre=NAME)


# The desk: how each goes through it when nobody touches it, its fader first; and what is done to a stroke. All of them are nearly
# dry: a stroke that is thrown is heard because the others are not
PLAIN = {"tune": Desk(1.45, 0.27, 0.13), "organ": Desk(1.4, 0.1), "guitar": Desk(0.75, 0.08, 0, 400), "bass": Desk(1, 0.02),
         "kick": Desk(0.38, 0.02), "tom": Desk(0.36, 0.12), "snare": Desk(0.8, 0.2), "rim": Desk(1.5, 0.25),
         "hat": Desk(2.2, 0.15), "ohat": Desk(1.5, 0.15)}
UP = {"drum and bass": 1.4, "the bass has it": 1.2}  # how far the bass and the drums are pushed up when the tune is taken away
KNOB = (100, 150, 250, 500, 1000, 2000, 3000, 5000)  # Hz: the filter's places, as the big knob on an old desk had them


def thrown(d: Desk, how: float = 1.0) -> Desk:
    return d._replace(echo=how)


def splashed(d: Desk, how: float = 1.6) -> Desk:
    return d._replace(hall=how)


# What the desk has open, a sign for every two bars of a tune of two times sixteen:
#   tune    * all of it   f its first note or its first three, thrown into the echo   l its last ones, thrown   . nothing
#   drums   o the one drop   r with a kick on the first beat too   s a kick on every beat   h no kick   . nothing
#   bass    x its line   t the tune   . nothing
#   chords  x organ and guitar   c without the organ's left hand   e one stroke, thrown   . nothing
#           v through the filter, which comes down a place at every sign: thin at first, and fuller each time
#   drums and chords  w through the filter, which goes up and comes down again (the drums are those of r)
#   any but the tune  - it stops on the way, for a fill   F only the fill   ! a stroke on the first beat, thrown, and no more
MIXES = {
    "the tune": {"tune": "**** **** **** ****", "drums": "oooo ooo- oooo oooo", "bass": "xxxx xxx- xxxx xxxx", "chords": "xxxx xxx- xxxx xxxx"},
    "drum and bass": {"tune": "fffl lffl ff.f lf**", "drums": "oooo oow- oohh oooo", "bass": "xxxx xxx- xx.. xxxx", "chords": "e... .ew- xxcc ..ex"},
    "the bass has it": {"tune": ".... ...l .f.f lf**", "drums": "hhhh ooo- ssss ss.F", "bass": "tttt tttt xxxx xx..", "chords": "vvvv vvv- xxxx xxe."},
    "everyone": {"tune": "**** **** **** ****", "drums": "rrrr rrw- ssss sss!", "bass": "xxxx xxx- xxxx xxx!", "chords": "xxxx xxw- xxxx xxx!"},
}


def laid(signs: str, first: int, second: int) -> str:
    """A line of a mix over a tune whose halves have so many times two bars. Each half ends as it does there; before that a longer one has the
    first four signs of it again, and a shorter one leaves out what it began with."""
    signs = signs.replace(" ", "")
    return "".join((half[:4] * many)[:max(0, many - 4)] + (half[4:][-many:] if many else "") for half, many in ((signs[:8], first), (signs[8:], second)))


# The kit

HATS = ("7363736373637363", "7.63736.7.637363", "7363736373.37363", "7.6.7363736.7363")  # how hard on each sixteenth
TOMS = (170.0, 128.0, 96.0)  # Hz: a kick tuned up
# Fills, (sixteenth, what, how hard): over the last beat of two bars, and over the last two
SMALL = (((12, "snare", 0.75), (13, "snare", 0.45), (14, 0, 0.8), (15, 2, 0.85)),
         ((13, "rim", 0.7), (14, "snare", 0.8), (14 + 2 / 3, "snare", 0.5), (15 + 1 / 3, "snare", 0.7)),
         ((12, 0, 0.8), (13 + 1 / 3, 1, 0.75), (14 + 2 / 3, 2, 0.85)))
LARGE = (((8, "snare", 0.9), (9, "snare", 0.45), (10, "snare", 0.75), (11, 0, 0.8), (12, 0, 0.65), (13, 1, 0.85), (14, 1, 0.7), (15, 2, 0.9)),
         ((8, "snare", 0.9), (9 + 1 / 3, "snare", 0.65), (10 + 2 / 3, "snare", 0.8), (12, 0, 0.9), (13 + 1 / 3, 1, 0.85), (14 + 2 / 3, 2, 0.95)),
         ((9, "rim", 0.8), (10, "rim", 0.55), (12, "snare", 0.9), (12.5, "snare", 0.45), (13, "snare", 0.8), (14, 1, 0.9), (15, 2, 0.9)))


def kit(sign: str, rng: random.Random, fill: tuple = (), top: str = "", drop: str = "") -> dict[int, list]:
    """Two bars of the kit: sixteenth -> [(what, how hard, Hz, how much of a sixteenth late, desk)]. `fill`: what it ends with. `top`:
    what is done to its first beat after a fill ("splash"), `drop`: to its first drop ("splash", "throw")."""
    out: dict[int, list] = defaultdict(list)

    def hit(at: float, what, v: float, done: str = "") -> None:
        name = what if isinstance(what, str) else "tom"
        desk = splashed(PLAIN[name]) if done == "splash" else thrown(PLAIN[name]) if done == "throw" else PLAIN[name]
        if sign == "w":
            desk = desk._replace(cut=turned(int(at)))
        out[int(at + EPS)].append(("kick" if name == "tom" else name, v * rng.uniform(0.92, 1.0), TOMS[what] if name == "tom" else 0.0,
                                   at - int(at + EPS), desk))

    begins = min((at for at, *_ in fill), default=STEPS)
    ends = 0 if sign in ".F!" else min(8, begins) if sign == "-" else begins
    hats = rng.choice(HATS)
    for k in range(int(ends)):
        if hats[k] != ".":
            hit(k, "hat", int(hats[k]) / 10)
            if k % 2 and rng.random() < 0.08:
                hit(k + 0.5, "hat", 0.25)
        if k % 8 == 4 or (sign in "rw" and k % 8 == 0) or (sign == "s" and k % 2 == 0):
            if sign != "h" and not (top and k == 0):
                hit(k, "kick", 0.95 if k % 8 == 4 else 0.72, "" if k != 4 or drop != "splash" else drop)
        if k % 8 == 4:
            hit(k, "rim", 0.95, drop if k == 4 else "")
            if sign == "s":
                hit(k, "snare", 0.5)
    if sign in "oh" and ends > 11 and rng.random() < 0.3:  # the stick goes on in threes, across the beat
        hit(7, "rim", 0.45)
        hit(10, "rim", 0.55)
    for i, (at, what, v) in enumerate(fill):
        hit(at, what, v, "throw" if i == 0 else "")
    if top or sign == "!":
        for what, v in (("kick", 0.95), ("ohat", 0.8), ("snare", 0.7)):
            hit(0, what, v, "splash")
    return out


def turned(k: int) -> int:
    """Where the filter is on this sixteenth, as it goes up and comes down again in two bars."""
    return KNOB[min(k % STEPS, STEPS - 1 - k % STEPS)]


def riddim(c, t: float, k: int) -> None:
    """The kit: what the band has for this sixteenth; without one, the one drop, and a fill in every fourth bar."""
    if isinstance(c.band, Version):
        strokes = c.band.strokes("drums", *c.place_in_tune(k))
    else:
        rng = random.Random(f"kit {c.bar}")
        its = kit("o", rng, rng.choice(SMALL) if c.bar % 4 == 3 else ())
        strokes = its.get(k, []) if k < 16 else kit("o", rng, ()).get(k - 16, [])  # a bar of five or seven begins another one
    for what, v, hz, late, desk in strokes:
        c.strike(t + late * c.step_s(), k, what, v, hz, desk if c.bands and c.band else None)


# The bass

LOWEST, HIGHEST = 28, 55  # its open E, and the twelfth fret of its G
# Two bars each, a word to a sixteenth: a degree of the chord or of the scale over its root ("5_": the fifth under it), "-" it goes on, "." nothing.
# "a" and "b" lead into the next chord. The first part's go up, with the tune's own figure in their middle; the other's come down
RIFFS = {
    "rise": "1 - - . . 1 2 3 5 - - 3 1 - - .",
    "answer": ". . . . 5_ - . 7_ 1 - - . a - b -",
    "fall": "8 - . 7 - . 5 - 1 - - - . . . .",
    "under": ". . . . 1 1 . 3 5 - . . a - b -",
    "home": "1 - . . 1 - . . 1 - 2 - 3 - 5 -",
}


def low(pc: int) -> int:
    return LOWEST + (pc - LOWEST) % 12


def riff(words: str, pcs: tuple[int, ...], goal: int, scale) -> list[tuple[int, int, float, float]]:
    """A riff on a chord, and into another that begins with the note `goal`: (sixteenth, MIDI, how many long, how hard)."""
    root = low(pcs[0])
    scale = set(scale) | set(pcs[:3])
    third, fifth = (pcs[1] - pcs[0]) % 12, (pcs[2] - pcs[0]) % 12
    beside = lambda m, way: next(x for x in range(m + way, m + 13 * way, way) if x % 12 in scale)
    under = beside(root, -1)
    b = beside(goal, 1 if goal < root else -1)
    a = beside(b, 1 if goal < root else -1)
    if goal > root and (b - a > 2 or a < LOWEST):  # round the goal, not over a gap in the scale, nor under the lowest string
        a = beside(goal, 1)
    if goal == root:
        a, b = root + fifth, beside(goal, 1)
    says = {"1": root, "2": beside(root, 1), "3": root + third, "5": root + fifth, "7": under + 12, "8": root + 12, "a": a, "b": b,
            "5_": root + fifth - 12 if root + fifth - 12 >= LOWEST else root + fifth, "7_": under if under >= LOWEST else root + third}
    out, words = [], words.split()
    for k, word in enumerate(words):
        if word in ".-":
            continue
        long = next((i for i, w in enumerate(words[k + 1:], 1) if w != "-"), STEPS - k)
        out.append((k, says[word], long - 0.25, 1.0 if k % 8 == 4 or k == 0 else 0.9 if long > 1 else 0.72))
    return out


def riffs(line: str, chords: list[tuple[int, ...]], goal: int, scales: list) -> list[tuple[int, int, float, float]]:
    """A riff over two bars in which the chord may change: `chords` and `scales` are those of each sixteenth. Each chord has the words that fall in its
    time, and begins with its root."""
    begins = [k for k in range(STEPS) if k == 0 or chords[k] != chords[k - 1]]
    if len(begins) == 1:
        return riff(line, chords[0], goal, scales[0])
    out = []
    for a, b in zip(begins, [*begins[1:], STEPS]):
        words = line.split()
        if a:
            words[a] = "1"
            if a + 1 < STEPS and words[a + 1] == ".":
                words[a + 1] = "-"
        nxt = goal if b == STEPS else low(chords[b][0])
        out += [(k, m, min(long, b - k - 0.25), hard) for k, m, long, hard in riff(" ".join(words), chords[a], nxt, scales[a]) if a <= k < b]
    return out


def riddim_bass(c, k0: int, root: int) -> None:
    """The bass's bar: what the band has; without one, a riff of two bars over whatever the chords are."""
    n = c.steps_in_bar()
    if isinstance(c.band, Version):
        for k in range(k0, n):
            for note, long, hard, desk in c.band.strokes("bass", *c.place_in_tune(k)):
                c.bass_plan[k] = (note, long, hard, Play(0, 0, note, desk=desk))
        return
    now, scale = c.chord_in_bar(k0), {m % 12 for m in c.scale_notes(48, 60)}
    if len(now) > 2:
        for k, note, long, hard in riff(RIFFS["answer" if c.bar % 2 else "rise"], tuple(now), low((c.next_bar_chord() or now)[0]), scale):
            if k0 <= k < n:
                c.bass_plan[k] = (note, long, hard)


# The chords

def near(pcs, middle: float) -> list[int]:
    """A triad, close together, as near to a height as it goes."""
    ways = []
    for lowest in range(int(middle) - 10, int(middle) + 4):
        if lowest % 12 in pcs[:3]:
            ways.append([m for m in range(lowest, lowest + 12) if m % 12 in pcs[:3]])
    return min(ways, key=lambda notes: abs(sum(notes) / len(notes) - middle))


def skank(c, t: float, k: int) -> None:
    """The organ: the right hand's chord, short, on 2 and 4 of each of the tune's bars, and between the beats the left hand's, lower,
    which is felt more than it is heard. Whatever else the voice is, it plays the same."""
    voice, own = c.voice("pad"), isinstance(c.band, Version)
    if own:
        strokes = c.band.strokes("organ", *c.place_in_tune(k))
    else:
        strokes = organ(tuple(c.pcs), k, "x") if c.pcs and len(c.pcs) > 2 else []
    level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords")
    for notes, v, long, desk in strokes:
        c.written = long
        seconds = long * c.step_s()
        for m in notes:
            if kind("pad", voice) == HELD:
                c.engine.note(t, instr("pad", voice), seconds + 0.06, *through(desk if own else None, c.hz(m), level * v, 0.004, 0.06, c.gen))
            else:
                play(c, "pad", t, seconds, m, level * v, Play(0, 0, m, quick=1.0, desk=desk if own else None), 0.4)
        c.emit(t, "stab", v=round(min(1.0, v), 2))


def organ(pcs: tuple[int, ...], k: int, sign: str) -> list[tuple]:
    """What the organ has on a sixteenth: [(notes, how hard, how many sixteenths long, desk)]."""
    if k % 4 == 2:
        return [(near(pcs, 64), 1.0, 0.55, PLAIN["organ"])]
    if k % 2 and sign not in "ce":
        return [(near(pcs, 53)[:2], 0.55, 0.5, PLAIN["organ"])]
    return []


class Version(Band):
    intro = 2
    echo_right = 2.0  # on the left every three sixteenths, on the right every six: a figure of three stays in step with itself on both sides
    ROUND = tuple(MIXES)

    def reset(self) -> None:
        super().reset()
        self.rest: dict[int, dict[str, dict[int, list]]] = {}  # which time through -> part -> sixteenth of it -> what it plays there
        self.pairs = -(-self.tune.beats // PAIR)  # how many times two bars the tune has
        self.half = max(1, divided(self.tune, 2)[1] // 2)  # and how many of them its first half
        self.mixes = {who: {part: laid(signs, self.half, self.pairs - self.half) for part, signs in mix.items()} for who, mix in MIXES.items()}
        self.others = [(a, b) for (a, b), letter in zip(self.tune.part_bars(), self.tune.letters()) if letter != "A"]  # the bars that are not the first part's
        whole = [s for s, runs in stretches(self.tune.melody, self.tune.bar) if runs]
        self.first = (whole[0] if whole else self.tune.melody)[:3]  # what the introduction has of the tune
        self.threes = in_threes(self.tune)

    # The form

    def who(self, pass_i: int) -> str:
        return self.ROUND[pass_i % len(self.ROUND)]

    def silent(self, pass_i: int, t: float) -> bool:
        """After the last stroke of the last time through, the echo has it."""
        return self.who(pass_i) == "everyone" and t > PAIR * (self.pairs - 1) + 1 - EPS

    def strokes(self, part: str, pass_i: int, t: float) -> list:
        """What the drums, the bass or the organ have on this beat of the tune, half a beat long."""
        self.lines(pass_i)
        return self.rest[pass_i][part].get(round(2 * t), [])

    # The parts, two bars at a time

    def write(self, pass_i: int, rng: random.Random) -> tuple[list[Play], list[Play]]:
        mix = self.mixes[self.who(pass_i)]
        for old in [p for p in self.rest if p < pass_i - 1]:
            del self.rest[old]
        self.rest[pass_i] = rest = {"drums": defaultdict(list), "bass": defaultdict(list), "organ": defaultdict(list)}
        lead, second, up = [], [], UP.get(self.who(pass_i), 1.0)
        push = lambda d: d._replace(dry=d.dry * up)
        if pass_i == 0:
            lead += self.before(rest["drums"], rng)
        for i in range(self.pairs):
            lead += self.sung(pass_i, i, mix["tune"][i], rng)
            second += self.chords_in(i, mix["chords"][i], self.who(pass_i), rest["organ"], rng)
            for k, note, long, hard, desk in self.bass_in(i, mix["bass"][i]):
                rest["bass"][STEPS * i + k].append((note, long, hard, push(desk)))
            for k, strokes in self.drums_in(i, mix["drums"], self.who(pass_i), rng).items():
                rest["drums"][STEPS * i + k] += [(*what, push(desk)) for *what, desk in strokes]
        return sorted(lead, key=lambda n: (n.t, n.late)), sorted(second, key=lambda n: (n.t, n.late))

    def before(self, drums: dict, rng: random.Random) -> list[Play]:
        """The introduction: hats, soft, as the page fades in; a stroke where the drop will be, with three notes, and what the echo makes of
        them; the drop; and a fill that lets everyone in."""
        begins = -self.intro * STEPS
        for k, v in enumerate((0.7, 0.3, 0.6, 0.4)):
            drums[begins + k].append(("hat", v, 0.0, 0.0, PLAIN["hat"]))
        for k, strokes in kit("!", rng).items():
            drums[begins + 4 + k] += strokes
        for what in ("kick", "rim"):
            drums[4 - STEPS].append((what, 0.95, 0.0, 0.0, splashed(PLAIN[what])))
        for k, strokes in kit("F", rng, LARGE[0]).items():
            drums[k - STEPS] += strokes
        return [Play((begins + 4 + i) / 2, 0.42, n.midi, 0.9, quick=1.0, desk=thrown(PLAIN["tune"], 1.1)) for i, n in enumerate(self.first)]

    def fits(self, n: breaks.Note) -> bool:
        """Whether the echo can have a note: it goes on over the next chord."""
        return n.midi % 12 in self.chord_at((n.t + 2.5) % self.tune.beats)

    def sung(self, pass_i: int, i: int, sign: str, rng: random.Random) -> list[Play]:
        """The tune's notes in two of its bars, as many as the desk lets through."""
        who, own = self.who(pass_i), self.tune.between(PAIR * i, PAIR * (i + 1))
        runs, desk, out = len(own) > 8, PLAIN["tune"], []
        if sign == "." and self.pull > 0.9:  # who wants to keep the tune gets the most of it
            sign = "f"
        if sign == "." or not own:
            return []
        last = pass_i % len(self.ROUND) == len(self.ROUND) - 1 and i == self.pairs - 1
        if sign == "*" and not last:
            kept = own
        elif runs and not last:
            kept = own[:3] if sign == "f" else own[-3:]
        else:
            kept = own[:1] if last or sign == "f" or len(own) == 1 else own[1:]
        alone = self.mixes[who]["bass"][i] == "."
        after = min((n.t for n in self.tune.melody if n.t > own[-1].t), default=self.tune.beats)
        room = after - own[-1].end > 1 - EPS or i % 4 == 3  # for the echo of a run's last notes: before the tune goes on, or where eight bars end
        for n in kept:
            j = own.index(n)
            if runs and n.dur < 1 - EPS and not last:
                on = j % 3 == 0 if self.threes else n.t % 1 < EPS
                out.append(Play(n.t, 0.88 * n.dur, n.midi, (0.95 if on else 0.72) * (0.92 + 0.012 * min(j, 24)), quick=1.0, late=max(0.0, rng.gauss(0.004, 0.002)),
                                desk=thrown(desk) if sign != "*" or (room and j >= len(own) - 3) else desk))
                continue
            nxt = own[j + 1].t if j + 1 < len(own) else PAIR * (i + 1)
            if not last and (n.dur < 2 - EPS or (sign == "l" and len(own) == 1)):  # what leads on
                out.append(Play(n.t, 0.85 * n.dur, n.midi, 0.85, quick=0.9, late=rng.uniform(0.004, 0.012),
                                desk=thrown(desk, 0.9) if self.fits(n) else desk))
                continue
            if sign == "f" or last:  # a stroke of it, and the echo
                out.append(Play(n.t, 1.1 if last else 0.9, n.midi, 1.0, quick=0.9, late=0.006, desk=thrown(desk, 1.1 if last else 1.0)))
                continue
            graced = rng.random() < 1.6 * (1 - self.pull)
            if graced:  # crushed in from the scale's next note under it
                scale = self.scales[int(n.t) % len(self.scales)]
                under = next(m for m in range(n.midi - 1, n.midi - 4, -1) if m % 12 in scale or m == n.midi - 3)
                out.append(Play(n.t, 0.14, under, 0.6, quick=1.0, desk=desk))
            long = min(some(min(nxt, n.end) - n.t - 0.6, min(nxt, n.end) - n.t), 5.0 if who == "the tune" else 3.6)
            out.append(Play(n.t, long, n.midi, 1.2 if n is own[0] and i in (0, self.half) else 0.95, quick=0.6, late=0.05 if graced else rng.uniform(0.01, 0.025),
                            desk=thrown(desk, 0.8) if alone else thrown(desk, 0.3) if who == "everyone" else desk))
        return out

    def chords_in(self, i: int, sign: str, who: str, keys: dict, rng: random.Random) -> list[Play]:
        """The organ's strokes, into `keys`, and the guitar's, which are the band's second line."""
        guitar: list[Play] = []

        def stroke(k: int, notes: list[int], v: float, long: float, how) -> None:
            keys[STEPS * i + k].append((notes, v, long, how(PLAIN["organ"])))

        def chop(k: int, how, v: float = 1.0) -> None:
            pcs = self.chord_at(PAIR * i + k / 2)
            stroke(k, near(pcs, 64), v, 0.55, how)
            for j, m in enumerate(near(pcs, 71)):
                guitar.append(Play(PAIR * i + k / 2, 0.3, m, v * rng.uniform(0.86, 0.96), quick=1.0, late=0.006 * j, desk=how(PLAIN["guitar"])))

        time = self.times((2,) if i % 2 else (6, 10, 14), i)  # where the echo of a stroke is gone by the next chord, if each lasts for four bars
        if sign == "!":
            chop(0, lambda d: thrown(splashed(d, 0.8)))
        elif sign == "-":
            chop(2, thrown)
        elif sign == "e":
            chop(2 if i % 4 == 0 else rng.choice(time), thrown)
        elif sign in "xcvw":
            often = 0.3 if i % 2 else 0.6
            out = (time[-1] if i % 4 == 2 else None) if who == "the tune" else rng.choice(time) if sign in "xc" and rng.random() < often else None
            for k in range(STEPS):
                cut = KNOB[7 - 8 * i // self.half] if sign == "v" else turned(k) if sign == "w" else 0
                turn = lambda d, cut=cut: d._replace(cut=max(d.cut, cut))
                if k % 4 == 2:
                    chop(k, thrown if k == out else turn)
                elif k % 2 and sign != "c":
                    stroke(k, near(self.chord_at(PAIR * i + k / 2), 53)[:2], 0.55, 0.5, turn)
        return guitar

    def times(self, ways: tuple[int, ...], i: int) -> tuple[int, ...]:
        """Of these sixteenths of two bars, those where the chord has the most in common with the one that its echo falls on."""
        chord = lambda k: set(self.chord_at((PAIR * i + k / 2) % self.tune.beats)[:3])
        shared = {k: len(chord(k) & chord(k + 5)) for k in ways}
        return tuple(k for k in ways if shared[k] == max(shared.values()))

    def bass_in(self, i: int, sign: str) -> list[tuple[int, int, float, float, Desk]]:
        """[(sixteenth, MIDI, how many long, how hard, desk)]"""
        t, desk = PAIR * i, PLAIN["bass"]
        if sign == ".":
            return []
        if sign == "t":
            return self.bass_sings(i)
        chords = [self.chord_at(t + k / 2) for k in range(STEPS)]
        if sign == "!":
            return [(0, low(chords[0][0]), 1.6, 1.0, desk)]
        after = (i + 1) % self.pairs
        goal = low(self.chord_at(PAIR * after)[0]) + 12 * (self.line_of(after) == "fall")
        scales = [self.scales[(t + k // 2) % len(self.scales)] for k in range(STEPS)]
        return [(k, m, long, hard, desk) for k, m, long, hard in riffs(RIFFS[self.line_of(i)], chords, goal, scales) if sign != "-" or k < 8]

    def line_of(self, i: int) -> str:
        """Which riff the bass has over these two bars: a riff, and over the next two its answer."""
        if i == self.pairs - 1:
            return "home"
        return (("fall", "under") if self.second_part(i) else ("rise", "answer"))[i % 2]

    def bass_sings(self, i: int) -> list[tuple[int, int, float, float, Desk]]:
        """The tune, where a bass has it. A long note is struck again every six sixteenths: its string does not sing on."""
        first, out = self.tune.melody[0].midi, []
        down = first - 36 - (first - 36) % 12
        beyond = lambda d: sum(not LOWEST <= n.midi - d <= HIGHEST for n in self.tune.between(0, PAIR * self.half))  # it has the first half
        down = min((down, down + 12, down - 12), key=beyond)
        for n in self.tune.between(PAIR * i, PAIR * (i + 1)):
            k, long, midi = round(2 * (n.t - PAIR * i)), 2 * n.dur, n.midi - down
            midi += 12 * (midi < LOWEST) - 12 * (midi > HIGHEST)
            for again in range(0, max(1, math.ceil(long)), 6):
                out.append((k + again, midi, min(6.0, long - again) - (0.7 if long > 2 else 0.25 * min(1, long)),
                            1.0 if k % (3 if self.threes else 4) == 0 or long > 2 else 0.85, PLAIN["bass"]))
        return out

    def second_part(self, i: int) -> bool:
        return any(a <= 2 * i < b for a, b in self.others)

    def drums_in(self, i: int, signs: str, who: str, rng: random.Random) -> dict[int, list]:
        sign = signs[i]
        large = sign in "-F" or i == self.pairs - 1
        fill = () if sign in ".!" else rng.choice(LARGE) if large else rng.choice(SMALL) if i % 4 == 3 else ()
        top = "splash" if sign not in ".F!" and i in (0, self.half) else ""
        drop = "splash" if i % 4 == 0 else "throw" if who != "the tune" and rng.random() < 0.35 else ""
        return kit(sign, rng, fill, top, drop)


PRESET = ("The tune in two", "Riddim", "Dub band", {})
add(Genre(NAME, "a harmonica in a melodica's place, an organ, a guitar, a bass, drums, and the mixing desk", arrange, Version, PRESET))
