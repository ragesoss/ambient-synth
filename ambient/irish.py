"""Irish traditional backing. The fiddle carries the air, the guitar the pulse.

For the right hand in 6/8 see the lessons in genres.md. A broad sweep from
the elbow sets the pulse. The wrist can play a much quicker treble on the
top strings to lead into an accent.
"""

from dataclasses import replace

from .genres import EPS, Band, Genre, Play, add, closed_shape, strum

NAME = "Irish traditional"


def arrange(t):
    # Keep the dance's metre, tempo, form and written chord changes.
    return replace(t, name=f"{t.name}, {NAME}", genre=NAME, credit=f"{t.credit}; arranged here",
                   swing=t.swing if t.jig else min(0.25, t.swing))


class Session(Band):
    ROUND = ("tune",)
    grain = 2

    def write(self, pass_i, rng):
        """Play the entire line. On returns a short upper cut separates some repeated bows."""
        out = []
        high = self.tune.range()[1]
        chance = min(0.85, (1 - self.pull) * self.density)
        for n in self.tune.melody:
            on = abs(n.t - round(n.t)) < EPS
            strong = on and round(n.t) % (3 if self.tune.bar == 3 else 2) == 0
            vel = (1.0 if strong else 0.88 if on else 0.76) * rng.uniform(0.95, 1.04)
            if pass_i and out and n.midi == out[-1].midi and min(out[-1].dur, n.t - out[-1].t) > 0.25 and rng.random() < chance:
                scale = self.scales[int(n.t * self.grain) % len(self.scales)]
                above = next((m for m in range(n.midi + 1, n.midi + 4) if m % 12 in scale), None)
                if above and above <= high:
                    dur = 0.09
                    out[-1] = replace(out[-1], dur=min(out[-1].dur, n.t - dur - out[-1].t))
                    out.append(Play(n.t - dur, dur, above, 0.55, quick=1))
            out.append(Play(n.t, n.dur, n.midi, vel, quick=0.85 if n.dur < 0.6 else 0.55))
        return out, []


def lilt(t, swing):
    """Delay the middle eighth of a dotted beat, leaving its last eighth and the next beat in place."""
    return swing * max(0, 1 - abs(3 * (t % 1) - 1)) / 9


# Two dotted beats per bar. In the second bar lean on four, in the third
# bring the accent forward to three. The last treble leads back to one.
JIG = (("plain", 1.0), ("open", 0.75),
       ("treble", 0.74), ("plain", 1.04),
       ("push", 0.74), ("open", 0.65),
       ("plain", 0.94), ("treble", 0.70))


def jig_strokes(shape, pulse, swing):
    """Offset, strings, upstroke, weight and length, in dotted beats."""
    hand, weight = JIG[pulse % len(JIG)]
    low = shape[:-2] or shape[:1]
    middle = 1 / 3 + lilt(1 / 3, swing)
    if hand == "treble":
        # The light return comes up across the top strings. Fit up-down-up
        # into the remaining time, landing on the *next* downstroke exactly.
        gap = (1 - middle) / 3
        return [(0, low, False, weight, 0.91),
                (middle, shape[-2:], True, 0.40, gap * 0.88),
                (middle + gap, shape[-2:], False, 0.56, gap * 0.88),
                (middle + 2 * gap, shape[-2:], True, 0.43, gap * 0.82)]
    if hand == "open":
        return [(0, shape, False, weight, 0.64), (2 / 3, shape[-3:], False, 0.46, 0.26)]
    push = hand == "push"
    return [(0, low, False, weight, 0.64),
            (middle, shape[-2:], True, 0.37, (2 / 3 - middle) * 0.9),
            (2 / 3, shape[-4:] if push else shape[-3:], False, 0.95 if push else 0.52, 0.27)]


def guitar(c, t, k):
    """The pattern also works on its own, under a different tune or another band."""
    per = 4 // c.laid_in()
    beat, step = divmod(k, per)
    if c.band and c.band.silent(*c.place_in_tune(k)):
        return
    seconds = per * c.step_s()
    shape = c.guitar_chord() or closed_shape(tuple(c.pcs))
    strong = beat == 0 or c.metre() != 3 and beat % 2 == 0
    swing = c.state["shape"]["swing"]
    if c.jig:
        strokes = jig_strokes(shape, int(c.place_in_tune(k)[1]), swing)
    else:
        # A reel alternates a bass-led stroke with a shorter chord. In
        # three, leave space after the low note and brush beats two and three.
        strokes = [(0, shape[:4] if strong else shape[-4:], False, 1.0 if strong else 0.78, 0.7 if strong else 0.45)]
        if not strong or c.metre() != 3 and beat % 4 == 2:
            strokes.append((0.5 + swing / 6, shape[-2:], True, 0.46, 0.25))
    for offset, notes, up, weight, length in strokes:
        # Schedule in the step containing the stroke so a change of chord
        # partway through the beat is already in the guitarist's hand.
        if int(offset * per) != step:
            continue
        at = t + (offset * per - step) * c.step_s()
        level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords")
        c.written = length * per
        gap = 0.004 if up else 0.006
        if c.jig:
            gap = 0.008 if len(notes) > 2 else 0.004
        strum(c, at, notes, [1 - 0.09 * i for i in range(len(notes))], gap, length * seconds, level * weight, up=up)
        c.emit(at, "stab", v=weight)


PRESET = ("The tune in two", "Irish traditional", "Fiddle and guitar", {})
add(Genre(NAME, "a fiddle with a strummed acoustic guitar", arrange, Session, PRESET, metres=(3, 4)))
