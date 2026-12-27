"""One musician, who plays a part of a plan and hears what others play (ambient/ensemble.py has who plays together).

It has a performance in mind (ambient/perform.py), the plan, and a clock of its own, which says when it comes to each moment of
it. It hears when others begin a note, and which pitch that has, and takes it for one of the notes that it expects of them
(ambient/listening.py). How much later that comes than by its own clock moves the clock (`notice`). It can also stop to wait
(`stop`), or go round the bar until they come. It decides on a note its `reaction` before it has to begin with it, and nothing that it
hears after that can change it (`decide`); if somebody else plays more than it expected, it can leave them room. What comes of that,
part by part, is in ambient/line.py.

The plan can become another while it plays: because it is told so (`vary`), or because the others play another chord (`considers`;
ambient/changes.py). What it has not decided on yet it plays from that.

It does one thing after another, each at a time that follows from what it did and heard before (`next`): so it plays the same in
however many steps it is advanced. What it heard, and what it did about it, is written down (`reactions`).
"""

import copy
import json
import math
from bisect import bisect_left, bisect_right
from functools import cached_property, partial

from . import articulation, asked, form, score
from .asked import plain, said
from .changes import Chords
from .dice import Own, normal
from .form import EPS
from .line import Line, lead, named
from .listening import SAME_S, Listening
from .perform import vary, version, whole
from .record import recorded
from .sounding import PIECE, one_at_a_time
from .state import Invalid
from .take import Take
from .timing import Time
from .voices import BLOCKS_S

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
    v, beyond, chords = but(v, "beyond", "chords")
    far = {"seconds": (0, 60, 0.0), "phase": (0, 2, 1.0), "tempo": (0, 2, 0.0)}
    return {**fields(v, name, {"phase": (0, 2, 0.0), "tempo": (0, 2, 0.0), "allows": (-2, 2, 0.0), "sure": (0, 1, 0.5)}, "phase"),
            "beyond": None if beyond is None else fields(beyond, f"the beyond of {name}", far, "seconds"),
            "chords": None if chords is None else asked.number(chords, f"the chords of {name}", 0.5, 1)}  # (less sure than that it stays where it is)


def beats_of(v, name: str):
    """At which of the beats something is: the first of each bar or phrase, or these."""
    if v is not None and v not in ("bar", "phrase") and not (isinstance(v, list) and v):
        raise Invalid(f'{name} is "bar", "phrase" or a list of beats, not {said(v)}')
    return v


def waits(v, name: str) -> dict:
    v, at, meanwhile = but(v, "at", "meanwhile")
    if meanwhile not in (None, "bar"):
        raise Invalid(f'the meanwhile of {name} is "bar", to go round that until they come, not {said(meanwhile)}')
    return {**fields(v, name, {"most": (0, 60, 2.0), "after": (0, 10, 0.1)}, "most"), "at": beats_of(at, f"the at of {name}"), "meanwhile": meanwhile}


def yields(v, name: str) -> dict:
    v, keeps, softer = but(v, "keeps", "softer")
    return {**fields(v, name, {"more": (1, 100, 2.0), "beats": (0.25, 64, 2.0)}, "more"), "keeps": beats_of(keeps, f"the keeps of {name}"),
            "softer": None if softer is None else asked.number(softer, f"the softer of {name}", 0, 60)}


ABOUT = {"hears": (hears, {"latency", "jitter", "misses", "mishears", "place"}), "follows": (follows, {"phase", "tempo", "allows", "sure", "beyond", "chords"}),
         "waits": (waits, {"most", "after", "at", "meanwhile"}),
         "yields": (yields, {"more", "beats", "keeps", "softer"})}  # what it can say about each of the others, or about all of them
# All that it can be given, and what each is if it is not
GIVEN = {"plays": None, "plan": None, "seed": None, "pace": 1, "limits": LIMITS, "steady": 0, "unsteady": 0, "reaction": 0.15, "hears": None, "follows": None,
         "waits": None, "yields": None, "knows": None, "mishaps": None, "begins": 0}


