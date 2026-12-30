"""A melody with some of its properties kept and others disturbed, for experiments on what a tune is known by; and how much of one
melody there is in another (tunes.md).

Seven properties, each with places of its own kind. The rhythm: the bars, and when their notes begin. The contour: the steps from one
note to the next, and which way they go. The intervals: the same steps, and how large they are, counted in steps of the scale. The
strong beats: the notes that begin there, and their pitch. The arrivals: the note that each phrase lands on. The ornaments: the
notes that are slid to, hammered on, pulled off or doubled. The chords: each note, and whether it is in the chord under it.

A property is disturbed by a dose: the share of its places at which it is to be otherwise. Which these are is thrown for with dice of
their own, so a larger dose has the places of a smaller one and some more, whatever is asked of the other properties. What is
kept is kept everywhere. What is neither changes as little as the rest allows: each change has a cost, and of all the melodies that do
what was asked the cheapest is taken (Viterbi's way through them); between those that are as good the dice decide. A phrase that
plays an earlier one again is altered as that one was, wherever it can be.
"""

import math
from bisect import bisect_right
from dataclasses import replace
from functools import cached_property

from . import asked, breaks, form, harmonise, material, music
from .breaks import EPS, LEGATO, Note
from .dice import Own
from .form import number
from .state import Invalid

PROPERTIES = ("rhythm", "contour", "intervals", "strong", "arrivals", "ornaments", "chords")
MELODY = PROPERTIES[:-1]  # those that are the melody's alone
CALLED = {"rhythm": "rhythm", "contour": "contour", "intervals": "intervals", "strong": "strong beats", "arrivals": "arrivals",
          "ornaments": "ornaments", "chords": "relation to the chords"}
NEVER = math.inf
MUST = 1000.0  # what it costs if a place that was chosen stays as it was
STAY = 100.0  # ... if another of its kind does not
AGAIN = 8.0  # ... if a note is not altered as the one that it plays again
COSTS = {"contour": 3.0, "intervals": 1.0, "strong": 3.0, "arrivals": 6.0, "ornaments": 2.0, "chords": 2.0}  # ... if one of a kind nobody asked about does not
MOVED, FAR, OUT, LUCK = 0.5, 0.1, 2.0, 1.5  # ... another pitch at all, each step of the scale that it is away, each half step out of the tune's range, and what the dice add at most
LEAP, LEVEL, TOO_MUCH = 0.3, 3.0, 0.2  # ... each step of the scale beyond a fifth, a step that is turned round and stays level, each step of the scale by which one is larger or smaller than needed
WIDER = 7  # half steps that a melody can go beyond its range, above and below
TRIES, CLOSE = 4, 0.01  # how often it is tried to come so close to the share that was asked for
SCALE = 12  # a step of the scale is counted as twelve: a note between two of its notes is part of the way

# How a beat can be divided: where in it notes begin, and what each costs that the tune has not. The tune's own cost nothing
CELLS = {(): 0.0, (0.0,): 0.0, (0.0, 0.5): 0.0, (0.0, 0.75): 0.4, (0.0, 0.25, 0.5): 0.4, (0.0, 0.5, 0.75): 0.4, (0.0, 0.25, 0.5, 0.75): 0.4, (0.5,): 1.0}
UNMOVED, DIVIDED = 0.6, 2.0  # what a note costs that comes when it came, in a bar of which another rhythm is asked, and what the dice add to a beat at most


def alter(tune, *, seed, rhythm=None, contour=None, intervals=None, strong=None, arrivals=None, ornaments=None, chords=None, keep=()) -> dict:
    """A tune like this one, with some of its properties disturbed, each by its dose from 0 to 1, and others kept."""
    laid = material.inspect(tune)
    given = {"rhythm": rhythm, "contour": contour, "intervals": intervals, "strong": strong, "arrivals": arrivals, "ornaments": ornaments, "chords": chords}
    doses = {k: asked.number(x, k, 0, 1) for k, x in given.items() if x is not None}
    kept = asked.names([keep] if isinstance(keep, str) else list(keep) if isinstance(keep, tuple) else keep, "keep", (*PROPERTIES, "melody"))
    kept = {*kept, *(MELODY if "melody" in kept else ())} - {"melody"}
    if both := [k for k in doses if doses[k] and k in kept]:
        raise Invalid(f"its {CALLED[both[0]]} cannot be kept and disturbed at once")
    seed = asked.seed(seed)
    work = Alter(material.read(laid), seed, {k: x for k, x in doses.items() if k not in kept}, kept)
    out = work.done(laid)
    changed = [CALLED[k] for k in PROPERTIES if any(step.get(k) for step in out["altered"])]
    if out["credit"] and changed:
        out["credit"] = {**out["credit"], "text": f"{out['credit']['text'].partition('; altered: ')[0]}; altered: {', '.join(changed)}"}
    return out


