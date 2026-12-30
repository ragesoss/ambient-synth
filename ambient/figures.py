"""Bounded variations of a written melody. Each operates on the same short list of lead notes.

A Figure proposes changes to notes by their place in the old line. It can use a second figure as a model.
The editor (mutations.py) checks the whole proposal, including other occurrences, before accepting any
of it. Nothing in this file changes the tune, chooses which figure to work on, or needs a player.
"""

from dataclasses import dataclass, field, replace

from . import alter, asked
from .breaks import EPS, Note
from .form import number
from .state import Invalid


class Cannot(Exception):
    """A perfectly good request that cannot be done here."""


def require(test, message):
    if not test:
        raise Cannot(message)


def beat(x):
    """In the reader's six decimals. Come back to exact binary and triplet grids after rounding a difference."""
    grid = round(x * 192) / 192
    return round(grid if abs(grid - x) < 2 * EPS else x, 6)


def timed(n, start, end):
    # Round endpoints, then take their difference. The middle of three even thirds is 0.333334.
    return replace(n, t=beat(start), dur=round(beat(end) - beat(start), 6))


def key(n):
    """The reader permits a pickup and a final note to have the same name."""
    return n.id + ("@0" if n.t < 0 else "")


@dataclass(frozen=True)
class Span:
    indices: tuple[int, ...]
    start: float
    end: float
    phrase: int


@dataclass
class Patch:
    changed: dict[int, Note | None] = field(default_factory=dict)
    inserted: list[Note] = field(default_factory=list)
    parents: dict[str, list[str]] = field(default_factory=dict)
    divisions: dict[int, int] = field(default_factory=dict)  # phrase -> new opening bar

    def include(self, other):
        require(not self.changed.keys() & other.changed.keys() and not self.divisions.keys() & other.divisions.keys(),
                "the two changes would use the same note or division")
        self.changed.update(other.changed)
        self.inserted.extend(other.inserted)
        self.parents.update(other.parents)
        self.divisions.update(other.divisions)


# The catalogue. A zero upper bound means as many as the caller selected. Dice use short figures.
UNITS = ["semitones", "degrees"]
WAYS = [-1, 1]
ADD = ["add", "remove"]
BOTH = ["pitches", "rhythm", "both"]
DEFAULTS = {"anchor": "start", "units": "semitones", "mode": None, "direction": None, "amount": None,
            "count": 2, "pivot": None, "index": None, "group": None, "factor": None}
LIMITS = {"amount": (0.000001, 256), "count": (2, 8), "pivot": (12, 120), "index": (1, 4096),
          "group": (2, 16), "factor": (0.0625, 16)}


@dataclass(frozen=True)
class Choice:
    name: str
    label: str
    least: int
    most: int
    parameters: dict = field(default_factory=dict)
    gentle: int = 0

    def check(self, params):
        if not isinstance(params, dict):
            raise Invalid("params gives the parameters of one melody change by name")
        out = {}
        for k, x in params.items():
            if k not in self.parameters:
                raise Invalid(f"{self.name} has no parameter {k}")
            enum = self.parameters[k]
            if enum:
                if x not in enum or isinstance(x, bool):
                    raise Invalid(f"{k} for {self.name} must be one of {', '.join(map(str, enum))}")
                out[k] = x
            else:
                whole = k not in ("factor", "amount") or self.name in ("transpose", "interval", "sequence")
                low, high = LIMITS[k]
                out[k] = (asked.whole if whole else asked.number)(x, k, 1 if whole and k == "amount" else low, high)
        return out


