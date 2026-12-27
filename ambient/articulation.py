"""How the melody is played by hand in a performance (ambient/perform.py), if an `articulation` is asked for: in strokes.

Without one every note is a single note of its own (ambient/sounding.py). With one, what is picked, bowed or blown once sounds on
until it is still, and a slide, a hammer-on or a pull-off is a movement in it. Three things are kept apart: the notes, as they are
meant; what the hands do (`gestures`), on which string, where it is stopped, how that place moves, what shakes it and what ends
it; and the single notes that sound (`events`), one for each stroke, whose pitch goes where the hand goes (ambient/curves.py).

What is asked for (performances.md, "Hands and strings") is checked by `read`, and for one note by `for_one`. `given` says what
each note has of it, with dice of its own where it is thrown for. `Strings` and `Voice` play the notes, one after another.
"""

import math

from . import asked, form
from .asked import said
from .conductor import MELODY_RING
from .curves import value
from .dice import Decisions
from .form import EPS
from .state import Invalid
from .strings import LEGATO, OPEN, REACH, REACHES, SHORT, Hand
from .timing import normal
from .voices import BLOCKS_S, lets_go

DAMP_S = 0.04  # a string dies away in this time under the hand
PICK_S = 0.01  # a pick is on the string for so long before it lets go: what sounded on it is stopped
LIFT_S = 0.03  # and for a note elsewhere the hand leaves so long before the pick
MOVE_S = 0.002  # nothing moves faster than this
# What there is to say of a slide, if nothing is asked for: s from when its note is to come. Of when it leaves and when it arrives
# one can be left open: it comes of the speed, in half steps a second (the synth's own, ambient/conductor.py)
SLIDES = {"slide": {"arrives": 0.0, "speed": 12.5, "path": "smooth"}, "slide-in": {"leaves": 0.0, "speed": 12.5, "path": "smooth"}}
HAMMER = {"takes": 0.01, "adds": 0.0}
VIBRATO = {"rate": 5.5, "from": 0.15, "over": 0.15, "least": 0.4}
STEPS = 12  # a way that is not even is so many straight ones
PATHS = {"even": lambda x: x, "smooth": lambda x: x * x * (3 - 2 * x), "early": lambda x: 1 - (1 - x) ** 3, "late": lambda x: x ** 3}
HAND = ("slide", "vibrato", "off", "level", "brightness", "again")  # what can be asked of one note
STRUNG = ("string", "rings", "damp", "pick")  # ... and only on a string


# What is asked for

def number(low: float, high: float):
    return lambda v, name: asked.number(v, name, low, high)


def between(low: float, high: float):
    """A number, or [from, to]: each note has its own in between."""
    def check(v, name):
        if not isinstance(v, list):
            return asked.number(v, name, low, high)
        if len(v) != 2 or asked.number(v[0], name, low, high) > asked.number(v[1], name, low, high):
            raise Invalid(f"{name} is a number, or [the least, the most], not {said(v)}")
        return [float(x) for x in v]
    return check


def path(v, name):
    """How much of the way is done at how much of the time."""
    if isinstance(v, str) and v in PATHS:
        return v
    fits = isinstance(v, list) and 2 <= len(v) <= 100 and all(isinstance(p, list) and len(p) == 2 for p in v)
    if not fits or v[0] != [0, 0] or v[-1] != [1, 1]:
        raise Invalid(f"{name} is one of {', '.join(PATHS)}, or a list of points, [how much of the time, how much of the way], from [0, 0] to [1, 1], "
                      f"not {said(v)}")
    return in_order([[asked.number(t, f"a time in {name}", 0, 1), asked.number(x, f"a place in {name}", -2, 3)] for t, x in v], name)


def in_order(points: list, name: str) -> list:
    if any(a[0] > b[0] for a, b in zip(points, points[1:])):
        raise Invalid(f"the points of {name} are in the order of their times")
    return points


