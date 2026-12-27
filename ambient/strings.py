"""A hand on a strung instrument (the dobro): the string and the fret each note is played at, and what each string holds."""

from .samples import RING_S

FRETS = 15
# How far a note can be slid to, hammered on or pulled off from the one its string holds, in half steps
SLIDE_MAX, HAMMER_MAX = 5, 4
LEGATO = ("slide", "hammer", "pull")  # played from the note the string holds, with no new pick


class Hand:
    def __init__(self, strings: tuple[int, ...]):
        self.strings = strings  # their open notes, the highest first
        self.held: dict[int, tuple[int, float]] = {}  # string -> (the note it holds, when it was picked)
        self.fret, self.last = 0, None  # where the bar is, and the string last played

    def pick(self, note: int) -> int:
        """The string for a note: an open string, or near where the bar is; a little dearer the lower the string, cheaper
        staying on the string just played."""
        best = None
        for k, open_note in enumerate(self.strings):
            fret = note - open_note
            if not 0 <= fret <= FRETS:
                continue
            cost = (0.3 if fret == 0 else abs(fret - self.fret)) + 0.1 * k
            if k == self.last and fret and abs(fret - self.fret) <= 4:
                cost -= 0.5
            if best is None or cost < best[0]:
                best = (cost, k, fret)
        if best is None:  # beyond the instrument: the nearest string
            return min(range(len(self.strings)), key=lambda i: abs(note - self.strings[i]))
        _, k, fret = best
        if fret:
            self.fret = fret
        self.last = k
        return k

    def live(self, k: int, at: float) -> bool:
        """Whether a string still sounds enough to go on from."""
        return k in self.held and at - self.held[k][1] < RING_S - 0.2

    def on(self, k: int, note: int) -> bool:
        """Whether a string has a note."""
        return 0 <= note - self.strings[k] <= FRETS

    def goes_on(self, k: int, at: float, note: int, how: str) -> bool:
        """Whether a note can be sounded from the one that a string holds, with no new pick."""
        return (how in LEGATO and k == self.last and self.live(k, at) and self.on(k, note)
                and 0 < abs(note - self.held[k][0]) <= (SLIDE_MAX if how == "slide" else HAMMER_MAX))

    def put(self, k: int, note: int, how: str) -> None:
        """The hand goes to a note on a string. For the added note of two it stays where it is."""
        if how != "double":
            self.last = k
            if note != self.strings[k]:
                self.fret = note - self.strings[k]

    def take(self, at: float, note: int, how: str) -> tuple[int, bool]:
        """The string for a note played as it says, and whether it goes on from what the string holds: a slide, a hammer-on
        or a pull-off on the string just played, if that sounds and reaches; the added note of two on another string, the bar
        and the string played left where they are."""
        if how == "double":
            near = [i for i in range(len(self.strings)) if i != self.last and 0 <= note - self.strings[i] <= FRETS]
            keep = self.fret, self.last
            k = min(near, key=lambda i: abs(note - self.strings[i] - self.fret)) if near else self.pick(note)
            self.fret, self.last = keep
            return k, False
        legato, k = how in LEGATO, None
        if legato and self.last is not None:
            fret = note - self.strings[self.last]
            if (0 <= fret <= FRETS and self.live(self.last, at)
                    and 0 < abs(note - self.held[self.last][0]) <= (SLIDE_MAX if how == "slide" else HAMMER_MAX)):
                k = self.last
                if fret:
                    self.fret = fret
        if k is None:
            k = self.pick(note)
        return k, legato and k == self.last and self.live(k, at) and self.held[k][0] != note