PITCH = [
    Choice("diatonic", "Move a scale step", 1, 1, {"direction": WAYS}, 4),
    Choice("chromatic", "Move a semitone", 1, 1, {"direction": WAYS}),
    Choice("chord", "Choose another chord tone", 1, 1, {"direction": WAYS}, 2),
    Choice("interval", "Resize an interval", 2, 2, {"mode": ["expand", "contract"], "amount": None}),
    Choice("turn", "Turn an interval", 2, 0, {"index": None}),
    Choice("octave", "Move an octave", 1, 0, {"direction": WAYS}),
    Choice("transpose", "Transpose a figure", 2, 0, {"units": UNITS, "direction": WAYS, "amount": None}),
    Choice("invert", "Invert a figure", 2, 0, {"units": UNITS, "pivot": None}),
    Choice("exchange", "Exchange two pitches", 2, 2),
    Choice("repeat", "Make or break a repetition", 2, 2, {"mode": ["repeat", "break"], "direction": WAYS}),
]
RHYTHM = [
    Choice("anticipate", "Bring a note forward", 1, 1, {"amount": None}, 2),
    Choice("delay", "Delay a note", 1, 1, {"mode": ["rest", "hold"], "amount": None}, 2),
    Choice("pair", "Redistribute a pair", 2, 2, {"mode": ["long-short", "short-long", "even"]}, 2),
    Choice("displace", "Shift a figure in time", 2, 0, {"direction": WAYS, "amount": None}),
    Choice("augment", "Stretch a figure", 2, 0, {"anchor": ["start", "end"], "factor": None}),
    Choice("diminish", "Compress a figure", 2, 0, {"anchor": ["start", "end"], "factor": None, "mode": ["hold", "rest"]}),
    Choice("regroup", "Move the breaks between groups", 3, 0, {"group": None, "amount": None}),
    Choice("subdivision", "Change subdivision", 3, 3, {"mode": ["straight", "triplet"]}),
    Choice("rest", "Leave a rest", 1, 1, {"amount": None}, 1),
    Choice("hold", "Fill a rest", 1, 1, {"amount": None}, 2),
    Choice("rhythm", "Borrow or exchange a rhythm", 2, 0, {"mode": ["borrow", "exchange"]}),
]
COUNT = [
    Choice("split", "Split a held note", 1, 1, {"count": None}, 2),
    Choice("merge", "Join repeated notes", 2, 0, gentle=3),
    Choice("fill", "Fill a leap by step", 2, 2, gentle=1),
    Choice("simplify", "Simplify a run", 3, 0, gentle=2),
    Choice("neighbour", "Change a neighbour note", 1, 3, {"mode": ADD, "direction": WAYS}, 1),
    Choice("pickup", "Change a pickup", 1, 1, {"mode": ADD, "direction": WAYS, "amount": None}),
    Choice("elide", "Elide a note or carve one out", 1, 1, {"mode": ["previous", "next", "carve"], "direction": WAYS, "amount": None}),
    Choice("arpeggiate", "Arpeggiate or sustain a chord tone", 1, 0, {"mode": ["add", "sustain"], "direction": WAYS}),
    Choice("space", "Leave or fill a space", 0, 0, {"mode": ["leave", "fill"]}),
]
FIGURE = [
    Choice("route", "Find another route", 3, 0, {"mode": ["steps", "turn", "chord"], "direction": WAYS}),
    Choice("sequence", "Sequence a motif", 2, 0, {"units": UNITS, "direction": WAYS, "amount": None}),
    Choice("borrow", "Borrow a motif", 2, 0, {"mode": BOTH}),
    Choice("extend", "Extend a motif", 2, 0, {"mode": ["interval", "rhythm", "both"]}),
    Choice("truncate", "Truncate a motif", 2, 0, {"mode": ["ring", "rest"], "index": None}),
    Choice("cadence", "Change the landing", 1, 1, {"direction": WAYS}),
    Choice("approach", "Change the approach", 2, 0, {"mode": ["above", "below"]}),
    Choice("resemble", "Bring two phrases closer or further apart", 1, 0, {"mode": ["closer", "further"], "direction": WAYS}),
    Choice("boundary", "Move a phrase boundary", 1, 1, {"direction": WAYS}),
    Choice("reverse", "Reverse a figure", 2, 0, {"mode": BOTH}),
]
FAMILIES = {"pitch": PITCH, "rhythm": RHYTHM, "count": COUNT, "figure": FIGURE}
CHOICES = {m.name: m for group in FAMILIES.values() for m in group}
FAMILY = {m.name: family for family, group in FAMILIES.items() for m in group}