def thing(known: dict, usual: dict, alone: str | None = None):
    """An object with some of these, and the rest as usual. `alone`: what a number by itself is."""
    def check(v, name):
        v = {alone: v} if alone and isinstance(v, (int, float, list)) and not isinstance(v, bool) else v
        if not isinstance(v, dict):
            raise Invalid(f"{name} is an object with {', '.join(known)}, not {said(v)}")
        for k in v:
            if k not in known:
                raise Invalid(f"{name} has {', '.join(known)}, not {k}")
        if alone and v.get(alone, usual.get(alone)) is None:
            raise Invalid(f"{name} needs {alone}")
        out = {k: check(v[k], f"the {k} of {name}") if v.get(k) is not None else usual.get(k) for k, check in known.items()}
        return {k: x for k, x in out.items() if x is not None}
    return check


def curve(low: float, high: float):
    """A number, or points, [seconds from the note's beginning, number]."""
    def check(v, name):
        if not isinstance(v, list):
            return asked.number(v, name, low, high)
        if not 1 <= len(v) <= 400 or not all(isinstance(p, list) and len(p) == 2 for p in v):
            raise Invalid(f"{name} is a number, or a list of points, [seconds, number] each, not {said(v)}")
        return in_order([[asked.number(t, f"a time in {name}", 0, 600), asked.number(x, name, low, high)] for t, x in v], name)
    return check


def times(v, name):
    v = v if isinstance(v, list) else [v]
    out = [asked.number(x, f"a time of {name}", 0.01, 600) for x in v]
    if not 1 <= len(out) <= 400 or any(a >= b for a, b in zip(out, out[1:])):
        raise Invalid(f"{name} is a list of seconds from the note's beginning, one after another, not {said(v)}")
    return out


def strings(v, name):
    """Open notes, the highest first, as midi numbers: 58.9 is a B that is 10 cents flat."""
    if not isinstance(v, list) or not 1 <= len(v) <= 12:
        raise Invalid(f"{name} is a list of the open strings' notes, such as [62, 59, 55, 50, 47, 43], not {said(v)}")
    return [asked.number(x, "a string", 12, 108) for x in v]


MOTION = {"leaves": between(-10, 10), "arrives": between(-10, 10), "speed": between(0.1, 1000), "path": path}
SHAKE = {"depth": between(0, 3), "rate": between(0.1, 20), "from": between(0, 60), "over": between(0, 60)}
ALL = {"slide": thing(MOTION, SLIDES["slide"]), "slideIn": thing(MOTION, SLIDES["slide-in"]),
       "hammer": thing({"takes": number(MOVE_S, 1), "adds": number(0, 4)}, HAMMER, "adds"),
       "vibrato": thing({**SHAKE, "least": number(0, 600)}, VIBRATO, "depth"), "off": number(0, 100),
       "strings": strings, "reach": number(0, 24), "ring": number(0.05, 60), "damp": number(MOVE_S, 5), "pick": between(0.01, 0.99),
       "seed": lambda v, name: asked.seed(v)}
ONE = {"off": curve(-1200, 1200), "level": curve(-60, 40), "brightness": curve(0, 1), "again": times,
       "rings": number(0.01, 60), "damp": number(MOVE_S, 5), "pick": number(0.01, 0.99), "string": lambda v, name: asked.whole(v, name, 1, 12)}


def read(v, voice: str) -> dict | None:
    """An articulation for the melody on this voice, checked. None in it takes away what was asked for before; None for the
    whole of it, everything."""
    if v is None:
        return None
    if not isinstance(v, dict):
        raise Invalid(f"articulation is an object, such as {{ vibrato: 0.2 }}, or {{}}, not {said(v)}")
    for k in v:
        if k not in ALL:
            raise Invalid(f"articulation has no {k}: there are {', '.join(ALL)}")
    for k in ("strings", "pick"):
        if v.get(k) is not None and voice not in OPEN:
            raise Invalid(f"{k} {'are' if k == 'strings' else 'is'} for what is played by string, {', '.join(OPEN)}, not for {said(voice)}")
    return {k: x if x is None else ALL[k](x, k) for k, x in v.items()}


def for_one(k: str, v, how: str | None):
    """The same of one note, that is played like that. None: as it has it of itself."""
    if v is None:
        return None
    if k == "vibrato":
        return thing(SHAKE, VIBRATO, "depth")(v, k)
    if k == "slide":
        if how not in (*SLIDES, *LEGATO):
            raise Invalid('a slide is for a note that is slid to or slid into: how: "slide" or "slide-in"')
        return thing(MOTION, SLIDES.get(how, {"leaves": 0.0, "arrives": HAMMER["takes"], "path": "even"}))(v, k)
    return ONE[k](v, k)


