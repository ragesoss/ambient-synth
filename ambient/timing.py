"""Time in a performance (ambient/perform.py): the clock that all go by, how each musician goes by it, and how loud.

What is asked for (performances.md, "Time") is checked by `read`. Some of it lies on the beats (`Time`): each beat's tempo, the
pauses, and how late and how loud each musician is there. That goes along with the beats when the form is edited. Some a note has
from its place in the beat and the bar (`Places`). The rest belongs to an attack, all that a musician plays at one moment, and
stays with its notes (`struck`). Whatever is thrown for has dice of its own, so timing never changes which notes are played.
"""

import math
from bisect import bisect_left, bisect_right

from . import asked, form
from .asked import said
from .dice import Decisions
from .dice import normal as thrown
from .form import EPS
from .score import PARTS
from .state import Invalid

WHO = tuple(p for p in PARTS if p != "texture")
LATE, LOUD = ("pace", "behind", "drift"), ("level", "swell")  # what a musician has on the beats: s, and dB
# What a note has by where it is, found anew whenever it is sounded; and what stays with it: `timing`, `dynamics`
PLACED = {"timing": ("swing", "beat", "bar", *LATE, "wait"), "dynamics": (*LOUD, "accent")}
KEPT = {"timing": ("jitter", "hesitate"), "dynamics": ("touch",)}


# What is asked for

def read(given, c: dict, parts: list[str]) -> dict | None:
    """A timing, checked, with each place by its name. None in it takes away what was asked for before; None for the whole of it,
    everything."""
    if given is None:
        return None
    out = fields(given, "timing", CLOCK, c)
    if out.get("musicians") is not None:
        who = [p for p in parts if p in WHO]
        for part in out["musicians"]:
            if part not in (*who, "all"):
                raise Invalid(f"timing is for the musicians there are, {', '.join(who)}, or for all, not {said(part)}")
        out["musicians"] = {part: own and fields(own, f"the {part}'s timing" if part != "all" else "all's timing", MUSICIAN, c)
                            for part, own in out["musicians"].items()}
    return out


def merged(before: dict, new: dict | None, depth: int = 2) -> dict:
    """What was asked for, with this put into it."""
    out = dict(before) if new is not None else {}
    for k, v in (new or {}).items():
        if depth and isinstance(v, dict) and (depth == 1 or k == "musicians"):
            v = merged(out.get(k, {}), v, depth - 1) or None
        if v is None:
            out.pop(k, None)
        else:
            out[k] = v
    if depth == 2 and "clock" in out and (no := [k for k in ("tempo", "pace", "phrases", "rubato") if k in out]):
        raise Invalid(f"a clock says itself when each beat comes: it cannot go with {no[0]}")
    return out


def fields(given, name: str, known: dict, c: dict) -> dict:
    if not isinstance(given, dict):
        raise Invalid(f"{name} is an object, such as {{ behind: 0.03 }}, not {said(given)}" if known is MUSICIAN else
                      f"{name} is an object, such as {{ tempo: 96, musicians: {{ bass: {{ behind: 0.03 }} }} }}, not {said(given)}")
    for k in given:
        if k not in known:
            raise Invalid(f"{name} has no {k}: there are {', '.join(known)}")
    return {k: v if v is None else known[k](v, k, c) for k, v in given.items()}


def number(low: float, high: float):
    return lambda v, name, c: asked.number(v, name, low, high)


def curve(low: float, high: float):
    """A number, or points, [beat, number] each: between them it changes evenly, and with two at one beat it jumps."""
    def check(v, name, c):
        if not isinstance(v, list):
            return asked.number(v, name, low, high)
        if not v or not all(isinstance(p, list) and len(p) == 2 for p in v):
            raise Invalid(f"{name} is a number, or a list of points, [beat, number] each, not {said(v)}")
        out = [[form.named(c, b, f"a beat of {name}", end=True, whole=True), asked.number(x, name, low, high)] for b, x in v]
        at = [form.position(c, b) for b, _ in out]
        if at != sorted(at):
            raise Invalid(f"the points of {name} are in the order of their beats, not {said(v)}")
        return out
    return check