class Steps:
    """The notes of a key's scale by their number, twelve to each: what is between two of them is part of the way."""

    def __init__(self, key: int, slots):
        self.key, self.slots = key, tuple(slots)

    def of(self, midi: int) -> int:
        octave, pc = divmod(midi - self.key, 12)
        i = bisect_right(self.slots, pc) - 1
        gap = (*self.slots, 12)[i + 1] - self.slots[i]
        return SCALE * (len(self.slots) * octave + i) + round(SCALE * (pc - self.slots[i]) / gap)

    def below(self, midi: int, by: int) -> int:
        """The scale's note that is so far below another, or the nearest to that."""
        octave, i = divmod(min(math.floor((self.of(midi) - by) / SCALE + 0.5), math.ceil(self.of(midi) / SCALE) - 1), len(self.slots))
        return self.key + 12 * octave + self.slots[i]


class Melody:
    """A tune's melody, one note after another. What goes along with a note, a double stop's, is left to it."""

    def __init__(self, t: material.Brought):
        m = self.laid = t.melody
        self.t, self.notes, self.along = t, [], []
        for n in (*m.lead, *m.notes):
            if n.how == "double":
                self.along[-1].append(n)
            else:
                self.notes.append(n), self.along.append([])
        if not self.notes:
            raise Invalid("it has chords and no melody: there is nothing to alter or to compare")
        self.steps, self.leads = Steps(m.key, t.slots), len([n for n in m.lead if n.how != "double"])
        self.names = [n.id + ("@0" if i < self.leads else "") for i, n in enumerate(self.notes)]
        lands = {id(m.arrival(j)) for j in range(len(m.cuts))}
        self.arrivals = {i for i, n in enumerate(self.notes) if id(n) in lands}

    def strong(self, t: float) -> bool:
        """Whether a beat is a strong one of its bar."""
        lines = self.laid.lines
        top = lines[max(0, bisect_right(lines, t + EPS) - 1)] if t > -EPS else -self.laid.bar
        return breaks.strong(t - top, self.laid.bar)

    def chord(self, t: float) -> tuple[int, ...]:
        """The chord on a beat. Those before the first are at the end of the tune, where its pickup is once it is played again."""
        t = t if t > -EPS else t + self.laid.beats
        return next(pitches for beat, _, pitches in reversed(self.t.chords) if beat <= t + EPS)

    def ornament(self, i: int) -> tuple:
        """How a note is adorned: how it is played, from how far below it is slid into, and how far below it others go along."""
        n = self.notes[i]
        return n.how, n.bend, tuple(self.steps.of(n.midi) - self.steps.of(x.midi) for x in self.along[i])


PLAIN = ("pick", 0, ())


