"""Electronic bands for the tune chooser. See dance.py for each one's two bars.

The bass reads the current chart, including changes within the bar. The kit,
bass and chords keep the same eight-bar count even if the listener switches
one of them to a different pattern. No additional clock or backing track.
"""

from dataclasses import replace
from functools import partial

from . import dance, arrangement
from .genres import EPS, Band, Desk, Genre, Play, add, play


def arrange(t, style):
    """One bar in four for each written bar. Stretch the first beat of
    a waltz, including any chord changes on it. Keep all the attacks."""
    def place(beat):
        bar, within = divmod(beat, t.metre)
        return 4 * bar + (within + min(1, within) if t.metre == 3 else within * 4 / t.metre)

    m = t.melody
    if t.metre != 4:
        notes = [replace(n, t=place(n.t), dur=place(n.end) - place(n.t)) for n in m.notes]
        m = replace(m, bar=4, notes=notes)
    # Clear the chords without changing the tune's key or contour.
    low, high = m.range()
    up = 12 * round((73 - (low + high) / 2) / 12)
    m = replace(m, notes=[replace(n, midi=n.midi + up) for n in m.notes])
    loop, at, start = [], 0, 0
    for e in t.loop:
        at += e["beats"] * t.k
        end = round(place(at) * 4)
        if end > start:
            loop.append({**e, "beats": (end - start) / 4})
        start = end
    return replace(t, name=f"{t.name}, {style.NAME}", genre=style.NAME, metre=4, k=1, jig=False,
                   tempo=(style.bpm - 50) / 100, swing=style.swing, melody=m, loop=loop,
                   credit=f"{t.credit}; arranged here")


