"""Which of the notes that a listener expects it has just heard (ambient/musician.py).

A listener knows what somebody is to play, and hears when they play something and which pitch it has. It is not told which note of
theirs that is: they can come in late, slow down, leave a note out, put one in, or go on somewhere else. So of all that it can have
been there is a price for each: for coming sooner or later than the note before it lets expect, for another pitch, for notes left
out. The cheapest way through all of them is what the listener takes it for. It keeps the others in mind: a few notes later it can
turn out that it was one of those. (This is how a computer follows a score since Dannenberg and Vercoe, 1984.)
"""

import math
from bisect import bisect_left

SAME_S = 0.05  # what somebody plays within so long of what they played before is one attack: a chord, a strum
# The price of taking what is heard for one of the notes expected: that it comes half a beat or more too soon or too late after the
# one before; that it is so far from where the listener is itself; another pitch; each note left out in between, and at most
LATE, APART, WRONG, SKIPPED, MOST = 1.0, 0.3, 1.7, 1.5, 2.0
EXTRA = 2.2  # ... and that of taking it for none of them
JUMP, FAR = 4.0, 0.05  # that whoever plays has gone somewhere else, and for each beat that this is away
OFFBEAT = 0.05  # if there is only a grid of beats to expect: that it is between two of them
BEAM, KEPT = 6.0, 16  # what is so much dearer than the cheapest is given up, and so many are kept


class Listening:
    """What a listener makes of what one other plays."""

    def __init__(self, notes: list[dict], grid: bool = False):
        """`notes`: what it expects of them, one attack after another: `at` which second of the plan, on which `beat`, how `long` that
        is, its `pitches`, and how far its notes are `spread`, s. `grid`: only these beats are known, and they can play on any of them or
        not."""
        self.notes, self.grid, self.at, self.beats = notes, grid, [x["at"] for x in notes], [x["beat"] for x in notes]
        self.can_be: list = [[0.0, -1, None, None]]  # what the last can have been: [its price, which, when it was heard, when something else was]
        self.due = 0  # which comes next
        self.last: list | None = None  # what it took the last for: [its name, when it was heard]

    def state(self) -> list:
        return [self.can_be, self.due, self.last]

    def restore(self, state: list) -> None:
        self.can_be, self.due, self.last = state

    def told(self, beat: float, t: float) -> dict | None:
        """It need not guess: it is on this beat. What it expects there, if that is anything."""
        self.due = bisect_left(self.beats, beat + 1e-6)
        self.can_be = [[0.0, self.due - 1, t if self.due else None, None]]
        there = self.notes[self.due - 1] if self.due else None
        return there if there and there["beat"] > beat - 1e-6 else None

    def takes(self, t: float, midi, here: float, long: float) -> tuple[int | None, bool]:
        """Which one it takes something for that it hears at a time, being `here` in the plan itself, with seconds so many times as
        `long`; and whether that is another than before. None: none of them."""
        if not self.notes:
            return None, True
        i, new = self.nearest(here) if self.grid else self.cheapest(t, None if midi is None else round(midi) % 12, here, long)
        if new and i is not None:
            self.due = i + 1
        return i, new

    def nearest(self, here: float) -> tuple[int, bool]:
        i, notes = bisect_left(self.at, here), self.notes
        away = lambda j: abs(self.at[j] - here) / notes[j]["long"] + OFFBEAT * (abs(notes[j]["beat"] - round(notes[j]["beat"])) > 1e-6)
        return min((j for j in (i - 1, i) if 0 <= j < len(notes)), key=away), True

    def cheapest(self, t: float, pitch: int | None, here: float, long: float) -> tuple[int | None, bool]:
        notes, at = self.notes, self.at
        off = lambda seconds, j: min(1, (2 * seconds / notes[j]["long"]) ** 2)
        wrong = lambda j: WRONG * (pitch is not None and pitch not in notes[j]["pitches"])
        found: dict[tuple, list] = {}  # (what this is: another note, more of the last, or none of them; which) -> as in `can_be`

        def put(what: str, price: float, j: int, when, stray) -> None:
            if (what, j) not in found or price < found[what, j][0]:
                found[what, j] = [price, j, when, stray]

        for price, i, when, stray in self.can_be:
            put("none", price + (0 if stray is not None and t - stray < SAME_S else EXTRA), i, when, t)
            if when is not None and t - when < SAME_S + notes[i]["spread"]:
                put("more", price + wrong(i), i, max(when, t), stray)
            soon = here if when is None else at[i] + (t - when) / long  # where they are if it was that, and they went on in time
            on_time = bisect_left(at, soon)
            for j in {i + 1, i + 2, i + 3, on_time - 1, on_time, on_time + 1}:
                if i < j < len(notes):
                    put("new", price + min(MOST, SKIPPED * (j - i - 1)) + LATE * off((at[j] - soon) * long, j) + APART * off((at[j] - here) * long, j) + wrong(j), j, t, None)
        least = min(x[0] for x in found.values())
        if least >= 1 and pitch is not None:  # nothing fits well: have they gone somewhere else?
            for j, x in enumerate(notes):
                if pitch in x["pitches"]:
                    put("new", JUMP + FAR * abs(at[j] - here) / x["long"], j, t, None)
            least = min(x[0] for x in found.values())
        left = sorted(((*x, what) for (what, _), x in found.items() if x[0] < least + BEAM), key=lambda x: (x[0], x[1], x[4]))[:KEPT]
        self.can_be = [[price - least, *more] for price, *more, _ in left]
        _, j, *_, what = left[0]
        return None if what == "none" else j, what != "more"

    def sure(self, t: float, long: float) -> float:
        """How sure it is, from 0 to 1: of all that it can have been, how much there is for what puts them at the same place."""
        if self.grid or not self.can_be[0][1] + 1:
            return 1.0
        there = [(math.exp(-price), self.at[i] + (t - when) / long if when is not None else -math.inf) for price, i, when, _ in self.can_be]
        near = there[0][1], 0.3 * self.notes[self.can_be[0][1]]["long"]
        return sum(p for p, x in there if abs(x - near[0]) < near[1]) / sum(p for p, _ in there)
