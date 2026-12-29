"""A tune in another metre: a waltz in four, a reel in three, anything in five or in seven.

What is kept is the tune: its notes in their order, the long ones long and the strong ones strong, and its chords under them. What gives is time.
Each bar of the tune becomes a bar of another length (`CYCLES`), and some of its beats are longer or shorter than they were, or gone. There are not
many ways to do that to a bar. Each has a price (`price`): for a note that is lost, the more the more the bar leans on it; for one that comes off the
beat that was on it; for a chord that changes between two beats; for haste. The cheapest is taken, and bars with the same rhythm are all treated alike,
or a tune would no longer sound like itself when it comes back to something.

Seven is a bar of four and a bar of three: so a waltz has every other bar as it was, and a tune in four too. A band that wants other bars asks for them
(`recast` takes any lengths, of whole beats or halves: `(3.5, 3.5)` is two bars of 7/8).

A tune in another metre is a tune like the others, "Red Wing in three", and can be put in a genre (ambient/genres.py) if its band has that metre.
"""

import itertools
import math
from dataclasses import replace
from functools import lru_cache

from . import breaks, tunes
from .genres import EPS, LONGEST, figure, run_on, stretches, twice, written_once

WORDS = {3: "three", 4: "four", 5: "five", 7: "seven"}
CYCLES = {3: (3,), 4: (4,), 5: (5,), 7: (4, 3)}  # how many beats each of the tune's bars has then, over and over: one of the new bars
FASTEST = 150  # beats a minute, if the tune is not laid in two; and only one in four is (ambient/material.py)


# One bar

@lru_cache(None)
def ways(beats: int, long: float) -> tuple[tuple[float, ...], ...]:
    """How long each beat of a bar can be, for the bar to last `long`: shorter ones or none, or longer ones, but not both."""
    lengths = (0, 0.5, 1) if long < beats else (1, 1.5, 2, 3)
    return tuple(w for w in itertools.product(lengths, repeat=beats) if abs(sum(w) - long) < EPS)


def leans(long: float) -> tuple[float, ...]:
    """The beats that a bar leans on, after its first."""
    return {4: (2,), 5: (3,), 3.5: (2,)}.get(long, ())


def lost(length: float, off: float) -> bool:
    """Whether a note `off` a beat's beginning is gone when that beat is so long."""
    return length == 0 or length < 1 and off > EPS


def price(way: tuple[float, ...], notes: list[breaks.Note], changes: tuple[float, ...], long: float, after: int | None) -> float:
    """What a way costs a bar, whose notes begin at beats from its own first. `changes`: where in it a chord does. `after`: the note that follows the bar."""
    begins = [0.0, *itertools.accumulate(way)]
    out, kept = 0.0, []
    for i, n in enumerate(notes):
        beat, off = int(n.t + EPS), n.t % 1 if n.t % 1 < 1 - EPS else 0.0
        length = way[beat]
        if lost(length, off):
            out += (6 if n.t < EPS else 2.6 if beat == 2 and off < EPS else 1.8 if off < EPS else 1.0) + 0.5 * (n.dur > 1 + EPS)
            continue
        kept.append(n.midi)
        there = begins[beat] + off * length
        if off < EPS and there % 1 > EPS:
            out += 0.7  # it was on the beat
        if off > EPS and length == 1.5:
            out += 3  # it would be nowhere
        if off < EPS and beat == 2 and len(way) == 4 and leans(long) and there not in leans(long):
            out += 0.5
        if length > 1 and n.dur < 1.5:  # what goes by quickly is held up; a long note has time
            out += 0.45 * (length - 1) * (1.6 if n.dur < 1 - EPS else 1)
        if length < 1 and n.dur < 1.5:
            out += 0.3 if beat else 0.6  # least of all where the bar begins
    line = [*kept, *([after] if after is not None else [])]
    was = [*(n.midi for n in notes), *([after] if after is not None else [])]
    leap = lambda x: max([abs(b - a) for a, b in zip(x, x[1:])], default=0)
    out += 0.15 * max(0, leap(line) - max(leap(was), 4))  # nor should it leap where it went by step,
    out += 0.4 * max(0, sum(a == b for a, b in zip(line, line[1:])) - sum(a == b for a, b in zip(was, was[1:])))  # or stand still
    out += sum(2.0 for x in changes if x % 1 < EPS and 0 < x and begins[int(x)] % 1 > EPS and long % 1 < EPS)
    out += sum(1.5 for x in changes if 0 < x < len(way) and way[int(x)] == 0)
    return out + 0.01 * sum(abs(a - b) for a, b in zip(way, way[1:]))  # all else alike, the smoother