def merged(before: dict | None, new: dict | None) -> dict | None:
    """What was asked for, with this put into it."""
    return None if new is None else {k: x for k, x in {**(before or {}), **new}.items() if x is not None}


def asked_in(p: dict) -> dict | None:
    """What is asked for in a performance, with all that its interventions made of it."""
    spec = p["provenance"]["options"].get("articulation")
    for e in p["provenance"]["interventions"]:
        if "articulation" in e:
            spec = merged(spec, e["articulation"])
    return spec


# What each note has

def by_hand(n: dict, voice: str | None) -> bool:
    """Whether a note is one that a hand can do such things with, on this voice of the melody: on a string, or one that is held. What
    is struck and left to ring, such as a bell, is not."""
    return n["part"] == "melody" and (voice in OPEN or voice not in MELODY_RING)


def given(n: dict, c: dict, spec: dict | None, dice: Decisions, voice: str) -> dict:
    """A note with its articulation: what is asked of it by hand, and the rest by what is asked for in all. `spec` None: it has none."""
    own = n.get("articulation", {})
    n = {k: x for k, x in n.items() if k != "articulation"}
    if spec is None or not by_hand(n, voice):
        return n
    own = its_own(n, c, spec, dice) | ({k: own[k] for k in own["asked"]} | {"asked": own["asked"]} if "asked" in own else {})
    return n | {"articulation": own} if own else n


def its_own(n: dict, c: dict, spec: dict, dice: Decisions) -> dict:
    place, out, how = form.place(c["beats"], n["beat"]), {}, n.get("how")

    def thrown(of: dict, what: str) -> dict:
        """Each in its range, with dice of its own."""
        rng = lambda k: dice.dice(f"{n['id']}:{what}:{k}", place, spec.get("seed"))
        return {k: round(rng(k).uniform(*x), 6) if isinstance(x, list) and k != "path" else x for k, x in of.items()}

    if how in SLIDES:
        out["slide"] = thrown(spec.get("slide" if how == "slide" else "slideIn", SLIDES[how]), "slide")
    elif how in LEGATO:
        out["slide"] = {"leaves": 0.0, "arrives": spec.get("hammer", HAMMER)["takes"], "path": "even"}
    if "vibrato" in spec and n["beats"] * 60 / c["tempo"] >= spec["vibrato"]["least"] - EPS:
        out["vibrato"] = {k: x for k, x in thrown(spec["vibrato"], "vibrato").items() if k != "least"}
    if "pick" in spec:
        out |= thrown({"pick": spec["pick"]}, "string")
    if spec.get("off"):
        out["off"] = round(spec["off"] * normal(dice, f"{n['id']}:off", place, spec), 6)
    return out


def asked_of(n: dict, what: dict) -> dict:
    """A note with this of its articulation, whatever is asked for in all. None: no longer."""
    own = dict(n.get("articulation", {}))
    names = {*own.pop("asked", ()), *(k for k, x in what.items() if x is not None)} - {k for k, x in what.items() if x is None}
    own = {k: x for k, x in {**own, **what}.items() if x is not None}
    return {**{k: x for k, x in n.items() if k != "articulation"}, **({"articulation": own | ({"asked": sorted(names)} if names else {})} if own else {})}


# Strokes

class Course:
    """Where the hand is, as time goes, for what sounds on one string: in half steps above the open string (frets), or, where strings
    are not told apart, as a midi number."""

    def __init__(self, place: float):
        self.first, self.moves = place, []

    def go(self, leaves: float, arrives: float, to: float, path) -> None:
        """From wherever it is by then."""
        self.moves = [m for m in self.moves if m["leaves"] < leaves - EPS]
        self.moves.append({"leaves": leaves, "arrives": max(arrives, leaves + MOVE_S), "from": self.at(leaves, drawn), "to": to, "path": path})

    def at(self, t: float, way=None) -> float:
        m = next((m for m in reversed(self.moves) if m["leaves"] <= t), None)
        if m is None:
            return self.first
        done = min(1.0, (t - m["leaves"]) / (m["arrives"] - m["leaves"]))
        return m["to"] if done == 1 else m["from"] + (m["to"] - m["from"]) * (way or gone)(m["path"], done)

    def points(self, t0: float, t1: float) -> list[tuple[float, float]]:
        """What it does from one time to another, as points with straight lines between them. What cuts a way lies on such a line: so what was
        before that stays as it was."""
        out = [(t0, self.at(t0))]
        for m, after in zip(self.moves, [*self.moves[1:], None]):
            over = min(m["arrives"], after["leaves"]) if after else m["arrives"]
            steps = m["path"] if isinstance(m["path"], list) else [(x, gone(m["path"], x)) for x in ((0, 1) if m["path"] == "even" else [k / STEPS for k in range(STEPS + 1)])]
            for x, done in steps:
                t = m["leaves"] + x * (m["arrives"] - m["leaves"])
                if t0 < t < min(over, t1) - 1e-9:
                    out.append((t, m["from"] + (m["to"] - m["from"]) * done))
            if t0 < over < t1:
                out.append((over, self.at(over, drawn)))
        return [*out, (t1, self.at(t1, drawn))]