class About:
    """What is said of each of the others, by its name: what is said of `all` goes for those that have nothing of their own."""

    def __init__(self, given, option: str, others):
        read, known = ABOUT[option]
        by_name = isinstance(given, dict) and (given.keys() <= {*others, "all"} or not given.keys() & known)  # (somebody can be called tempo, or chords)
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
        self.others: dict[str, "Plan"] = {}  # what became of it

    @cached_property
    def take(self) -> Take:
        return Take.of(self.p, version())

    @cached_property
    def notes(self) -> dict[str, dict]:
        return {n["id"]: n for n in self.p["notes"]}

    @cached_property
    def chords(self) -> Chords:
        """The chords that there can be."""
        return Chords(self.p["provenance"]["state"], self.c)

    def varied(self, interventions, propagate: bool) -> "Plan":
        """The plan with something in it changed (ambient/perform.py)."""
        name = json.dumps([interventions, propagate], sort_keys=True)
        if name not in self.others:
            self.others[name] = Plan(vary(self.p, interventions=interventions, propagate=propagate))
        return self.others[name]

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

    @cached_property
    def attack(self) -> dict[str, dict]:
        """Which of them each note is of."""
        return {n["id"]: a for part in score.PARTS for a in self.attacks(part) for n in a["notes"]}

    @cached_property
    def lengths(self) -> dict[str, float]:
        """How long its single notes are, s."""
        return {e["id"]: e["duration"] for e in self.p["events"]}

    @cached_property
    def goes_on(self) -> dict[str, dict]:
        """What goes on from each note, on its string or in its breath."""
        return {a["id"]: self.notes[b["id"]] for g in self.p["gestures"] for a, b in zip(g["notes"], g["notes"][1:])}

    def after(self, part: str) -> dict[str, dict]:
        """The next of each note, where one is played at a time."""
        if part not in self.followed:
            self.followed[part] = one_at_a_time([n for n in self.p["notes"] if n["part"] == part and not n.get("missed")])
        return self.followed[part]

    def expected(self, parts: list[str]) -> list[dict]:
        """What is expected of somebody who plays these parts (ambient/listening.py): each attack when it is to come in this piece, whoever
        plays it. How they play it, a little later or not evenly, nobody else knows."""
        at: dict[float, list[dict]] = {}
        for part in parts:
            for a in self.attacks(part):
                at.setdefault(a["beat"], []).append(a)
        out = []
        for beat in sorted(at):
            notes = sorted((n for a in at[beat] for n in a["notes"]), key=lambda n: n["start"])
            spread = max((b["start"] - a["start"] for a, b in zip(notes, notes[1:])), default=0.0)
            out.append({"beat": beat, "at": at[beat][0]["at"] + min(sum(n["timing"].get(x, 0) for x in PIECE) for n in notes), "long": self.long(beat), "spread": spread,
                        "pitches": {n["midi"] % 12 for n in notes if "midi" in n}, "name": f"{at[beat][0]['part']}:{self.place(beat)}",
                        "chord": next((n["chord"] for n in notes if n["part"] != "melody" and n.get("chord")), None)})  # (a tune is the same over any)
        return out

    def grid(self, each: float) -> list[dict]:
        """And of somebody of whom only this is known: something so many times a beat at most."""
        return [{"beat": i / each, "at": self.time.at(i / each), "long": self.long(i / each), "name": f"beat:{self.place(i / each)}"}
                for i in range(math.floor(len(self.beats) * each + EPS))]


# All that becomes of one, as a snapshot has it (besides what it makes of the others)
STATE = ("t", "now", "own", "history", "relaxed", "coming", "count", "waiting", "gave_up", "mishaps", "mishap", "busy", "reactions", "named", "changes", "turned", "chart",
         "went", "harmony", "theirs", "odd", "onsets")


