"""One part of what a musician plays who hears others (ambient/musician.py): what they decide on, and what comes to sound of it.

That is sounded by the rules of any performance (ambient/sounding.py), but by the clock that they kept. A note is held until they are
where it ends, wherever the others have taken them by then; or until they play the next of a line that is played one note at a time.
What sounds at a moment never hangs on what they decide on, or hear, later than that.
"""

import copy
import json
import math
import zlib
from bisect import bisect_right

from .asked import plain
from .conductor import GRACE_S
from .sounding import NEXT_S
from .strings import LEGATO

AGAIN = 0.5  # what was played, and comes again so many beats later or more, is played again
SURE_S = 1e-9
STATE = "k", "reached", "played", "done", "told"


def named(name: str, times: int, word: str) -> str:
    """A name of its own for what has the same name as something before it."""
    return name if times == 1 else f"{name}:{word}" if times == 2 else f"{name}:{word}:{times - 1}"


class Line:
    def __init__(self, m, part: str):
        self.m, self.part, self.attacks = m, part, m.plan.attacks(part)
        self.k = self.reached = 0  # the attack to decide on next, and the one after the furthest that was played
        self.played: list[list] = []  # [which attack, when it sounds, when it was decided on, the beats more, for the how manieth time, by which clock]
        self.began: dict[float, tuple] = {}  # the beat that something is on, with those played more -> (that beat in the plan, where in it that begins, s; when, by which clock, which of `played`)
        self.sounding = m.plan.take.sounding()  # what comes of the first of all that is played, as far as nothing changes it any more
        self.done = 0  # so many are that
        self.told: dict[str, int] = {}  # the other single notes, as they were said last

    # What they decide on

    def ended(self) -> bool:
        return self.k >= len(self.attacks)

    def meant(self, k: int) -> float:
        """When something is meant to sound, by their clock."""
        return self.m.comes(self.attacks[k]["at"]) + self.attacks[k]["late"]

    def means(self, n: dict) -> float | None:
        """The same of a note that is to come next, if it is; if the musician stands, as if they went on now."""
        m = self.m
        if self.ended() or not any(x is n for x in self.attacks[self.k]["notes"]):
            return None
        return self.meant(self.k) + n["start"] - self.attacks[self.k]["notes"][0]["start"] + (max(0, m.now - m.history[-1][0]) if m.waiting else 0)

    def lead(self, at: float) -> float:
        """How long before it is to sound they begin with the next, if that is to sound at a time."""
        long, share = self.attacks[self.k]["lead"]
        return long and min(long, max(0, share * (at - (self.played[-1][1] if self.played else -math.inf))))

    def due(self) -> float:
        """When they decide on the next."""
        meant = self.meant(self.k)
        return meant - self.m.reaction - self.lead(meant)

    def decide(self, t: float) -> float | None:
        """They decide on the next. If by then the one after it is due as well, they leave it out: how late it would have been."""
        k, meant, soonest = self.k, self.meant(self.k), t + self.m.reaction
        late = soonest + self.lead(meant) - meant
        if late > SURE_S:
            late = soonest + self.lead(soonest + self.attacks[k]["lead"][0]) - meant
        if self.played:
            last, at, *_ = self.played[-1]
            late = max(late, at + min(NEXT_S, meant - self.meant(k - 1) if last == k - 1 else NEXT_S) - meant)
        self.k += 1
        if late > SURE_S and not self.ended() and self.meant(k + 1) <= meant + late:
            return late
        times = 1 + sum(x[0] == k for x in self.played) if k < self.reached else 1
        self.played.append([k, meant + late if late > SURE_S else meant, t, self.m.history[-1][4], times, len(self.m.history) - 1])
        self.reached = max(self.reached, k + 1)

    def goes(self, t: float) -> bool:
        """They are somewhere else in the plan now. What was played, and comes again, is played again; what is over there is not. Whether
        anything comes again."""
        sounded, k = {x[0]: x[1] for x in self.played}, self.k
        while k and (meant := self.meant(k - 1)) >= t + self.m.reaction and meant - sounded.get(k - 1, -math.inf) >= AGAIN * self.m.plan.long(self.attacks[k - 1]["beat"]) * self.m.own:
            k -= 1
        back, self.k = k < self.k, k
        while self.k + 1 < len(self.attacks) and self.meant(self.k + 1) <= t:
            self.k += 1
        return back

    def notes(self, i: int) -> list[dict]:
        """What is played at one moment."""
        k, at, decided, _, times, _ = self.played[i]
        a, out = self.attacks[k], []
        for n in a["notes"]:
            start = round(at + n["start"] - a["at"] - a["late"], 6)
            reacts = round(start - n["start"], 6)
            out.append({**n, "id": named(n["id"], times, "replay"), "start": start, "timing": {**n["timing"], **({"reacts": reacts} if reacts else {})}, "decided": round(decided, 6)})
        return out

    # The time that they kept, as ambient/sounding.py asks for it

    def lasts(self, beat: float, beats: float, part: str | None = None, share: float = 1.0) -> float:
        """How long a note is that lasts so many beats, or a share of that: until they are where that is over in the plan."""
        m, (own, begins, since, *_) = self.m, self.began[beat]
        long = m.plan.time.lasts(own, beats, part, share)
        i = max(0, bisect_right(m.history, since, key=lambda x: x[0]) - 1)
        plain_ = m.history[i][2:4] == [1, False] and not m.unsteady and abs(m.where(since, m.history[i]) - begins) < 1e-7
        if plain_ and (i + 1 == len(m.history) or m.history[i + 1][0] >= since + long):
            return long  # as planned
        ends = m.plan.beat(begins + long) - own
        return max(0.01, m.passes(lambda more: begins + long if more == beat - own else m.plan.second(beat + ends - more), since) - since)

    def expected(self, beat: float, beats: float, part: str | None = None) -> float:
        """How long they thought that it would be when they decided on it."""
        m, (own, begins, _, clock, _) = self.m, self.began[beat]
        long = m.plan.time.lasts(own, beats, part)
        if m.history[clock][2] == 1 and not m.unsteady:
            return long
        return max(0.01, m.comes(begins + long, m.history[clock]) - m.comes(begins, m.history[clock]))

    def planned(self, n: dict, after: dict) -> tuple:
        """Two notes, one after another, as they are in the plan, and its clock."""
        own = self.began[n["beat"]][0]
        return n | {"beat": own}, after | {"beat": own + after["beat"] - n["beat"]}, self.m.plan.time

    # What comes to sound

    def prepared(self, its) -> tuple[list[dict], dict]:
        """What was played, so many of `played`, for ambient/sounding.py: each on a beat of its own, also what is played again. And what comes
        after each note of a line, where one is played at a time."""
        notes, of, line = [], {}, []
        for i in its:
            k, at, _, more, _, clock = self.played[i]
            a = self.attacks[k]
            beat = a["beat"] + more
            while beat in self.began and self.began[beat][-1] != i:
                beat += 1e-7
            self.began[beat] = a["beat"], a["at"] + a["late"], at, clock, i
            for n, own in zip(self.notes(i), a["notes"]):
                notes.append(n | {"beat": beat})
                of[n["id"]] = own
                if "alone" in n["sounds"] and not n.get("missed"):
                    line.append((i, notes[-1]))
        after = {}
        for j, (i, n) in enumerate(line):
            own, then = of[n["id"]], next((x for i_, x in line[j + 1:] if i_ > i), None)
            next_ = self.m.plan.after(self.part).get(own["id"])  # they know which that is to be
            if then and next_ and of[then["id"]] is next_ and abs(then["beat"] - n["beat"] - next_["beat"] + own["beat"]) < 1e-6:
                after[n["id"]] = then
                continue
            if next_:
                n |= {"written": n["beats"], "beats": min(n["beats"], next_["beat"] - own["beat"])}
            if then:  # it is another, that only ends this one
                after[n["id"]] = then | {"beat": n["beat"] + n["beats"], "timing": {"swing": n["timing"].get("swing", 0)}}
            elif next_ and next_.get("how") in LEGATO and self.sounding.player and (start := self.means(next_)) is not None:
                after[n["id"]] = {"start": start, "beat": n["beat"] + n["beats"], "holds": True}
        return notes, after

    def whole(self) -> tuple[list, list, list]:
        """All of it: the notes, what the strings do, and the single notes."""
        notes, after = self.prepared(range(len(self.played)))
        out, gestures, events = self.m.plan.take.sounding().whole(notes, self, after)
        own = {n["id"]: n for i in range(len(self.played)) for n in self.notes(i)}
        its_own = lambda n: {k: v for k, v in n.items() if k != "written"} | {k: own[n["id"]][k] for k in ("beat", "beats")}
        return [its_own(n) for n in out], gestures, events

    def new(self) -> list[dict]:
        """The single notes that are new since they were said last, or sound otherwise from now on; and those that are not to sound after all."""
        its = range(self.done, len(self.played))
        notes, after = self.prepared(its)
        heard = [n for n in notes if not n.get("missed")]
        events = {e["id"]: e for e in plain(copy.deepcopy(self.sounding).play(heard, self, after)[1])}
        now = {i: zlib.crc32(json.dumps({k: v for k, v in e.items() if k != "cut"}, sort_keys=True).encode()) for i, e in events.items()}
        out = [e for i, e in events.items() if self.told.get(i) != now[i]] + [{"id": i, "gone": True} for i in self.told if i not in events]
        still, theirs = self.settle(its, heard, after)
        self.told = {i: x for i, x in now.items() if i in still or events[i]["note"] in theirs}
        return out

    def settle(self, its: range, heard: list[dict], after: dict) -> tuple[set[str], set[str]]:
        """What nothing changes any more is done with. The names of what goes on of it, in the hand or on a string, and those of the other notes."""
        names, over = {n["id"]: n for n in heard}, 0
        by = [[names[n["id"]] for n in self.notes(i) if n["id"] in names] for i in its]
        for own, then in zip(by, its[1:]):
            comes = min(n["start"] for n in self.notes(then))
            if not all(self.over(n, after) and self.ends(n) <= comes for n in own):
                break
            over += 1
        if over:
            self.sounding.play(sum(by[:over], []), self, after)
            self.done += over
        return self.sounding.settle(), {n["id"] for own in by[over:] for n in own}

    def over(self, n: dict, after: dict) -> bool:
        """Whether they are beyond where a note ends, and have decided on what comes after it."""
        known, long = "alone" not in n["sounds"] or n["id"] in after and not after[n["id"]].get("holds"), max(1.0, n["sounds"].get("share", 1.0))
        return known and n["start"] + self.lasts(n["beat"], n["beats"], n["part"], long) < self.m.t - SURE_S

    def ends(self, n: dict) -> float:
        """When it is picked last."""
        return n["start"] + max(n.get("articulation", {}).get("again", [0]))

    # A snapshot

    def state(self) -> list:
        return [getattr(self, k) for k in STATE]

    def restore(self, state: list) -> None:
        for k, v in zip(STATE, state):
            setattr(self, k, v)
        notes, after = self.prepared(range(len(self.played)))
        first = {n["id"] for i in range(self.done) for n in self.notes(i)}
        self.sounding.play([n for n in notes if n["id"] in first and not n.get("missed")], self, after)
        self.sounding.settle()


def lead(n: dict, before: dict | None, player) -> tuple[float, float]:
    """How long before a note its player begins with it, s, and which share of the time since the note before that is at most: the hand
    leaves for it, and what is slid into has a short note of its own before it. `player`: who plays it in strokes, if that is asked for."""
    if player and player.plays(n):
        return player.lead(n, before)
    return GRACE_S if n.get("how") == "slide-in" else 0.0, 1.0