def gone(path, x: float) -> float:
    """How much of a way is done after a share of the time."""
    return PATHS[path](x) if isinstance(path, str) else value(path, x)


def drawn(path, x: float) -> float:
    """The same as it is drawn, straight on between so many STEPS."""
    if path == "even" or not isinstance(path, str):
        return gone(path, x)
    step = min(STEPS - 1, int(x * STEPS))
    a, b = (gone(path, k / STEPS) for k in (step, step + 1))
    return a + (b - a) * (x * STEPS - step)


class Stroke:
    """What is set going once, and all that becomes of it until it is still."""

    def __init__(self, name: str, n: dict, at: float, by: str, course: Course, share: float = 1.0):
        self.name, self.notes, self.at, self.by, self.course, self.share = name, [n], at, by, course, share
        self.left: list[float] = []  # when the hand leaves each of its notes but the last
        self.until, self.damp, self.ended = math.inf, 0.0, "rang out"  # when it is still, in what time it was stopped, and by what
        self.rings, self.stops = at, math.inf  # since when it rings; and when something else than its own end stops it
        self.over = math.inf  # when it has died away by itself, if nothing does
        self.pick = None  # where on its string, as a share of all of it from the bridge, if that is known

    def goes_on(self, n: dict, leaves: float) -> None:
        self.notes.append(n)
        self.left.append(leaves)

    def stop(self, still: float, damp: float, by: str) -> None:
        """It is stopped, so that it is still by then, if it would sound for longer."""
        self.stops = min(self.stops, max(still, self.at + MOVE_S))
        if still < self.until:
            self.until = max(still, self.at + MOVE_S)
            self.damp, self.ended = min(damp, self.until - self.at), by

    def gesture(self, on: dict) -> dict:
        """As a performance has it. `on`: its string, and what that sounds if it is open."""
        moves = [m for m in self.course.moves if m["arrives"] > self.at and m["leaves"] < self.until]
        return {"id": self.name, "part": self.notes[0]["part"], "by": self.by, **on, **({"pick": self.pick} if self.pick else {}), "at": self.at, "until": self.until, "ended": self.ended,
                "damp": self.damp, "place": self.course.at(self.at), "moves": moves, "vibrato": self.shaken(),
                "notes": [{"id": n["id"], "at": max(n["start"], self.at), **({"fret": n["fret"]} if "fret" in n else {}),
                           **({"how": n["how"]} if i else {})} for i, n in enumerate(self.notes)]}

    def shaken(self) -> list[dict]:
        """Its vibratos, each with its note: from when on, and until the hand leaves that."""
        out = []
        for n, after, left in zip(self.notes, [*self.notes[1:], {}], [*self.left, math.inf]):
            v = n.get("articulation", {}).get("vibrato")
            if v and v["depth"] and n.get("fret") != 0:  # (an open string is not to be shaken)
                begins, ends = max(n["start"] + v["from"], self.at), min(left, self.until)
                # it is over the last time that it comes by the pitch itself (ambient/curves.py): but not before it is known that it is to be
                swings, sure = 2 * v["rate"], known(after) + BLOCKS_S
                if begins < sure and begins + math.floor((ends - begins) * swings + 1e-9) / swings < sure:
                    ends = begins + (math.ceil((sure - begins) * swings) + 0.1) / swings
                if begins < ends - EPS:
                    out.append({"note": n["id"], "depth": v["depth"], "rate": v["rate"], "from": begins, "over": v["over"], "until": ends})
        return out

    # As curves of a single note (ambient/curves.py)

    def curve(self, points) -> list | float:
        """From its own beginning; a number, if it does not change."""
        out: list = []
        for t, x in points:
            p = [round(t - self.at, 6), round(x, 6)]
            if len(out) > 1 and out[-2][1] == out[-1][1] == p[1]:
                out[-1] = p
            elif not out or p != out[-1]:
                out.append(p)
        return out[0][1] if all(x == out[0][1] for _, x in out) else out

    def through(self, of) -> list[tuple[float, float]]:
        """What each of its notes has while it is the one that sounds. `of`: a note's, as points from its beginning."""
        out = []
        for i, n in enumerate(self.notes):
            begins, ends = n["start"] if i else self.at, self.notes[i + 1]["start"] if i + 1 < len(self.notes) else self.until
            points = [(n["start"] + t, x) for t, x in of(n)]
            out += [(begins, value(points, begins)), *((t, x) for t, x in points if begins < t < ends), (ends, value(points, ends, True))]
        return out

    def frequency(self, hz_at) -> list | float:
        return self.curve((t, hz_at(x)) for t, x in self.course.points(self.at, self.until))

    def gain(self, loud) -> list | float:
        """`loud`: how loud each note is by itself. How it is stopped comes on top."""
        points = self.through(lambda n: [(t, min(100, self.share * loud(n) * 10 ** (x / 20))) for t, x in level(n)])
        if self.damp:
            stops = max(self.at, self.until - self.damp)
            points = [*((t, x) for t, x in points if t < stops), (stops, value(points, stops)), (self.until, 0.0)]
        return self.curve(points)

    def brightness(self, usual: float) -> list | float | None:
        """None: it is not asked for in any of its notes. `usual`: for those in which it is not."""
        if not any("brightness" in n.get("articulation", {}) for n in self.notes):
            return None

        def own(n: dict) -> list:
            x = n.get("articulation", {}).get("brightness", usual)
            points = x if isinstance(x, list) else [(0, x)]
            if n is self.notes[0] and all(y == points[0][1] for _, y in points):
                # a recording takes no notice of a number, only of what changes: so it does at once, by next to nothing
                return [(0, points[0][1]), (MOVE_S, points[0][1] + (1e-6 if points[0][1] < 0.5 else -1e-6))]
            return points
        return self.curve(self.through(own))