class Musician:
    """`others`: those that it plays with, and which parts of the plan they play, or how many notes to a beat."""

    def __init__(self, plans: list[Plan], name: str, plays: list[str], seed: str, given: dict, others: dict[str, list[str]]):
        """`plans`: all that it has had in mind, one after another."""
        self.plans, self.plan, self.name, self.plays, self.seed, self.given = plans, plans[-1], name, plays, seed, given
        plan = plans[0]
        given, there = {**GIVEN, **given}, [part for part in score.PARTS if plan.attacks(part)]
        for part in plays:
            if part not in there:
                raise Invalid(f"{name} plays the {part}, and there is none in the plan: there are {', '.join(there)}")
        # (what it does can change the sound from a little before on, which nobody is to have heard by then)
        self.reaction, self.steady = max(BLOCKS_S, asked.number(given["reaction"], "reaction", 0, 10)), asked.number(given["steady"], "steady", 0, 1)
        self.unsteady, slow_fast = asked.number(given["unsteady"], "unsteady", 0, 0.2), given["limits"]
        if not isinstance(slow_fast, list) or len(slow_fast) != 2:
            raise Invalid(f"limits is [how slow, how fast] it can get, times its own tempo, such as [0.5, 2], not {said(slow_fast)}")
        self.limits = asked.number(slow_fast[0], "the slowest of the limits", 0.01, 1), asked.number(slow_fast[1], "the fastest of the limits", 1, 100)
        self.others = others
        self.hears, self.follows, self.waits, self.yields = (About(given[x], x, others) for x in ABOUT)
        if any(self.follows[who]["chords"] is not None for who in others if who in self.follows):
            plan.take.ours()  # it can play it with other chords
        self.changes: list[list] = []  # how each of its plans came of the one before: [the interventions, whether they propagate, the name of the reaction]
        self.turned: list[list] = []  # and by which clock, and when
        self.chart = 0  # the last of them that was not only because of what it heard: from that it knows what the others play
        self.went: dict[str, int] = {}  # ... but for those whom it has heard play another chord since: from which of them it knows that
        self.mishaps = sorted((self.happens(x) for x in given["mishaps"] or ()), key=lambda x: x["at"])
        self.ears: dict[str, Listening] = {}
        self.awaited_of: dict[str, list[bool]] = {}
        self.kept_of: dict[str, list[float]] = {}
        self.beaten_of: dict[int, list[float]] = {}
        self.ahead = None  # what it does next, once that is known

        self.own = 1 / asked.number(given["pace"], "pace", *PACE)  # how long the plan's seconds are by its own tempo
        ahead = self.reaction + max(plan.attacks(part)[0]["lead"][0] for part in plays)
        self.t = self.now = asked.number(given["begins"], "begins", -1e6, 1e9) - ahead  # when it did the last thing; until when it was advanced
        # Its clock: from when on, where it is in the plan then, how long a second of the plan is, until when it stands, if it does, and how many
        # beats it has played more than the plan has until there, because it went back
        self.history: list[list] = [[self.t, -ahead / self.own, self.own, None, 0]]
        self.relaxed = 0.0  # on which beat it went back towards its own tempo last
        self.coming: list[dict] = []  # what it is still to hear
        self.count: dict[str, int] = {}  # how much of each it was given to hear
        self.waiting: dict | None = None
        self.gave_up: list[str] = []  # for whom it waits no more, until it hears them again
        self.mishap = 0  # which comes next
        self.busy = self.t  # until when a mishap keeps it from following
        self.reactions: list[dict] = []
        self.named: dict[str, int] = {}  # their names -> how many have it
        self.harmony: list[list] = []  # what it has heard of those whose chords it goes by: [the beat, who, which pitch] each
        self.theirs: list[list] = []  # which chords it takes them to play instead of the one that it expects there: [since which beat, its pitches] each
        self.odd = False  # whether there was something in it that it has not considered yet
        self.onsets: dict[str, list[float]] = {}  # when it has heard those play for whom it leaves room
        self.lines = {part: Line(self, part) for part in plays}
        for who in others:  # (what makes no sense is refused now, and not when it gets there)
            if who in self.waits:
                self.awaited(who)
            if who in self.yields:
                self.keeps(who)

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
            self.ears[who] = Listening(self.expected(who), not isinstance(self.others.get(who, GRID), list))
        return self.ears[who]

    def its(self, who: str) -> Plan:
        """The plan that somebody else plays from, as far as it can know."""
        return self.plans[self.went.get(who, self.chart)]

    def expected(self, who: str) -> list[dict]:
        """What it expects them to play."""
        known = self.others.get(who, GRID)
        return self.its(who).expected(known) if isinstance(known, list) else self.its(who).grid(known)

    # What it has in mind

    def turns(self, t: float, plan: Plan, change: list, whose: list[str] | None = None) -> None:
        """From now on it has another plan in mind. `change`: how that came of the one before. `whose`: who plays from that as well, if not all."""
        was, voices = self.plan, lambda p: [p.p["musicians"].get(part, {}).get("voice") for part in self.plays]
        if voices(plan) not in (voices(was), [None] * len(self.plays)) or articulation.asked_in(plan.p) != articulation.asked_in(was.p):
            raise Invalid(f"{self.name} goes on on the same instrument, and plays it as before: neither can change while it plays")
        been = [self.where(until, clock) for clock, until in zip(self.history, [x[0] for x in self.history[1:]] + [t])]
        on = [*map(was.beat, been), *(line.of(i)["beat"] for line in self.lines.values() for i in range(len(line.played)))]
        here = min(len(was.beats) - 1, math.floor(max(on) + EPS))
        if plan.beats[:here + 1] != was.beats[:here + 1] or any(abs(a - b) > 1e-6 for a, b in zip(plan.begins[:here + 2], was.begins)):
            raise Invalid(f"{self.name} is on beat {was.beats[max(0, here)]} already: until there its beats stay as they are")
        self.plan = plan
        self.plans.append(plan)
        self.changes.append(change)
        self.turned.append([len(self.history) - 1, t])
        self.awaited_of, self.kept_of, self.mishaps[self.mishap:] = {}, {}, [y for x in self.mishaps[self.mishap:] if (y := self.still_happens(x))]
        if whose is None:
            self.chart, self.went = len(self.changes), {}
        self.went |= dict.fromkeys(whose or (), len(self.changes))
        for who in self.ears if whose is None else whose:
            self.ear(who).expects(self.expected(who))
        if self.waiting and "round" in self.waiting:  # it goes round the same bars, if they are still there
            first, end = self.waiting["round"]
            bars = [x["beat"] + x["beats"] for x in plan.c["bars"] if x["beat"] + x["beats"] > max(first, plan.beat(self.where(t))) + EPS]
            self.waiting["round"][1] = plan.beats.index(was.beats[end]) if was.beats[end:end + 1] and was.beats[end] in plan.beats[first + 1:] else min(bars)
        for line in self.lines.values():
            line.turns(t)

    def still_happens(self, x: dict) -> dict | None:
        try:
            return self.happens({k: v for k, v in x.items() if k != "at"})
        except Invalid:  # there is no such place any more
            return None

    def why(self, which: int, n: dict) -> list[str]:
        """Since which reaction it has meant to play a note of one of its plans as it is there, if it has not from the beginning."""
        as_it_is = lambda i: {k: v if k != "beat" else self.plans[i].place(v) for k, v in self.plans[i].notes.get(n["id"], {}).items() if k not in ("chord", "by", "start")}
        while which and as_it_is(which - 1) == as_it_is(which):
            which -= 1
        return [self.changes[which - 1][2]] if which else []

    def kind(self, who: str) -> str:
        """Whether somebody plays chords, or a bass, or a line of their own, as it is taken for if nothing is known of them (ambient/changes.py)."""
        known = self.others.get(who, GRID)
        return "bass" if known == ["bass"] else "chords" if isinstance(known, list) and known != ["melody"] else "solo"

    def to_consider(self) -> tuple[float, int] | None:
        """The next beat that it can begin another chord on, and when it has to know about that: before it decides on what it plays there."""
        now, lines = max(self.t, self.now), [line for line in self.lines.values() if not line.ended()]
        on = [self.plan.beat(self.where(now)), *(line.attacks[line.k - 1]["beat"] for line in self.lines.values() if line.k)]
        for beat in range(max(0, math.floor(max(on) + EPS) + 1), len(self.plan.beats)):
            at = min([self.comes(self.plan.begins[beat]) - self.reaction, *(line.due() for line in lines if abs(line.attacks[line.k]["beat"] - beat) < EPS)])
            if at >= now - EPS:
                return at, beat
        return None

    def considers(self, t: float, beat: int) -> None:
        """Whether the others play another chord than the one that it would play from a beat on: then it goes along."""
        self.odd = False
        expected, plays = (form.chord_at(plan.c, beat) for plan in (self.plans[self.chart], self.plan))
        ends = expected["beat"] + expected["beats"]
        self.harmony, self.theirs = ([x for x in all_ if x[0] >= expected["beat"] - EPS] for all_ in (self.harmony, self.theirs))
        heard = [x for x in self.harmony if x[0] < ends - EPS]
        if not heard:
            return
        who, theirs = heard[-1][1], self.theirs or ([] if plays["pitches"] == expected["pitches"] else [[expected["beat"], plays["pitches"]]])
        found = self.plans[0].chords.other(expected, theirs, heard, {x[1]: self.kind(x[1]) for x in heard})
        if not found or found[2] < self.follows[who]["chords"]:
            return
        other, since, sure = found
        self.theirs = [x for x in theirs if x[0] < since - EPS] + [[since, other["pitches"]]]
        whole = abs(plays["beat"] - beat) < EPS and abs(plays["beat"] + plays["beats"] - ends) < EPS
        change = {"change": plays["id"], "to": other["item"]} if whole else {"insert": {"chord": other["item"], "beat": self.plan.place(beat), "beats": ends - beat}}
        # (where they have no chart, and choose their chords themselves, the players would choose others after it as well)
        plan = self.plan.varied(change, propagate := self.plan.p["provenance"]["state"]["harmony"]["style"] == "Loop")
        name = self.reacts(t, {"id": f"{self.name}:goes along:{expected['id']}", "what": "goes along", "with": who, "chord": expected["id"], "to": other["name"],
                               "since": self.plan.place(since), "beat": self.plan.place(beat), "sure": round(sure, 3)})
        played = [x for x in heard if x[0] >= since - EPS]  # of the others nobody knows yet whether they play that too
        new = {x[1] for x in played if x[2] in other["pitches"] and x[2] not in plays["pitches"]} or {x[1] for x in played} or {who}
        self.turns(t, plan, [change, propagate, name], sorted(new))

    def hears_of_chord(self, who: str, midi: float, x: dict | None, comes: float) -> None:
        """A note of somebody whose chords it goes by: what it says about the chord that is there."""
        beat, pitch = x["beat"] if x else max(0, round(self.plan.beat(self.where(comes)) * 4) / 4), round(midi) % 12
        plays, expected, theirs = (form.chord_at(plan.c, beat)["pitches"] for plan in (self.plan, self.plans[self.chart], self.its(who)))
        if x and pitch in x.get("pitches", ()) and (pitch not in theirs or self.kind(who) == "solo") or [beat, who, pitch] in self.harmony:
            return  # it is to be there, and does not belong to the chord, or is of a tune that is played whatever the chord is; or it is known
        self.harmony.append([beat, who, pitch])
        self.odd = self.odd or pitch not in plays or plays != expected

    # Its clock

    def beaten(self, plan: Plan) -> list[float]:
        """Where each beat of a plan is for it, whose own beats are not all as long."""
        if id(plan) not in self.beaten_of:
            out = self.beaten_of[id(plan)] = [plan.begins[0]]
            for i, beat in enumerate(plan.beats):
                long = plan.long(i)
                out.append(out[-1] + max(long / 2, long + self.unsteady * normal(Own(f"{self.seed} {self.name} beat {beat}"))))
        return self.beaten_of[id(plan)]

    def laid(self, x: float, a: list[float], b: list[float]) -> float:
        """What is there on one of these scales is where on the other? Before the first beat, both are the same."""
        if x < a[0]:
            return b[0] + x - a[0]
        i = min(len(a) - 2, bisect_right(a, x) - 1)
        return b[i] + (x - a[i]) * (b[i + 1] - b[i]) / (a[i + 1] - a[i])

    def beats(self, t: float) -> float:
        """How many beats it has gone, with those that it has gone more than once."""
        return self.plan.beat(self.where(t)) + self.history[-1][4]

    def comes(self, at: float, clock: list | None = None, plan: Plan | None = None) -> float:
        """When it comes to a moment of the plan, if nothing happens until then. Or when it would have by an earlier clock, and an earlier plan."""
        since, where, long, *_ = clock or self.history[-1]
        if self.unsteady:
            plan = plan or self.plan
            at, where = (self.laid(x, plan.begins, self.beaten(plan)) for x in (at, where))
        return since + (at - where) * long

    def where(self, t: float, clock: list | None = None) -> float:
        """Where it is in the plan at a time."""
        since, where, long, stands, _ = clock or self.history[-1]
        if stands is not None:
            return where
        if self.unsteady:
            begins, own = self.plan.begins, self.beaten(self.plan)
            return self.laid(self.laid(where, begins, own) + (t - since) / long, own, begins)
        return where + (t - since) / long

    def turn(self, t: float, where: float, long: float | None = None, stands: float | None = None, more: float | None = None) -> None:
        """From now on its clock is there. `stands`: until when at the most, if it does."""
        last, (slow, fast) = self.history[-1], self.limits
        self.history.append([t, where, min(self.own / slow, max(self.own / fast, long or last[2])), stands, last[4] if more is None else more])

    def goes(self, t: float, where: float, long: float) -> None:
        """It goes to where the others are. What it has played, and now comes to again, it plays again."""
        beat, more = self.plan.beat(self.where(t)), self.history[-1][4]
        self.turn(t, where, long)
        self.relaxed, self.harmony, self.theirs = self.plan.beat(where), [], []
        if any([line.goes(t) for line in self.lines.values()]):
            self.history[-1][4] = more + beat - self.relaxed

    def relax(self, t: float) -> None:
        """It goes back towards its own tempo, by so much in each beat."""
        _, _, long, stands, _ = self.history[-1]
        beat = self.plan.beat(self.where(t))
        if beat > self.relaxed and stands is None:
            beats, self.relaxed = beat - self.relaxed, beat
            if self.steady and abs(long / self.own - 1) > 1e-9:
                self.turn(t, self.where(t), self.own * (long / self.own) ** ((1 - self.steady) ** beats))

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
            self.reacts(t, r | {"what": "misses"})
            return
        before, stopped = ear.last, self.waiting
        if o["beat"] is not None:
            beat = form.position(self.plan.c, o["beat"])
            x, new, sure = ear.told(beat, comes), True, 1.0
            x = x or {"at": self.plan.time.at(beat), "beat": beat, "long": self.plan.long(beat), "name": f"beat:{o['beat']}"}
        else:
            i, new = ear.takes(comes, o["midi"], self.where(comes), self.history[-1][2])
            x, sure = None if i is None else ear.notes[i], ear.sure(comes, self.history[-1][2])
        how = self.follows[who]
        if how["chords"] is not None and o["midi"] is not None:
            self.hears_of_chord(who, o["midi"], x, comes)
        if who in self.yields and not (self.onsets.get(who) and comes - self.onsets[who][-1] < SAME_S):
            self.onsets[who] = [at for at in self.onsets.get(who, ()) if at > comes - 2 * self.recently(who, t)] + [comes]
        if x is None or not new or before and before[0] == x["name"]:  # nothing that it expects, or more of what it heard just before
            self.reacts(t, r | {"as": x and x["name"]})
            return
        ear.last = [x["name"], comes]
        if who in self.gave_up:
            self.gave_up.remove(who)
        late = comes - self.comes(x["at"]) - how["allows"]
        late = late if abs(late) > 1e-6 else 0.0  # (when a note begins is known to the millionth)
        r |= {"as": x["name"], "sure": round(sure, 3), "late": late}
        if stopped:
            if stopped["for"] == who and x["at"] >= stopped["at"] - EPS:  # this is what it waited for: from here it goes on
                self.waiting = None
                self.goes(t, x["at"] + (t - comes + how["allows"]) / self.history[-1][2], self.history[-1][2])
                if "round" in stopped:
                    self.all_are_here(t, but=who)
                self.reacts(t, r)
                self.reacts(t, {"id": f"{self.name}:goes on:{x['name']}", "what": "goes on", "for": who, "note": x["name"], "waited": t - stopped["since"]})
                return
            if "round" not in stopped or stopped["for"] == who or abs(late) > x["long"] * self.history[-1][2] / 2:
                self.reacts(t, r)
                return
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
                there = self.where(t - phase * late)  # (by the clock that says how late it is: that goes back towards its own tempo only from now on)
                much = 1 + tempo * abs(late) / (x["long"] * long)  # a beat becomes so many times as long or, if the others are ahead, as short
                self.relax(t)
                long = self.history[-1][2]
                (self.goes if far else self.turn)(t, there, long * much if late > 0 else long / much)
                r |= {"moves": phase * late, **({"pace": 1 / self.history[-1][2]} if tempo else {})}
        self.reacts(t, r)

    def reacts(self, t: float, r: dict) -> str:
        """That is written down. Its name."""
        times = self.named[r["id"]] = self.named.get(r["id"], 0) + 1
        self.reactions.append({"at": t, "who": self.name, **r, "id": named(r["id"], times, "again")})
        return self.reactions[-1]["id"]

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
                first = {bisect_left(ear.beats, beat - EPS) for beat in self.places(at, f"where {self.name} waits for {who}")}
                self.awaited_of[who] = [i in first for i in range(len(ear.notes))]
        return self.awaited_of[who]

    def places(self, at, what: str) -> list[float]:
        """The first beat of each bar or phrase, or these, as far as they are in the plan that it has in mind now."""
        if isinstance(at, str):
            return [x["beat"] for x in self.plan.c[f"{at}s"]]
        its = [form.named(self.plans[0].c, x, what) for x in at or ()]
        return [form.position(self.plan.c, x) for x in its if form.beat_of(x) in self.plan.beats]

    def absent(self, who: str) -> tuple[float, int] | None:
        """When it will notice that somebody does not play what it waits for, if they do not; and what that is."""
        if who in self.gave_up:
            return None
        awaited = self.awaited(who)
        i = next((i for i in range(self.ear(who).due, len(awaited)) if awaited[i]), None)
        return None if i is None else (self.comes(self.ear(who).notes[i]["at"]) + self.follows[who]["allows"] + self.waits[who]["after"], i)

    def stop(self, t: float, who: str, i: int) -> None:
        """Somebody is late: it waits."""
        x, goes_on = self.ear(who).notes[i], self.waits[who]["meanwhile"]
        self.relax(t)
        self.waiting = {"for": who, "at": x["at"], "since": t, "note": x["name"], **({"round": self.round(t, x["beat"])} if goes_on else {})}
        if not goes_on:
            self.turn(t, self.where(t), stands=t + self.waits[who]["most"])
        self.reacts(t, {"id": f"{self.name}:waits:{x['name']}", "what": "waits", "for": who, "note": x["name"]})

    def round(self, t: float, beat: float) -> list[int]:
        """The beats that it goes round until somebody comes: from the bar that they are to come in to the one that it is in now. What it would
        hold over the beginning of that it has to begin with again: so it goes back to there."""
        bar = lambda beat: next((x for x in reversed(self.plan.c["bars"]) if x["beat"] <= beat + EPS), self.plan.c["bars"][0])
        lines, first = [line for line in self.lines.values() if line.part != "texture"], bar(beat)["beat"]
        last = bar(max([first, self.plan.beat(self.where(t)), *(line.attacks[line.k - 1]["beat"] for line in lines if line.k)]))
        while held := [a["beat"] for line in lines for a in line.attacks if a["beat"] < first - EPS and a["beat"] + max(n["beats"] for n in a["notes"]) > first + 0.5]:
            first = math.floor(min(held) + EPS)
        return [first, last["beat"] + last["beats"]]

    def back(self) -> float | None:
        """When it goes back to the beginning of what it goes round: before it decides on the first that it plays there again. None: there is something
        to decide on before that."""
        first, end = self.waiting["round"]
        lines, again = self.lines.values(), self.plan.begins[end] - self.plan.begins[first]
        if any(not line.ended() and line.attacks[line.k]["beat"] < end - EPS for line in lines):
            return None
        comes = [self.comes(a["at"] + again) + a["late"] - a["lead"][0] for line in lines for a in line.attacks[bisect_left(line.attacks, first - EPS, key=lambda a: a["beat"]):][:1]]
        return min(comes + [self.comes(self.plan.begins[end])]) - self.reaction

    def goes_round(self, t: float) -> None:
        """Nobody has come yet: once more."""
        first, end = self.waiting["round"]
        self.goes(t, self.where(t) - self.plan.begins[end] + self.plan.begins[first], self.history[-1][2])
        self.all_are_here(t, but=self.waiting["for"])
        place = self.plan.place(first)
        self.reacts(t, {"id": f"{self.name}:goes round:{place}", "what": "goes round", "for": self.waiting["for"], "beat": place})

    def all_are_here(self, t: float, but: str) -> None:
        """It has gone somewhere else, and takes it that all have but one."""
        for who, ear in self.ears.items():
            if who != but:
                ear.about(self.where(t))

    def give_up(self, t: float) -> None:
        """It has waited for long enough, and goes on."""
        w, self.waiting = self.waiting, None
        self.gave_up.append(w["for"])
        if "round" not in w:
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
                line.goes_to(next((k for k, a in enumerate(line.attacks) if a["at"] >= to - EPS), len(line.attacks)), t)
            self.relaxed, self.harmony, self.theirs = self.plan.beat(there), [], []
            if self.waiting:  # it does not know any more where it is to wait
                self.gave_up.append(self.waiting["for"])
                self.waiting = None
        self.reacts(t, {"id": f"{self.name}:mishap:{self.mishap}", "what": "mishap", **{k: v for k, v in x.items() if k != "at"}})

    def recently(self, who: str, t: float) -> float:
        """For how long, s, it counts what somebody has played, to know whether that is more than expected."""
        return self.yields[who]["beats"] * self.plan.long(self.plan.beat(self.where(t))) * self.history[-1][2]

    def leaves_room(self, t: float, beat: float) -> tuple[str, int] | None:
        """For whom it leaves out what it would play on a beat, or plays it softer: who has just played more than it expected of them. And how many
        notes more."""
        for who in self.others:
            if who in self.yields:
                ear, long, here = self.ear(who), self.recently(who, t), self.where(t)
                expected = 0 if ear.grid else bisect_right(ear.at, here) - bisect_right(ear.at, here - long / self.history[-1][2])
                more = sum(at > t - long for at in self.onsets.get(who, ())) - expected
                if more >= self.yields[who]["more"] and not any(abs(x - beat) < EPS for x in self.keeps(who)):
                    return who, more
        return None

    def keeps(self, who: str) -> list[float]:
        """What it plays however much somebody else does."""
        if who not in self.kept_of:
            self.kept_of[who] = self.places(self.yields[who]["keeps"], f"what {self.name} keeps for {who}")
        return self.kept_of[who]

    def decide(self, t: float, line: Line) -> None:
        """It decides on what it plays next of a part: from now on nothing changes that any more."""
        self.relax(t)
        a = line.attacks[line.k]
        if self.mishap < len(self.mishaps) and self.mishaps[self.mishap]["at"] <= a["at"] + EPS:
            return self.goes_wrong(t, a)
        name, room, softer = f"{line.part}:{self.plan.place(a['beat'])}", self.leaves_room(t, a["beat"]) if self.yields.each else None, None
        if room:
            softer = self.yields[room[0]]["softer"]
            r = {"id": f"{self.name}:leaves room:{name}", "what": "leaves room", "for": room[0], "note": name, "more": room[1], **({} if softer is None else {"softer": softer})}
        if room and softer is None:
            line.goes_to(line.k + 1, t)
            self.reacts(t, r)
        elif (late := line.decide(t)) is not None:  # the next is due already
            self.reacts(t, {"id": f"{self.name}:leaves out:{name}", "what": "leaves out", "note": name, "late": late})
        elif room:
            line.played[-1][7] = [softer, self.reacts(t, r)]

    # One thing after another

    @property
    def next(self) -> float | None:
        """When it does the next thing, if it hears nothing new before; None: it is done."""
        if self.ahead is None:
            can, now, round_ = [], max(self.t, self.now), self.waiting and self.waiting.get("round")
            if self.waiting:
                can.append((max(now, self.waiting["since"] + self.waits[self.waiting["for"]]["most"]), 2, self.give_up))
            if (round_ or not self.waiting) and not self.ended():
                can += [(max(now, line.due()), 0, partial(self.decide, line=line)) for line in self.lines.values()
                        if not line.ended() and not (round_ and line.attacks[line.k]["beat"] >= round_[1] - EPS)]
                if self.odd and (found := self.to_consider()):
                    can.append((max(now, found[0]), -1, partial(self.considers, beat=found[1])))
                if round_ and (back := self.back()) is not None:
                    can.append((max(now, back), 0, self.goes_round))
                for who in self.others if not self.waiting else ():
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
        return self.did(notes, had)

    def did(self, notes: list[dict], had: int) -> dict:
        return plain({"now": self.now, "next": self.next, "ended": self.ended(), "notes": sorted(notes, key=lambda n: n["start"]),
                      "events": self.new_events() if notes or len(self.reactions) > had else [], "reactions": self.reactions[had:]})

    def vary(self, *, interventions, propagate: bool = False) -> dict:
        """From now on it means to play something else: its plan with these interventions in it (ambient/perform.py). What it has decided on already
        stays as it is. What comes of that at once, as `advance` gives it."""
        had, change = len(self.reactions), plain([interventions, propagate, f"{self.name}:varies:{1 + sum(r['what'] == 'varies' for r in self.reactions)}"])
        self.turns(self.now, self.plan.varied(*change[:2]), change)
        self.harmony, self.theirs, self.odd, self.ahead = [], [], False, None
        self.reacts(self.now, {"id": change[2], "what": "varies", "interventions": change[0], "propagate": change[1]})
        return self.did([], had)

    def new_events(self) -> list[dict]:
        """The single notes that are new since it said them last, or that sound otherwise from now on: they last longer, or less long."""
        return [e for line in self.lines.values() for e in line.new()]

    def ended(self) -> bool:
        """Whether there is nothing left that it could play."""
        return all(line.ended() for line in self.lines.values()) and not (self.waiting and "round" in self.waiting)

    def snapshot(self) -> dict:
        """All that has become of it: with the same plan, it goes on from there."""
        return copy.deepcopy({"composer": version(), "plan": self.plans[0].p["provenance"]["id"], "name": self.name, "seed": self.seed, "options": self.given,
                              "state": {**{k: getattr(self, k) for k in STATE}, "ears": {who: ear.state() for who, ear in self.ears.items()},
                                        "lines": {part: line.state() for part, line in self.lines.items()}}})

    def record(self, others: list["Musician"] = ()) -> dict:
        """What it has played so far, as a performance (ambient/perform.py); and what `others` have who play the same plan, or their own."""
        all_ = [self, *others]
        for what, its in ("name", [m.name for m in all_]), ("part", [part for m in all_ for part in m.plays]):
            if len(set(its)) < len(its):
                raise Invalid(f"those who are recorded together have the same {what}, {next(x for x in its if its.count(x) > 1)}")
        return recorded(self.plans[0], all_, self.seed, {m.name: m.given | ({"seed": m.seed} if m.seed != self.seed else {}) for m in all_})

    def restore(self, state: dict, before: dict) -> "Musician":
        """It goes on from there. `before`: what it went by until then: from now on it goes by what it was `given`."""
        state, own = copy.deepcopy(state), self.mishaps
        for k in STATE:
            setattr(self, k, state[k])
        self.ears, self.awaited_of, self.kept_of = {}, {}, {}  # (what it knows of the others can be from another of its plans now)
        for who, its in state["ears"].items():
            self.ear(who).restore(its)
        for part, its in state["lines"].items():
            self.lines[part].restore(its)
        faster, here, stands = self.given.get("pace", 1) / before.get("pace", 1), self.where(self.now), self.history[-1][3]
        until = None if stands is None else max(self.now, self.waiting["since"] + self.waits[self.waiting["for"]]["most"])
        if faster != 1 or until != stands:
            self.own /= faster
            self.turn(self.now, here, self.history[-1][2] / faster, until)
        if self.given.get("mishaps") != before.get("mishaps"):  # what is still to come of them
            self.mishaps, self.mishap = own, sum(x["at"] < here for x in own)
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

    def decisions(self) -> list[dict]:
        """The decisions that it plays by: those about what it has played as they were in the plan that it had then."""
        out = {d["id"]: d for d in self.plan.p["decisions"] if d["part"] in self.plays}
        for which, plan in enumerate(self.plans[:-1]):
            played = {n["id"] for line in self.lines.values() for i, x in enumerate(line.played) if x[6] == which for n in line.of(i)["notes"]}
            out |= {d["id"]: d for d in plan.p["decisions"] if d["part"] in self.plays and played & {*d["notes"], *d["gone"]}}
        return [*out.values()]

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
                elif clock[3] is not None or (comes := self.comes(at, clock)) >= until:
                    break
                else:
                    out[b] = comes, clock[4]
            for b in range(bisect_right(self.plan.begins, here)) if last and last[3] is not None and clock[3] is None else ():  # it has waited, and is there since a moment ago
                if (comes := self.comes(self.plan.begins[b], clock)) >= last[0]:
                    out[b] = comes, clock[4]
        for line in self.lines.values():
            for i, (_, at, _, more, *_) in enumerate(line.played):  # what it has played on a beat says it better
                a = line.of(i)
                b, off = divmod(a["beat"], 1)
                if off < EPS and out[int(b)][1] in (None, more):
                    out[int(b)] = at - a["late"], more
        return [None if t is None else round(t, 6) for t, _ in out]
