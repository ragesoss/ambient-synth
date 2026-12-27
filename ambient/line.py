"""One part of what a musician plays who hears others (ambient/musician.py): what they decide on, and what comes to sound of it.

That is sounded by the rules of any performance (ambient/sounding.py), but by the clock that they kept. A note is held until they are
where it ends, wherever the others have taken them by then; or until they play the next of a line that is played one note at a time.

What sounds at a moment never hangs on what they decide on, or hear, later than that. A sound needs time to fade out: so they let go
of a note that much sooner, by the clock that they go by then, and nothing changes its end after that (`Line.lasting`).
"""

import copy
import json
import math
import zlib
from bisect import bisect_right

from .asked import plain
from .conductor import GRACE_S
from .form import EPS
from .sounding import NEXT_S, written
from .strings import LEGATO
from .voices import BLOCKS_S, lets_go

AGAIN = 0.5  # what was played, and comes again so many beats later or more, is played again
SURE_S = 1e-9
SAME_S = 2e-6  # times are given to a millionth of a second: what differs by no more is the same
STATE = "k", "played", "done", "told", "long"


def named(name: str, times: int, word: str) -> str:
    """A name of its own for what has the same name as something before it."""
    return name if times == 1 else f"{name}:{word}" if times == 2 else f"{name}:{word}:{times - 1}"


class Then:
    """What somebody who plays knew at one moment of how long a note of theirs was to last: by which clock they went then, and which plan they
    had. For ambient/sounding.py."""

    def __init__(self, line, clock: int, plan):
        self.line, self.plan, self.expected, (self.since, *self.clock) = line, plan, line.expected, line.m.history[clock]
        # if they wait, and nobody comes, they go on some time: from then on their clock is
        self.clock = [self.since if self.clock[2] is None else self.clock[2], *self.clock[:2], None, self.clock[3]]
        self.to_come: dict[float, tuple] = {}  # what is on a beat of what they have not decided on yet

    def on(self, beat: float) -> tuple:
        """That beat in the plan, where in it what is on that begins, s, and when; and which plan that is."""
        if beat in self.to_come:
            return self.to_come[beat]
        own, begins, since, _, i = self.line.began[beat]
        return own, begins, since, self.line.m.plans[self.line.played[i][6]]

    def lasts(self, beat: float, beats: float, part: str | None = None, share: float = 1.0) -> float:
        """How long, s, something is that lasts so many beats, or a share of that, if nothing happens."""
        (own, begins, since, plan), m, (goes_on, where, long, _, more) = self.on(beat), self.line.m, self.clock
        lasts, same = plan.time.lasts(own, beats, part, share), abs(more - beat + own) < 1e-5
        if long == 1 and goes_on == self.since and not m.unsteady and same and abs(m.where(since, self.clock) - begins) < 1e-7:
            return lasts  # as planned
        if self.plan is plan or self.plan.begins == plan.begins:
            there = begins + lasts if same else plan.second(plan.beat(begins + lasts) + beat - own - more)
        else:  # its beats come at other times now
            there = self.plan.second(plan.beat(begins + lasts) + beat - own - more)
        return max(0.01, (self.since if goes_on > self.since and where >= there - 1e-9 else m.comes(there, self.clock, self.plan)) - since)

    def comes(self, n: dict, beat: float) -> dict:
        """A note of their plan as it is to come, on such a beat."""
        a = self.plan.attack[n["id"]]
        at = self.line.m.comes(a["at"], self.clock, self.plan) + a["late"]
        self.to_come[beat] = n["beat"], a["at"] + a["late"], at, self.plan
        return n | {"beat": beat, "start": round(at + n["start"] - a["at"] - a["late"], 6), "own": n["id"]}

    def planned(self, n: dict, after: dict) -> tuple:
        """Two notes, one after another, as they are in the plan, and its clock."""
        own, *_, plan = self.on(n["beat"])
        return n | {"beat": own}, after | {"beat": own + after["beat"] - n["beat"]}, plan.time