class Alter(Melody):
    """A melody while it is altered: `notes` as they were, and `now` as they are."""

    def __init__(self, t: material.Brought, seed: str, doses: dict[str, float], keep: set[str]):
        super().__init__(t)
        self.seed, self.doses, self.keep, self.now = seed, doses, keep, list(self.notes)
        self.chosen: dict[str, set[int]] = {}  # where each property is to be otherwise
        self.came: dict[str, set[int]] = {}  # and where it has come to be, which can be more: one brings another about
        self.there: dict[str, int] = {}  # how many places each has
        self.aimed: set[str] = set()  # those of which any place was chosen
        self.beats: dict[int, int | None] = {}  # a note that was on a strong beat -> the one that is there now, if any
        self.chart, self.steps_cost = list(t.chords), {}

    def luck(self, what: str, *where) -> float:
        return Own(" ".join((self.seed, what, *map(str, where)))).random()

    @cached_property
    def known(self) -> list[str]:
        """What each note's dice are known by: its name, or that of the note that it plays again."""
        m, first, out = self.laid, {}, []
        for i, n in enumerate(self.notes):
            j = root = m.phrase_of(n.t) if i >= self.leads else None
            while root is not None and m.repeats(root) is not None:
                root = m.repeats(root)
            here = (root, root is not None and round(n.t - m.span(j)[0], 6), n.midi)
            out.append(first.setdefault(here, self.names[i]) if root is not None else self.names[i])
        return out

    def step_known(self, i: int) -> str:
        return f"{self.known[i]} {self.known[i + 1]}"

    def choose(self, what: str, places: dict, can: set, more: int = 0) -> set:
        """Where a property is to be otherwise: at the share of its places that was asked for, first of all where it can be. All that play
        the same again are taken together. `more`: so many places more, or fewer."""
        same: dict[str, list] = {}
        for place, known in places.items():
            same.setdefault(known, []).append(place)
        self.there[what], out = len(places), set()
        for known in sorted(same, key=lambda k: (not can & set(same[k]), self.luck(what, k))):
            if len(out) + len(same[known]) / 2 > self.doses[what] * len(places) + more + EPS:
                break
            out |= set(same[known])
            self.aimed.add(what)
        return out

    def cost(self, what: str, chosen: bool, changed: bool) -> float:
        """What it costs that a property is changed at a place, or is not, if that was chosen or if not."""
        if what in self.keep:
            return NEVER if changed else 0.0
        if what not in self.doses:
            return COSTS[what] if changed else 0.0
        if chosen:
            return 0.0 if changed else MUST
        return STAY if changed else 0.0

    def done(self, laid: dict) -> dict:
        """The tune as it is then, laid out as `laid` was."""
        if "rhythm" in self.doses:
            self.rhythm()
        if any(self.doses.get(k) for k in ("contour", "intervals", "strong", "arrivals")) or self.doses.get("chords") and not set(MELODY) <= self.keep:
            self.pitches()
        elif self.doses.get("chords"):
            self.other_chords()
        self.adorn()
        for what in self.doses:
            if self.doses[what] and not self.came.get(what):
                raise Invalid(self.why(what))
        notes = []
        for i, n in enumerate(self.now):
            notes.append({"id": n.id, "beat": n.t, "beats": n.dur, "midi": n.midi, "how": n.how, **({"bend": n.bend} if n.bend else {})})
            notes += [{"beat": x.t, "beats": x.dur, "midi": x.midi, "how": "double"} for x in self.along[i]]
        where = {id(n): i for i, n in enumerate(self.notes)}
        lands = [self.laid.arrival(j) for j in range(len(self.laid.cuts))]
        phrases = [{**p, "arrival": self.now[where[id(n)]].t if n else None} for p, n in zip(laid["phrases"], lands)]
        spelt = music.spell(self.t.key, self.t.slots)
        chart = [{"beat": beat, "beats": beats, "name": music.chord_symbol(list(p), spelt), "pitches": list(p)} for beat, beats, p in self.chart]
        steps = [*(laid.get("altered") or ()), {"seed": self.seed, **self.doses, "keep": [k for k in PROPERTIES if k in self.keep]}]
        return material.inspect({**laid, "notes": notes, "phrases": phrases, "chords": chart, "altered": steps})

    def why(self, what: str) -> str:
        """Why nothing came of what was asked."""
        there = self.there.get(what, 0)
        if not there:
            return {"ornaments": "it has no ornaments: no note is slid to, hammered on, pulled off or doubled", "strong": "no note of it begins on a strong beat",
                    "arrivals": "no phrase of it lands on a note"}.get(what, "it has one note, and no steps")
        if what not in self.aimed:
            return (f"a dose of {number(self.doses[what])} is too little to change its {CALLED[what]}: there {'are' if there > 1 else 'is'} {there} "
                    f"place{'s' * (there > 1)}, and those that play the same again change together")
        kept, others = (" and ".join(CALLED[k] for k in PROPERTIES if k in x and k != what) for x in (self.keep, self.doses))
        return f"its {CALLED[what]} cannot be otherwise" + (f" while its {kept} stay as they are" if kept else "") + (f", not with these doses of its {others}" if others else "")

    # When the notes come

    def rhythm(self) -> None:
        """Other times for the notes of some bars, as many in each as before. What is on the strong beats stays there, if it can."""
        lines = [*([math.floor(self.notes[0].t + EPS)] if self.leads else []), *self.laid.lines]
        bars = [[i for i, n in enumerate(self.notes) if t0 - EPS <= n.t < t1 - EPS] for t0, t1 in zip(lines, lines[1:])]
        places = {b: " ".join(f"{self.known[i]}+{number(round(self.notes[i].t - lines[b], 6))}" for i in bar) for b, bar in enumerate(bars) if bar}
        own = {tuple(round(n.t - beat, 6) for n in self.notes if beat - EPS <= n.t < beat + 1 - EPS) for beat in range(lines[0], lines[-1])}
        cells = sorted({**CELLS, **dict.fromkeys(own, 0.0)}.items())
        found = {b: self.divided(bars[b], lines[b], lines[b + 1], known, cells) for b, known in places.items()}
        self.came["rhythm"] = {b for b in self.choose("rhythm", places, {b for b in found if found[b]}) if found[b]}
        times = {i: t for b in self.came["rhythm"] for i, t in zip(bars[b], found[b])}
        ends = [*(n.t for n in self.notes[1:]), self.laid.beats]
        now = [times.get(i, n.t) for i, n in enumerate(self.notes)]
        for i, (n, was, then) in enumerate(zip(self.notes, ends, [*now[1:], self.laid.beats])):
            if abs(now[i] - n.t) > EPS or abs(then - was) > EPS:
                gap, new = was - n.t, then - now[i]
                lasts = n.dur + new - gap if n.dur >= gap - EPS else n.dur if i in self.arrivals and "arrivals" in self.keep else n.dur * new / gap
                self.now[i] = replace(n, t=round(now[i], 6), dur=max(1 / 64, round(lasts, 6)))

    def divided(self, bar: list[int], t0: int, t1: int, known: str, cells: list) -> list[float] | None:
        """Another way for a bar's notes to come, beat by beat; None if there is none."""
        best = {(0, False): (0.0, ())}  # how many have come, and whether any came at another time -> what that costs, and when they did
        for b in range(t0, t1):
            then: dict = {}
            for (used, moved), (so_far, times) in best.items():
                for cell, price in cells:
                    if used + len(cell) > len(bar):
                        continue
                    cost = so_far + price + DIVIDED * self.luck("rhythm", known, b - t0, *cell)
                    cost += sum(self.at(i, b + x) for i, x in zip(bar[used:], cell))
                    if cost < NEVER:
                        now = moved or any(abs(self.notes[i].t - b - x) > EPS for i, x in zip(bar[used:], cell))
                        key = (used + len(cell), now)
                        if key not in then or cost < then[key][0]:
                            then[key] = (cost, (*times, *(b + x for x in cell)))
            best = then
        return list(best[len(bar), True][1]) if (len(bar), True) in best else None

    def at(self, i: int, t: float) -> float:
        """What it costs that a note comes on this beat."""
        n, stays = self.notes[i], abs(self.notes[i].t - t) < EPS
        cost = UNMOVED if stays else 0.0
        if not stays and (self.strong(n.t) or "strong" in self.keep and self.strong(t)):
            cost += NEVER if "strong" in self.keep else STAY if "strong" in self.doses else COSTS["strong"]
        if i in self.arrivals and not stays:
            cost += NEVER if "arrivals" in self.keep else COSTS["arrivals"]
        if "arrivals" in self.keep and i - 1 in self.arrivals and t < min(self.notes[i - 1].end, n.t) - EPS:
            cost += NEVER
        if (n.midi % 12 in self.chord(t)) != (n.midi % 12 in self.chord(n.t)):
            cost += NEVER if "chords" in self.keep else COSTS["chords"]
        return cost

    # Which notes they are

    def pitches(self) -> None:
        """Other pitches, where what was asked needs them."""
        n = len(self.notes)
        within = [x.midi % 12 in self.chord(x.t) for x in (self.notes if "chords" in {*self.doses, *self.keep} else self.now)]
        on = {round(x.t, 6): i for i, x in enumerate(self.now)}
        self.beats = {i: on.get(round(x.t, 6)) for i, x in enumerate(self.notes) if self.strong(x.t)}
        places = {"contour": {i: self.step_known(i) for i in range(n - 1)}, "intervals": {i: self.step_known(i) for i in range(n - 1)},
                  "strong": {i: self.known[i] for i in self.beats},
                  "arrivals": {i: self.known[i] for i in sorted(self.arrivals)},
                  "chords": dict(enumerate(self.known))}
        asked_for = [k for k in places if k in self.doses]
        self.chosen |= {k: set(places[k]) for k in asked_for}
        most = self.otherwise(places, within, self.alike(places, within))  # with all of them asked for: where it can be done at all
        more, tried, before = dict.fromkeys(asked_for, 0), [], None
        for _ in range(TRIES):  # what is done at one place can bring it about at another: then with fewer of them
            chosen = {k: self.choose(k, places[k], most[k], more[k]) for k in asked_for}
            if chosen == before:
                break
            self.chosen, before = {**self.chosen, **chosen}, chosen
            found = self.alike(places, within)
            done = self.otherwise(places, within, found)
            beside = {k: len(done[k]) - math.floor(self.doses[k] * len(places[k]) + 0.5) for k in asked_for}
            none = sum(1 for k in asked_for if self.doses[k] and not done[k])  # one where nothing came of something that was asked is the last to be taken
            tried.append((none, sum(abs(x) / len(places[k]) for k, x in beside.items() if x), len(tried), found, {k: done[k] for k in asked_for}))
            if all(abs(x) <= CLOSE * len(places[k]) for k, x in beside.items()):
                break
            more = {k: more[k] - x for k, x in beside.items()}
        *_, found, came = min(tried)
        self.came |= came
        self.now = [replace(x, midi=m) for x, m in zip(self.now, found)]

    def up(self, line: list[int]) -> int:
        """How many half steps a melody is higher, if all of it is: it is the same melody still."""
        by = {m - n.midi for n, m in zip(self.notes, line)}
        return by.pop() if len(by) == 1 else 0

    def alike(self, places: dict, within: list[bool]) -> list[int]:
        """The cheapest, and in what plays the same again the same, if it can be. Not the same melody, higher or lower, if there is another."""
        found, first = self.cheapest(places, within), {}
        if up := self.up(found):
            for i in sorted(range(len(found)), key=lambda i: self.luck("up", i))[:4]:
                if other := self.cheapest(places, within, unlike=(i, up)):
                    return other
        like = [first.setdefault(known, i) for i, known in enumerate(self.known)]
        return found if all(found[i] == found[j] for i, j in enumerate(like)) else self.cheapest(places, within, [found[j] for j in like])

    def otherwise(self, places: dict, within: list[bool], line: list[int]) -> dict[str, set[int]]:
        """Where each property is not as it was. If all of it is as much higher or lower, it is the same melody still."""
        was, now = [self.steps.of(n.midi) for n in self.notes], [self.steps.of(m) for m in line]
        size = lambda x, i: x[i + 1] - x[i]
        up = self.up(line)
        return {"contour": {i for i in places["contour"] if sign(size(was, i)) != sign(size(now, i))},
                "intervals": {i for i in places["intervals"] if abs(size(was, i)) != abs(size(now, i))},
                "strong": {i for i, j in self.beats.items() if j is None or line[j] != self.notes[i].midi + up}, "arrivals": {i for i in places["arrivals"] if line[i] != self.notes[i].midi + up},
                "chords": {i for i in places["chords"] if (line[i] % 12 in self.chord(self.now[i].t)) != within[i]}}

    def cheapest(self, places: dict, within: list[bool], like: list[int] | None = None, unlike: tuple[int, int] | None = None) -> list[int] | None:
        """The melody, a pitch for each note, that does what was asked and changes the least besides. `like`: the pitches that it would
        better have. `unlike`: a note, and how many half steps it must not be higher; then there may be none."""
        lows, highs = min(n.midi for n in self.notes), max(n.midi for n in self.notes)
        span = range(lows - WIDER, highs + WIDER + 1)
        at = {m: self.steps.of(m) for m in span}
        inside = [m for m in span if at[m] % SCALE == 0]
        dice: dict[str, dict[int, float]] = {}
        turned, sized, adorned = (self.chosen.get(k, ()) for k in ("contour", "intervals", "ornaments"))
        beat_of = {j: i for i, j in self.beats.items()}  # a note -> the one that was on the strong beat where it is now

        def alone(i: int, m: int) -> float:
            n, cost = self.notes[i], 0.0
            if unlike == (i, m - n.midi):
                return NEVER
            if m != n.midi:
                cost += MOVED + FAR * abs(at[m] - at[n.midi]) / SCALE + OUT * max(0, lows - m, m - highs) + LUCK * dice[self.known[i]][m]
            for what, j in (("strong", beat_of.get(i)), ("arrivals", i if i in self.arrivals else None)):
                if j is not None:
                    here, was = j in self.chosen.get(what, ()), self.notes[j].midi
                    cost += self.cost(what, here, m % 12 != was % 12 if here else m != was)
            cost += self.cost("chords", i in self.chosen.get("chords", ()), (m % 12 in self.chord(self.now[i].t)) != within[i])
            return cost + AGAIN * (like is not None and m != like[i])

        def step(kind: tuple, d: int, half: int) -> float:
            was, turn, size, how, was_half = kind
            cost = self.cost("contour", turn, sign(d) != sign(was)) + self.cost("intervals", size, abs(d) != abs(was))
            if turn and was and not d:
                cost += LEVEL
            cost += LEAP * max(0, abs(d) - max(4 * SCALE, abs(was))) / SCALE + TOO_MUCH * max(0, abs(abs(d) - abs(was)) - SCALE) / SCALE
            if how and not reaches(how, half) and half != was_half:
                cost += self.cost("ornaments", False, True)
            return cost

        best: dict[int, float] = {}
        came: list[dict[int, int]] = []
        for i, n in enumerate(self.notes):
            if self.known[i] not in dice:
                rng = Own(f"{self.seed} pitch {self.known[i]}")
                dice[self.known[i]] = {m: rng.random() for m in span}
            may = {m: x for m in (inside if at[n.midi] % SCALE == 0 else span) if (x := alone(i, m)) < NEVER}
            if not i:
                best = may
                continue
            last, legato = self.notes[i - 1], n.how in LEGATO and i not in adorned
            kind = (at[n.midi] - at[last.midi], i - 1 in turned, i - 1 in sized, n.how if legato else None, n.midi - last.midi if legato else 0)
            steps = self.steps_cost.setdefault(kind, {})  # what steps from one pitch to another cost, for all that are alike
            then, via = {}, {}
            for m, own in may.items():
                least, by = NEVER, None
                for before, so_far in best.items():
                    key = (at[m] - at[before], m - before)
                    x = steps.get(key)
                    if x is None:
                        x = steps[key] = step(kind, *key)
                    if so_far + x < least:
                        least, by = so_far + x, before
                if by is not None:
                    then[m], via[m] = least + own, by
            best = then
            came.append(via)
        if not best:
            return None
        m = min(best, key=best.get)
        line = [m]
        for via in reversed(came):
            line.append(m := via[m])
        return line[::-1]

    # How they are played

    def adorn(self) -> None:
        """The ornaments: where they were, if they can be played there still, and those that were chosen on other notes. What goes along
        with a note goes with it."""
        had = {i: x for i in range(len(self.notes)) if (x := self.ornament(i)) != PLAIN}
        places = {i: self.known[i] for i in had}
        if "ornaments" in self.doses and had:
            self.came["ornaments"] = self.chosen["ornaments"] = self.choose("ornaments", places, set(places))
        moved, has = self.chosen.get("ornaments", set()), {}
        for i in had:
            if i not in moved:
                has[i] = had[i]
        for i in sorted(moved):
            free = [j for j in range(len(self.notes)) if j not in had and j not in has and self.playable(j, had[i])]
            if free:
                j = min(free, key=lambda j: (self.laid.phrase_of(self.notes[j].t) != self.laid.phrase_of(self.notes[i].t), self.luck("ornaments", self.known[i], self.known[j])))
                has[j] = had[i]
        step = lambda notes, i: notes[i].midi - notes[i - 1].midi if i else 0
        for i, n in enumerate(self.now):
            how, bend, below = has.get(i, PLAIN)
            as_it_was = i in had and i not in moved
            if as_it_was and how in LEGATO and not reaches(how, step(self.now, i)) and step(self.now, i) != step(self.notes, i):
                how = "pick"
            self.now[i] = replace(n, how=how, bend=bend if how == "slide-in" else 0)
            if as_it_was:
                longer, stays = n.dur / self.notes[i].dur, n.midi == self.notes[i].midi
                self.along[i] = [replace(x, t=n.t, dur=round(x.dur * longer, 6), midi=x.midi if stays else self.steps.below(n.midi, by)) for x, by in zip(self.along[i], below)]
            else:
                self.along[i] = [Note(n.t, n.dur, self.steps.below(n.midi, by), "double") for by in below]
            self.along[i] = list({x.midi: x for x in self.along[i] if x.midi >= 12}.values())

    def playable(self, i: int, ornament: tuple) -> bool:
        """Whether a note can have an ornament: what is not picked begins on the note before."""
        if ornament[0] not in LEGATO:
            return True
        return i > 0 and self.now[i - 1].end > self.now[i].t - EPS and reaches(ornament[0], self.now[i].midi - self.now[i - 1].midi)

    # What is under them

    def other_chords(self) -> None:
        """Other chords under the same melody, where they were: of the key's, the one that has the most of what the last had not, and the
        least of what it had."""
        m, minor = self.laid, 3 in self.t.slots and 4 not in self.t.slots
        triads = [tuple((m.key + root + x) % 12 for x in (0, third, 7)) for root, third in (harmonise.MINOR if minor else harmonise.MAJOR)]
        under = [[n for n in self.notes if beat - EPS <= n.t < beat + beats - EPS] for beat, beats, _ in self.chart]
        root = lambda j: j if m.repeats(j) is None else root(m.repeats(j))
        whole: list[list[int]] = []  # one that comes again within its phrase goes on
        for c, (beat, _, pitches) in enumerate(self.chart):
            if whole and set(pitches) == set(self.chart[c - 1][2]) and m.phrase_of(beat) == m.phrase_of(self.chart[c - 1][0]):
                whole[-1].append(c)
            else:
                whole.append([c])
        known = {}
        for w, its in enumerate(whole):
            beat, _, pitches = self.chart[its[0]]
            j = m.phrase_of(beat)
            known[w] = f"{root(j)}+{number(beat - m.span(j)[0])} {pitches} {[(round(n.t - beat, 6), n.midi) for c in its for n in under[c]]}"
        self.came["chords"] = self.choose("chords", known, {w for w in known if any(under[c] for c in whole[w])})
        for w in sorted(self.came["chords"]):
            its, was = whole[w], self.chart[whole[w][0]][2]
            turned = lambda p: sum(n.dur * ((n.midi % 12 in p) != (n.midi % 12 in was)) for c in its for n in under[c])
            may = [p for p in triads if set(p) != set(was) and not (its[0] and set(p) == set(self.chart[its[0] - 1][2]))]
            new = max(may, key=lambda p: (round(turned(p), 6), self.luck("chords", known[w], p)))
            for c in its:
                self.chart[c] = (*self.chart[c][:2], new)