def level(n: dict) -> list[tuple[float, float]]:
    """A note's own level, dB: between two points in steps so small that they can be straight in the gain."""
    given = n.get("articulation", {}).get("level", 0)
    points = given if isinstance(given, list) else [(0, given)]
    out = [points[0]]
    for (t, x), (u, y) in zip(points, points[1:]):
        many = max(1, math.ceil(abs(y - x) / 1.5)) if u > t else 1
        out += [(t + (u - t) * k / many, x + (y - x) * k / many) for k in range(1, many + 1)]
    return out


def off(n: dict, t: float = 0.0) -> float:
    """How far off a note's place the hand is so many seconds after its beginning, in half steps. An open string is as it is tuned."""
    x = n.get("articulation", {}).get("off", 0) if n.get("fret") != 0 else 0
    return (value(x, t) if isinstance(x, list) else x) / 100


def motion(slide: dict, at: float, far: float, since: float, long: float) -> tuple[float, float]:
    """When a slide leaves and when it arrives. What is left open comes of its speed: but half of the note before it is heard, that
    began at `since`, or half of its own, that is so `long`."""
    takes = far / slide.get("speed", 1)
    leaves = slide["leaves"] if "leaves" in slide else max(slide["arrives"] - takes, (since - at) / 2)
    arrives = slide["arrives"] if "arrives" in slide else min(slide["leaves"] + takes, long / 2)
    return max(at + leaves, since), at + arrives


def known(n: dict) -> float:
    """Since when it is known that a note comes: since its player decided on it, if they hear others (ambient/musician.py)."""
    return n.get("decided", -math.inf)