class ElectronicBand(Band):
    grain = 2
    ROUND = ("head", "break", "return")
    style: dance.Style

    def write(self, pass_i, rng):
        """The tune leads all the way through. On returns retrigger some
        long lead notes at the band's own rate."""
        line, s = [], self.style
        variation = min(1, (1 - self.pull) * self.density * 2)
        for n in self.tune.melody:
            beat = int(n.t + EPS) % 4
            on = abs(n.t - round(n.t)) < EPS
            weight = 1 if on and beat in (0, 2) else 0.89 if on else 0.76
            gate = s.gate
            if pass_i % 3 == 1 and int(n.t // 4) % 8 >= 6:
                gate *= 0.6
                weight *= 0.8
            echo = s in (dance.DUBSTEP, dance.TRAP) and n.dur >= 1 and beat >= 2
            desk = None
            if s is dance.TRAP:
                desk = Desk(1.48, 0.36, 0.72 if echo else 0.29)
            elif s is dance.DUBSTEP:
                desk = Desk(1.2, 0.22, 0.85 if echo else 0.19)
            elif s is dance.GARAGE:
                desk = Desk(1.49, 0.28, 0.17)
            elif s is dance.FUTURE:
                desk = Desk(1.23, 0.42, 0.22)
            repeat = pass_i and n.dur >= 1 and rng.random() < variation
            step = 0.25 if s in (dance.BROSTEP, dance.BASS_HOUSE) else 0.5
            held = min(step, n.dur) if repeat else n.dur
            line.append(Play(n.t, held * gate, n.midi, weight * rng.uniform(0.92, 1.05), desk=desk))
            if repeat:
                high = s in (dance.FUTURE, dance.ELECTRO) and n.midi <= 69
                line.append(Play(n.t + step, min(n.dur - step, 0.5) * gate, n.midi + 12 * high, 0.62))
        return line, []


def kit(c, t, k):
    """The fourth bar answers the second. Thin out the end of eight
    bars before the full kit and bass come back together."""
    s = dance.PATTERNS[c.pattern("drums")]
    bar, i = c.bar % 8, k % 16
    t += c.swung(k)
    if bar == 7 and k >= c.steps_in_bar() - 4:
        if s in (dance.BROSTEP, dance.ELECTRO, dance.FUTURE):
            c.strike(t, k, "snare", 0.44 + 0.14 * (k % 4))
        elif i == 12:
            c.strike(t, k, "clap", 0.76, desk=Desk(0.85, 0.22, 0.6))
        return
    if i in s.kicks[bar % 2]:
        c.strike(t, k, "kick", 1 if i % 4 == 0 else 0.87)
    if i in s.snares:
        if s in (dance.ELECTRO, dance.BASS_HOUSE, dance.DUBSTEP):
            c.strike(t, k, "clap", 0.88)
        else:
            c.strike(t, k, "snare", 1)
        if s in (dance.BROSTEP, dance.FUTURE):
            c.strike(t, k, "clap", 0.67)
    if s is dance.DUBSTEP and i in (3, 8, 15) or s is dance.GARAGE and i in (3, 8, 11):
        c.strike(t, k, "rim", 0.73 if i == 8 else 0.42)
    # The hats can pick up the incoming groove before the kick changes.
    s = c.hats or s
    roll = s is dance.TRAP and (6 <= i < 8 or bar % 2 and i >= 12)
    if roll:
        c.strike(t, k, "hat", 0.52 + 0.13 * (i % 2))
        if i in (7, 14, 15):
            c.strike(t + c.step_s() * 0.5, k, "hat", 0.37)
    elif i in s.open_hats:
        c.strike(t, k, "ohat", 0.65 if bar % 4 == 3 else 0.51)
    elif i in s.hats:
        c.strike(t, k, "hat", 0.39 if i % 2 else 0.63)


def bass(c, k0, root):
    """Follow the chord at the actual attack and release before it changes.
    On the wobble and growl voices strength also controls the filter rhythm."""
    s = dance.PATTERNS[c.pattern("bass")]
    bar, steps = c.bar % 8, c.steps_in_bar()
    end = steps - 4 if bar == 7 else steps
    pcs = [c.chord_in_bar(k) for k in range(steps)]
    for start in range(0, steps, 16):
        for i, length, degree in s.line[bar % 2]:
            k = start + i
            if not k0 <= k < end or not pcs[k]:
                continue
            chord = pcs[k]
            base = 29 + (chord[0] - 29) % 12
            fifth = (chord[2] - chord[0]) % 12 if len(chord) >= 3 else 0
            midi = base + (12 if degree == "high" else fifth if degree == "fifth" else 0)
            stop = min(end, k + length)
            stop = next((j for j in range(k + 1, stop) if pcs[j] != chord), stop)
            strength = 0.98 if i == 0 or bar == 3 else 0.86 if degree == "root" else 0.7
            if s is dance.BASS_HOUSE:
                strength = 0.82 if degree == "root" else 0.56
            c.bass_plan[k] = (midi, stop - k, strength)


def chords(c, t, k):
    """Short answers in the gaps. Future bass opens out above the voicing
    and swells back in after the kick."""
    s = dance.PATTERNS[c.pattern("chords")]
    bar = c.bar % 8
    if bar == 7 and k >= c.steps_in_bar() - 4:
        return
    for i, steps in s.chords[bar % 2]:
        if i != k % 16:
            continue
        span = min(steps, c.steps_in_bar() - k)
        span = next((d for d in range(1, span) if tuple(c.chord_in_bar(k + d)) != tuple(c.pcs)), span)
        c.written = span
        dur = span * c.step_s() * (0.93 if s is dance.FUTURE else 0.74)
        notes = sorted(c.voicing)
        if s is dance.FUTURE:
            notes = sorted(set([*notes, notes[0] + 12, notes[-1] + 12]))
        weight = 0.78 if i % 4 else 1
        level = 0.11 * c.trim_of("pad") * c.pattern_gain("chords") * weight
        for midi in notes:
            n = None
            if s is dance.FUTURE and c.voice("pad") == "Supersaw":
                n = Play(0, 0, midi, swell=(dur * 0.34, 0.06))
            elif s is dance.DUBSTEP and i > 8:
                n = Play(0, 0, midi, desk=Desk(0.8, 0.18, 0.85))
            play(c, "pad", t + c.swung(k), dur, midi, level, n, 0.4)
        c.emit(t + c.swung(k), "stab", v=weight)


def register(s):
    class Players(ElectronicBand):
        style = s

    preset = ("The tune in two", s.pattern, s.pattern, {})
    # Trap leaves the 808 ringing under just two chord attacks per bar.
    add(Genre(s.NAME, s.about, partial(arrange, style=s), Players, preset,
              tempo=(s.bpm - 8, min(150, s.bpm + 8)), chart_speed=s.chart_speed,
              sparse=0.9 if s is dance.TRAP else 1.0))


for style in dance.STYLES:
    register(style)


class Techno(ElectronicBand):
    style = dance.GARAGE


add(Genre(dance.TECHNO.NAME, dance.TECHNO.about, partial(arrange, style=dance.TECHNO), Techno,
          ("The tune in two", dance.GARAGE.pattern, dance.GARAGE.pattern, {}),
          tempo=(128, 146), chart_speed=2, variations=arrangement.Techno))