def sign(x: int) -> int:
    return (x > 0) - (x < 0)


def reaches(how: str, half: int) -> bool:
    """Whether a note so many half steps from the one before can be played from it."""
    low, high = LEGATO[how]
    return low <= half <= high and half != 0


# How alike two melodies are

class Seen:
    """A melody that is compared: a tune's, or what was played of one the `time`-th time through it. `lead`: the tune's names of the notes
    of its pickup, which are played in the last bar of the time before."""

    def __init__(self, x, time: int = 1, lead: set[str] = frozenset()):
        self.performed, self.tune = isinstance(x, dict) and "composition" in x, None
        if self.performed:
            self.played(x, time, lead)
        else:
            m = Melody(material.read(x))
            starts = [m.laid.span(j)[0] for j in range(len(m.laid.cuts))]
            self.key, self.steps, self.names, self.lands = m.laid.key, m.steps, m.names, [m.names[i] for i in sorted(m.arrivals)]
            self.phrases, self.phrase = set(starts), {name: starts[m.laid.phrase_of(max(0, n.t))] for name, n in zip(m.names, m.notes)}
            self.notes = {name: {"beat": n.t, "beats": n.dur, "midi": n.midi, "ornament": m.ornament(i), "within": n.midi % 12 in m.chord(n.t), "strong": m.strong(n.t)}
                          for i, (name, n) in enumerate(zip(m.names, m.notes))}
            self.written = {name: n["midi"] for name, n in self.notes.items()}
        self.on = {}  # a beat -> the note that begins there
        for n in self.notes.values():
            self.on.setdefault(round(n["beat"], 3), n["midi"])

    def played(self, p: dict, time: int, leads: set[str]) -> None:
        """From a performance: its notes, by the names that they have in the tune, and the phrases of which they are."""
        c = p["composition"]
        if not c.get("melody"):
            raise Invalid("it is a performance without a tune: there is nothing to compare")
        self.phrases = {form.source(x["id"].partition(":")[2]) for x in c["phrases"] if named(x["id"])[1] == time}
        if not self.phrases:
            times = sorted({named(x["id"])[1] for x in c["phrases"]})
            raise Invalid(f"there is no time {time} through the tune: there {'are' if len(times) > 1 else 'is'} {', '.join(map(str, times))}")
        self.key = music.KEYS.index(c["key"])
        self.steps = Steps(self.key, music.slots_of(p["provenance"]["state"]["tones"]))
        chords, along, self.notes, self.written = {x["id"]: x["pitches"] for x in c["chords"]}, {}, {}, {}
        for n in p["notes"]:
            if n["part"] != "melody":
                continue
            name, nth = named(n["id"])
            # A pickup's written ID can be "7.5:2". Keep that number, dropping only performance suffixes.
            base, _, more = name.partition(":")
            suffix = more.partition(":")[0]
            anchor = f"{base}:{suffix}" if suffix.isdigit() else base
            if nth != time and not (nth == time - 1 and anchor in leads):
                continue
            i = min(len(c["beats"]) - 1, int(n["beat"] + EPS))
            on, lead = form.source(c["beats"][i]), "@0" if nth != time else ""
            if n["how"] == "double":
                along.setdefault(name.rpartition(":double")[0] + lead, []).append(n["midi"])
                continue
            self.notes[name + lead] = {
                "beat": -NEVER if on is None else round(on + n["beat"] - i - (c["once"] if lead else 0), 6), "beats": n["beats"], "midi": n["midi"],
                "ornament": (n["how"], n.get("bend", 0), ()), "within": n["midi"] % 12 in chords.get(n.get("chord"), ())}
        for name, n in self.notes.items():
            n["ornament"] = (*n["ornament"][:2], tuple(self.steps.of(n["midi"]) - self.steps.of(m) for m in along.get(name, ())))
        its = p["provenance"]["options"].get("tune")
        self.tune = its and Seen(its)  # the tune that they were given; none: one of the synth's own
        for n in c["melody"]:  # and as it is laid out there, before anyone plays with it
            name, nth = named(n["id"])
            if n["how"] != "double":
                self.written.setdefault(name + "@0" * (nth == 0), n["midi"])