def numbers(low: float, high: float):
    """One for each equal part of a beat, or of a bar."""
    def check(v, name, c):
        if not isinstance(v, list) or not 1 <= len(v) <= 96:
            raise Invalid(f"{name} is a list of numbers, one for each equal part, not {said(v)}")
        return [asked.number(x, name, low, high) for x in v]
    return check


def several(**known):
    """An object of numbers, or the first of them alone. `known`: (from, to, if it is left out; None: it is needed)."""
    def check(v, name, c):
        v = v if isinstance(v, dict) else {next(iter(known)): v}
        for k in v:
            if k not in known:
                raise Invalid(f"{name} has {', '.join(known)}, not {k}")
        out = {}
        for k, (low, high, other) in known.items():
            if k not in v and other is None:
                raise Invalid(f"{name} needs {k}, a number from {low} to {high}")
            out[k] = asked.number(v[k], f"the {k} of {name}", low, high) if k in v else other
        return out
    return check


def phrases(v, name, c):
    if not isinstance(v, dict) or not v.keys() & {"arch", "slowing"}:
        raise Invalid(f"{name} is an object with arch, slowing or both, such as {{ slowing: 0.1, over: 4 }}, not {said(v)}")
    out = several(arch=(-0.9, 0.9, 0), slowing=(-1, 0.9, 0), over=(1, 64, 2))(v, name, c)
    return out | {"over": asked.whole(out["over"], f"the over of {name}", 1, 64)}


def pauses(v, name, c):
    if not isinstance(v, list) or not all(isinstance(p, dict) and {"before", "seconds"} <= p.keys() <= {"before", "seconds", "held"} for p in v):
        raise Invalid(f"{name} is a list, such as [{{ before: 16, seconds: 0.5 }}], each with held: true if what ends there is held, not {said(v)}")
    return [{"before": form.named(c, p["before"], "a pause's before", whole=True), "seconds": asked.number(p["seconds"], "a pause's seconds", 0, 600),
             "held": asked.yes_or_no(p.get("held", False), "a pause's held")} for p in v]


def clock(v, name, c):
    if not isinstance(v, list) or len(v) < 2:
        raise Invalid(f"{name} is a list of seconds, when each beat comes, not {said(v)}")
    out = [asked.number(x, f"a time of the {name}", 0, 1e6) for x in v]
    if any(b - a < 0.05 for a, b in zip(out, out[1:])):
        raise Invalid(f"the times of the {name} go up, by 0.05 seconds or more from beat to beat")
    return out


def musicians(v, name, c):
    if not isinstance(v, dict):
        raise Invalid(f"{name} is an object, such as {{ bass: {{ behind: 0.03 }} }}, not {said(v)}")
    return v


def hesitate(v, name, c):
    v = dict(v) if isinstance(v, dict) else {"chance": v}
    long, back = v.pop("seconds", 0.2), v.pop("recover", 2)
    out = several(chance=(0, 1, None))(v, name, c)
    if isinstance(long, list) and len(long) == 2:
        long = [asked.number(x, f"the seconds of {name}", 0, 10) for x in long]
    else:
        long = asked.number(long, f"the seconds of {name}", 0, 10)
    return out | {"seconds": long, "recover": back if back is False else asked.number(back, f"the recover of {name}", 0, 64)}


CLOCK = {"tempo": curve(10, 600), "pace": curve(0.1, 10), "phrases": phrases, "rubato": several(amount=(0, 0.5, None), beats=(0.25, 256, 4)),
         "pauses": pauses, "clock": clock, "swing": number(0, 1), "seed": lambda v, name, c: asked.seed(v), "musicians": musicians}
MUSICIAN = {"behind": curve(-2, 2), "pace": curve(0.1, 10), "swing": number(0, 1), "beat": numbers(-1, 1), "bar": numbers(-1, 1),
            "drift": several(seconds=(0, 0.5, None), beats=(0.25, 256, 4)), "jitter": number(0, 0.2),
            "hesitate": hesitate, "miss": several(chance=(0, 1, None), beats=(0, 64, 0)),
            "level": curve(-60, 20), "swell": number(-40, 40), "accents": numbers(-40, 40), "touch": number(0, 12)}