# A whole tune

def can(t: tunes.Tune, metre: int | None, genre: str | None = None) -> bool:
    """Whether a tune can be put in another metre than it goes in by itself: any one can, in a genre if that has it, unless whoever made it has not said that
    it may be changed."""
    from .genres import GENRES
    return (metre in CYCLES and bool(t.name in tunes.OWN or t.terms or t.open) and (genre is None or metre in GENRES[genre].metres)
            and metre != goes(t, genre))


def goes(t: tunes.Tune, genre: str | None = None) -> int:
    """The metre that a tune is in if nobody chooses one: its own, or in a genre the one that its band takes for it."""
    from .genres import GENRES
    if genre is None or not GENRES[genre].bars:
        return t.metre
    if (t.name, genre) not in tunes.GOES:
        tunes.GOES[t.name, genre] = round(sum(GENRES[genre].bars(t, None)))
    return tunes.GOES[t.name, genre]


def by_genre(t: tunes.Tune) -> dict[str, int]:
    """The metre that a tune goes in if nobody chooses one, in each genre ("": as it was written)."""
    from .genres import GENRES
    return {g or "": goes(t, g) for g in (None, *GENRES)}


def in_eighths(t: tunes.Tune) -> list[str]:
    """The genres in which seven is two bars of 7/8 for a tune, and not one of four and one of three."""
    from .genres import GENRES
    return [g for g, its in GENRES.items() if its.bars and 7 in its.metres and tuple(its.bars(t, 7)) == (3.5, 3.5)]


def for_band(t: tunes.Tune, genre, metre: int | None = None) -> tunes.Tune:
    """A tune in the bars that a genre's band wants for it (`Genre.bars`), in the metre that somebody chose if there is one: then that is in its name."""
    cycle = tuple(genre.bars(t, metre)) if genre.bars else CYCLES[metre or t.metre]
    its = round(sum(cycle))
    if its not in genre.metres or metre not in (None, its):
        raise ValueError(f"{genre.name} has {cycle} for {t.name}, and was asked for {metre or genre.metres}")
    if cycle != (t.metre,):
        t = put(t, its, cycle)
    return replace(t, name=f"{t.of} in {WORDS[its]}" if metre else t.of, put=metre)