def named(name: str) -> tuple[str, int]:
    """A thing's name without its kind and its time, and which time that is: melody:6.5@2:fill:1 -> 6.5:fill:1, 2"""
    at, *rest = name.split(":")[1:]
    base, _, nth = at.partition("@")
    return ":".join([base, *rest]), int(nth or 1)


def raised(a: Seen, b: Seen) -> int:
    """How many half steps higher the other has the same melody: it can be in another key, or in another octave. A performance of a tune
    that was brought has it as that tune has, and as much higher as its musicians play it: the notes of an altered one do not say that."""
    apart = lambda one: sorted(midi - one.notes[name]["midi"] for name, midi in b.written.items() if name in one.notes)
    if b.tune and (its := apart(b.tune)):
        return raised(a, b.tune) + its[len(its) // 2]
    its, up = apart(a), b.key - a.key
    if its[0] == its[-1]:
        return its[0]
    return up + 12 * round((its[len(its) // 2] - up) / 12) if up or b.performed else 0


def alike(one: tuple, other: tuple) -> bool:
    """Whether two notes are adorned in the same way: a note that goes along can be half a step of the scale nearer, or further away."""
    return one[:2] == other[:2] and len(one[2]) == len(other[2]) and all(abs(x - y) <= SCALE / 2 for x, y in zip(one[2], other[2]))


def likeness(one, other, *, time=1) -> dict:
    """How much of the melody of `one`, a tune, is in `other`, a tune or a performance of one: of each property the share of its places
    at which both are the same, how many places there are, and the notes at which they differ. Of a performance only the phrases count
    that were played. `time`: which time through the tune, there. In another key it is the same melody still."""
    a = Seen(one)
    if a.performed:
        raise Invalid("the first is a tune, and what it is compared with a tune or a performance; what is different between two performances says compare(one, other)")
    b = Seen(other, asked.whole(time, "time", 1, 10 ** 6), {name.removesuffix("@0") for name in a.names if name.endswith("@0")})
    if not any(name in b.written for name in a.names):
        raise Invalid("the two have no note in common, by its name: is it another tune?")
    names = [x for x in a.names if not b.performed or a.phrase[x] in b.phrases]
    up, its = raised(a, b), set(names)
    size = lambda x, i, j: x.steps.of(x.notes[j]["midi"]) - x.steps.of(x.notes[i]["midi"])
    steps = {j: (i, j) for i, j in zip(a.names, a.names[1:]) if i in its and j in its}
    there = lambda *names: all(name in b.notes for name in names)
    pitch = lambda x: there(x) and a.notes[x]["midi"] + up == b.notes[x]["midi"]
    found = {
        "rhythm": (names, lambda x: there(x) and all(abs(a.notes[x][k] - b.notes[x][k]) < 1e-3 for k in ("beat", "beats"))),
        "contour": (steps, lambda x: there(*steps[x]) and sign(size(a, *steps[x])) == sign(size(b, *steps[x]))),
        "intervals": (steps, lambda x: there(*steps[x]) and abs(size(a, *steps[x])) == abs(size(b, *steps[x]))),
        "strong": ([x for x in names if a.notes[x]["strong"]], lambda x: b.on.get(round(a.notes[x]["beat"], 3)) == a.notes[x]["midi"] + up),
        "arrivals": ([x for x in a.lands if x in its], pitch),
        "ornaments": ([x for x in names if a.notes[x]["ornament"] != PLAIN], lambda x: there(x) and alike(a.notes[x]["ornament"], b.notes[x]["ornament"])),
        "chords": (names, lambda x: there(x) and a.notes[x]["within"] == b.notes[x]["within"]), "pitches": (names, pitch)}
    out = {}
    for what, (places, same) in found.items():
        differ = [x for x in places if not same(x)]
        out[what] = {"share": round(1 - len(differ) / len(places), 4) if places else None, "of": len(places), "differ": differ}
    return out


CALLS = {"alter": alter, "likeness": likeness}