class Player:
    """Who plays the notes one after another, in strokes. Those that something can still become of are `still`."""
    strung = False
    ring: float | None = None  # for how long a string rings, if that is asked for

    def __init__(self, voice: str):
        self.voice = voice
        self.strokes: list[Stroke] = []

    def plays(self, n: dict) -> bool:
        return by_hand(n, self.voice)

    def lead(self, n: dict, before: dict | None) -> tuple[float, float]:
        """How long before a note the hand leaves for it, s, and which share of the time since the note before that is at most (`motion`)."""
        lift, slide = LIFT_S if self.strung else 0.0, n.get("articulation", {}).get("slide") or SLIDES["slide"]
        if before is None or n.get("how") not in LEGATO:
            return lift, 1.0
        if "leaves" in slide:
            return max(lift, -slide["leaves"]), 1.0
        far = 12 * abs(math.log2(n["frequency"] / before["frequency"])) + abs(off(before, before["beats"]))
        return max(lift, far / slide["speed"] - slide["arrives"]), 0.5

    def play(self, notes: list[dict], lasts, long, holds) -> list[Stroke]:
        """`lasts`: how long a note sounds, if nothing else ends it, s, what is said to have ended it then, and how long it would if it was not damped;
        `before`: the one that it goes on from; `by`: as its player knew it when they decided on that one. `long`: for how many seconds it is written, as far as its player knows
        when it begins. `holds`: whether another can still go on from it, by when they decided on that."""
        self.lasts, self.long, self.holds = lasts, long, holds
        attacks = [(n["start"] + t, i, n) for n in notes for i, t in enumerate([0, *n.get("articulation", {}).get("again", ())])]
        for at, nth, n in sorted(attacks, key=lambda x: x[:2]):
            if nth:
                self.again(n, at, f"{n['id']}:again" + (f":{nth}" if nth > 1 else ""))
            else:
                self.note(n)
        return self.strokes

    def begin(self, n: dict, place: float, lowest: float = -math.inf) -> Stroke:
        """A note that is set going at its place or, if it is slid into, so far below."""
        s = Stroke(n["id"], n, n["start"], "pick", Course(place + off(n)))
        below = max(lowest, place - n["bend"]) if n.get("how") == "slide-in" else place
        if below < place - EPS:
            s.course.first = below
            self.slide(s.course, n, place, place - below, -math.inf)
        else:
            self.stay(s.course, n, place, 0.0)
        self.strokes.append(s)
        return s

    def go_on(self, there: list[Stroke], n: dict, place: float) -> float:
        """The hand goes on to a note in what sounds. When it leaves."""
        course = there[0].course
        leaves = self.slide(course, n, place, abs(place - course.at(n["start"])), there[0].notes[-1]["start"])
        for s in there:
            s.goes_on(n, leaves)
        return leaves

    def slide(self, course: Course, n: dict, place: float, far: float, since: float) -> float:
        slide = n.get("articulation", {}).get("slide") or SLIDES["slide-in" if n["how"] == "slide-in" else "slide"]
        leaves, arrives = motion(slide, n["start"], far, since, self.long(n))
        if leaves < known(n) + BLOCKS_S - EPS and arrives > leaves:  # they did not know then that they were to go so far
            leaves = min(known(n) + BLOCKS_S, arrives)
        there = max(0.0, arrives - n["start"])
        course.go(leaves, arrives, place + off(n, there), slide["path"])
        self.stay(course, n, place, there)
        return leaves

    def stay(self, course: Course, n: dict, place: float, since: float) -> None:
        """At a note, from so many seconds after its beginning on: where that is off by a curve, the hand follows it."""
        points = n.get("articulation", {}).get("off")
        for (t, x), (u, y) in zip(points, points[1:]) if isinstance(points, list) and n.get("fret") != 0 else ():
            if x != y and (u > since or t == u == since):
                leaves = max(t, since)
                since = max(u, leaves + MOVE_S)
                course.go(n["start"] + leaves, n["start"] + since, place + y / 100, "even")