def recast(tune: breaks.Tune, cycle: tuple[float, ...], changes: tuple[float, ...] = ()):
    """The melody with its bars as long as `cycle` says, over and over; and where a beat of the old one is in the new one, as a function.
    `changes`: the beats at which its chords do. A bar of the new tune is one time through the cycle, and the tune has to have a whole number of those."""
    was, many = tune.bar, len(cycle)
    if tune.bars % many or abs(sum(cycle) - round(sum(cycle))) > EPS:
        raise ValueError(f"{tune.bars} bars do not go into {cycle}")
    inside = lambda b: [replace(n, t=n.t - b * was) for n in tune.melody if b * was - EPS <= n.t < (b + 1) * was - EPS]
    alike: dict[tuple, list[tuple]] = {}
    for b in range(tune.bars):
        its, turns = inside(b), tuple(round(x - b * was, 3) for x in changes if b * was - EPS <= x < (b + 1) * was - EPS)
        after = next((n.midi for n in tune.melody if n.t >= (b + 1) * was - EPS), None)
        alike.setdefault((cycle[b % many], tuple((round(n.t, 3), round(n.dur, 3)) for n in its), turns), []).append((b, its, after))
    chosen: dict[int, tuple[float, ...]] = {}
    for (long, _, turns), bars in alike.items():
        found = (1.0,) * was if long == was else min(ways(was, long), key=lambda w: round(sum(price(w, its, turns, long, after) for _, its, after in bars), 6))
        chosen |= {b: found for b, *_ in bars}
    beats = [x for b in range(tune.bars) for x in chosen[b]]
    begins = [0.0, *itertools.accumulate(beats)]

    def place(t: float) -> float:
        i = min(int(t + EPS), len(beats) - 1)
        return begins[i] + max(0.0, t - i) * beats[i]

    out: list[breaks.Note] = []
    for stretch, runs in stretches(tune.notes, was):
        a, b, turn = stretch[0].t, stretch[-1].end, figure([n.midi for n in stretch])
        even = len({round(n.dur, 3) for n in stretch}) == 1
        if runs and even and 2 * turn <= len(stretch) and place(b) - place(a) > b - a + EPS:  # what goes round and round goes round some more
            nxt = next((n.midi for n in tune.melody if n.t >= b - EPS), tune.melody[0].midi)
            out += run_on([replace(n, t=place(a) + n.t - a) for n in stretch], place(b), nxt)
            continue
        there: list[breaks.Note] = []  # with the times that they had
        for n in stretch:
            if not lost(beats[min(int(n.t + EPS), len(beats) - 1)], n.t % 1 if n.t % 1 < 1 - EPS else 0.0):
                there.append(n)
            elif n.how != "double":  # what is lost leaves its time to the note before it, if that went on to there
                last = next((i for i in reversed(range(len(there))) if there[i].how != "double"), None)
                if last is not None and abs(there[last].end - n.t) < EPS:
                    there[last] = replace(there[last], dur=n.end - there[last].t)
        out += [replace(n, t=place(n.t), dur=place(n.end) - place(n.t)) for n in there]
    lines, at = {0}, 0
    for p in tune.parts:
        at += p
        if at % many == 0:
            lines.add(at // many)
    edges = sorted(lines | {tune.bars // many})
    return replace(tune, bars=tune.bars // many, bar=round(sum(cycle)), cycle=tuple(cycle), parts=tuple(b - a for a, b in zip(edges, edges[1:])),
                   notes=sorted(out, key=lambda n: n.t)), place


def pace(t: tunes.Tune, metre: int) -> tuple[int, float]:
    """How a tune is laid then, and its beats a minute. Between three and four a bar lasts as long as it did; in five and seven a beat does."""
    bpm = (50 + 100 * t.tempo) * t.k * (metre / t.metre if {metre, t.metre} == {3, 4} else 1)
    k = 2 if metre == 4 and bpm > FASTEST else 1
    return k, max(50.0, min(float(FASTEST), bpm / k))


def put(t: tunes.Tune, metre: int, cycle: tuple[float, ...] | None = None) -> tunes.Tune:
    """A tune as it was written, in another metre. `cycle`: with other bars than those that this one has here."""
    cycle = cycle or CYCLES[metre]
    if t.melody.bars % len(cycle):
        t = twice(t)
    at = [0.0, *itertools.accumulate(e["beats"] * t.k for e in t.loop)]
    m, place = recast(t.melody, cycle, tuple(at[:-1]))
    k, bpm = pace(t, metre)
    its = [{**{x: v for x, v in e.items() if x != "tune"}, "beats": round((place(b) - place(a)) / k, 3)} for e, a, b in zip(t.loop, at, at[1:])]
    loop = written_once([e for e in its if e["beats"] > EPS])
    loop = [x for e in loop for x in ([e] if e["beats"] <= LONGEST else math.ceil(e["beats"] / LONGEST) * [{**e, "beats": e["beats"] / math.ceil(e["beats"] / LONGEST)}])]
    return tunes.signed(replace(t, name=f"{t.name} in {WORDS[metre]}", metre=metre, k=k, tempo=(bpm - 50) / 100, loop=loop, melody=m, put=metre,
                                credit=f"{t.credit}; put in {WORDS[metre]} here"))