def asked_in(p: dict) -> dict:
    """What is asked for in a performance, with all that its interventions made of it."""
    spec = p["provenance"]["options"].get("timing", {})
    for e in p["provenance"]["interventions"]:
        if "timing" in e:
            spec = merged(spec, e["timing"])
    return spec


def of(spec: dict, part: str) -> dict:
    """What is asked of one musician."""
    who = spec.get("musicians", {})
    return {**who.get("all", {}), **who.get(part, {})} if part in WHO else {}


# On the beats

class Time:
    """Time, as it lies on the beats of a composition: `lies` has a list of what each beat has, by what it is.

    "tempo": [at its beginning, at its end], beats a minute, and in between it changes evenly. "pause": before it, [seconds, whether
    what ends there is held], or None. (a musician, what makes it late or loud): [at its beginning, at its end] too, s or dB."""

    def __init__(self, c: dict, lies: dict | None = None):
        self.beats, self.tempo = len(c["beats"]), c["tempo"]
        self.lies = {k: v for k, v in (lies or {}).items() if any(x != self.none(k) for x in v)}
        self.even = None if {"tempo", "pause"} & self.lies.keys() else 60 / c["tempo"]  # each beat's length, if there is nothing to it
        if self.even is None:
            at, self.comes, self.over = 0.0, [], []  # when each beat comes; and when the one before it is over
            for tempo, pause in zip(self.each("tempo"), self.each("pause")):
                self.over.append(at)
                self.comes.append(at + (pause[0] if pause else 0))
                at = self.comes[-1] + seconds(tempo)
            self.over.append(at), self.comes.append(at)

    @classmethod
    def laid(cls, c: dict, spec: dict, dice: Decisions) -> "Time":
        """As it is asked for."""
        n, lies = len(c["beats"]), {}
        by = [along(spec["tempo"], c) if "tempo" in spec else [[c["tempo"]] * 2] * n]
        if "clock" in spec:
            each = [b - a for a, b in zip(spec["clock"], spec["clock"][1:])]
            by = [[[60 / s, 60 / s] for s in (each + each[-1:] * n)[:n]]]
        if "pace" in spec:
            by.append(along(spec["pace"], c))
        if "phrases" in spec:
            how = spec["phrases"]
            by.append(by_phrase(c, lambda b, b0, b1: 1 - how["slowing"] * max(0, 1 - (b1 - b) / min(how["over"], b1 - b0))))
            by.append(by_phrase(c, lambda b, b0, b1: 1 - how["arch"] * (2 * (b - b0) / (b1 - b0) - 1) ** 2))
        if "rubato" in spec:
            wanders = wander(c, dice, "clock", "rubato", spec, spec["rubato"]["amount"], spec["rubato"]["beats"])
            by.append([[math.exp(x) for x in pair] for pair in wanders])
        lies["tempo"] = tempi = [[round(min(1000, max(1, math.prod(x[i][side] for x in by))), 6) for side in (0, 1)] for i in range(n)]
        lies["pause"] = [None] * n
        for p in [*spec.get("pauses", ()), *([{"before": c["beats"][0], "seconds": spec["clock"][0], "held": False}] if "clock" in spec else ())]:
            if p["seconds"] and (at := where(c, p["before"])) < n:
                lies["pause"][at] = [p["seconds"], p["held"]]
        for part in WHO:
            own = of(spec, part)
            if "pace" in own:  # a clock of its own: how far that is from the common one
                late = [0.0]
                for tempo, pace in zip(tempi, along(own["pace"], c)):
                    late.append(late[-1] + seconds([t * p for t, p in zip(tempo, pace)]) - seconds(tempo))
                lies[part, "pace"] = [list(x) for x in zip(late, late[1:])]
            if "behind" in own:
                lies[part, "behind"] = along(own["behind"], c)
            if "drift" in own:
                lies[part, "drift"] = wander(c, dice, part, "drift", spec, own["drift"]["seconds"], own["drift"]["beats"])
            if "level" in own:
                lies[part, "level"] = along(own["level"], c)
            if "swell" in own:
                lies[part, "swell"] = by_phrase(c, lambda b, b0, b1: -own["swell"] * (2 * (b - b0) / (b1 - b0) - 1) ** 2)
        return cls(c, {k: v if k == "pause" else [[round(x, 6) for x in pair] for pair in v] for k, v in lies.items()})

    @classmethod
    def given(cls, p: dict) -> "Time":
        """As it is in a performance."""
        c, has = p["composition"], p.get("timing", {})
        lies = {(part, what): x for part, own in has.get("musicians", {}).items() for what, x in own.items()}
        if "tempo" in has:
            lies["tempo"] = has["tempo"]
        if "pauses" in has:
            lies["pause"] = [None] * len(c["beats"])
            for x in has["pauses"]:
                lies["pause"][x["beat"]] = [x["seconds"], x["held"]]
        return cls(c, lies)

    def as_given(self) -> dict:
        out = {"tempo": self.lies["tempo"]} if "tempo" in self.lies else {}
        if "pause" in self.lies:
            out["pauses"] = [{"beat": i, "seconds": x[0], "held": x[1]} for i, x in enumerate(self.lies["pause"]) if x]
        for part, what in (k for k in self.lies if isinstance(k, tuple)):
            out.setdefault("musicians", {}).setdefault(part, {})[what] = self.lies[part, what]
        return out

    def none(self, what) -> list | None:
        return {"tempo": [self.tempo] * 2, "pause": None}.get(what, [0, 0])

    def each(self, what) -> list:
        return self.lies.get(what) or [self.none(what)] * self.beats

    # As it is edited

    def spliced(self, pieces: list, c: dict) -> "Time":
        """When its beats are put together otherwise (form.spliced). On beats that are held all stays as it was."""
        lies = {}
        for what, old in self.lies.items():
            lies[what] = new = []
            for b0, b1, *_ in pieces:
                new += old[int(b0):int(b1)] if b0 is not None else [
                    None if what == "pause" else [new[-1][1]] * 2 if new else [old[0][0]] * 2] * int(b1)
        return Time(c, lies)

    def changed(self, was: "Time", now: "Time", c: dict) -> "Time":
        """With all that is different between two others."""
        what = {**self.lies, **was.lies, **now.lies}
        return Time(c, {k: [y if x != y else z for x, y, z in zip(was.each(k), now.each(k), self.each(k))] for k in what})

    def until(self, beat: int, now: "Time", c: dict) -> "Time":
        """As this one before a beat, and from there on as another."""
        return Time(c, {k: self.each(k)[:beat] + now.each(k)[beat:] for k in {**self.lies, **now.lies}})

    # What the time is, in seconds

    def at(self, beat: float) -> float:
        """When a place comes."""
        if self.even is not None:
            return beat * self.even
        i = min(self.beats - 1, int(beat + EPS))
        x = max(0.0, beat - i)
        return self.comes[i] + seconds(self.each("tempo")[i], x) if x < 1 else self.comes[-1] + (x - 1) * 60 / self.each("tempo")[i][1]

    def lasts(self, beat: float, beats: float, part: str | None = None, share: float = 1.0) -> float:
        """How long a musician's note is that lasts so many beats, or a share of that."""
        if self.even is not None:
            held = beats * self.even
        else:
            end = beat + beats
            i = round(end)
            on_it = abs(end - i) < EPS and i < self.beats and self.each("pause")[i]
            held = (self.over[i] if on_it and not on_it[1] else self.at(end)) - self.at(beat)
        late = [self.on(part, what, beat + beats, True) - self.on(part, what, beat) for what in LATE if (part, what) in self.lies]
        return share * (max(0.01, held + sum(late)) if late else held)

    # Of what is planned everything comes as expected. Who hears others can turn out to have been wrong (ambient/line.py)
    expected = lasts

    def planned(self, n: dict, after: dict) -> tuple:
        return n, after, self

    def lasting(self, n: dict, after: dict | None, how, fade: float | None = None, before: dict | None = None, by: dict | None = None) -> dict:
        return how(n, after, self)

    def intended(self, n: dict, name: str, at: float, duration: float) -> dict:
        return {}

    def holds(self, n: dict, after: dict) -> bool:
        return True

    def on(self, part: str, what: str, beat: float, end: bool = False) -> float:
        """How late or how loud a musician is at a place. `end`: for what ends there."""
        each = self.lies[part, what]
        i = min(self.beats - 1, max(0, math.ceil(beat - EPS) - 1 if end else int(beat + EPS)))
        a, b = each[i]
        return a + (b - a) * min(1.0, max(0.0, beat - i))

    def has(self, part: str, which: tuple[str, ...], beat: float) -> dict:
        found = {what: round(self.on(part, what, beat), 6) for what in which if (part, what) in self.lies}
        return {what: x for what, x in found.items() if x}

    def clock(self, part: str | None = None) -> list[float] | None:
        """When each beat comes, and the end. For a musician: when it has them, if it is ever late or early by what lies on them."""
        common = [self.at(i) for i in range(self.beats + 1)]
        late = [k[1] for k in self.lies if k[0] == part and k[1] in LATE]
        if part and not late:
            return None
        return [round(t + sum(self.on(part, what, i, end=i == self.beats) for what in late), 6) for i, t in enumerate(common)]