class Voice(Player):
    """A line that is played one note at a time, by an instrument whose strings, if it has any, are not told apart (a fiddle, a
    harmonica): a note that is slid to, hammered on or pulled off goes on in the stroke of the one before it, if that is held until then."""

    def __init__(self, voice: str):
        super().__init__(voice)
        self.last: Stroke | None = None  # the line's
        self.sounding: list[Stroke] = []  # and with it what was added to its note

    def still(self) -> list[Stroke]:
        return self.sounding

    def on(self, s: Stroke) -> dict:
        return {}

    def hz(self, s: Stroke):
        return lambda place: 440 * 2 ** ((place - 69) / 12)

    def loud(self, s: Stroke, own):
        """A bow or a breath makes each note as loud as it is meant to be."""
        return own

    def note(self, n: dict) -> None:
        place, s = 69 + 12 * math.log2(n["frequency"] / 440), self.last
        before = s.notes[-1] if s and n.get("how") in LEGATO else None
        if before and before["beat"] + before["beats"] > n["beat"] - EPS and before["start"] < n["start"] and self.holds(before, n):
            self.go_on([s], n, place)
        else:
            s, before = self.begin(n, place), None
        if n.get("how") == "double":
            self.sounding.append(s)
        else:
            over, still = [x for x in self.sounding if x is not s and x.at < n["start"] - MOVE_S], max(n["start"], known(n) + lets_go(self.voice))
            for x in over:  # one note at a time
                if x.until > still and "alone" in x.notes[-1]["sounds"]:
                    x.until, x.ended = still, n["id"]
            self.last, self.sounding = s, [s, *(x for x in self.sounding if x is not s and x not in over)]
        lasts, s.ended, _ = self.lasts(n, before=before)
        s.until = n["start"] + lasts

    def again(self, n: dict, at: float, name: str) -> None:
        s = self.last
        if s and s.notes[-1] is n and at < s.until - MOVE_S:
            new = Stroke(name, n, at, "pick", s.course)
            new.until, new.ended, s.until, s.ended = s.until, s.ended, at, name
            self.last = new
            self.sounding.append(new)
            self.strokes.append(new)


