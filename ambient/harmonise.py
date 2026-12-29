"""Chords for a melody that comes with none (ambient/material.py).

A simple listener's: major and minor triads of the key, each as likely as it is common, one to a bar or to half of one. The notes that
are long, and those on the strong beats, are to be in the chord; a chord comes more easily on a bar line than within a bar, it likes to
fall by a fifth, and the tune ends at home. Of all the ways through the tune the best is taken (Viterbi's), so nothing here is thrown
for.
"""

import math

from .breaks import EPS

# How common each chord is, its root in half steps above the key note, and its third: in a major key, and in a minor one. A chord
# that has a note outside of the scale costs OUTSIDE more. (All these were set by six tunes whose charts are known, five of which are here:
# it had the chart's own chord on 68 of 100 beats. The best of a thousand settings had 71, the average one 62.)
MAJOR = {(0, 4): 1.0, (5, 4): 0.6, (7, 4): 0.7, (9, 3): 0.3, (2, 3): 0.25, (10, 4): 0.25, (4, 3): 0.1, (2, 4): 0.12}
MINOR = {(0, 3): 1.0, (10, 4): 0.6, (3, 4): 0.45, (5, 3): 0.4, (8, 4): 0.4, (7, 4): 0.4, (7, 3): 0.35, (5, 4): 0.4}
OUTSIDE = 1.7
IN, OUT = 1.0, -1.3  # what a beat of a note is worth that is in the chord, or is not
STRONG, WEAK = 2.0, 0.7  # ... on a strong beat, and between the beats
COMMON = 0.3  # how much it matters how common a chord is
CHANGE, WITHIN = 0.6, 1.3  # what another chord costs on a bar line, and within a bar
FIFTH = 0.5  # and how much less if its root is a fifth lower
HOME = {"first": 0.8, "last": 2.5}


def chords(tune, slots, lines: list[int]) -> list[tuple[int, None, tuple[int, ...]]]:
    """From which beat on, and which notes: pitch classes, the root first."""
    minor = 3 in slots and 4 not in slots
    triads = [(root, third) for root, third in (MINOR if minor else MAJOR)]
    cost = {c: -COMMON * math.log((MINOR if minor else MAJOR)[c]) + OUTSIDE * sum((c[0] + x) % 12 not in slots for x in (0, c[1], 7)) for c in triads}
    starts = [b + x for b, end in zip(lines, lines[1:]) for x in range(0, end - b, 2 if tune.bar == 4 else 3)]
    best, came, notes = {}, [], tune.melody
    for i, (t0, t1) in enumerate(zip(starts, [*starts[1:], lines[-1]])):
        near = [n for n in notes if n.t < t1 and n.end > t0]
        fits = {c: fit(tune, t0, t1, {(tune.key + c[0] + x) % 12 for x in (0, c[1], 7)}, near) for c in triads}
        if not i:
            best, via = {c: fits[c] - cost[c] + HOME["first"] * (c[0] == 0) for c in triads}, {}
        else:
            another = CHANGE if t0 in lines else WITHIN
            via = {c: max(triads, key=lambda b: best[b] - (b != c) * (another + cost[c] - FIFTH * ((b[0] - c[0]) % 12 == 7))) for c in triads}
            best = {c: best[b] - (b != c) * (another + cost[c] - FIFTH * ((b[0] - c[0]) % 12 == 7)) + fits[c] for c, b in via.items()}
        came.append(via)
    c = max(triads, key=lambda c: best[c] + HOME["last"] * (c[0] == 0))
    line = [c]
    for via in reversed(came[1:]):
        line.append(c := via[c])
    line.reverse()
    return [(t, None, tuple((tune.key + c[0] + x) % 12 for x in (0, c[1], 7))) for i, (t, c) in enumerate(zip(starts, line)) if not i or c != line[i - 1]]


def fit(tune, t0: float, t1: float, chord: set[int], notes=None) -> float:
    """How well a chord goes with what the melody has from one beat to another."""
    worth = 0.0
    for n in tune.melody if notes is None else notes:
        there = min(n.end, t1) - max(n.t, t0)
        if there > EPS:
            place = tune.place(n.t) if getattr(tune, "lines", ()) == () else (n.t - max(x for x in tune.lines if x <= n.t + EPS)) % tune.bar
            weight = STRONG if place % 2 < EPS and tune.bar == 4 or place < EPS else 1.0 if place % 1 < EPS else WEAK
            worth += there * weight * (IN if n.midi % 12 in chord else OUT)
    return worth