def seconds(tempo: list[float], x: float = 1.0) -> float:
    """How long so much of a beat lasts, whose tempo changes evenly from one to another."""
    a, b = tempo
    return 60 * x / a if a == b else 60 * math.log1p((b - a) * x / a) / (b - a)


def along(v, c: dict) -> list[list[float]]:
    """A curve's value at the beginning and at the end of every beat."""
    if not isinstance(v, list):
        return [[v, v]] * len(c["beats"])
    at, x = [where(c, b) for b, _ in v], [x for _, x in v]

    def between(k: int, t: float) -> float:
        return x[0] if k < 0 else x[k] if k + 1 == len(x) else x[k] + (x[k + 1] - x[k]) * (t - at[k]) / (at[k + 1] - at[k])

    return [[between(bisect_right(at, i) - 1, i), between(bisect_left(at, i + 1) - 1, i + 1)] for i in range(len(c["beats"]))]


def by_phrase(c: dict, how) -> list[list[float]]:
    """The same of what is so in every phrase: how(a beat, where the phrase begins, where it ends)."""
    return [[how(b, p["beat"], p["beat"] + p["beats"]), how(b + 1, p["beat"], p["beat"] + p["beats"])]
            for p in c["phrases"] for b in range(int(p["beat"]), int(p["beat"] + p["beats"]))]


