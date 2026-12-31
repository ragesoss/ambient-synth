"""Where an automatic step of Evolve belongs in the current performance."""

from bisect import bisect_right
from dataclasses import dataclass
from enum import IntEnum

from . import arrangement, harmony, tunes


# Preserve the numeric rates in links. The opening waltz takes 38.4 seconds
# per pass, almost exactly the old interval at the default rate of .45.
RATES = (0, .15, .30, .45, .60, .75, .88, 1)


class Boundary(IntEnum):
    BAR = 1
    PHRASE = 2
    SECTION = 3
    TOP = 4


@dataclass(frozen=True)
class Timing:
    length: int  # backing bars until the pattern repeats
    pass_bars: int  # one pass, even when we skip some returns
    starts: tuple | range  # downbeats within it, counting from zero
    labels: tuple
    index: int
    sections: frozenset | range
    phrases: frozenset | range

    def tempo_bars(self, bar):
        """Arrive at the next part, or take one whole pass at slow rates."""
        if self.index <= 3:
            return self.pass_bars
        here = bar % self.pass_bars
        return min((i for i in self.sections if i > here), default=self.pass_bars) - here

    def boundary(self, bar):
        """Speed chooses the opportunities. The form determines what fits."""
        here = bar % self.length
        if bar <= 0 or here not in self.starts:
            return None
        if here == 0:
            return Boundary.TOP
        if here in self.sections:
            return Boundary.SECTION
        if here in self.phrases:
            return Boundary.PHRASE
        return Boundary.BAR

    def countdown(self, c):
        """From the audio clock to the next scheduled step, and the full
        interval. Recalculate from position so changes of tempo, speed and
        arrangement need no timer to be cancelled or moved."""
        if not self.starts:
            return None, None
        bar = max(0, c.bar)
        here = bar % self.length
        i = bisect_right(self.starts, here)
        past = bar - here + self.starts[i - 1]
        future = bar - here + (self.starts[i] if i < len(self.starts) else self.length)
        n = c.steps_in_bar()
        steps = (future - c.bar - 1) * n + (-c.step % n)
        remaining = c.seconds_for_steps(steps)
        at = c.next_step + remaining
        period = ((future - past) * n - steps) * c.step_s() + remaining
        return max(0, at - c.engine.time() + c.engine.latency()), period


def musical(state):
    """The chart on stage owns the count, including a temporary 2× reading.
    Plain loops have a top but no written sections. Free music counts bars."""
    ev, h = state["evolve"], state["harmony"]
    if not ev["form"]:
        return None
    rate = ev["rate"]
    index = min(range(1, len(RATES)), key=lambda i: abs(RATES[i] - rate)) if rate else 0
    n, remainder = divmod(harmony.timeline(h)[1], harmony.bar_steps(h)) if h["style"] == "Loop" else (0, 0)
    chart = n > 0 and not remainder
    if not chart:
        n = 16
    labels = ("Off", "Every 4 passes", "Every 2 passes", "Once per pass") if chart else (
        "Off", "Every 64 bars", "Every 32 bars", "Every 16 bars")
    tune = tunes.playing(state) if chart else None
    if tune and tune.melody.bars == n * tune.k:
        parts, phrases = arrangement.landmarks(tune.melody, tune.k)
        parts, phrases = frozenset(parts), frozenset(phrases)
        labels += ("Every section", "Every phrase")
    else:
        parts, phrases = range(0, n, 8), range(0, n, 4)
        labels += ("Every 8 bars", "Every 4 bars")
    labels += ("Every 2 bars", "Every bar")
    pass_bars = n
    if index <= 3:
        n *= (1, 4, 2, 1)[index]
        starts = (0,) if index else ()
    elif index == 4:
        starts = tuple(sorted(parts))
    elif index == 5:
        starts = tuple(sorted(phrases))
    elif index == 6 and tune:
        # Count pairs afresh at each phrase, including after an odd ending.
        cuts = [*sorted(phrases), n]
        starts = tuple(i for a, b in zip(cuts, cuts[1:]) for i in range(a, b, 2))
    else:
        starts = range(0, n, 2 if index == 6 else 1)
    return Timing(n, pass_bars, starts, labels, index, parts, phrases)