class Fixed:
    """The same of a note that is let go now: it has lasted so long."""

    def __init__(self, line, seconds: float):
        self.expected, self.lasts = line.expected, lambda *_: seconds


class Line:
    def __init__(self, m, part: str):
        self.m, self.part, self.attacks = m, part, m.plan.attacks(part)
        self.k = 0  # the attack to decide on next
        # [which attack, when it sounds, when it was decided on, the beats more, for the how manieth time, by which clock, from which of their
        # plans; if it is softer than there: by how many dB, and the name of the reaction that made it so; and if what was to come after it
        # does not: each time that they knew that: by which clock, when, and the beat of what was to come then]
        self.played: list[list] = []
        self.had: dict[str, int] = {}  # how many times each note was played
        self.long: dict[str, list] = {}  # a note that is held for longer, or not for as long, since the plan is another -> [for how many beats, by which clock, and when that was] each time
        self.lets: dict[str, tuple] = {}  # when they let go of a note, or are to, and when it is over
        self.first: dict[str, float] = {}  # for how long it was to last when they decided on it
        self.began: dict[float, tuple] = {}  # the beat that something is on, with those played more -> (that beat in the plan, where in it that begins, s; when, by which clock, which of `played`)
        self.sounding = m.plan.take.sounding()  # what comes of the first of all that is played, as far as nothing changes it any more
        self.done = 0  # so many are that
        self.told: dict[str, int] = {}  # the other single notes, as they were said last

    # What they decide on

    def ended(self) -> bool:
        return self.k >= len(self.attacks)

    def of(self, i: int) -> dict:
        """What was played, as it was in the plan that they had then."""
        return self.m.plans[self.played[i][6]].attacks(self.part)[self.played[i][0]]

    def meant(self, k: int) -> float:
        """When something is meant to sound, by their clock."""
        return self.m.comes(self.attacks[k]["at"]) + self.attacks[k]["late"]

    def lead(self, at: float, k: int | None = None) -> float:
        """How long before it is to sound they begin with the next, if that is to sound at a time."""
        long, share = self.attacks[self.k if k is None else k]["lead"]
        return long and min(long, max(0, share * (at - (self.played[-1][1] if self.played else -math.inf))))

    def due(self, k: int | None = None) -> float:
        """When they decide on the next."""
        meant = self.meant(self.k if k is None else k)
        return meant - self.m.reaction - self.lead(meant, k)

    def decide(self, t: float) -> float | None:
        """They decide on the next. If by then the one after it is due as well, they leave it out: how late it would have been."""
        k, meant, soonest = self.k, self.meant(self.k), t + self.m.reaction
        late = soonest + self.lead(meant) - meant
        if late > SURE_S:
            late = soonest + self.lead(soonest + self.attacks[k]["lead"][0]) - meant
        if self.played:
            just_before = k and self.of(-1)["beat"] == self.attacks[k - 1]["beat"]
            late = max(late, self.played[-1][1] + min(NEXT_S, meant - self.meant(k - 1) if just_before else NEXT_S) - meant)
        if late > SURE_S and k + 1 < len(self.attacks) and self.meant(k + 1) <= meant + late:
            self.goes_to(k + 1, t)
            return late
        self.k += 1
        names = [n["id"] for n in self.attacks[k]["notes"]]
        times = 1 + max(self.had.get(x, 0) for x in names)
        self.played.append([k, meant + late if late > SURE_S else meant, t, self.m.history[-1][4], times, len(self.m.history) - 1, len(self.m.plans) - 1, None, None])
        self.had |= dict.fromkeys(names, times)

    def goes_to(self, k: int, t: float) -> None:
        """What they play next is another than what was to come."""
        if k != self.k and self.played:  # (what they have gone back from, or beyond, does not come)
            there = self.attacks[k]["beat"] if self.k < k < len(self.attacks) else 1e9
            self.played[-1][8] = [*(self.played[-1][8] or ()), [len(self.m.history) - 1, t, there]]
        self.k = k

    def goes(self, t: float) -> bool:
        """They are somewhere else in the plan now. What was played, and comes again, is played again; what is over there is not. Whether
        anything comes again."""
        sounded, k = {self.of(i)["beat"]: x[1] for i, x in enumerate(self.played)}, self.k
        while k and (meant := self.meant(k - 1)) >= t + self.m.reaction and (
                meant - sounded.get(beat := self.attacks[k - 1]["beat"], -math.inf) >= AGAIN * self.m.plan.long(beat) * self.m.own):
            k -= 1
        back = k < self.k
        while k + 1 < len(self.attacks) and self.meant(k + 1) <= t:
            k += 1
        self.goes_to(k, t)
        return back

    def turns(self, t: float) -> None:
        """The plan is another now. What they have not decided on yet they play from that; but nothing new that would be due already."""
        k, was, self.attacks = self.k, self.attacks, self.m.plan.attacks(self.part)
        behind, next_ = was[k - 1]["beat"] if k else -math.inf, was[k]["beat"] if k < len(was) else math.inf
        self.k = k = bisect_right(self.attacks, behind + EPS, key=lambda a: a["beat"])
        while k < len(self.attacks) and self.attacks[k]["beat"] < next_ - EPS and self.due(k) < t:
            k += 1
        self.goes_to(k, t)
        _, heard, follows = self.now()
        for n in heard:  # what they hold still, and that is held for longer now, or not for as long
            i = self.began[n["beat"]][-1]
            own = self.m.plans[self.played[i][6]].notes[n["own"]]
            now, long = self.m.plan.notes.get(own["id"]), self.long.get(n["id"], [[own["beats"]]])[-1][0]
            if now and all(now.get(x) == own.get(x) for x in ("beat", "midi", "how")) and now["beats"] != long and self.held(n, follows) >= t:
                self.long.setdefault(n["id"], []).append([max(now["beats"], round(self.m.beats(t) - own["beat"] - self.played[i][3], 6)), len(self.m.history) - 1, t])

    def notes(self, i: int) -> list[dict]:
        """What is played at one moment."""
        _, at, decided, _, times, _, which, softer, _ = self.played[i]
        a, out = self.of(i), []
        for n in a["notes"]:
            name, start = named(n["id"], times, "replay"), round(at + n["start"] - a["at"] - a["late"], 6)
            reacts, why = round(start - n["start"], 6), [*self.m.why(which, n), *(softer or [])[1:]]
            out.append({**n, **({"beats": self.long[name][-1][0]} if name in self.long else {}), "id": name, "start": start,
                        "timing": {**n["timing"], **({"reacts": reacts} if reacts else {})}, **({"dynamics": {**n.get("dynamics", {}), "room": -softer[0]}} if softer else {}),
                        **({"because": why} if why else {}), "decided": round(decided, 6)})
        return out

    # The time that they kept, as ambient/sounding.py asks for it

    def lasting(self, n: dict, follows: tuple | None, how, fade: float | None = None, before: dict | None = None, by: dict | None = None) -> dict:
        """How long a note lasts, as `how` has it, by what they knew when they let go of it: `fade` before it is over, s (None: when its voice
        begins to fade out). If that is not for as long as they meant it to when they decided on it, that is there as well: `meant`. `before`: the
        note that it goes on from. `by`: only by what they knew when they decided on that note."""
        if by:
            lets, ends = self.lets[n["id"]]
            _, _, decided, _, _, clock, *_ = self.played[self.began[by["beat"]][-1]]
            return {"duration": ends - n["start"]} if lets < decided else self.let(n, follows, how, fade, before, [clock, decided])[0]
        out, lets, meant = self.let(n, follows, how, fade, before)
        self.lets[n["id"]], self.first[n["id"]] = (lets, n["start"] + out["duration"]), meant
        return out if abs(out["duration"] - meant) < SAME_S else out | {"meant": meant}

    def holds(self, n: dict, after: dict) -> bool:
        """Whether another note can go on from one: they had not let go of that when they decided on it; or it dies away so slowly that it sounds
        for half of the other all the same."""
        lets, ends = self.lets.get(n["id"], (math.inf, math.inf))
        return lets >= self.played[self.began[after["beat"]][-1]][2] or ends - after["start"] > self.expected(after["beat"], after["written"], after["part"]) / 2

    def let(self, n: dict, follows: tuple | None, how, fade: float | None, before: dict | None = None, by: list | None = None) -> tuple[dict, float, float]:
        """How a note lasts, when they let go of it, or are to, and how long it was to last. They go by the clock that they have, by the plan and by
        what they have decided on to come next, as each of that changes, until they do. `by`: as they knew it before such a moment."""
        m, (*_, clock, i) = self.m, self.began[n["beat"]]
        _, _, decided, _, _, _, which, *_ = self.played[i]
        own, (then, as_planned) = m.plans[which].notes[n["own"]], follows or (None, False)
        comes, changes = then and [self.played[then[0]][5], self.played[then[0]][2]], self.long.get(n["id"], ())
        skips = [x for y in self.played[i:] for x in y[8] or ()]
        others = sorted(x for x in (comes, *(x[:2] for x in skips), *(when for _, *when in changes), *m.turned[which:]) if x and x > [clock, decided])
        moments, out, final = self.moments([clock, decided], others), None, False
        at = next(moments)
        while at and not (by and out and at >= by):
            until, plan = next(moments), m.plans[which + sum(x <= at for x in m.turned[which:])]
            time, after, x = Then(self, at[0], plan), None, n | {"beats": next((beats for beats, *when in reversed(changes) if when <= at), n["written"])}
            next_, there = plan.after(self.part).get(n["own"]), max((x[2] for x in skips if x[:2] <= at), default=-math.inf)
            if comes and comes <= at:
                after = then[1] | ({} if as_planned else {"beat": n["beat"] + n["beats"], "timing": {"swing": n["timing"].get("swing", 0)}})
                x["beats"] = x["beats"] if as_planned else n["beats"]
            elif next_ and next_["beat"] < there - EPS:
                x["beats"] = min(x["beats"], next_["beat"] - own["beat"])
            elif next_:
                after = time.comes(next_, n["beat"] + next_["beat"] - own["beat"])
            was, out = out, how(x, after, time)
            if not (comes and comes <= at):  # they do not know yet that anything comes; but what is to go on from it as well
                out = {k: v for k, v in out.items() if k != "cut"} | {"duration": max(out["duration"], self.slurred(x, time, how, there))}
            if was and abs(was["duration"] - out["duration"]) < SAME_S:
                out |= {"duration": was["duration"]}
            meant = meant if was else out["duration"]
            goes = lets_go(n["voice"], out) if fade is None else fade
            lets = n["start"] + out["duration"] - goes
            if before and not was and self.lets.get(before["id"], (math.inf,))[0] < decided:  # they had let go of all of it already
                lets, ends = self.lets[before["id"]]
                out, final = out if abs(ends - n["start"] - out["duration"]) < SAME_S else out | {"duration": ends - n["start"]}, True
            elif (was or before) and lets < at[1]:
                out, lets = self.let_at(x, how, out, goes, at[1]), at[1]
            if final := final or bool(until and lets < until[1]):
                break
            at = until
        if not by and final and as_planned and comes > at and (cut := how(x, then[1], Then(self, comes[0], plan)).get("cut")):
            out |= {"cut": cut}
        return out, lets, meant

    def slurred(self, n: dict, time: Then, how, there: float) -> float:
        """How long, s, all lasts from a note on that is to go on from it, if nothing happens. `there`: what comes before that beat they leave out."""
        own, next_ = time.plan.notes.get(n["own"]), time.plan.goes_on.get(n["own"])
        if not next_ or next_["beat"] < there - EPS:
            return 0.0
        x, after = time.comes(next_, n["beat"] + next_["beat"] - own["beat"]), time.plan.after(self.part).get(next_["id"])
        out = how(x, after and time.comes(after, x["beat"] + after["beat"] - next_["beat"]), time)
        return x["start"] - n["start"] + max(out["duration"], self.slurred(x, time, how, there))

    def let_at(self, n: dict, how, out: dict, goes: float, t: float) -> dict:
        """The same of a note that they let go of at a time."""
        if "swell" in n["sounds"]:
            return how(n, None, Fixed(self, t + BLOCKS_S - n["start"]))
        return out | {"duration": max(how(n, None, Fixed(self, 0.0))["duration"], t + goes - n["start"])}

    def moments(self, first: list, others: list[list]):
        """From one moment on each at which they learnt something: by which clock, and when; and None."""
        yield first
        for clock in range(first[0], len(self.m.history)):
            if clock > first[0]:
                yield [clock, self.m.history[clock][0]]
            while others and others[0][0] == clock:
                yield others.pop(0)
        yield None
        yield None

    def intended(self, n: dict, name: str, at: float, duration: float) -> dict:
        """How long a single note was to last that comes of a note, or of more, if it is not for so long."""
        (*_, clock, i), m, own = self.began[n["beat"]], self.m, n["own"]
        plan, then = m.plans[self.played[i][6]], m.history[clock]
        meant = plan.lengths.get(own + name[len(n["id"]):])
        if meant is None:
            meant = max(0.01, n["start"] + self.first.get(n["id"], duration) - at)
        elif then[2] != 1 or m.unsteady:
            begins = plan.notes[own]["start"]
            meant = max(0.01, m.comes(begins + meant, then, plan) - m.comes(begins, then, plan))
        return {} if abs(duration - meant) < SAME_S else {"meant": meant}

    def expected(self, beat: float, beats: float, part: str | None = None) -> float:
        """How long they thought that a note would be when they decided on it."""
        m, (own, begins, _, clock, i) = self.m, self.began[beat]
        plan, then = m.plans[self.played[i][6]], m.history[clock]
        long = plan.time.lasts(own, beats, part)
        if then[2] == 1 and not m.unsteady:
            return long
        return max(0.01, m.comes(begins + long, then, plan) - m.comes(begins, then, plan))

    # What comes to sound

    def prepared(self, its) -> tuple[list[dict], dict]:
        """What was played, so many of `played`, for ambient/sounding.py: each on a beat of its own, also what is played again. And of each note
        of a line, where one is played at a time: what they played next, and whether that was what was to come."""
        notes, line, follows = [], [], {}
        for i in its:
            _, at, _, more, _, clock, *_ = self.played[i]
            a = self.of(i)
            beat = a["beat"] + more
            while beat in self.began and self.began[beat][-1] != i:
                beat += 1e-7
            self.began[beat] = a["beat"], a["at"] + a["late"], at, clock, i
            for n, own in zip(self.notes(i), a["notes"]):
                notes.append(n | {"beat": beat, "written": own["beats"], "own": own["id"]})
                if "alone" in n["sounds"] and not n.get("missed"):
                    line.append((i, notes[-1], own))
        for j, (i, n, own) in enumerate(line):
            while j < len(line) and line[j][0] == i:
                j += 1
            then = line[j] if j < len(line) else None
            next_ = self.m.plans[self.played[then[0] if then else i][6]].after(self.part).get(own["id"])
            as_planned = bool(then and next_) and then[2]["id"] == next_["id"] and abs(then[1]["beat"] - n["beat"] - next_["beat"] + own["beat"]) < 1e-6
            if next_ and not as_planned:
                n["beats"] = min(n["beats"], next_["beat"] - own["beat"])
            follows[n["id"]] = then, as_planned
        return notes, follows

    def whole(self) -> tuple[list, list, list]:
        """All of it: the notes, what the strings do, and the single notes."""
        notes, follows = self.prepared(range(len(self.played)))
        out, gestures, events = self.m.plan.take.sounding().whole(notes, self, follows)
        own = {n["id"]: n for i in range(len(self.played)) for n in self.notes(i)}
        its_own = lambda n: {k: v for k, v in n.items() if k not in ("written", "own")} | {k: own[n["id"]][k] for k in ("beat", "beats")}
        return [its_own(n) for n in out], gestures, events

    def now(self) -> tuple[dict, list, dict]:
        """The single notes that can still become others, as they are now; and the notes that they are of, with what comes after each."""
        notes, follows = self.prepared(range(self.done, len(self.played)))
        heard = [n for n in notes if not n.get("missed")]
        return {e["id"]: e for e in plain(copy.deepcopy(self.sounding).play(heard, self, follows)[1])}, heard, follows

    def new(self) -> list[dict]:
        """The single notes that are new since they were said last, or sound otherwise from now on; and those that are not to sound after all."""
        events, heard, follows = self.now()
        now = {i: zlib.crc32(json.dumps({k: v for k, v in e.items() if k != "cut"}, sort_keys=True).encode()) for i, e in events.items()}
        out = [e for i, e in events.items() if self.told.get(i) != now[i]] + [{"id": i, "gone": True} for i in self.told if i not in events]
        still, theirs = self.settle(range(self.done, len(self.played)), heard, follows)
        self.told = {i: x for i, x in now.items() if i in still or events[i]["note"] in theirs}
        return out

    def settle(self, its: range, heard: list[dict], follows: dict) -> tuple[set[str], set[str]]:
        """What nothing changes any more is done with. The names of what goes on of it, in the hand or on a string, and those of the other notes."""
        names, over = {n["id"]: n for n in heard}, 0
        by = [[names[n["id"]] for n in self.notes(i) if n["id"] in names] for i in its]
        for own, then in zip(by, its[1:]):
            comes = min(n["start"] for n in self.notes(then))
            if not all(("alone" not in n["sounds"] or follows[n["id"]][0]) and self.held(n, follows) < self.m.t - SURE_S and self.ends(n) <= comes for n in own):
                break
            over += 1
        if over:
            self.sounding.play(sum(by[:over], []), self, follows)
            self.done += over
        return self.sounding.settle(), {n["id"] for own in by[over:] for n in own}

    def held(self, n: dict, follows: dict) -> float:
        """Until when a note can still become another, longer or shorter: they hold it, or are where it is over as it was written."""
        return max(n["start"], self.lets.get(n["id"], (0.0,))[0], self.let(n, follows.get(n["id"]), written, BLOCKS_S)[1])

    def ends(self, n: dict) -> float:
        """When it is picked last."""
        return n["start"] + max(n.get("articulation", {}).get("again", [0]))

    # A snapshot

    def state(self) -> list:
        return [getattr(self, k) for k in STATE]

    def restore(self, state: list) -> None:
        for k, v in zip(STATE, state):
            setattr(self, k, v)
        self.attacks = self.m.plan.attacks(self.part)
        for i, x in enumerate(self.played):
            self.had |= {n["id"]: x[4] for n in self.of(i)["notes"]}
        notes, follows = self.prepared(range(len(self.played)))
        first = {n["id"] for i in range(self.done) for n in self.notes(i)}
        self.sounding.play([n for n in notes if n["id"] in first and not n.get("missed")], self, follows)
        self.sounding.settle()


def lead(n: dict, before: dict | None, player) -> tuple[float, float]:
    """How long before a note its player begins with it, s, and which share of the time since the note before that is at most: the hand
    leaves for it, and what is slid into has a short note of its own before it. `player`: who plays it in strokes, if that is asked for."""
    if player and player.plays(n):
        return player.lead(n, before)
    return GRACE_S if n.get("how") == "slide-in" else 0.0, 1.0
