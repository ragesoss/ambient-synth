"""A phrase of the synth's music as single notes (web/notes.js), for other pages (ambient/compose.py, `phrase`).

The conductor plays it as it plays anything, in silence from the top to where the phrase begins; what it then sends is
written down here instead of being sent to Csound: every note by the name of its voice, with its frequency, its place, its
length and its level, and why it is there.

Each part has dice of its own, so the band is the same whatever its line does. The harmony, the bass and the free line
(ambient/melody.py) go on from the top, as they do in the synth: the top of the tune, each time through it anew, if one is
played. The Tune line's phrase has its own dice, and is played as if those before it had been as written: it does not depend
on what was asked for in them.
"""

import contextlib
import json
import random
import zlib
from pathlib import Path

from . import music, samples, tunes
from .conductor import GRACE_S, Conductor, melody_gap
from .engine import Engine
from .harmony import timeline
from .sounds import OFF, instr
from .voices import voices

PARTS = ("melody", "pad", "bass", "pulse", "drums", "texture")  # as a state's `layers` names them
SCATTERED = 4  # bars to a phrase where the line has none
START = 10.0  # when the phrase begins, s: what comes just before it has a time too
MELT = 0.5  # an atmosphere's fade into the next phrase's, s
# A bar of the free line, by its place in the line's form (ambient/melody.py, FORMS)
FORM = {"a": "idea", "a2": "variation", "a3": "variation", "b": "contrast", "b2": "contrast", "c": "fragment", "cad": "cadence"}
VOICES = {v["instrument"]: {"name": name, **v} for name, v in voices().items()}  # an instrument -> what it is as a single note
VOICES[instr("melody", "Acid")] = {**VOICES[instr("bass", "Acid")], "kind": "struck"}  # the melody's 303 is the bass's, there
# How much louder each part's voices are in the synth, at its usual volume, than the same notes alone at the level it sends, dB
# (tools/level_parts.py)
BALANCE = json.loads((Path(__file__).parent / "balance.json").read_text(encoding="utf-8"))


