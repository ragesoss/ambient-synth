"""The conductor without its sound: a clock moved by hand, and every note it sends."""

import random

from ambient.conductor import Conductor
from ambient.engine import Engine


class Clock(Engine):
    def __init__(self):
        super().__init__()
        self.t = 0.0
        self.notes: list[tuple] = []  # (when, instrument, length, ...values)

    def time(self):
        return self.t

    def note(self, at, instr, dur, *p):
        self.notes.append((at, instr, dur, *p))


def run(c, clock, seconds):
    end = clock.t + seconds
    while clock.t < end:
        c.tick()
        clock.t += 0.2


def play(state, seconds, seed=1, break_seed=1):
    """(the conductor, its notes) after that long. It must not have failed on the way."""
    clock = Clock()
    c = Conductor(clock, random.Random(seed))
    c.break_seed = break_seed
    c.apply(state)
    run(c, clock, seconds)
    assert c.error is None, c.error
    return c, clock.notes
