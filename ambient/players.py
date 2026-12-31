"""The band in a performance that others are compared with (ambient/perform.py).

It plays by the rules that it has in the synth (ambient/conductor.py, ambient/breaks.py), but for three things. What it plays
is laid out beforehand, from the first beat to the last: a composition (ambient/form.py). Each decision has dice of its own,
known by its name (ambient/dice.py). And what it plays is written down, not sent to Csound: every note with its name, what it
is for, and how it is to sound (ambient/sounding.py).
"""

from bisect import bisect_right
from functools import cached_property

from . import breaks, form, music, samples
from .breaks import EPS, Note
from .conductor import ATTACK, CHICK_S, GUITARS, MELODY_RING, SLIDE, SLIDE_IN, Conductor, melody_gap
from .dice import Decided, Decisions
from .engine import Engine
from .harmony import chord_scale, timeline
from .patterns import BASS_SHORT
from .samples import RING_S
from .score import BALANCE, FORM, MELT, START, VOICES
from .sounds import OFF, instr
from .strings import HAMMER_MAX

DRUMS = {61: "kick", 91: "kick", 62: "snare", 92: "snare", 63: "clap", 64: "hat", 94: "hat", 66: "rim", 96: "rim", 93: "roll", 95: "block", 97: "cymbal"}
TICK = 1e-7


def strings_of(voice: str) -> tuple[int, ...] | None:
    """The open strings of a melody's voice that is played by string, the highest first: in a performance also where its
    recording is not used."""
    recording = samples.VOICES.get(("melody", voice))
    return recording and samples.SAMPLES[recording[0]].strings


