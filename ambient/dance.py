"""The seven electronic arrangements. The players are in electronic.py.

Two bars of sixteenths, numbered from zero in each bar. A bass hit says
where, how many steps to hold it and which note of the sounding chord.
A chord hit only needs the first two. The levels of the four instruments
are independent of how often they play.
"""

from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Style:
    NAME: str
    about: str
    bpm: int
    swing: float
    pump: float
    energy: float
    pad: tuple[str, float]
    bass: tuple[str, float]
    lead: tuple[str, float]
    kit: float
    space: float
    echo: float
    bright: float
    motion: float
    drive: float
    gate: float  # how long the lead holds a note
    kicks: tuple
    snares: tuple
    hats: tuple
    open_hats: tuple
    line: tuple
    chords: tuple
    chart_speed: int = 2  # written bars per backing bar

    @property
    def pattern(self):
        # Trap is also the name of a pre-existing drum pattern and preset.
        return "Trap rolls" if self.NAME == "trap" else self.NAME[0].upper() + self.NAME[1:]


DUBSTEP = Style(
    "dubstep", "a deep wobble, rim shots and echoes in half time",
    140, 0.28, 0.27, 0.56, ("Organ", 0.72), ("Wobble", 0.67), ("Synth pluck", 0.85), 0.43,
    space=0.42, echo=0.39, bright=0.34, motion=0.52, drive=0.19, gate=0.66,
    kicks=((0, 6), (0, 11)), snares=(8,), hats=(2, 5, 7, 10, 13, 15), open_hats=(14,),
    line=(((0, 7, "root"), (10, 5, "root")), ((0, 4, "root"), (6, 4, "fifth"), (12, 3, "root"))),
    chords=(((2, 1), (11, 1)), ((6, 1), (14, 1))), chart_speed=1)

BROSTEP = Style(
    "brostep", "a growling bass trading short bursts with a sync lead",
    146, 0, 0.44, 0.97, ("Synth stab", 0.51), ("Growl", 0.47), ("Sync lead", 0.64), 0.49,
    space=0.14, echo=0.10, bright=0.75, motion=0.94, drive=0.68, gate=0.54,
    kicks=((0, 3, 6, 11), (0, 5, 10, 14)), snares=(8,), hats=(0, 2, 4, 6, 7, 10, 12, 13, 15), open_hats=(4, 14),
    line=(((0, 3, "root"), (3, 1, "high"), (5, 2, "root"), (9, 4, "root"), (14, 2, "fifth")),
          ((0, 5, "root"), (6, 1, "high"), (9, 1, "high"), (10, 2, "root"), (12, 3, "root"))),
    chords=(((4, 1), (8, 2), (13, 1)), ((5, 1), (8, 1), (15, 1))))

ELECTRO = Style(
    "electro house", "a saw lead and clipped chord hits over four kicks",
    128, 0, 0.71, 0.87, ("Synth stab", 0.58), ("Synth", 0.64), ("Saw stack", 0.72), 0.47,
    space=0.23, echo=0.14, bright=0.73, motion=0.43, drive=0.32, gate=0.85,
    kicks=((0, 4, 8, 12),) * 2, snares=(4, 12), hats=(1, 5, 7, 9, 13, 15), open_hats=(2, 6, 10, 14),
    line=(((2, 2, "root"), (6, 2, "high"), (10, 2, "root"), (14, 2, "high")),
          ((2, 2, "root"), (6, 2, "high"), (9, 1, "fifth"), (10, 2, "root"), (14, 2, "root"))),
    chords=(((0, 2), (3, 2), (6, 1), (10, 2), (14, 1)), ((0, 2), (3, 2), (6, 1), (11, 1), (12, 3))))

TRAP = Style(
    "trap", "a ringing 808, a bell and runs of closed hats",
    144, 0.08, 0.18, 0.69, ("Keys", 0.56), ("808", 0.54), ("Bell", 0.88), 0.41,
    space=0.29, echo=0.23, bright=0.45, motion=0.30, drive=0.45, gate=0.81,
    kicks=((0, 6, 11), (0, 3, 10, 13)), snares=(8,), hats=(0, 2, 4, 6, 8, 10, 12, 14), open_hats=(5,),
    line=(((0, 6, "root"), (6, 2, "high"), (11, 5, "root")),
          ((0, 3, "root"), (3, 5, "root"), (10, 3, "fifth"), (13, 2, "high"), (15, 1, "root"))),
    chords=(((0, 5), (11, 2)), ((3, 4), (10, 3))))

FUTURE = Style(
    "future bass", "swelling detuned chords and a high answering pluck",
    150, 0.08, 0.77, 0.78, ("Supersaw", 0.72), ("Sub", 0.65), ("Synth pluck", 0.87), 0.42,
    space=0.41, echo=0.17, bright=0.65, motion=0.77, drive=0.15, gate=0.91,
    kicks=((0, 7, 10), (0, 5, 11)), snares=(8,), hats=(2, 4, 6, 7, 10, 14, 15), open_hats=(12,),
    line=(((0, 6, "root"), (7, 2, "fifth"), (10, 6, "root")),
          ((0, 5, "root"), (5, 3, "high"), (11, 5, "root"))),
    chords=(((0, 5), (6, 2), (10, 3), (14, 2)), ((0, 3), (4, 2), (7, 4), (12, 4))), chart_speed=1)

GARAGE = Style(
    "UK garage", "a swung two-step kick, organ stabs and a round sub",
    132, 0.63, 0.29, 0.66, ("Organ", 0.78), ("Soft", 0.59), ("E. piano", 0.95), 0.40,
    space=0.23, echo=0.18, bright=0.56, motion=0.48, drive=0.13, gate=0.59,
    kicks=((0, 7, 10), (0, 6, 11)), snares=(4, 12), hats=(1, 2, 5, 7, 9, 10, 13, 15), open_hats=(6, 14),
    line=(((0, 3, "root"), (5, 2, "fifth"), (7, 3, "root"), (11, 2, "high"), (14, 2, "root")),
          ((1, 3, "root"), (6, 2, "high"), (9, 2, "root"), (11, 4, "fifth"))),
    chords=(((3, 1), (6, 1), (9, 1), (14, 1)), ((2, 1), (7, 1), (10, 1), (13, 1))))

BASS_HOUSE = Style(
    "bass house", "a four-on-the-floor kick with syncopated bass replies",
    126, 0.24, 0.55, 0.86, ("Keys", 0.70), ("Growl", 0.69), ("Organ lead", 0.82), 0.46,
    space=0.13, echo=0.08, bright=0.42, motion=0.31, drive=0.30, gate=0.51,
    kicks=((0, 4, 8, 12),) * 2, snares=(4, 12), hats=(1, 3, 5, 9, 11, 13, 15), open_hats=(2, 6, 10, 14),
    line=(((2, 2, "root"), (5, 1, "high"), (7, 1, "root"), (10, 2, "root"), (13, 2, "fifth")),
          ((1, 2, "root"), (3, 1, "high"), (6, 2, "root"), (10, 1, "fifth"), (11, 1, "root"), (14, 2, "high"))),
    chords=(((0, 1), (6, 1), (11, 1)), ((4, 1), (9, 1), (12, 1))))

STYLES = DUBSTEP, BROSTEP, ELECTRO, TRAP, FUTURE, GARAGE, BASS_HOUSE
PATTERNS = {s.pattern: s for s in STYLES}
# One clock through the transitions. The first strain starts with two-step.
TECHNO = replace(GARAGE, NAME="techno", bpm=136, about="seven electronic styles, changing with the phrases of the tune")