def wander(c: dict, dice: Decisions, who: str, what: str, spec: dict, by: float, beats: float) -> list[list[float]]:
    """What goes up and down by itself around nothing, mostly by less than `by` (its standard deviation). The further apart two
    beats are, the less what it is at one says about the other: `beats` apart, a third. (An autoregressive process of the first order.)"""
    keep = math.exp(-1 / beats)
    x, out = by * normal(dice, f"{who}:start:{what}", c["beats"][0], spec), []
    for beat in c["beats"]:
        out.append([x, x := keep * x + by * math.sqrt(1 - keep ** 2) * normal(dice, f"{who}:{beat}:{what}", beat, spec)])
    return out


def normal(dice: Decisions, name: str, place: str, spec: dict) -> float:
    """A number that is thrown for with dice of its own."""
    return thrown(dice.dice(name, place, spec.get("seed")))


def where(c: dict, name: str) -> int:
    """The beat of a place, from the first; if that was taken out, of the first that comes after it in the tune."""
    try:
        return round(form.position(c, name))
    except Invalid:
        def order(beat):
            base, _, time = beat.partition("@")
            whole, _, more = base.partition("+")
            return int(time or 1), float(whole), float(more or 0)
        return next((i for i, b in enumerate(c["beats"]) if order(b) >= order(name)), len(c["beats"]))


# By their place