class Players(Conductor):
    bands = False
    def __init__(self, composition: dict, state: dict, dice: Decisions):
        c = self.composition = composition
        self.dice, self.notes = dice, []
        self.k = 2 if c["in_two"] else 1  # the tune's bars to one of the synth's
        self.per = 4 // self.k  # sixteenths to a beat
        self.part, self.midi, self.item, self.late, self.nth, self.k_now = "pad", None, None, 0.0, 0, 0
        self.holding = False  # what is being played is held as long as the chord
        self.now_made: dict[str, Decided] = {}  # a kind of decision -> the last one of it
        self.lay_out()
        engine = Engine()
        engine.note = self.write
        super().__init__(engine)
        self.harmonist = Chart(self.chords_there, music.KEYS.index(c["key"]))
        own = c["melody"] is None and state["melody"]["style"] != "Scattered"
        self.melodist = form.Free(dice, lambda bar: self.place(self.tops[bar]), self.laid() if own else None)
        self.apply(state)

    def lay_out(self) -> None:
        """The grid: each sixteenth's place in a bar of the synth's (None: held), where those bars begin, and the chords. After a
        jump in the tune a bar begins there, wherever in it that is. On the beats of a pickup into the first bar the melody is
        alone."""
        c, bars, last = self.composition, form.Bars(self.composition), None
        self.alone = {i for b in c["bars"] if "from" in b for i in range(round(b["beat"]), round(b["beat"] + b["beats"]))}
        self.grid: list[int | None] = []
        self.tops: list[int] = []
        for i, beat in enumerate(c["beats"]):
            b = form.source(beat)
            if b is None:
                self.grid += [None] * self.per
                continue
            at = bars.in_band(b)
            if last is None or at == 0 or b != last + 1:
                self.tops.append(i * self.per)
            self.grid += [at * self.per + s for s in range(self.per)]
            last = b
        self.chords_there = form.chords_of(c)
        self.starts = [round(x["beat"] * self.per) for x in c["chords"]] + [len(self.grid)]

    def laid(self) -> dict[int, dict]:
        """A line of its own: the bar that each of its phrases starts in, and what the phrase is."""
        c, out = self.composition, {}
        for p in c["phrases"]:
            bars = [a for a, s in enumerate(self.tops) if p["beat"] - EPS <= s / self.per < p["beat"] + p["beats"] - EPS]
            if bars:
                out[bars[0]] = {"kind": p.get("kind"), "form": [
                    next((b["form"] for b in reversed(c["bars"]) if b["beat"] <= self.tops[a] / self.per + EPS), "a") for a in bars]}
        return out

    def play(self) -> list[dict]:
        """The whole of it: its notes, in order."""
        self.next_melody = START + self.dice.dice("melody:gap", self.composition["beats"][0]).expovariate(
            1 / melody_gap(self.state["shape"]["notes"]))
        for step, k in enumerate(self.grid):
            if k is None:
                self.steps += 1
                continue
            self.k_now = self.melodist.into = k
            self.do_step(START + step * self.step_s(), k)
        texture = self.voice("texture")
        if texture != OFF:
            self.steps, self.midi = 0, None
            v = next(v for v in VOICES.values() if v["name"] == texture)
            self.note("texture", v, "texture:0", 0, len(self.composition["beats"]), 1.0,
                      {"share": 1, "tail": MELT, "attack": MELT, "release": MELT})
        return sorted(self.notes, key=lambda n: n["beat"])

    # Where it is

    def place(self, step: float) -> str:
        return form.place(self.composition["beats"], step / self.per)

    def slot_at(self, step: float) -> int:
        """Which chord is there."""
        return min(bisect_right(self.starts, step), len(self.chords_there)) - 1

    def begins(self, k):
        return self.bar + 1 < len(self.tops) and self.tops[self.bar + 1] == self.steps

    def chart_bar(self):
        h = self.state["harmony"]
        if h["style"] != "Loop":
            return None
        c, n = self.composition, self.steps_in_bar()
        whole = c["once"] * self.per if "once" in c else timeline(h)[1]
        at = form.source(c["beats"][self.tops[max(0, self.bar)] // self.per])
        return None if whole % n or "lines" in c else (at * self.per // n % (whole // n), whole // n)

    def step_s(self):
        c = self.composition
        return 60 / c["tempo"] / self.per if "once" in c else super().step_s()

    def compass(self, wide=0.5):
        return self.composition.get("compass") or super().compass(wide)

    def chord_due(self, k):
        comes_in = (self.steps - 1) // self.per in self.alone and not self.waits()
        return self.slot_at(self.steps) != self.slot or comes_in

    def chord_span(self, t, k):
        slot = self.slot_at(self.steps)
        return slot, t + (self.chord_end_step(slot) - self.steps) * self.step_s()

    def slash_bass(self, slot):
        if 0 <= slot < len(self.chords_there):
            return self.chords_there[slot].get("bass")
        return None

    def chord_end_step(self, slot: int) -> int:
        return self.starts[slot + 1] if slot + 1 < len(self.starts) else len(self.grid)

    def chord_in_bar(self, onset):
        top = self.tops[self.bar]
        at = top + onset - self.grid[top]
        if at < 0 or 0 <= onset and at <= top or onset < 0 and self.state["harmony"]["style"] != "Loop":
            return self.pcs or []
        return self.chords_there[self.slot_at(at)]["pitches"]

    def bar_ahead(self):
        nxt = self.tops[self.bar + 1] if self.bar + 1 < len(self.tops) else len(self.grid)
        new, wanders = self.slot_at(self.tops[self.bar]) != self.slot_at(nxt), self.state["harmony"]["style"] == "Wander"
        return new, None if wanders else self.chords_there[self.slot_at(nxt)]["pitches"][0] % 12

    def root_due(self, k0):
        return self.steps in self.starts or k0 > 0

    # Whose dice

    def throw(self, what, k=None, rng=None):
        at = self.steps if k is None else self.steps + k - self.k_now
        place, first = self.place(at), self.steps - self.k_now
        name = f"{self.part}:{place}:{what}"
        if (what == "stabs" and self.pattern("chords") != "Stabs" or what == "acid" and self.pattern("bass") != "Acid line"
                or self.part != "melody" and self.waits()):
            return Decided({}, self.dice.dice(name, place))  # no one plays by it
        made = self.dice.throw(name, self.part, what, round(at / self.per, 6), place)
        made.name_of = lambda step, part=self.part: f"{part}:{self.place(first + step)}"
        self.now_made[what] = made
        return made

    def luck(self, what, which=""):
        place = self.place(self.steps)
        return self.dice.dice(f"{self.part}:{place}:{which}:{what}", place)

    def waits(self) -> bool:
        """Whether the band still waits for the first bar, and the melody is alone."""
        return self.steps // self.per in self.alone

    # Whose turn it is

    def turn_of(self, part: str, late: float = 0.0) -> None:
        self.part, self.late, self.midi, self.item, self.nth = part, late, None, None, 0

    def chord(self, t, k):
        self.turn_of("pad")
        self.holding = True
        super().chord(t, k)
        self.holding = False
        if self.waits():  # the first bar is this chord's first, for the bass
            self.root_bar = self.bar + 1

    def acid_line(self, pcs):
        self.part = "bass"
        line = super().acid_line(pcs)
        self.part = "pad"
        return line

    def plan_bass(self, k0):
        if not self.waits():
            self.turn_of("bass")
            super().plan_bass(k0)

    def drums(self, t, k):
        if not self.waits():
            self.turn_of("drums", self.swung(k))
            super().drums(t, k)

    def bass_line(self, t, k):
        if not self.waits():
            self.turn_of("bass", self.swung(k))
            super().bass_line(t, k)

    def chords(self, t, k, new_chord):
        if not self.waits():
            self.turn_of("pad", 0 if self.pattern("chords") == "Irish strum" else self.swung(k))
            super().chords(t, k, new_chord)

    def pulse(self, t, tp, k):
        if self.waits():
            return
        pattern = self.pattern("pulse")
        self.turn_of("pulse", 0.0 if pattern == "Heartbeat" else self.swung(k))
        if pattern.startswith("Arp"):  # where it is in its figure: by the beat, whichever of its notes were played
            b = form.source(self.composition["beats"][self.steps // self.per])
            self.arp_i = (b * self.per + self.steps % self.per) // (2 if pattern == "Arp" else 1)
        super().pulse(t, tp, k)

    def shaped_melody(self, t):
        self.turn_of("melody", self.swung(self.k_now))
        line = self.breaker or self.melodist
        for self.item in line.at(self.steps):  # one by one, each known while it is played
            line.plan[self.steps] = [self.item]
            super().shaped_melody(t)

    def melody(self, t):
        self.turn_of("melody", self.swung(self.k_now))
        super().melody(t)

    def emit(self, t, kind, **data):
        pass  # no page shows it

    def show_chord(self, t, hold, bass):
        pass

    # The line over a tune

    def sync_break(self):
        tune = self.composition["melody"] is not None and self.state["melody"]["style"] == "Tune"
        self.breaker = Line(self) if tune else None

    def plan_break(self):
        end = self.tops[self.bar + 1] if self.bar + 1 < len(self.tops) else len(self.grid)
        free, self.melodist.plan = {st: notes for st, notes in self.melodist.plan.items() if self.steps <= st < end}, {}
        self.breaker.plan_bar(0, self.bar, self.steps, free)

    # What is played, written down

    def hz(self, midi, over=None):
        self.midi = midi  # the note about to be sent
        return super().hz(midi, over)

    def write(self, at: float, instrument: float, length: float, *p: float) -> None:
        v, part = VOICES[int(instrument)], self.part
        late, by = at - (START + self.steps * self.step_s() + self.late), None
        pattern = self.pattern({"pad": "chords"}.get(part, part)) if part != "melody" else None
        beat, beats, place, more = self.steps / self.per, self.written / self.per, self.place(self.steps), {}
        if v["kind"] == "drum":  # level, decay, Hz
            drum = DRUMS[v["instrument"]]
            if pattern == "Trap rolls" and drum == "hat" and late > TICK:
                # A second hat inside this sixteenth needs its own beat and name.
                beat += late / self.step_s() / self.per
                place = self.place(beat * self.per)
            name = f"drums:{place}:{'ohat' if drum == 'hat' and p[1] > 0.2 else drum}"
            ghost = self.dice.made.get(f"drums:{place}:ghost")
            if drum == "hat" and ghost and ghost.record["outcome"]:
                by = "ghost"
                ghost.notes.append(name)
            self.note(part, v, name, beat, 1 / self.per, p[0], {"least": p[1] + 0.01 if p[1] else length}, p[2], by=by or pattern)
            return
        if self.holding:
            chord = self.chords_there[self.slot]
            part, whose = "bass" if v["kind"] == "bass" else "pad", chord["id"].split(":", 1)[1]
            name = f"{part}:{whose}" + ("" if part == "bass" else f":{self.nth}")
            self.nth += part == "pad"
            self.note(part, v, name, beat, (self.chord_end_step(self.slot) - self.steps) / self.per, p[1],
                      {"swell": ATTACK.get(self.voice("pad"), 1)}, p[0], {"spread": late} if late > TICK else {}, by="Held")
            return
        if part == "melody":
            if self.item is None:
                self.sung(v, p[0], p[1], {"share": 1})
            elif self.midi == self.item[0]:  # the grace note of a slide into it: ambient/sounding.py plays that
                ring = MELODY_RING.get(self.voice("melody"))
                self.sung(v, p[0], p[1], {"share": 0.95, "least": ring} if ring else {"share": 0.95, "least": 0.06, "alone": True})
            return
        if part == "bass":
            name = f"bass:{place}"
            sounds = {"share": BASS_SHORT.get(pattern, 0.92), "tail": 0.05, "attack": p[2], "release": p[3], "alone": True}
            made = self.now_made.get("walk-up")
            by = "walk-up" if made and name in made.notes else None
            if pattern == "Acid line":
                self.now_made["acid"].notes.append(name)
        elif part == "pad":
            name = f"pad:{place}:{self.nth}"
            self.nth += 1
            shape = self.voice("pad") in GUITARS and self.guitar_chord()
            if v["kind"] == "held":
                sounds = {"share": 0.9, "tail": 0.08, "attack": p[2], "release": p[3]}
            elif v["kind"] == "stab":
                sounds = {"share": 0.45, "tail": 0.02}
            elif shape and (pattern in ("Offbeat", "Stabs", "Chop") or pattern != "Strum" and abs(length - 0.9 * CHICK_S) < TICK):
                beats, sounds = min(beats, 1.5 / self.per), {"least": length}  # damped
            else:
                sounds = {"share": 0.9, "least": 0.1 if shape else 0.25}
            if pattern in ("Comp", "Stabs"):
                self.now_made[pattern.lower()].notes.append(name)
            if pattern == "Irish strum":
                sounds["straight"] = True  # the brush already includes the right hand's lilt
            more = {"timing": {"strum": late}} if late > TICK else {}
        else:
            sounds = {"Heartbeat": {"least": 0.5, "straight": True}, "Glints": {"least": 0.4}}.get(pattern) or (
                {"share": 1.5, "least": 0.15} if pattern.startswith("Arp") else {"share": 3, "least": 0.2})
            if pattern == "Heartbeat":
                beat, beats = beat + late / self.step_s() / self.per, 1 / self.per
                place = self.place(beat * self.per)
            name, made = f"pulse:{place}", self.dice.made.get(f"pulse:{place}:{'glint' if pattern == 'Glints' else 'play'}")
            if made:
                made.notes.append(name)
        self.note(part, v, name, beat, beats, p[1], sounds, p[0], by=by or pattern, **more)

    def strung(self, voice):
        return strings_of(voice) and (instr("melody", voice), strings_of(voice))

    def play_strung(self, at, note, length_s, amp, how=None):
        """On a string: which one, and what it can do, is seen to when it is sounded (ambient/sounding.py)."""
        self.sung(VOICES[self.strung(self.voice("melody"))[0]], self.hz(note), amp, {"ring": RING_S}, how, length_s)

    def sung(self, v: dict, hz: float, level: float, sounds: dict, how: str | None = None, length_s: float = 0) -> None:
        """A note of the melody's."""
        item, off = self.item, self.item[3] if self.item else 0.0
        own, beat = item[5] if item and len(item) > 5 else None, (self.steps + off) / self.per
        name = own.id if own else f"melody:{self.place(self.steps + off)}"
        how = (item[4] if item and len(item) > 4 else None) or how or (self.habit(name, beat, length_s) if "ring" in sounds else "pick")
        how, _, bend = how.partition(":")
        more = {"by": own.by if own else "free"}
        if self.jig and self.breaker is not None:
            sounds["jig"] = True
        if more["by"] == "free":
            line = self.melodist.phrase
            if line and item and 0 <= self.bar - line["start"] < len(line["form"]):
                more["form"] = FORM[line["form"][self.bar - line["start"]]]
            if item is None:
                self.now_made["pitch"].notes.append(name)
            made = self.dice.made.get(name.rpartition(":")[0]) if own else None
            if made:
                made.notes.append(name)
        self.note("melody", v, name, beat, self.written / self.per, level, sounds, hz, how=how, **({"bend": int(bend)} if bend else {}), **more)

    def habit(self, name: str, beat: float, length_s: float) -> str:
        """The hand's own way with a note of the free line on a string: now and then slid to from the one before, or into from
        below."""
        before = next((n for n in reversed(self.notes) if n["part"] == "melody"), None)
        place = self.place(beat * self.per)
        if before and 0 < abs(self.midi - before["midi"]) <= HAMMER_MAX and (beat - before["beat"]) * self.per * self.step_s() < RING_S - 0.2:
            throw = self.dice.throw(f"{name}:slide", "melody", "slide", round(beat, 6), place)
            if throw.chance(SLIDE):
                throw.settle(True, name)
                return "slide"
        if length_s >= 0.2:
            throw = self.dice.throw(f"{name}:slide-in", "melody", "slide-in", round(beat, 6), place)
            if throw.chance(SLIDE_IN) and (bend := throw.pick([1, 2])):
                throw.settle(bend, name)
                return f"slide-in:{bend}"
        return "pick"

    def note(self, part: str, v: dict, name: str, beat: float, beats: float, level: float, sounds: dict, hz=None, timing=None, **more) -> None:
        gain = level * self.state["layers"][part]["level"] * 10 ** (BALANCE[part][v["name"]] / 20)
        if gain > 0 and (part in ("melody", "texture") or not self.waits()):
            pitched = {"midi": self.midi} if self.midi is not None else {}
            self.notes.append({
                "id": name, "part": part, "voice": v["name"], "beat": round(beat, 6), "beats": round(beats, 6), **pitched,
                **({"frequency": round(hz, 6)} if hz else {}), **more, **({"chord": self.chords_there[self.slot]["id"]} if pitched else {}),
                "gain": round(gain, 6), "timing": {k: round(x, 6) for k, x in (timing or {}).items()}, "sounds": sounds})


class Chart:
    """The harmony, as it is laid out."""

    def __init__(self, chords: list[dict], key: int):
        self.chords, self.key = chords, key

    def reset(self):
        pass

    def next(self, s, slot, last_root, wish, u):
        c = self.chords[slot]
        return (c["pitches"][0] - self.key) % 12, list(c["pitches"]), c["voices"]


class Written(breaks.Tune):
    """The tune as it is laid out: its bars and phrases where they are, crooked or not."""

    def __init__(self, c: dict):
        super().__init__(music.KEYS.index(c["key"]), 0, c["metre"], (), [
            Note(n["beat"], n["beats"], n["midi"], n["how"], n.get("bend", 0), "tune", n["id"]) for n in c["melody"]])
        self.c, self.places, self.lies = c, [form.source(b) for b in c["beats"]], form.Bars(c)

    @cached_property
    def melody(self):
        return [n for n in self.notes if n.how != "double"]

    def range(self):
        return tuple(self.c["range"])

    def phrases(self):
        return self.c["phrases"]

    def span(self, j):
        p = self.c["phrases"][j]
        return p["beat"], p["beat"] + p["beats"]

    def place(self, t):
        i = min(len(self.places) - 1, max(0, int(t + EPS)))
        at = i
        while self.places[at] is None and at:  # held: as much further on in the bar
            at -= 1
        return (self.lies.place(self.places[at] or 0) + t - at) % self.bar

    def downbeat(self, j):
        t0 = self.span(j)[0]
        return next((b["beat"] + b["beats"] for b in self.c["bars"] if "from" in b and b["beat"] == t0), t0)

    def phrase_of(self, t):
        return next((j for j in reversed(range(len(self.c["phrases"]))) if self.span(j)[0] <= t + EPS), 0)

    def arrival(self, j):
        (t0, t1), name = self.span(j), self.c["phrases"][j]["arrival"]
        last = [n for n in self.between(t0, t1) if n.id == name] or self.between(max(t0, t1 - self.bar), t1) or self.between(t0, t1)[-1:]
        return max(reversed(last), key=lambda n: n.dur, default=None)

    def repeats(self, j):
        return next((i for i, p in enumerate(self.c["phrases"][:j]) if p["id"] == self.c["phrases"][j]["repeats"]), None)


class Line(breaks.Break):
    """The improviser, with dice of its own for every decision about every note."""

    own = True

    def __init__(self, band: Players):
        s, c = band.state, band.composition
        self.band, slots, home = band, band.slots(), music.KEYS.index(s["key"])
        chords = [tuple(band.chords_there[band.slot_at(i * band.per)]["pitches"]) for i in range(len(c["beats"]) + 2 * c["metre"])]
        scales = [frozenset((home + x) % 12 for x in chord_scale(slots, [(p - home) % 12 for p in pcs])) for pcs in chords]
        super().__init__(Written(c), chords, scales, s["melody"]["pull"], "", band.k, form.idiom(c, band.voice("melody")),
                         breaks.density_of(s["melody"]["density"]))
        self.asked = {n["id"]: n["asked"] for n in c["melody"] if "asked" in n}  # what of a note no move may change
        self.still = False  # the density changes nothing: the phrase is as written

    def place(self, t: float) -> str:
        return form.place(self.band.composition["beats"], t)

    def throw(self, what, at, rng=None):
        beat = at.t if isinstance(at, Note) else at
        name = at.id if isinstance(at, Note) else f"melody:{self.place(beat)}"
        return self.band.dice.throw(f"{name}:{what}", "melody", what, round(beat, 6), self.place(beat))

    def luck(self, what, n, rng):
        return self.band.dice.dice(f"{n.id}:{what}", self.place(n.t)).random()

    def in_any_order(self, some, line, rng):
        some.sort(key=lambda i: self.luck("order", line[i], rng))

    def told(self, n, what):
        return what in self.asked.get(n.id, ())

    def free_name(self, t0, i):
        return f"melody:{self.place(t0)}:free:{i}"

    def bar_span(self, a):
        tops = self.band.tops
        return tops[a] / self.band.per, (tops[a + 1] if a + 1 < len(tops) else len(self.band.grid)) / self.band.per

    def _bar_of(self, t):
        return max(0, bisect_right(self.band.tops, (t + EPS) * self.band.per) - 1)

    def _next_tune_note(self, t):
        return next((n.midi for n in self.tune.melody if n.t >= t - EPS), self.band.composition["after"]["midi"])

    def departure(self, pass_i, j):
        return super().departure(self.tune.c["phrases"][j]["time"] - 1, j)

    # The density: at fidelity 1 it changes nothing. Where all but what is asked about is firm it takes away the notes that it
    # took away before, and no others, however many there are

    def target(self, own, have):
        return have if self.still else super().target(own, have)

    def phrase(self, pass_i, j):
        if (pass_i, j) not in self.played:
            plan, d = self.varied(pass_i, j), self.departure(pass_i, j)
            self.still = d <= EPS
            if d < 1 - EPS and any(isinstance(n, Note) for n in plan):
                plan = self._dense(plan, pass_i, j)
            self.still = False
            self.played[(pass_i, j)] = plan
        return self.played[(pass_i, j)]

    def as_before(self, line, throw):
        """Which of these notes are kept, if that is as it was. None: it is asked about."""
        dice, name = self.band.dice, throw.record["id"]
        return None if dice.open(name) else [i for i, n in enumerate(line) if n.id not in dice.gone.get(name, ())]

    def _held_to(self, mel, want, j, walls, doubled, rng, throw):
        keep, t1 = self.as_before(mel, throw), self.tune.span(j)[1]
        if keep is None:
            line = super()._held_to(mel, want, j, walls, doubled, rng, throw)
            return mel if want < len(mel) <= len(line) else line  # with nothing left out it stays as it is
        if len(keep) < len(mel):
            return self._hold(mel, keep, max(n.end for n in mel), self._must(mel, j), rng, walls)
        dice = self.band.dice
        more = [i for i in self._fillable(mel, doubled) if dice.told.get(f"{mel[i].id}:more") or dice.asked == f"{mel[i].id}:more"]
        filled = {i: f for i in more if (f := self._more(mel, i, t1, rng))}
        return [x for i, n in enumerate(mel) for x in filled.get(i, [n])] if filled else mel

    def _thinned(self, line, want, rng, throw):
        keep = self.as_before(line, throw)
        return super()._thinned(line, want, rng, throw) if keep is None else keep

    def _vary(self, notes, j, d, *before):
        if not self.tune.between(*self.tune.span(j)):
            return notes
        known = set(self.band.dice.made)
        plan = super()._vary(notes, j, d, *before)
        if d > EPS:
            return plan
        # at fidelity 1 what no move is about stays as written, also a note that rings on under the next
        made = [x for name, x in self.band.dice.made.items() if name not in known and x.record["outcome"]]
        written, about = {n.id: n for n in notes}, {i for x in made for i in x.notes}
        return [written[x.id] if isinstance(x, Note) and x.id in written.keys() - about else x for x in plan] if made else notes
