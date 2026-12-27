"""One musician, who plays a part of a plan and hears what others play (ambient/ensemble.py has who plays together).

It has a performance in mind (ambient/perform.py), the plan, and a clock of its own, which says when it comes to each moment of
it. It hears when others begin a note, and which pitch that has, and takes it for one of the notes that it expects of them
(ambient/listening.py). How much later that comes than by its own clock moves the clock (`notice`). It can also stop to wait
(`stop`). It decides on a note its `reaction` before it has to begin with it, and nothing that it hears after that can change it
(`decide`). What comes of that, part by part, is in ambient/line.py.

It does one thing after another, each at a time that follows from what it did and heard before (`next`): so it plays the same in
however many steps it is advanced. What it heard, and what it did about it, is written down (`reactions`).
"""

import copy
import math
from bisect import bisect_left, bisect_right
from functools import cached_property, partial

from . import articulation, asked, form, score
from .asked import plain, said
from .dice import Own, normal
from .form import EPS
from .line import Line, lead, named
from .listening import Listening
from .perform import version, whole
from .record import recorded
from .sounding import one_at_a_time
from .state import Invalid
from .take import Take
from .timing import Time

GRID = 2  # onsets to a beat that are expected of somebody of whom nothing is known
PACE = 0.1, 10  # how fast its own tempo can be, times the plan's
LIMITS = [0.1, 2]  # and how slow and how fast others can make it, times its own: at the first it has all but stopped


# What it goes by

def fields(given, name: str, known: dict, first: str | None = None) -> dict:
    """An object of numbers, each (from, to, if it is left out); or the first of them alone."""
    if first and isinstance(given, (int, float)) and not isinstance(given, bool):
        given = {first: given}
    if not isinstance(given, dict):
        raise Invalid(f"{name} is an object with {', '.join(known)}" + (f", or a number, the {first}" if first else "") + f", not {said(given)}")
    for k in given:
        if k not in known:
            raise Invalid(f"{name} has no {k}: there are {', '.join(known)}")
    return {k: asked.number(given[k], f"the {k} of {name}", low, high) if k in given else other for k, (low, high, other) in known.items()}


def but(given, *names: str) -> tuple:
    """An object without some of what is in it, and those."""
    if not isinstance(given, dict):
        return given, *(None for _ in names)
    return {k: v for k, v in given.items() if k not in names}, *(given.get(k) for k in names)


def hears(v, name: str) -> dict:
    v, place = but(v, "place")
    return {**fields(v, name, {"latency": (0, 10, 0.0), "jitter": (0, 0.5, 0.0), "misses": (0, 1, 0.0), "mishears": (0, 1, 0.0)}),
            "place": place is not None and asked.yes_or_no(place, f"the place of {name}")}


def follows(v, name: str) -> dict:
    v, beyond = but(v, "beyond")
    far = {"seconds": (0, 60, 0.0), "phase": (0, 2, 1.0), "tempo": (0, 2, 0.0)}
    return {**fields(v, name, {"phase": (0, 2, 0.0), "tempo": (0, 2, 0.0), "allows": (-2, 2, 0.0), "sure": (0, 1, 0.5)}, "phase"),
            "beyond": None if beyond is None else fields(beyond, f"the beyond of {name}", far, "seconds")}


def waits(v, name: str) -> dict:
    v, at = but(v, "at")
    if at is not None and at not in ("bar", "phrase") and not (isinstance(at, list) and at):
        raise Invalid(f'the at of {name} is "bar", "phrase" or a list of beats, not {said(at)}')
    return {**fields(v, name, {"most": (0, 60, 2.0), "after": (0, 10, 0.1)}, "most"), "at": at}


ABOUT = {"hears": (hears, {"latency", "jitter", "misses", "mishears", "place"}), "follows": (follows, {"phase", "tempo", "allows", "sure", "beyond"}),
         "waits": (waits, {"most", "after", "at"})}  # what it can say about each of the others, or about all of them
