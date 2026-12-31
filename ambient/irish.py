"""Irish traditional backing. The fiddle carries the air, the guitar the pulse.

For the right hand in 6/8 see Flynn Cohen's jig lesson, linked in genres.md.
The first brush takes the bass strings. The hand comes back up across the
treble, then down again, lifting clear for the next strong downstroke.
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
        # 1 2 3, 4 5 6. Give the two low strokes different weights. The
        # treble strokes are short enough for the hand to clear the strings.
        middle = 1 / 3 + lilt(1 / 3, swing)
        strokes = [(0, shape[:4], False, 1.0 if strong else 0.87, 0.58),
                   (middle, shape[-2:], True, 0.36, 0.16),
                   (2 / 3, shape[-3:], False, 0.57, 0.21)]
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
        strum(c, at, notes, [1 - 0.09 * i for i in range(len(notes))], 0.004 if up else 0.006,
              length * seconds, level * weight, up=up)
        c.emit(at, "stab", v=weight)


PRESET = ("The tune in two", "Irish traditional", "Fiddle and guitar", {})
add(Genre(NAME, "a fiddle with a strummed acoustic guitar", arrange, Session, PRESET, metres=(3, 4)))
