"""Which of the notes that a listener expects it has just heard (ambient/musician.py).

A listener knows what somebody is to play, and hears when they play something and which pitch it has. It is not told which note of
theirs that is: they can come in late, slow down, leave a note out, put one in, play another chord, or go on somewhere else. So of all
that it can have been there is a price for each: for coming sooner or later than the note before it lets expect, for another pitch, for
notes left out. The cheapest way through all of them is what the listener takes it for. It keeps the others in mind: a few notes later it
can turn out that it was one of those. (This is how a computer follows a score since Dannenberg and Vercoe, 1984.)
"""

import math
from bisect import bisect_left, bisect_right

SAME_S = 0.05  # what somebody plays within so long of what they played before is one attack: a chord, a strum
# The price of taking what is heard for one of the notes expected: that it comes half a beat or more too soon or too late after the
# one before; that it is so far from where the listener is itself; another pitch; each note left out in between, and at most
LATE, APART, WRONG, SKIPPED, MOST = 1.0, 0.3, 1.7, 1.5, 2.0
OTHER, LIKE = 3.0, 0.1  # that they play another chord there, until it is over; and each note that is taken for one of that
EXTRA = 2.2  # ... and that of taking it for none of them
JUMP, FAR = 4.0, 0.05  # that whoever plays has gone somewhere else, and for each beat that this is away
OFFBEAT = 0.05  # if there is only a grid of beats to expect: that it is between two of them
BEAM, KEPT = 6.0, 16  # what is so much dearer than the cheapest is given up, and so many are kept


class Listening:
    """What a listener makes of what one other plays."""

    def __init__(self, notes: list[dict], grid: bool = False):
        """`notes`: what it expects of them, one attack after another: `at` which second of the plan, on which `beat`, how `long` that
        is, its `pitches`, the `chord` that these hang on, and how far its notes are `spread`, s. `grid`: only these beats are known, and
        they can play on any of them or not."""
        self.notes, self.grid, self.at, self.beats = notes, grid, [x["at"] for x in notes], [x["beat"] for x in notes]
        # What the last can have been: [its price, which, when it was heard, when something else was, instead of which chord they play another]
        self.can_be: list = [[0.0, -1, None, None, None]]
        self.due = 0  # which comes next
        self.last: list | None = None  # what it took the last for: [its name, when it was heard]

    def state(self) -> list:
        return [self.can_be, self.due, self.last]

    def restore(self, state: list) -> None:
        self.can_be, self.due, self.last = state

    def expects(self, notes: list[dict]) -> None:
        """Other notes from now on. Where they are in them stays as it was."""
        beats, was, self.notes = [x["beat"] for x in notes], self.beats, notes
        now = lambda i: bisect_right(beats, was[i] + 1e-6) - 1 if i >= 0 else -1
        self.can_be = [[price, now(i), *more] for price, i, *more in self.can_be]
        self.due = bisect_left(beats, was[self.due] - 1e-6) if self.due < len(was) else len(beats)
        self.beats, self.at = beats, [x["at"] for x in notes]

    def about(self, at: float) -> None:
        """All that is known of them is that they are about there in the plan."""
        self.due = bisect_left(self.at, at - 1e-6)
        self.can_be, self.last = [[0.0, self.due - 1, None, None, None]], None

    def told(self, beat: float, t: float) -> dict | None:
        """It need not guess: it is on this beat. What it expects there, if that is anything."""
        self.due = bisect_left(self.beats, beat + 1e-6)
        self.can_be = [[0.0, self.due - 1, t if self.due else None, None, None]]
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
        found: dict[tuple, list] = {}  # (what this is: another note, more of the last, or none of them; which; what is another chord) -> as in `can_be`

        def put(what: str, price: float, j: int, when, stray, other=None) -> None:
            if (what, j, other) not in found or price < found[what, j, other][0]:
                found[what, j, other] = [price, j, when, stray, other]

        def fits(what: str, price: float, j: int, when, stray, other) -> None:
            chord = notes[j].get("chord")
            if chord and chord == other:
                put(what, price + LIKE, j, when, stray, other)
            elif pitch is None or pitch in notes[j]["pitches"]:
                put(what, price, j, when, stray)
            else:
                put(what, price + WRONG, j, when, stray)
                if chord:
                    put(what, price + OTHER, j, when, stray, chord)

        for price, i, when, stray, other in self.can_be:
            put("none", price + (0 if stray is not None and t - stray < SAME_S else EXTRA), i, when, t, other)
            if when is not None and t - when < SAME_S + notes[i]["spread"]:
                fits("more", price, i, max(when, t), stray, other)
            soon = here if when is None else at[i] + (t - when) / long  # where they are if it was that, and they went on in time
            on_time = bisect_left(at, soon)
            for j in {i + 1, i + 2, i + 3, on_time - 1, on_time, on_time + 1}:
                if i < j < len(notes):
                    fits("new", price + min(MOST, SKIPPED * (j - i - 1)) + LATE * off((at[j] - soon) * long, j) + APART * off((at[j] - here) * long, j), j, t, None, other)
        least = min(x[0] for x in found.values())
        if least >= 1 and pitch is not None:  # nothing fits well: have they gone somewhere else?
            for j, x in enumerate(notes):
                if pitch in x["pitches"]:
                    put("new", JUMP + FAR * abs(at[j] - here) / x["long"], j, t, None)
            least = min(x[0] for x in found.values())
        left = sorted(((*x, what) for (what, *_), x in found.items() if x[0] < least + BEAM), key=lambda x: (x[0], x[1], x[5], x[4] or ""))[:KEPT]
        self.can_be = [[price - least, *more] for price, *more, _ in left]
        _, j, *_, what = left[0]
        return None if what == "none" else j, what != "more"

    def sure(self, t: float, long: float) -> float:
        """How sure it is, from 0 to 1: of all that it can have been, how much there is for what puts them at the same place."""
        if self.grid or not self.can_be[0][1] + 1:
            return 1.0
        there = [(math.exp(-price), self.at[i] + (t - when) / long if when is not None else -math.inf) for price, i, when, *_ in self.can_be]
        near = there[0][1], 0.3 * self.notes[self.can_be[0][1]]["long"]
        return sum(p for p, x in there if abs(x - near[0]) < near[1]) / sum(p for p, _ in there)