# All that it can be given, and what each is if it is not
GIVEN = {"plays": None, "plan": None, "seed": None, "pace": 1, "limits": LIMITS, "steady": 0, "unsteady": 0, "reaction": 0.15, "hears": None, "follows": None,
         "waits": None, "knows": None, "mishaps": None, "begins": 0}


class About:
    """What is said of each of the others, by its name: what is said of `all` goes for those that have nothing of their own."""

    def __init__(self, given, option: str):
        read, known = ABOUT[option]
        by_name = isinstance(given, dict) and not given.keys() & known
        self.each = {who: read(v, f"{option}.{who}") for who, v in (given if by_name else {} if given is None else {"all": given}).items() if v is not None}
        self.none = read({}, option)

    def __getitem__(self, who: str) -> dict:
        return self.each.get(who) or self.each.get("all") or self.none

    def __contains__(self, who: str) -> bool:
        return who in self.each or "all" in self.each


class Plan:
    """A performance as a musician has it in mind."""

    def __init__(self, p):
        self.p = whole(p)
        if "reactions" in p:
            raise Invalid("a plan is what perform() or vary() gives, not what musicians made of one")
        self.c, self.time = p["composition"], Time.given(p)
        self.beats = self.c["beats"]
        self.begins = [self.time.at(i) for i in range(len(self.beats) + 1)]
        self.attacked: dict[str, list[dict]] = {}
        self.followed: dict[str, dict] = {}

    @cached_property
    def take(self) -> Take:
        return Take.of(self.p, version())

    @cached_property
    def hand(self):
        """Who plays the melody in strokes, if that is asked for."""
        return self.take.player() if articulation.asked_in(self.p) is not None else None

    def beat(self, at: float) -> float:
        """The beat that a second is in, and how far."""
        i = min(len(self.beats) - 1, max(0, bisect_right(self.begins, at + EPS) - 1))
        return i + (at - self.begins[i]) / self.long(i)

    def long(self, beat: float) -> float:
        """How long a beat lasts, s."""
        i = min(len(self.beats) - 1, max(0, int(beat + EPS)))
        return max(0.01, self.begins[i + 1] - self.begins[i])

    def second(self, beat: float) -> float:
        """And the other way round."""
        i = min(len(self.beats) - 1, max(0, int(beat + EPS)))
        return self.begins[i] + (beat - i) * self.long(i)

    def place(self, beat: float) -> str:
        return form.place(self.beats, beat)

    def attacks(self, part: str) -> list[dict]:
        """All that a part plays at one moment, one after another: when that is by the clock that all go by, how much later it plays, and how
        long before that it begins with it (ambient/line.py)."""
        if part not in self.attacked:
            at: dict[float, list[dict]] = {}
            for n in self.p["notes"]:
                if n["part"] == part:
                    at.setdefault(n["beat"], []).append(n)
            out = self.attacked[part] = []
            for beat in sorted(at):
                notes = sorted(at[beat], key=lambda n: (n["start"], n["id"]))
                leads = [lead(n, out[-1]["notes"][-1] if out else None, self.hand) for n in notes] if part == "melody" else [(0.0, 1.0)]
                out.append({"part": part, "beat": beat, "at": self.time.at(beat), "late": notes[0]["start"] - self.time.at(beat), "notes": notes, "lead": max(leads)})
        return self.attacked[part]

    def after(self, part: str) -> dict[str, dict]:
        """The next of each note, where one is played at a time."""
        if part not in self.followed:
            self.followed[part] = one_at_a_time([n for n in self.p["notes"] if n["part"] == part and not n.get("missed")])
        return self.followed[part]

    def expected(self, parts: list[str]) -> list[dict]:
        """What is expected of somebody who plays these parts (ambient/listening.py): each attack when the plan means it to come."""
        at: dict[float, list[dict]] = {}
        for part in parts:
            for a in self.attacks(part):
                at.setdefault(a["beat"], []).append(a)
        out = []
        for beat in sorted(at):
            notes = sorted((n for a in at[beat] for n in a["notes"]), key=lambda n: n["start"])
            spread = max((b["start"] - a["start"] for a, b in zip(notes, notes[1:])), default=0.0)
            out.append({"beat": beat, "at": at[beat][0]["at"] + min(n["timing"].get("swing", 0) for n in notes), "long": self.long(beat), "spread": spread,
                        "pitches": {n["midi"] % 12 for n in notes if "midi" in n}, "name": f"{at[beat][0]['part']}:{self.place(beat)}"})
        return out

    def grid(self, each: float) -> list[dict]:
        """And of somebody of whom only this is known: something so many times a beat at most."""
        return [{"beat": i / each, "at": self.time.at(i / each), "long": self.long(i / each), "name": f"beat:{self.place(i / each)}"}
                for i in range(math.floor(len(self.beats) * each + EPS))]