def mutations():
    """All musical choices in their documented order. A null default depends on the site or is chosen by the dice."""
    return [{"number": i, "name": x.name, "family": FAMILY[x.name], "label": x.label,
             "attacks": [x.least, x.most or None], "gentle": x.gentle, "modes": list(x.parameters.get("mode", [])),
             "parameters": {k: list(v) if v else {"range": [1, 256], "integer": True}
                            if k == "amount" and x.name in ("transpose", "interval", "sequence") else
                            {"range": list(LIMITS[k]), "integer": k not in ("amount", "factor")} for k, v in x.parameters.items()},
             "defaults": {k: DEFAULTS[k] for k in x.parameters}} for i, x in enumerate(CHOICES.values(), 1)]


class Figure:
    """One occurrence of an edit. The model, if any, is always read from the parent, even in an exchange."""

    def __init__(self, line, move, site, donor, params, rng, size, fresh):
        self.line, self.move, self.site, self.donor = line, move, site, donor
        self.params, self.rng, self.size, self.fresh = dict(params), rng, size, fresh
        self.used, self.patch = set(), Patch()
        self.indices = site.indices
        self.notes = [line.notes[i] for i in self.indices]
        self.model = [line.notes[i] for i in donor.indices] if donor else []
        self.pitches = [n.midi for n in self.notes]
        if self.notes:
            self.lo, self.hi = self.indices[0], self.indices[-1]
            self.a, self.z = self.notes[0], self.notes[-1]
            self.before = line.notes[self.lo - 1] if self.lo else None
            self.after = line.notes[self.hi + 1] if self.hi + 1 < len(line.notes) else None

    def propose(self):
        choice = CHOICES[self.move]
        require(len(self.notes) >= choice.least and (not choice.most or len(self.notes) <= choice.most),
                f"{self.move} cannot use a selection of {len(self.notes)} notes")
        if self.donor:
            require(not set(self.indices).intersection(self.donor.indices), "the motif and its destination overlap")
        getattr(self, FAMILY[self.move])()
        if unused := sorted(self.params.keys() - self.used):
            raise Cannot(f"{unused[0]} does not apply to this mode of {self.move}")
        return self.patch

    def value(self, name, default):
        self.used.add(name)
        return self.params.setdefault(name, default)

    def mode(self, options=None):
        return self.value("mode", self.rng.choice(options or CHOICES[self.move].parameters["mode"]))

    def direction(self):
        return self.value("direction", self.rng.choice(WAYS))

    def amount(self):
        return self.value("amount", self.rng.randint(1, 1 + round(3 * self.size)))

    def time(self, room):
        # A half beat when there is room, a quarter or a smaller binary division otherwise.
        bound = min(room, 0.25 if self.size < 0.34 else 0.5 if self.size < 0.8 else 1)
        return self.value("amount", next((x for x in (1, 0.5, 0.25, 0.125, 0.0625, 0.03125) if x <= bound + EPS), 1 / 64))

    def step(self, pitch, direction):
        return next(pitch + direction * i for i in range(1, 13) if (pitch + direction * i) % 12 in self.line.scale)

    def chord_tone(self, pitch, t, direction):
        tones = self.line.chord(t)
        return next(pitch + direction * i for i in range(1, 13) if (pitch + direction * i) % 12 in tones)

    def transform(self, pitches, invert=False):
        degrees = self.value("units", "semitones") == "degrees"
        scale = self.line.steps
        pivot = self.value("pivot", pitches[0]) if invert else None
        if degrees:
            require(all(scale.of(m) % alter.SCALE == 0 for m in [*pitches, *([pivot] if invert else [])]),
                    "a figure in scale degrees must lie in the scale")
            pitches = [scale.of(m) // alter.SCALE for m in pitches]
            if invert:
                pivot = scale.of(pivot) // alter.SCALE
        if invert:
            pitches = [2 * pivot - m for m in pitches]
        else:
            by = self.amount() * self.direction()
            pitches = [m + by for m in pitches]
        if not degrees:
            return pitches
        return [scale.key + octave * 12 + scale.slots[index] for octave, index in (divmod(m, len(scale.slots)) for m in pitches)]

    def write(self, notes, indices=None):
        for i, n in zip(self.indices if indices is None else indices, notes, strict=True):
            if n != self.line.notes[i]:
                self.patch.changed[i] = n

    def set_pitches(self, values):
        self.write([replace(n, midi=m) for n, m in zip(self.notes, values, strict=True)])

    def insert(self, start, end, midi, source):
        n = self.fresh(beat(start), round(beat(end) - beat(start), 6), midi, len(self.patch.inserted))
        self.patch.inserted.append(n)
        self.patch.parents[key(n)] = [key(source)]

    def join(self, first, last):
        """Give the time of all these notes to their first."""
        group = self.notes[first:last + 1]
        self.write([timed(group[0], group[0].t, group[-1].end)] + [None] * (len(group) - 1), self.indices[first:last + 1])
        self.patch.parents[key(group[0])] = [key(n) for n in group]

    def divide(self, pitches):
        """Carve equally spaced attacks out of the first note, leaving its end exactly where it was."""
        a, count = self.a, len(pitches)
        points = [a.t + a.dur * i / count for i in range(count + 1)]
        self.write([timed(a, a.t, points[1])], [self.lo])
        for i in range(1, count):
            self.insert(points[i], points[i + 1], pitches[i], a)

    def pitch(self):
        m, line = self.move, self.pitches[:]
        a, z = line[0], line[-1]
        if m == "diatonic":
            line[0] = self.step(a, self.direction())
        elif m == "chromatic":
            line[0] += self.direction()
        elif m == "chord":
            line[0] = self.chord_tone(a, self.a.t, self.direction())
        elif m == "interval":
            sign, width = alter.sign(z - a), abs(z - a)
            width += self.amount() * (1 if self.mode() == "expand" else -1)
            require(sign and width > 0, "an interval must keep its direction")
            line[-1] = a + sign * width
        elif m == "turn":
            i = self.value("index", self.rng.randrange(1, len(line)))
            require(i < len(line), "the interval lies outside the figure")
            line[i] = 2 * line[i - 1] - line[i]
        elif m == "octave":
            by = 12 * self.direction()
            line = [v + by for v in line]
        elif m in ("transpose", "invert"):
            line = self.transform(line, m == "invert")
        elif m == "exchange":
            line.reverse()
        elif m == "repeat":
            repeat = self.mode(["repeat" if a != z else "break"]) == "repeat"
            require(repeat == (a != z), "these notes are already alike" if repeat else "these notes are already different")
            line[-1] = a if repeat else self.step(a, self.direction())
        self.set_pitches(line)

    @staticmethod
    def fit(source, target, pitches=False, rhythm=True):
        """Map a model into the sounding span of another figure, including the spaces between its notes."""
        require(len(source) == len(target) and source, "the model and destination need equal numbers of notes")
        scale = (target[-1].end - target[0].t) / (source[-1].end - source[0].t)
        def at(t):
            return target[0].t + (t - source[0].t) * scale
        return [replace(timed(n, at(x.t), at(x.end)) if rhythm else n, midi=x.midi if pitches else n.midi)
                for x, n in zip(source, target)]

    def rhythm(self):
        m, a, z, prev = self.move, self.a, self.z, self.before
        if m == "anticipate":
            room = (a.t - prev.t) / 2 if prev else min(a.t, a.dur / 2)
            t = a.t - self.time(room)
            if prev and prev.end > t + EPS:
                self.write([timed(prev, prev.t, t)], [self.lo - 1])
            self.write([timed(a, t, a.end)])
        elif m == "delay":
            t = a.t + self.time(a.dur / 2)
            if self.mode(["hold", "rest"] if prev else ["rest"]) == "hold":
                require(prev and abs(prev.end - a.t) <= EPS, "there is no preceding sound to hold")
                self.write([timed(prev, prev.t, t)], [self.lo - 1])
            self.write([timed(a, t, a.end)])
        elif m in ("pair", "subdivision"):
            if m == "pair":
                mode = self.mode(["long-short", "short-long"] if abs(a.dur - z.dur) < EPS else ["even"])
                cuts = [{"long-short": 0.75, "short-long": 0.25, "even": 0.5}[mode]]
            else:
                triplet = abs(self.notes[1].t - (a.t + (z.end - a.t) / 3)) < 2 * EPS
                cuts = [1/3, 2/3] if self.mode(["straight" if triplet else "triplet"]) == "triplet" else [0.5, 0.75]
            times = [a.t, *(a.t + x * (z.end - a.t) for x in cuts), z.end]
            self.write([timed(n, x, y) for n, x, y in zip(self.notes, times, times[1:])])
        elif m == "displace":
            by = self.direction() * self.time(min(a.dur, z.dur) / 2)
            self.write([replace(n, t=beat(n.t + by)) for n in self.notes])
        elif m in ("augment", "diminish"):
            stretch = m == "augment"
            factor = self.value("factor", (2 if self.size >= 0.7 else 1.5) if stretch else 0.5)
            require(factor > 1 if stretch else factor < 1, "augmentation stretches and diminution compresses")
            start = self.value("anchor", "start") == "start"
            pivot = a.t if start else z.end
            def at(t):
                return pivot + factor * (t - pivot)
            self.write([timed(n, at(n.t), at(n.end)) for n in self.notes])
            if not stretch and self.mode(["rest", "hold"] if not start and prev else ["rest"]) == "hold":
                require(not start and prev and abs(prev.end - a.t) <= EPS, "hold needs an end anchor and a preceding sound")
                self.write([timed(prev, prev.t, at(a.t))], [self.lo - 1])
        elif m == "regroup":
            group = self.value("group", 3 if len(self.notes) > 3 and self.notes[1].end < self.notes[2].t - EPS else 2)
            require(group < len(self.notes), "the group would fill the whole figure")
            gap = self.time(min(n.dur for n in self.notes) / 4)
            self.write([timed(n, n.t, other.t - (gap if i % group == 0 else 0))
                        for i, (n, other) in enumerate(zip(self.notes, self.notes[1:]), 1)] + [z])
        elif m == "rest":
            self.write([timed(a, a.t, a.end - self.time(a.dur / 2))])
        elif m == "hold":
            space = (self.after.t if self.after else self.line.laid.beats) - a.end
            amount = self.value("amount", space)
            require(0 < amount <= space + EPS, "there is not that much rest to fill")
            self.write([timed(a, a.t, a.end + amount)])
        elif m == "rhythm":
            self.write(self.fit(self.model, self.notes))
            if self.mode() == "exchange":
                self.write(self.fit(self.notes, self.model), self.donor.indices)

    def count(self):
        m = self.move
        if m == "space":
            return self.space()
        a, z, prev, following = self.a, self.z, self.before, self.after
        if m == "split":
            self.divide([a.midi] * self.value("count", 2))
        elif m == "merge":
            require(len(set(self.pitches)) == 1 and all(abs(x.end - y.t) <= EPS for x, y in zip(self.notes, self.notes[1:])),
                    "only adjacent repetitions can be joined")
            self.join(0, len(self.notes) - 1)
        elif m == "fill":
            by = alter.sign(z.midi - a.midi)
            run = [a.midi]
            while by and by * (z.midi - (next_ := self.step(run[-1], by))) > 0:
                run.append(next_)
            require(1 < len(run) <= 9 and abs(a.end - z.t) <= EPS, "a fill needs a short leap without a rest")
            self.divide(run)
        elif m == "simplify":
            by = alter.sign(z.midi - a.midi)
            require(by and all(self.step(x, by) == y for x, y in zip(self.pitches, self.pitches[1:])),
                    "the interior is not a run by step")
            self.join(0, len(self.notes) - 2)
        elif m == "neighbour":
            if self.mode(["add" if len(self.notes) == 1 else "remove"]) == "add":
                require(len(self.notes) == 1, "add a neighbour within a single held note")
                self.divide([a.midi, self.step(a.midi, self.direction()), a.midi])
            else:
                require(len(self.notes) == 3 and a.midi == z.midi and self.pitches[1] in (self.step(a.midi, 1), self.step(a.midi, -1)),
                        "this is not a neighbour and return")
                self.join(0, 2)
        elif m == "pickup":
            # The target is the fixed entry in BOTH directions.
            if self.mode(["add", "remove"] if prev and prev.dur <= 1 else ["add"]) == "add":
                amount = self.time((a.t - prev.t) / 2 if prev else 0.5)
                t = beat(a.t - amount)
                require(t >= -EPS or abs(a.t) < EPS, "a pickup before the loop must lead to the downbeat")
                if prev and prev.end > t + EPS:
                    self.write([timed(prev, prev.t, t)], [self.lo - 1])
                self.insert(t, a.t, self.step(a.midi, -self.direction()), a)
            else:
                require(prev and prev.dur <= 1 + EPS and abs(prev.end - a.t) <= EPS, "there is no short pickup to remove here")
                self.write([None], [self.lo - 1])
        elif m == "elide":
            mode = self.mode()
            if mode == "previous":
                require(prev, "there is no preceding note")
                self.write([timed(prev, prev.t, a.end), None], [self.lo - 1, self.lo])
                self.patch.parents[key(prev)] = [key(prev), key(a)]
            elif mode == "next":
                require(following, "there is no following note")
                self.write([None, timed(following, a.t, following.end)], [self.lo, self.lo + 1])
                self.patch.parents[key(following)] = [key(a), key(following)]
            else:
                t = a.end - self.time(a.dur / 2)
                self.write([timed(a, a.t, t)])
                self.insert(t, a.end, self.step(a.midi, self.direction()), a)
        elif m == "arpeggiate":
            chord = self.line.chord(a.t)
            require(a.midi % 12 in chord, "the first note must be a chord tone")
            if self.mode(["add" if len(self.notes) == 1 else "sustain"]) == "add":
                require(len(self.notes) == 1 and len(chord) >= 2, "choose one chord tone to arpeggiate")
                by = self.direction()
                other = self.chord_tone(a.midi, a.t, by)
                self.divide([a.midi, other, self.chord_tone(other, a.t, by)])
            else:
                require(len(set(self.pitches)) >= 2 and all(x % 12 in chord for x in self.pitches),
                        "these notes do not make an arpeggio")
                self.join(0, len(self.notes) - 1)

    def space(self):
        if self.mode(["leave" if self.notes else "fill"]) == "leave":
            require(len(self.notes) >= 2 and (not self.before or self.before.end <= self.a.t + EPS),
                    "choose at least two notes that can give way to silence")
            self.write([None] * len(self.notes))
        else:
            require(not self.notes and self.model, "choose an empty span and a model")
            require(self.model[-1].end - self.model[0].t <= self.site.end - self.site.start + EPS,
                    "the model is longer than the rest")
            offset = self.site.start - self.model[0].t
            for n in self.model:
                self.insert(n.t + offset, n.end + offset, n.midi, n)

    def figure(self):
        m, a, z = self.move, self.a, self.z
        if m == "route":
            self.route()
        elif m == "sequence":
            require(self.donor and self.donor.indices[-1] == self.lo - 1 and len(self.model) == len(self.notes),
                    "the sequence must follow its model with as many notes")
            offset = a.t - self.model[0].t
            require(self.model[-1].end + offset <= z.end + EPS, "the sequence would overrun the selected span")
            pitches = self.transform([n.midi for n in self.model])
            self.write([replace(n, midi=p, t=beat(x.t + offset), dur=x.dur) for p, n, x in zip(pitches, self.notes, self.model)])
        elif m == "borrow":
            mode = self.mode()
            self.write(self.fit(self.model, self.notes, mode != "rhythm", mode != "pitches"))
        elif m == "extend":
            mode = self.mode()
            # Repeat the first interval and/or inter-onset time after the last note of the motif.
            until = self.after.t if self.after else self.line.laid.beats
            by = self.pitches[1] - a.midi if mode != "rhythm" else 0
            spacing = self.notes[1].t - a.t if mode != "interval" else (until - z.t) / 2
            t = z.t + spacing
            require(t < until - EPS, "the continuation would hit the next entry")
            end = min(until, t + (a.dur if mode != "interval" else spacing))
            if t < z.end:
                self.write([timed(z, z.t, t)], [self.hi])
            self.insert(t, end, z.midi + by, z)
        elif m == "truncate":
            at = self.value("index", len(self.notes) - 1)
            require(at < len(self.notes), "the tail must leave part of the motif")
            if self.mode() == "ring":
                self.join(at - 1, len(self.notes) - 1)
            else:
                self.write([None] * (len(self.notes) - at), self.indices[at:])
        elif m == "cadence":
            require(self.lo in self.line.arrivals, "the selected note is not a landing")
            self.set_pitches([self.chord_tone(a.midi, a.t, self.direction())])
        elif m == "approach":
            require(self.hi in self.line.arrivals, "the approach must end at a landing")
            by = 1 if self.mode() == "above" else -1
            run = [z.midi]
            for _ in self.notes[:-1]:
                run.append(self.step(run[-1], by))
            self.set_pitches(run[::-1])
        elif m == "resemble":
            require(self.donor and self.site.phrase != self.donor.phrase and len(self.notes) == len(self.model),
                    "choose corresponding figures from two phrases")
            closer = self.mode() == "closer"
            candidates = [i for i, (x, y) in enumerate(zip(self.notes, self.model)) if (x.midi != y.midi) == closer]
            require(candidates, "the figures have no such pitch detail")
            i = self.rng.choice(candidates)
            n, other = self.notes[i], self.model[i]
            pitch = other.midi if closer else self.step(n.midi, self.direction())
            self.write([replace(n, midi=pitch)], [self.indices[i]])
        elif m == "boundary":
            self.boundary()
        elif m == "reverse":
            mode = self.mode()
            center = a.t + z.end
            self.write([replace(timed(n, center - x.end, center - x.t) if mode != "pitches" else n,
                                midi=x.midi if mode != "rhythm" else n.midi) for n, x in zip(self.notes, reversed(self.notes))])

    def route(self):
        mode = self.mode()
        a, z = self.a, self.z
        if mode == "steps":
            by = alter.sign(z.midi - a.midi)
            run = [a.midi]
            while by and by * (z.midi - (next_ := self.step(run[-1], by))) > 0:
                run.append(next_)
            require(1 < len(run) <= 9, "there is no short path by step here")
            pitches = run[1:]
        elif mode == "turn":
            pitches = [self.step(a.midi, self.direction()), a.midi]
        else:
            by = self.direction()
            pitches = [self.chord_tone(n.midi, n.t, by) for n in self.notes[1:-1]]
        if len(pitches) == len(self.notes) - 2:
            self.set_pitches([a.midi, *pitches, z.midi])
            return
        # Only the interior may give up its time. Keep as many of its identities as possible.
        start = self.notes[1].t
        points = [start + (z.t - start) * i / len(pitches) for i in range(len(pitches) + 1)]
        for i, n in enumerate(self.notes[1:-1]):
            out = replace(timed(n, points[i], points[i + 1]), midi=pitches[i]) if i < len(pitches) else None
            self.write([out], [self.indices[i + 1]])
        for i in range(len(self.notes) - 2, len(pitches)):
            self.insert(points[i], points[i + 1], pitches[i], a)

    def boundary(self):
        """Move the division after a phrase. Make an audible breath just before the new answer."""
        j, laid = self.site.phrase, self.line.laid
        phrases = self.line.score["phrases"]
        require(j + 1 < len(phrases) and phrases[j]["part"] == phrases[j + 1]["part"],
                "the boundary must be inside one part")
        lower, middle = laid.cuts[j]
        upper = laid.cuts[j + 1][1]
        bar = middle + self.direction() * self.line.t.k
        require(lower < bar < upper, "both phrases must have at least one bar")
        left = [i for i, n in enumerate(self.line.notes) if laid.line(lower) <= n.t < laid.line(bar)]
        right = [n for n in self.line.notes if laid.line(bar) <= n.t < laid.line(upper)]
        require(left and right, "both phrases need notes")
        self.patch.divisions[j + 1] = bar
        i = left[-1]
        n = self.line.notes[i]
        # A breath on the new seam. If there was one there already, lead across it with a pickup.
        seam = laid.line(bar)
        if n.end >= seam - EPS:
            gap = min((seam - n.t) / 2, 0.25)
            self.write([timed(n, n.t, seam - gap)], [i])
        else:
            self.insert(max(n.end, seam - 0.5), seam, self.step(right[0].midi, -1), right[0])