class Places:
    """What a note has from its place in the beat and in the bar."""

    def __init__(self, c: dict, spec: dict, swing: float):
        """`swing`: the state's."""
        self.c, self.bars, self.own = c, [b["beat"] for b in c["bars"]], {part: of(spec, part) for part in WHO}
        self.swings = {part: own.get("swing", spec.get("swing", swing)) for part, own in self.own.items()}

    def late(self, n: dict) -> dict:
        return self.those(n, ("beat", "beat", n["beat"] % 1), ("bar", "bar", self.in_bar(n)))

    def loud(self, n: dict) -> dict:
        return self.those(n, ("accents", "accent", self.in_bar(n)))

    def in_bar(self, n: dict) -> float:
        """From 0 to 1; more in a bar that was made longer. A pickup is in the end of one."""
        i = max(0, bisect_right(self.bars, n["beat"] + EPS) - 1)
        return (n["beat"] - self.bars[i] + self.c["bars"][i].get("from", 0)) / self.c["metre"]

    def those(self, n: dict, *which) -> dict:
        out = {}
        for asked_as, name, place in which:
            each = self.own.get(n["part"], {}).get(asked_as)
            i = int(place * len(each) + EPS) if each else 0
            if each and (x := each[i] if i < len(each) else each[0] if place > 1 - EPS and name == "beat" else 0):
                out[name] = x
        return out


# By the attack

def struck(notes, c: dict, spec: dict, dice: Decisions) -> list[dict]:
    """The notes, each with what its attack has of its own: a little sooner or later, louder or softer than meant; late after a
    hesitation, and less so with each beat; or missed. All that a musician plays at one moment goes together."""
    out = [bare(n) for n in notes]
    if "musicians" not in spec:
        return out
    seed = spec.get("seed")
    for part in WHO:
        own, attacks = of(spec, part), {}
        for n in out if own.keys() & {"jitter", "touch", "hesitate", "miss"} else ():
            if n["part"] == part:
                attacks.setdefault(n["beat"], []).append(n)
        late, lost = [], []  # hesitations: (beat, seconds, the decision); attacks missed: (beat, the decision)
        for beat in sorted(attacks):
            place, group = form.place(c["beats"], beat), sorted(attacks[beat], key=lambda n: n["id"])
            name, ids = f"{part}:{place}", [n["id"] for n in group]
            timing, dynamics, missed = {}, {}, False
            if own.get("jitter"):
                timing["jitter"] = own["jitter"] * normal(dice, f"{name}:jitter", place, spec)
            if own.get("touch"):
                dynamics["touch"] = own["touch"] * normal(dice, f"{name}:touch", place, spec)
            if "hesitate" in own:
                how, made = own["hesitate"], dice.throw(f"{name}:hesitate", part, "hesitate", round(beat, 6), place, seed)
                happens, long = made.chance(how["chance"]), how["seconds"]
                long = made.rng.uniform(*long) if isinstance(long, list) else long
                if happens:
                    long = made.told if isinstance(made.told, (int, float)) and not isinstance(made.told, bool) and 0 < made.told <= 10 else long
                    made.settle(round(long, 6))
                    late.append((beat, long, made))
                timing["hesitate"] = 0
                for since, long, by in late:
                    if left := still_late(long, beat - since, how["recover"]):
                        timing["hesitate"] += left
                        by.notes += ids
            if "miss" in own:
                made = dice.throw(f"{name}:miss", part, "miss", round(beat, 6), place, seed)
                if made.chance(own["miss"]["chance"]):
                    made.settle(True)
                    lost.append((beat, made))
                for since, by in lost:
                    if beat == since or beat < since + own["miss"]["beats"] - EPS:
                        missed = True
                        by.notes += ids
            for n in group:
                n["timing"] = {**n["timing"], **{k: round(x, 6) for k, x in timing.items() if abs(x) > EPS}}
                if any(abs(x) > EPS for x in dynamics.values()):
                    n["dynamics"] = {**n.get("dynamics", {}), **{k: round(x, 6) for k, x in dynamics.items()}}
                if missed:
                    n["missed"] = True
    return out


def bare(n: dict) -> dict:
    """A note without what `struck` gives it."""
    out = {k: v for k, v in n.items() if k != "missed"}
    for k, which in KEPT.items():
        if k in out:
            out[k] = {j: x for j, x in out[k].items() if j not in which}
            if k == "dynamics" and not out[k]:
                del out[k]
    return out


def still_late(long: float, beats: float, recover) -> float:
    """How much of a hesitation is left so many beats later."""
    if recover is False or beats < EPS:
        return long
    return long * max(0.0, 1 - beats / recover) if recover else 0.0