def phrase(state: dict, seed: str, index: int, parts, recordings: bool = True) -> dict:
    """The phrase `index` of what the state plays with a seed: its notes, in the parts asked for, and what it is. Over a
    tune a phrase is one of the tune's; else one of the line's own or, where the line has none, four bars."""
    with recorded(samples.SAMPLES if recordings else ()):
        t, again, j, bars = tunes.playing(state), None, None, None
        if t is not None:
            again, j = divmod(index, len(t.melody.phrases()))
            b0, b1 = t.melody.phrases()[j]
            band, bars = Band(state, f"{seed} {again}", again * t.melody.bars // t.k), b1 - b0
            band.pass_by(b0 // t.k)
        else:
            band = Band(state, seed)
            if state["melody"]["style"] == "Scattered":
                bars = SCATTERED
                band.pass_by(bars * index)
            else:
                for _ in range(index):
                    band.pass_by(1)  # the line begins a phrase, and knows where it ends
                    band.pass_by(band.melodist.phrase["end"] - band.bar - 1)
        return {"index": index, "pass": again, "phrase": j, **band.play(f"{seed} {index}", bars, parts, t, again, j)}


def finished(e: dict, seconds: float) -> dict:
    """A note as it is given: a chord held past the phrase's end is let go there. Its numbers are the same in any browser."""
    if "release" in e and e["start"] + e["duration"] - e["release"] > seconds:
        hold = seconds - e["start"]
        attack, release = min(e["attack"], max(0.03, 0.35 * hold)), min(e["release"], max(0.3, 0.5 * hold))
        e |= {"duration": hold + release, "attack": attack, "release": release}
    return {k: round(max(0.0, v), 6) if isinstance(v, float) else v for k, v in e.items()}


@contextlib.contextmanager
def recorded(names):
    """As if these recordings were in, and no others: their voices are played as the synth plays them then."""
    was = set(samples.LOADED)
    samples.LOADED.clear()
    samples.LOADED.update(names)
    try:
        yield
    finally:
        samples.LOADED.clear()
        samples.LOADED.update(was)


class Band(Conductor):
    bands = False
    def __init__(self, state: dict, seed: str, bar: int = 0):
        """`bar`: where it begins, for a loop: at the top of one time through."""
        self.dice = {part: random.Random(f"{part} {seed}") for part in (*PARTS, "acid")}
        self.playing, self.part, self.midi, self.item = False, "pad", None, None
        self.tune, self.first = None, 0
        self.score: list[dict] = []
        self.strings: dict[int, dict] = {}  # the dobro's: the note that each holds
        self.symbols: dict[tuple, str] = {}
        starts, self.loop = timeline(state["harmony"])  # where a loop's chords begin in it, and its length, in sixteenths
        self.starts, self.known = {at for at, _ in starts}, {}
        engine = Engine()
        engine.note = self.write
        super().__init__(engine, self.dice["pad"], random.Random(f"line {seed}"))
        harmony = self.harmonist
        harmony.rng, following = random.Random(f"harmony {seed}"), harmony.next
        harmony.next = lambda s, slot, root, wish, _: following(s, slot, root, wish, harmony.rng.random())
        self.apply(state)
        self.bar, self.steps = bar - 1, bar * self.steps_in_bar()

    # Whose turn it is to play. Until the phrase begins only the harmony, the free line and the bass's plans go on.

    def turn_of(self, part: str) -> bool:
        self.part, self.rng, self.midi, self.item = part, self.dice[part], None, None
        return self.playing

    def chord(self, t, k):
        self.turn_of("pad")
        super().chord(t, k)

    def acid_line(self, pcs):
        chords, self.rng = self.rng, self.dice["acid"]  # drawn with every chord, whatever the bass plays
        line = super().acid_line(pcs)
        self.rng = chords
        return line

    def plan_bass(self, k0):
        self.turn_of("bass")
        super().plan_bass(k0)

    def plan_break(self):
        if self.tune is not None:  # also plan a bar in which the requested phrase begins halfway through
            super().plan_break()

    def drums(self, t, k):
        if self.turn_of("drums"):
            super().drums(t, k)

    def bass_line(self, t, k):
        if self.turn_of("bass"):
            super().bass_line(t, k)

    def chords(self, t, k, new_chord):
        if self.turn_of("pad"):
            super().chords(t, k, new_chord)

    def pulse(self, t, tp, k):
        if self.turn_of("pulse"):
            super().pulse(t, tp, k)

    def shaped_melody(self, t):
        if self.turn_of("melody"):
            line = self.breaker or self.melodist
            for self.item in line.at(self.steps):  # one by one, each known while it is played
                line.plan[self.steps] = [self.item]
                super().shaped_melody(t)

    def melody(self, t):
        if self.turn_of("melody"):
            super().melody(t)

    def hz(self, midi, over=None):
        self.midi = midi  # the note about to be sent
        return super().hz(midi, over)

    # A loop's chords, as the conductor finds them but sooner: it asks again and again on the way

    def chord_due(self, k):
        if self.state["harmony"]["style"] != "Loop":
            return super().chord_due(k)
        return self.loop_step(k) % self.loop in self.starts

    def chord_in_bar(self, onset):
        if self.state["harmony"]["style"] != "Loop" or onset == 0:
            return super().chord_in_bar(onset)
        at = self.loop_step(onset) % self.loop
        if at not in self.known:
            self.known[at] = super().chord_in_bar(onset)
        return self.known[at]

    def emit(self, t, kind, **data):
        pass  # no page shows it

    def show_chord(self, t, hold, bass):
        pass

    # Bars

    def pass_by(self, bars: int) -> None:
        """These bars go by in silence: their chords, and what is planned on them."""
        n = self.steps_in_bar()
        for i in range(bars):
            for k in range(n):
                if k and not self.chord_due(k):
                    self.steps += 1
                else:
                    self.do_step(START + ((i - bars) * n + k) * self.step_s(), k)
            self.melodist.plan.clear()

    def play(self, own: str, bars: int | None, parts, tune: tunes.Tune | None, again: int | None, j: int | None) -> dict:
        """The written bars that come next (None: as many as the line's own phrase has). `own`: the seed of the phrase's own dice.
        `again`, `j`: which time through the tune, and which of its phrases."""
        self.tune, n = tune, self.steps_in_bar()
        per = n // tune.k if tune else n
        into = tune.melody.phrases()[j][0] * per % n if tune else 0
        self.first = self.steps + into
        self.dice |= {part: random.Random(f"{part} {own}") for part in ("melody", "pad", "pulse", "drums")}
        self.hand = random.Random(f"hand {own}")
        self.next_melody = START + self.dice["melody"].expovariate(1 / melody_gap(self.state["shape"]["notes"]))
        departure = None
        if self.breaker is not None:
            self.breaker.alone(again, j, f"tune {own}")
            departure = round(self.breaker.departure(again, j), 4)
        # In two, the backing bar can start a written bar before the phrase. Plan it in silence up to the phrase.
        for k in range(into):
            self.do_step(START + (k - into) * self.step_s(), k)
        self.playing = True
        if self.pcs is not None:  # a chord that goes on is struck again: a phrase is whole by itself
            here = self.bar
            if not into:
                self.bar += 1
            self.change_now = self.retune = not self.chord_due(into)
            self.bar = here
        first, step = self.bar + 1, 0
        while bars is None or step < bars * per:
            self.do_step(START + step * self.step_s(), (into + step) % n)
            step += 1
            if bars is None:
                bars = self.melodist.phrase["end"] - first
        seconds, texture = bars * per * self.step_s(), self.voice("texture")
        if texture != OFF:
            self.turn_of("texture")
            self.steps = self.first
            self.note("texture", next(v for v in VOICES.values() if v["name"] == texture), START, seconds + MELT, 1.0,
                      attack=MELT, release=MELT)
        # a grace note before the phrase's first would be in the phrase before
        events = [finished(e, seconds) for e in self.score if e["why"]["part"] in parts and e["start"] > -1e-9 and e["gain"] > 0]
        return {"bars": bars, "beats": bars * self.metre(), "duration": round(seconds, 6), "departure": departure,
                "events": sorted(events, key=lambda e: e["start"])}

    # What is sent

    def write(self, at: float, instrument: float, length: float, *p: float) -> None:
        if not self.playing:
            return
        number, string = int(abs(instrument)), round(abs(instrument) % 1 * 10)
        if number >= samples.STRUNG:
            self.on_string(string, VOICES[number - samples.STRUNG + samples.STRUCK], at, None if instrument < 0 else p)
            return
        v = VOICES[number]
        if v["kind"] == "drum":  # level, decay, Hz
            self.note("drums", v, at, p[1] + 0.01 if p[1] else length, p[0], p[2])
        elif v["kind"] in ("held", "bass"):  # Hz, level, attack, release
            self.note("bass" if v["kind"] == "bass" else self.part, v, at, length, p[1], p[0], attack=p[2], release=p[3])
        else:  # Hz, level; a stab, its fall
            self.note(self.part, v, at, p[3] + 0.02 if v["kind"] == "stab" else length, p[1], p[0])

    def on_string(self, string: int, v: dict, at: float, p) -> None:
        """The dobro's strings (None: a string is stopped). A note rings until its string is picked again, or for RING_S.
        One slid to or hammered is a note of its own from when it arrives; one slid into has a grace note."""
        tied = p is not None and not p[3] and p[4] > 0
        at += p[4] if tied else 0
        held = self.strings.pop(string, None)
        if held is not None:
            held["duration"] = min(held["duration"], max(0.01, at - START - held["start"] + 0.04))
        if p is None:
            return
        note, bend = self.midi, int(p[3])
        if bend:
            self.note("melody", v, at - GRACE_S, GRACE_S * 1.2, 0.6 * p[1], self.hz(note - bend))
            self.midi = note
        self.strings[string] = self.note("melody", v, at, samples.RING_S, p[1], p[0])

    def note(self, part: str, v: dict, at: float, length: float, level: float, hz: float = 0, **own) -> dict:
        shape, name, why = self.state["shape"], v["name"], self.why(part)
        # its seed is its place's: two versions of a phrase have the same sound where they have the same note
        place = f"{self.first} {part} {name} {why['beat']} {why.get('midi')}"
        self.score.append({
            "voice": name, **({"frequency": hz} if hz else {}), "start": at - START, "duration": length,
            "gain": level * self.state["layers"][part]["level"] * 10 ** (BALANCE[part][name] / 20), "pan": 0, **own,
            "brightness": shape["bright"], "motion": shape["motion"], "seed": 1 + zlib.crc32(place.encode()) % 10 ** 9, "why": why})
        return self.score[-1]

    def why(self, part: str) -> dict:
        """What a note is for: its part, its place in beats (from the tune's first, or the phrase's), and what put it there."""
        item, k = self.item, self.tune.k if self.tune else 1
        step = self.steps % (self.tune.melody.beats * 4 // k) if self.tune else self.steps - self.first
        out = {"part": part, "beat": round((step + (item[3] if item else 0)) * k / 4, 4)}
        if self.midi is not None:
            out |= {"midi": self.midi, "chord": self.symbol()}
        if part != "melody":
            return out
        if item is None:  # Scattered
            return {**out, "by": "free", "how": "pick"}
        # the break's notes say how they are played (slide-in:2), and which note they are
        how, own = item[4].split(":")[0] if len(item) > 4 else "pick", item[5] if len(item) > 5 else None
        out |= {"beats": round(item[1] * k / 4, 4), "by": own.by if own else "free",
                "how": "grace" if self.midi != item[0] else how}
        if own is None:
            line = self.melodist.phrase
            out["form"] = FORM[line["form"][self.bar - line["start"]]]
        return out

    def symbol(self) -> str:
        bass = self.slash_bass(self.slot)
        key = (tuple(self.pcs), bass)
        if key not in self.symbols:
            self.symbols[key] = music.chord_symbol(self.pcs, music.spell(self.state["key"], self.slots()), bass)
        return self.symbols[key]