class Strings(Player):
    """A line on an instrument with strings. A string rings until it is picked again, or as long as it does, or until the hand goes
    elsewhere: a bar is at one fret, and what it stopped at another is still when it leaves; the fingers of a hand reach further."""
    strung = True

    def __init__(self, voice: str, spec: dict, in_tune):
        """`in_tune`: a midi number, as the frequency that a player tunes a string to."""
        super().__init__(voice)
        tuned = spec.get("strings", OPEN[voice])
        self.hand = Hand(open_strings(spec, voice), SHORT.get(voice, ()) if len(tuned) == len(OPEN[voice]) else ())
        self.reach, self.ring, self.damp = spec.get("reach", REACHES.get(voice, REACH)), spec.get("ring"), spec.get("damp", DAMP_S)
        self.adds = spec.get("hammer", HAMMER)["adds"]
        self.in_tune = [in_tune(x) for x in self.hand.strings]
        self.open = [round(hz * 2 ** ((x - round(x)) / 12), 6) for hz, x in zip(self.in_tune, tuned)]
        self.sounding: dict[int, list[Stroke]] = {}  # what there is on each string: all in it goes where the hand goes

    def still(self) -> list[Stroke]:
        return [s for there in self.sounding.values() for s in there]

    def on(self, s: Stroke) -> dict:
        k = s.notes[0]["string"] - 1
        return {"string": k + 1, "open": self.open[k]}

    def hz(self, s: Stroke):
        return lambda place: self.open[s.notes[0]["string"] - 1] * 2 ** (place / 12)

    def loud(self, s: Stroke, own):
        """A string is as loud as it was picked."""
        return lambda n: own(s.notes[0])

    def died(self, at: float) -> None:
        for k in [k for k, there in self.sounding.items() if all(s.until <= at for s in there)]:
            del self.sounding[k]
            self.hand.held.pop(k, None)

    def ends(self, n: dict, before: dict | None = None, by: dict | None = None) -> tuple[float, str, float, float]:
        """How long, s, a string sounds that has a note, if nothing else stops it, what is said to have ended it, and in what time it is damped;
        and how long it would sound if it was not."""
        own = n.get("articulation", {})
        lasts, ended, rings = self.lasts(n, before=before, by=by)
        lasts, ended = (own["rings"], "damped") if "rings" in own else (lasts, ended)
        damp = own.get("damp", self.damp) if ended == "damped" else 0.0
        return lasts + damp, ended, damp, max(rings, lasts + damp)

    def until(self, s: Stroke, n: dict) -> float:
        """When a stroke is still, as its player knew it when they decided on a note."""
        if known(n) == -math.inf:
            return s.until
        lasts, ended, *_ = self.ends(s.notes[-1], by=n)
        return min(s.stops, (s.notes[-1]["start"] if ended == "damped" else s.rings) + lasts)

    def note(self, n: dict) -> None:
        """It gets its string and its fret, if it has none yet."""
        hand, at, how, k, own = self.hand, n["start"], n.get("how", "pick"), n.get("string", 0) - 1, n.get("articulation", {})
        self.died(n.get("decided", at))
        held = hand.held
        hand.held = {i: x for i, x in held.items() if any(self.until(s, n) > at for s in self.sounding[i])}
        if hand.on(k, n["midi"]):  # where it was played before
            on = hand.goes_on(k, at, n["midi"], how)
            hand.put(k, n["midi"], how)
        else:
            k, on = hand.take(at, n["midi"], how)
            n["string"] = k + 1
        n["fret"] = fret = n["midi"] - hand.strings[k]
        # the hand goes by its ear on a string that is in tune: if that is not, all that is played on it is off as much
        place, leaves = 12 * math.log2(n["frequency"] / self.in_tune[k]) if fret else 0.0, at - LIFT_S
        there, hand.held = self.sounding.get(k), held
        before = there[0].notes[-1] if on and there else None
        if before and self.holds(before, n):
            leaves = self.go_on(there, n, place)
            if how != "slide" and self.adds:  # it is struck where it is stopped now, or plucked where it was stopped
                there.append(Stroke(n["id"], n, at, how, there[0].course, self.adds))
                there[-1].pick = min(0.99, 2 ** (-max(place, there[0].course.at(leaves)) / 12))
                self.strokes.append(there[-1])
        else:
            for s in there or ():
                s.stop(at, PICK_S if s.notes[-1]["fret"] == fret else LIFT_S, n["id"])
            self.sounding[k], on, before = [self.begin(n, place, 0.0)], False, None
            self.sounding[k][0].pick = own.get("pick")
        if fret and how != "double":
            self.leave(k, fret, at, leaves, n["id"])
        lasts, ended, damp, rings = self.ends(n, before)
        for s in self.sounding[k]:
            s.until, s.ended, s.damp, s.rings, s.stops, s.over = at + lasts, ended, damp, at, math.inf, at + rings
        hand.held[k] = (n["midi"], hand.held[k][1] if on and k in hand.held else at)

    def leave(self, k: int, fret: int, at: float, leaves: float, by: str) -> None:
        """The hand goes to a fret on a string: what it stopped on others, further away than it reaches, is still soon after it left."""
        for i, there in self.sounding.items():
            n = there[0].notes[-1]
            if i != k and n["fret"] and abs(n["fret"] - fret) > self.reach and n["start"] < at - EPS and "rings" not in n.get("articulation", {}):
                damp = n.get("articulation", {}).get("damp", self.damp)
                for s in there:
                    s.stop(max(leaves, n["start"]) + damp, damp, by)

    def again(self, n: dict, at: float, name: str) -> None:
        """The same note picked again, if its string still has it and it sounds. It rings from there on as it did before."""
        k = n["string"] - 1
        there = self.sounding.get(k)
        if there and there[0].notes[-1] is n and there[0].ended in ("rang out", "damped") and any(s.until > at for s in there):
            s = Stroke(name, n, at, "pick", there[0].course)
            s.pick = n.get("articulation", {}).get("pick")
            s.until, s.ended, s.damp = (there[0].until, "damped", there[0].damp) if there[0].ended == "damped" else (at + self.ends(n)[0], "rang out", 0.0)
            s.over = at + max(self.ends(n)[3], s.until - at)
            for x in there:
                x.stop(at, PICK_S, name)
            self.sounding[k] = [s]
            self.strokes.append(s)
            self.hand.held[k] = (n["midi"], at)


def open_strings(spec: dict, voice: str) -> tuple[int, ...]:
    """The notes of a voice's open strings, whatever they are off."""
    return tuple(round(x) for x in spec.get("strings", OPEN[voice]))


def player(spec: dict, voice: str, in_tune) -> Player:
    """Who plays the melody on this voice."""
    return Strings(voice, spec, in_tune) if voice in OPEN else Voice(voice)