# All that becomes of one, as a snapshot has it (besides what it makes of the others)
STATE = ("t", "now", "own", "history", "relaxed", "coming", "count", "waiting", "gave_up", "mishap", "busy", "reactions", "named")


class Musician:
    """`others`: those that it plays with, and which parts of the plan they play, or how many notes to a beat."""

    def __init__(self, plan: Plan, name: str, plays: list[str], seed: str, given: dict, others: dict[str, list[str]]):
        self.plan, self.name, self.plays, self.seed, self.given = plan, name, plays, seed, given
        given, there = {**GIVEN, **given}, [part for part in score.PARTS if plan.attacks(part)]
        for part in plays:
            if part not in there:
                raise Invalid(f"{name} plays the {part}, and there is none in the plan: there are {', '.join(there)}")
        self.reaction, self.steady = asked.number(given["reaction"], "reaction", 0, 10), asked.number(given["steady"], "steady", 0, 1)
        self.unsteady, slow_fast = asked.number(given["unsteady"], "unsteady", 0, 0.2), given["limits"]
        if not isinstance(slow_fast, list) or len(slow_fast) != 2:
            raise Invalid(f"limits is [how slow, how fast] it can get, times its own tempo, such as [0.5, 2], not {said(slow_fast)}")
        self.limits = asked.number(slow_fast[0], "the slowest of the limits", 0.01, 1), asked.number(slow_fast[1], "the fastest of the limits", 1, 100)
        self.others = others
        self.hears, self.follows, self.waits = (About(given[x], x) for x in ABOUT)
        self.mishaps = sorted((self.happens(x) for x in given["mishaps"] or ()), key=lambda x: x["at"])
        self.ears: dict[str, Listening] = {}
        self.awaited_of: dict[str, list[bool]] = {}
        self.ahead = None  # what it does next, once that is known

        self.own = 1 / asked.number(given["pace"], "pace", *PACE)  # how long the plan's seconds are by its own tempo
        ahead = self.reaction + max(plan.attacks(part)[0]["lead"][0] for part in plays)
        self.t = self.now = asked.number(given["begins"], "begins", -1e6, 1e9) - ahead  # when it did the last thing; until when it was advanced
        # Its clock: from when on, where it is in the plan then, how long a second of the plan is, whether it stands, and how many
        # beats it has played more than the plan has until there, because it went back
        self.history: list[list] = [[self.t, -ahead / self.own, self.own, False, 0]]
        self.relaxed = 0.0  # on which beat it went back towards its own tempo last
        self.coming: list[dict] = []  # what it is still to hear
        self.count: dict[str, int] = {}  # how much of each it was given to hear
        self.waiting: dict | None = None
        self.gave_up: list[str] = []  # for whom it waits no more, until it hears them again
        self.mishap = 0  # which comes next
        self.busy = self.t  # until when a mishap keeps it from following
        self.reactions: list[dict] = []
        self.named: dict[str, int] = {}  # their names -> how many have it
        self.lines = {part: Line(self, part) for part in plays}

    def happens(self, x) -> dict:
        """Something that goes wrong, checked."""
        kinds = {"pause": lambda v, name: asked.number(v, name, 0, 600), "pace": lambda v, name: asked.number(v, name, *PACE),
                 "to": lambda v, name: form.named(self.plan.c, v, name)}
        if not isinstance(x, dict) or len(x) != 2 or "before" not in x or not x.keys() & kinds.keys():
            raise Invalid(f"a mishap is {{ before, pause }}, {{ before, pace }} or {{ before, to }}, such as {{ before: 16, pause: 0.8 }}, not {said(x)}")
        place, kind = form.named(self.plan.c, x["before"], "the before of a mishap"), next(k for k in x if k != "before")
        return {"at": self.plan.time.at(form.position(self.plan.c, place)), "before": place, kind: kinds[kind](x[kind], f"the {kind} of a mishap")}

    def ear(self, who: str) -> Listening:
        """What it makes of what somebody plays."""
        if who not in self.ears:
            known = self.others.get(who, GRID)
            grid = not isinstance(known, list)
            self.ears[who] = Listening(self.plan.grid(known) if grid else self.plan.expected(known), grid)
        return self.ears[who]

    # Its clock

    @cached_property
    def beaten(self) -> list[float]:
        """Where each beat of the plan is for it, whose own beats are not all as long."""
        out = [self.plan.begins[0]]
        for i, beat in enumerate(self.plan.beats):
            long = self.plan.long(i)
            out.append(out[-1] + max(long / 2, long + self.unsteady * normal(Own(f"{self.seed} {self.name} beat {beat}"))))
        return out

    def laid(self, x: float, a: list[float], b: list[float]) -> float:
        """What is there on one of these scales is where on the other? Before the first beat, both are the same."""
        if x < a[0]:
            return b[0] + x - a[0]
        i = min(len(a) - 2, bisect_right(a, x) - 1)
        return b[i] + (x - a[i]) * (b[i + 1] - b[i]) / (a[i + 1] - a[i])

    def comes(self, at: float, clock: list | None = None) -> float:
        """When it comes to a moment of the plan, if nothing happens until then."""
        since, where, long, *_ = clock or self.history[-1]
        if self.unsteady:
            at, where = (self.laid(x, self.plan.begins, self.beaten) for x in (at, where))
        return since + (at - where) * long

    def where(self, t: float, clock: list | None = None) -> float:
        """Where it is in the plan at a time."""
        since, where, long, stands, _ = clock or self.history[-1]
        if stands:
            return where
        if self.unsteady:
            return self.laid(self.laid(where, self.plan.begins, self.beaten) + (t - since) / long, self.beaten, self.plan.begins)
        return where + (t - since) / long

    def turn(self, t: float, where: float, long: float | None = None, stands: bool = False, more: float | None = None) -> None:
        """From now on its clock is there."""
        last, (slow, fast) = self.history[-1], self.limits
        self.history.append([t, where, min(self.own / slow, max(self.own / fast, long or last[2])), stands, last[4] if more is None else more])

    def goes(self, t: float, where: float, long: float) -> None:
        """It goes to where the others are. What it has played, and now comes to again, it plays again."""
        beat, more = self.plan.beat(self.where(t)), self.history[-1][4]
        self.turn(t, where, long)
        self.relaxed = self.plan.beat(where)
        if any([line.goes(t) for line in self.lines.values()]):
            self.history[-1][4] = more + beat - self.relaxed

    def relax(self, t: float) -> None:
        """It goes back towards its own tempo, by so much in each beat."""
        _, _, long, stands, _ = self.history[-1]
        beat = self.plan.beat(self.where(t))
        if beat > self.relaxed and not stands:
            beats, self.relaxed = beat - self.relaxed, beat
            if self.steady and abs(long / self.own - 1) > 1e-9:
                self.turn(t, self.where(t), self.own * (long / self.own) ** ((1 - self.steady) ** beats))

    def passes(self, at, after: float) -> float:
        """The first time from then on that it is there in the plan, or beyond. `at`: that, or what it is with so many beats more."""
        first = max(0, bisect_right(self.history, after, key=lambda x: x[0]) - 1)
        for i in range(first, len(self.history)):
            clock, until = self.history[i], self.history[i + 1][0] if i + 1 < len(self.history) else math.inf
            t, there = max(after, clock[0]), at(clock[4]) if callable(at) else at
            if self.where(t, clock) >= there - 1e-9:
                return t
            if clock[3]:
                if until == math.inf:
                    return max(t, self.now)
            elif (comes := self.comes(there, clock)) < until:
                return max(t, comes)
        return after

    # What it hears

    def hear(self, who: str, at: float, midi=None, beat: str | None = None, note: str | None = None, told: bool = False) -> None:
        """Somebody plays something, at a time that need not have come yet. `beat`: which place of the plan that is. It hears that only
        if it is `told`, or has an ear for it (`hears`). `note`: what that is, for the record: it does not hear that."""
        ear = self.hears[who]
        if beat is not None and not told:
            try:
                form.position(self.plan.c, beat)
            except Invalid:  # a place that is not in the plan as it has it in mind
                beat = None
        self.count[who] = self.count.get(who, 0) + 1
        name = f"{self.name}:hears:{note or f'{who}:{self.count[who]}'}"
        dice = Own(f"{self.seed} {name}")
        missed, off = dice.random() < ear["misses"], ear["jitter"] * normal(dice)
        if midi is not None and dice.random() < ear["mishears"]:
            midi += dice.choice([-1, 1]) * dice.randint(1, 6)
        o = {"heard": at + ear["latency"], "id": name, "who": who, "at": at + ear["latency"] + off, "midi": midi,
             "beat": beat if told or ear["place"] else None, "note": note, "missed": missed}
        when = lambda x: (x["heard"], x["who"], x["id"])  # (what it hears at the same time is in the same order whoever says it first)
        self.coming.insert(bisect_right(self.coming, when(o), key=when), o)
        self.ahead = None

    def notice(self, t: float) -> None:
        """It hears something."""
        o = self.coming.pop(0)
        who, comes, ear = o["who"], o["at"], self.ear(o["who"])
        r = {"id": o["id"], "what": "hears", "from": who, **({"note": o["note"]} if o["note"] is not None else {}),
             **({"midi": o["midi"]} if o["midi"] is not None else {})}
        if o["missed"]:
            return self.reacts(t, r | {"what": "misses"})
        before, stopped = ear.last, self.waiting
        if o["beat"] is not None:
            beat = form.position(self.plan.c, o["beat"])
            x, new, sure = ear.told(beat, comes), True, 1.0
            x = x or {"at": self.plan.time.at(beat), "beat": beat, "long": self.plan.long(beat), "name": f"beat:{o['beat']}"}
        else:
            i, new = ear.takes(comes, o["midi"], self.where(comes), self.history[-1][2])
            x, sure = None if i is None else ear.notes[i], ear.sure(comes, self.history[-1][2])
        if x is None or not new or before and before[0] == x["name"]:  # nothing that it expects, or more of what it heard just before
            return self.reacts(t, r | {"as": x and x["name"]})
        ear.last = [x["name"], comes]
        if who in self.gave_up:
            self.gave_up.remove(who)
        how = self.follows[who]
        late = comes - self.comes(x["at"]) - how["allows"]
        r |= {"as": x["name"], "sure": round(sure, 3), "late": late}
        if stopped:
            if stopped["for"] == who and x["at"] >= stopped["at"] - EPS:  # this is what it waited for: from here it goes on
                self.waiting = None
                self.goes(t, x["at"] + (t - comes + how["allows"]) / self.history[-1][2], self.history[-1][2])
                self.reacts(t, r)
                return self.reacts(t, {"id": f"{self.name}:goes on:{x['name']}", "what": "goes on", "for": who, "note": x["name"], "waited": t - stopped["since"]})
            return self.reacts(t, r)
        if late and comes >= self.busy and sure >= how["sure"]:
            long = self.history[-1][2]
            beats = 1.0 if before is None else min(1.0, max(0.0, (comes - before[1]) / (x["long"] * long)))
            far = how["beyond"] and abs(late) > how["beyond"]["seconds"]
            if far:
                phase, tempo = how["beyond"]["phase"], how["beyond"]["tempo"]
            else:
                phase, tempo = how["phase"], how["tempo"] * beats
                phase = 1 - (1 - phase) ** beats if phase <= 1 and beats else phase and beats * phase
            if phase or tempo:
                self.relax(t)
                long = self.history[-1][2]
                much = 1 + tempo * abs(late) / (x["long"] * long)  # a beat becomes so many times as long or, if the others are ahead, as short
                (self.goes if far else self.turn)(t, self.where(t - phase * late), long * much if late > 0 else long / much)
                r |= {"moves": phase * late, **({"pace": 1 / self.history[-1][2]} if tempo else {})}
        self.reacts(t, r)

    def reacts(self, t: float, r: dict) -> None:
        times = self.named[r["id"]] = self.named.get(r["id"], 0) + 1
        self.reactions.append({"at": t, "who": self.name, **r, "id": named(r["id"], times, "again")})

    # When it waits

    def awaited(self, who: str) -> list[bool]:
        """Which of the notes that it expects of somebody it waits for."""
        if who not in self.awaited_of:
            at, ear, c = self.waits[who]["at"], self.ear(who), self.plan.c
            if at is None:
                if ear.grid:
                    raise Invalid(f'{self.name} does not know what {who} plays, and cannot wait for every note of it: at says where it waits, "bar", "phrase" or a list of beats')
                self.awaited_of[who] = [True] * len(ear.notes)
            else:
                places = [x["beat"] for x in c[f"{at}s"]] if isinstance(at, str) else [form.position(c, form.named(c, x, f"where {self.name} waits for {who}")) for x in at]
                first = {bisect_left(ear.beats, beat - EPS) for beat in places}
                self.awaited_of[who] = [i in first for i in range(len(ear.notes))]
        return self.awaited_of[who]

    def absent(self, who: str) -> tuple[float, int] | None:
        """When it will notice that somebody does not play what it waits for, if they do not; and what that is."""
        if who in self.gave_up:
            return None
        awaited = self.awaited(who)
        i = next((i for i in range(self.ear(who).due, len(awaited)) if awaited[i]), None)
        return None if i is None else (self.comes(self.ear(who).notes[i]["at"]) + self.follows[who]["allows"] + self.waits[who]["after"], i)

    def stop(self, t: float, who: str, i: int) -> None:
        """Somebody is late: it waits."""
        x = self.ear(who).notes[i]
        self.relax(t)
        self.turn(t, self.where(t), stands=True)
        self.waiting = {"for": who, "at": x["at"], "since": t, "note": x["name"]}
        self.reacts(t, {"id": f"{self.name}:waits:{x['name']}", "what": "waits", "for": who, "note": x["name"]})

    def give_up(self, t: float) -> None:
        """It has waited for long enough, and goes on."""
        w, self.waiting = self.waiting, None
        self.gave_up.append(w["for"])
        self.turn(t, self.history[-1][1])
        self.reacts(t, {"id": f"{self.name}:gives up:{w['note']}", "what": "gives up", "for": w["for"], "note": w["note"], "waited": t - w["since"]})

    # What it plays

    def goes_wrong(self, t: float, next_: dict) -> None:
        """What is to go wrong before the next that it plays."""
        x, here = self.mishaps[self.mishap], self.where(t)
        self.mishap += 1
        if "pace" in x:
            self.own /= x["pace"]
            self.turn(t, here, self.history[-1][2] / x["pace"])
        elif "pause" in x:
            self.turn(t, self.where(t - x["pause"]))
            self.busy = self.comes(next_["at"])
        else:  # it goes on somewhere else, as if it were there
            to = self.plan.time.at(form.position(self.plan.c, x["to"]))
            there = to + here - x["at"]
            self.turn(t, there, more=self.history[-1][4] + self.plan.beat(here) - self.plan.beat(there))
            for line in self.lines.values():
                line.k = next((k for k, a in enumerate(line.attacks) if a["at"] >= to - EPS), len(line.attacks))
            self.relaxed = self.plan.beat(there)
        self.reacts(t, {"id": f"{self.name}:mishap:{self.mishap}", "what": "mishap", **{k: v for k, v in x.items() if k != "at"}})

    def decide(self, t: float, line: Line) -> None:
        """It decides on what it plays next of a part: from now on nothing changes that any more."""
        self.relax(t)
        a = line.attacks[line.k]
        if self.mishap < len(self.mishaps) and self.mishaps[self.mishap]["at"] <= a["at"] + EPS:
            return self.goes_wrong(t, a)
        late = line.decide(t)
        if late is not None:  # the next is due already
            name = f"{line.part}:{self.plan.place(a['beat'])}"
            self.reacts(t, {"id": f"{self.name}:leaves out:{name}", "what": "leaves out", "note": name, "late": late})

    # One thing after another

    @property
    def next(self) -> float | None:
        """When it does the next thing, if it hears nothing new before; None: it is done."""
        if self.ahead is None:
            can, now = [], max(self.t, self.now)
            if self.waiting:
                can.append((max(now, self.waiting["since"] + self.waits[self.waiting["for"]]["most"]), 2, self.give_up))
            elif not self.ended():
                can += [(max(now, line.due()), 0, partial(self.decide, line=line)) for line in self.lines.values() if not line.ended()]
                for who in self.others:
                    if who in self.waits and (found := self.absent(who)):
                        can.append((max(now, found[0]), 3, partial(self.stop, who=who, i=found[1])))
            if self.coming:
                can.append((max(now, self.coming[0]["heard"]), 1, self.notice))
            self.ahead = min(can, key=lambda x: x[:2]) if can else (None,)
        return self.ahead[0]

    def step(self) -> list[dict]:
        """It does the next thing. The notes that it decided to play."""
        if self.next is None:
            return []
        (t, _, does), had = self.ahead, [len(line.played) for line in self.lines.values()]
        does(t)
        self.t, self.ahead = t, None
        return [n for line, first in zip(self.lines.values(), had) for i in range(first, len(line.played)) for n in line.notes(i)]

    # For whoever plays with it

    def observe(self, notes) -> None:
        """What others play: { who, at }, with midi if it has a pitch, and with the beat if that is known; or notes as other musicians here
        play them. Of those it hears whose they are, when they begin and which pitch they have, and no more."""
        heard = []
        for o in notes if isinstance(notes, list) else [notes]:
            if not isinstance(o, dict) or not ({"who", "at"} <= o.keys() or {"part", "start"} <= o.keys()):
                raise Invalid(f'what is heard is {{ who, at }}, with midi if it has a pitch, such as {{ who: "bass", at: 1.5, midi: 43 }}, or a note that another musician plays, not {said(o)}')
            own = "at" in o
            who, at, midi = o.get("who", o.get("part")), o["at" if own else "start"], o.get("midi")
            if not isinstance(who, str):
                raise Invalid(f"who is a name, not {said(who)}")
            if who in (self.name, *self.plays) or o.get("missed"):
                continue
            beat = o.get("beat")
            if beat is not None:
                beat = form.named(self.plan.c, beat, "the beat of what is heard") if own else self.plan.place(beat)
            heard.append((who, asked.number(at, "the at of what is heard", -1e6, 1e9), None if midi is None else asked.number(midi, "the midi of what is heard", 0, 127),
                          beat, o.get("id"), own))
        for it in heard:  # (if all of them make sense)
            self.hear(*it)

    def advance(self, until, heard=()) -> dict:
        """All that it does until then: the notes that it decides to play, which begin its `reaction` later or later still. `heard`: what others
        play, as for `observe`."""
        if asked.number(until, "until", -1e6, 1e9) < self.now:
            raise Invalid(f"{self.name} has been advanced to {round(self.now, 6)}: it does not go back to {said(until)} (a snapshot does)")
        self.observe(list(heard))
        had, notes = len(self.reactions), []
        while self.next is not None and self.next <= until:
            notes += self.step()
        self.now, self.ahead = float(until), None
        return plain({"now": self.now, "next": self.next, "ended": self.ended(), "notes": sorted(notes, key=lambda n: n["start"]),
                      "events": self.new_events() if notes or len(self.reactions) > had or self.waiting else [], "reactions": self.reactions[had:]})

    def new_events(self) -> list[dict]:
        """The single notes that are new since it said them last, or that sound otherwise from now on: they last longer, or less long."""
        return [e for line in self.lines.values() for e in line.new()]

    def ended(self) -> bool:
        """Whether there is nothing left that it could play."""
        return all(line.ended() for line in self.lines.values())

    def snapshot(self) -> dict:
        """All that has become of it: with the same plan, it goes on from there."""
        return copy.deepcopy({"plan": self.plan.p["provenance"]["id"], "name": self.name, "seed": self.seed, "options": self.given,
                              "state": {**{k: getattr(self, k) for k in STATE}, "ears": {who: ear.state() for who, ear in self.ears.items()},
                                        "lines": {part: line.state() for part, line in self.lines.items()}}})

    def record(self, others: list["Musician"] = ()) -> dict:
        """What it has played so far, as a performance (ambient/perform.py); and what `others` have who play the same plan, or their own."""
        all_ = [self, *others]
        for what, its in ("name", [m.name for m in all_]), ("part", [part for m in all_ for part in m.plays]):
            if len(set(its)) < len(its):
                raise Invalid(f"those who are recorded together have the same {what}, {next(x for x in its if its.count(x) > 1)}")
        return recorded(self.plan, all_, self.seed, {m.name: m.given | ({"seed": m.seed} if m.seed != self.seed else {}) for m in all_})

    def restore(self, state: dict, before: dict) -> "Musician":
        """It goes on from there. `before`: what it went by until then: from now on it goes by what it was `given`."""
        state = copy.deepcopy(state)
        for k in STATE:
            setattr(self, k, state[k])
        for who, its in state["ears"].items():
            self.ear(who).restore(its)
        for part, its in state["lines"].items():
            self.lines[part].restore(its)
        faster, here = self.given.get("pace", 1) / before.get("pace", 1), self.where(self.now)
        if faster != 1:
            self.own /= faster
            self.turn(self.now, here, self.history[-1][2] / faster, self.waiting is not None)
        if self.given.get("mishaps") != before.get("mishaps"):  # what is still to come of them
            self.mishap = sum(x["at"] < here for x in self.mishaps)
        self.ahead = None
        return self

    # What it comes to

    def sounded(self) -> tuple[list, list, list]:
        """The notes that it decided to play, what the strings do, and the single notes."""
        out = [], [], []
        for line in self.lines.values():
            for all_, some in zip(out, line.whole()):
                all_ += some
        return out

    def clock(self) -> list[float | None]:
        """When it has each beat of the plan, and the end: the last time that it comes there. None: it has not yet."""
        out: list = [(None, None)] * len(self.plan.begins)  # when, and how many beats it has played more until then
        over = math.inf if self.ended() else self.now + 1e-9
        for i, clock in enumerate(self.history):
            until, here, last = self.history[i + 1][0] if i + 1 < len(self.history) else over, clock[1], self.history[i - 1] if i else None
            before = self.where(clock[0], last) if last else here
            for b in range(bisect_left(self.plan.begins, min(here, before) - 1e-9), len(out)):
                at = self.plan.begins[b]
                if at < here - 1e-9:
                    if at > before - 1e-9:  # it jumps over it, or away from it
                        out[b] = clock[0], clock[4]
                elif clock[3] or (comes := self.comes(at, clock)) >= until:
                    break
                else:
                    out[b] = comes, clock[4]
            for b in range(bisect_right(self.plan.begins, here)) if last and last[3] and not clock[3] else ():  # it has waited, and is there since a moment ago
                if (comes := self.comes(self.plan.begins[b], clock)) >= last[0]:
                    out[b] = comes, clock[4]
        for line in self.lines.values():
            for k, at, _, more, *_ in line.played:  # what it has played on a beat says it better
                b, off = divmod(line.attacks[k]["beat"], 1)
                if off < EPS and out[int(b)][1] in (None, more):
                    out[int(b)] = at - line.attacks[k]["late"], more
        return [None if t is None else round(t, 6) for t, _ in out]
