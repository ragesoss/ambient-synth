"""The conductor: turns the settings into notes, a second ahead, on a grid.

Time runs on a grid of sixteenth notes at the tempo, 16 to a bar of four beats, 12 to one of three. tick()
is called a few times a second; it plays every step that starts within
LOOKAHEAD seconds of the engine's clock, so the engine places each note
exactly. Chords change on the first beat of a bar. apply() pushes the
settings to the engine's channels, which glide.

Each part in time has a voice (state["layers"]) and a pattern
(state["beat"]): the patterns' notes are in ambient/patterns.py, the voices' sounds in the
orchestra.
"""

import math
import random
from collections import Counter, deque
from contextlib import nullcontext
from dataclasses import dataclass

from . import acid, ambient, bossa, breaks, dance, dub, electronic, genres, gypsy, irish, mathrock, music, neworleans, samples, tango, technopunk, tunes
from .dice import Throw
from .evolution_timing import musical
from .harmony import (Harmonist, at_step, bar_steps, chord_bars, chord_scale, item_slot, item_tones, loop_bass, loop_chord, numeral as
                      degree_numeral, played, restarts, timeline)
from .melody import Melodist
from .patterns import (BASS_LINES, BASS_SHORT, CHORD_HITS, CHORD_LEN, COMPS, DRUMS, PICKED, ROLLS, STABS, STRUM,
                       hits)
from .sounds import HELD, LAYERS, LEVEL, OFF, gain, instr, kind, phrase_trim, trim
from .strings import Hand

LOOKAHEAD = 1.0
# how many swing delays late each sixteenth of a beat comes: in four the off sixteenths, in three the off eighths (and
# the sixteenths around them)
SWUNG = {4: (0, 1, 0, 1), 3: (0, 1, 2, 1), 5: (0, 1, 2, 1), 7: (0, 1, 2, 1)}

# Scattered melody: how long each voice's notes last, in seconds
MELODY_DUR = {"Bell": (4, 7), "Pluck": (2.5, 4), "Kalimba": (2, 3.5), "Flute": (1.2, 3.5), "Felt": (3, 5),
              "E. piano": (2, 4), "Vibes": (3, 5), "Strings": (1.5, 4), "Marimba": (1, 1.6), "Steel drum": (1.2, 2),
              "Harp": (2, 4), "Voice": (1.5, 3.5), "Organ lead": (1, 3), "Guitar": (1.5, 3),
              "Fiddle": (1, 3), "Mandolin": (0.8, 2), "Banjo": (0.6, 1.5), "Acoustic guitar": (1.5, 3),
              "Dobro": (1.5, 3.5), "Harmonica": (1, 3), "Nylon guitar": (1.5, 3),
              "Trumpet": (1, 3), "Clarinet": (1, 3), "Trombone": (1.2, 3.5), "Electric guitar": (1.5, 3.5)}
MELODY_STEPS = {"Lead": (2, 6), "Synth pluck": (2, 4), "Chip": (1, 4), "Brass": (2, 6), "Sync lead": (2, 6),
                "Saw stack": (2, 6), "Acid": (1, 4)}  # rhythmic voices: lengths in steps
# Shaped melody: struck and plucked voices ring at least this long, whatever the note's length
MELODY_RING = {"Bell": 2.5, "Pluck": 1.5, "Kalimba": 1.5, "Felt": 1.8, "E. piano": 1.6, "Vibes": 2.5,
               "Marimba": 1.0, "Steel drum": 1.4, "Harp": 2.0, "Guitar": 1.6, "Synth pluck": 0.5,
               "Mandolin": 0.6, "Banjo": 0.5, "Acoustic guitar": 1.2, "Dobro": 1.4, "Nylon guitar": 1.2, "Electric guitar": 1.4}

# A melody voice played by string (the dobro, ambient/samples.py): a note on the string just played,
# up to 4 semitones from it, slides there now and then instead of a new pick; a note an eighth or
# longer is now and then picked 1-2 semitones below and slid up. The slides take SLIDE_S a semitone
# (as a real player's do) and a slide between notes arrives on the beat.
SLIDE, SLIDE_IN, SLIDE_S = 0.3, 0.1, 0.08
# A note the Tune line (ambient/breaks.py) says how to play: slid from the string's note (SLIDE_S a semitone), hammered on
# or pulled off (sounded from it with no pick, HAMMER_S), slid into from below, or picked; no habits of the hand's. A struck
# voice takes a slide into a note as a grace note GRACE_S before it.
HAMMER_S, GRACE_S = 0.012, 0.06
# A string's note is held until the string is picked again, or until samples.RING_S, when its Csound note ends itself.
# A pick on the string stops that note first whenever it may still sound (up to RING_S and STOP_MARGIN_S over, the
# margin for a note that started late): Csound ties a note with the same p1 into one still held, so a pick 3.8-4.0 s
# after the string's last (past where a slide still starts from it, before the note ended) would be tied into the dying
# note, with no attack, and cut with it.
STOP_MARGIN_S = 0.5

# Guitar voices play their chords' patterns as guitar chords (music.guitar_shape): the bass on its
# own string, then the other strings strummed (STRUM_S apart, down low to high), damped short for a
# chick or a chop (CHICK_S)
GUITARS = {"Acoustic guitar", "Nylon guitar", "Electric guitar"}
STRUM_S, CHICK_S = 0.007, 0.16
STRUM_GAIN = 1.26  # +2 dB: damped short, the strings sound that much quieter

# Drum kits: part -> (instrument, level, length s, decay s, kick pitch Hz)
KITS = {
    "Electronic": {"kick": (61, 0.9, 0.6, 0.35, 50), "snare": (62, 0.6, 0.4, 0.18, 0), "clap": (63, 0.7, 0.35, 0, 0),
                   "hat": (64, 0.35, 0.12, 0.045, 0), "ohat": (64, 0.3, 0.5, 0.32, 0), "rim": (66, 0.4, 0.15, 0, 0)},
    "Acoustic": {"kick": (91, 0.9, 0.5, 0.28, 58), "snare": (92, 0.6, 0.45, 0.2, 0), "clap": (92, 0.5, 0.4, 0.15, 0),
                 "hat": (94, 0.3, 0.15, 0.05, 0), "ohat": (94, 0.28, 0.7, 0.45, 0), "rim": (96, 0.45, 0.15, 0, 0)},
}
KITS["Jazz kit"] = KITS["Acoustic"]  # until its recording is in

# What a drummer has besides, or had before there were hi-hats, whatever the kit is: as in KITS, and what the page shows it as
TRAPS = {"boom": (91, 0.9, 0.6, 0.42, 47, "kick"), "roll": (93, 0.5, 0.4, 0.3, 0, "snare"), "block": (95, 0.4, 0.15, 0, 880, "rim"),
         "ride": (97, 0.12, 0.8, 0.5, 0, "hat"), "choke": (97, 0.34, 0.16, 0, 0, "ohat"), "crash": (97, 0.34, 1.9, 1.3, 0, "ohat")}

ATTACK = {"Supersaw": 0.15}  # how fast a pad voice swells, against the usual

# The patterns of the genres' bands (ambient/genres.py): each plays a sixteenth, or plans the bass's bar
BAND_CHORDS = {"La pompe": gypsy.pompe, "Marcato": tango.marcato, "Skank": dub.skank, "Bossa nova": bossa.batida,
               "Acid techno": acid.drone, "Techno punk": technopunk.downstrokes, "New Orleans": neworleans.four_to_the_bar,
               "Math rock": mathrock.picking, "Ambient": ambient.bed, "Irish strum": irish.guitar}
BAND_BASS = {"Swing two": gypsy.swing_bass, "Marcato": tango.marcato_bass, "Riddim": dub.riddim_bass, "Bossa nova": bossa.surdo,
             "Acid techno": acid.line, "Techno punk": technopunk.roots, "New Orleans": neworleans.tuba,
             "Math rock": mathrock.riff, "Ambient": ambient.drone}
BAND_DRUMS = {"Riddim": dub.riddim, "Bossa nova": bossa.kit, "Acid techno": acid.machine, "Techno punk": technopunk.bash,
              "New Orleans": neworleans.kit, "Math rock": mathrock.kit}
BAND_CHORDS.update(dict.fromkeys(dance.PATTERNS, electronic.chords))
BAND_BASS.update(dict.fromkeys(dance.PATTERNS, electronic.bass))
BAND_DRUMS.update(dict.fromkeys(dance.PATTERNS, electronic.kit))


def lerp(a: float, b: float, x: float) -> float:
    return a + (b - a) * x


def clamp(x: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, x))


# What the controls mean musically. ambient/explain.py shows these.

def bpm(tempo: float) -> float:
    """The tempo: 50 to 150 BPM."""
    return 50 + 100 * tempo


def bar_seconds(tempo: float, beats: int = 4) -> float:
    return beats * 60 / bpm(tempo)


@dataclass
class TempoRamp:
    """BPM moves an equal amount per beat, even as the beats change length."""
    start: float
    target: float
    steps: int = 0  # measured after the band chooses the incoming chart speed
    done: int = 0

    def tempo(self):
        if not self.steps:
            return self.start
        if self.done >= self.steps:
            return self.target
        return lerp(self.start, self.target, self.done / self.steps)

    def seconds(self, steps):
        """Integrate 15 / BPM per sixteenth, including any hold past the end."""
        if not self.steps:
            return steps * 15 / bpm(self.start)
        moving = min(steps, self.steps - self.done)
        slope = (bpm(self.target) - bpm(self.start)) / self.steps
        now = bpm(self.tempo())
        elapsed = 15 * math.log1p(moving * slope / now) / slope if slope else moving * 15 / now
        return elapsed + (steps - moving) * 15 / bpm(self.target)


def melody_gap(notes: float) -> float:
    """The average time between melody notes: 12 s at 0, 0.6 s at 1."""
    return 12 * 0.05 ** notes


def swing_delay(swing: float, step_s: float) -> float:
    """How late the off sixteenths come: up to a third of a step (a triplet feel). In three it is the off eighths, twice
    as late."""
    return swing * step_s / 3


def center(height: float) -> float:
    """The MIDI note the chords are voiced around (within 10 semitones)."""
    return 50 + 18 * height


def melody_range(height: float, wide: float = 0.5) -> tuple[int, int]:
    """The melody's notes: 19 semitones above the chords, widening past the
    middle of the Range control to 26."""
    c = center(height)
    extra = round(14 * max(0.0, wide - 0.5))
    return int(c + 7) - extra // 2, int(c + 26) + extra - extra // 2


class Conductor:
    bands = True  # whether a tune in another genre is played by its band; else its line is a break like any other's

    def __init__(self, engine, rng: random.Random | None = None, melody_rng: random.Random | None = None):
        """`melody_rng`: the melody's own dice, to compare lines over the same band; None, the conductor's."""
        self.engine = engine
        self.rng = rng or random.Random()
        self.state: dict | None = None
        self.after_bar: dict | None = None  # chart speed changes with the next bar's melody
        self.before_bar = None  # the live arrangement, if this band has one
        self.hats = None
        self.melodist = Melodist(melody_rng or self.rng)
        self.harmonist = Harmonist(self.rng)
        # the Tune line (ambient/breaks.py): its break, the seed of the break's own dice (None: the system's), and
        # what it was made for
        self.breaker: breaks.Break | None = None
        self.break_seed = None
        self.break_for: tuple | None = None
        # a tune in another genre: its band (ambient/genres.py), and what it was made for
        self.band: genres.Band | None = None
        self.band_for: tuple | None = None
        self.bass_seed = 0
        self.echo_right = genres.Band.echo_right  # as the engine has it
        # what the page draws as it is heard: drum hits, notes, steps, each
        # with its score time
        self.events: deque = deque(maxlen=800)
        self.seq = 0
        # A revision can be on the page while the last bar of its predecessor is still sounding.
        self.edition = self.on_stage = 0
        self.error: str | None = None  # the last step that failed
        self.reset()

    def from_the_top(self) -> None:
        """The first bar comes next: at the start, for a tune that has just been chosen, and in a new metre."""
        self.step = 0  # within the bar
        self.steps = 0  # since the start
        self.next_bar = False  # a revised score is waiting for the bar line
        self.bar = -1 - (self.band.intro if self.band else 0)  # bars since the start: phrases and chord changes count from here
        self.slot = 0  # chords since the start: each chord_bars long, on bar lines
        self.root_bar = 0  # the bar the sounding chord's root came in
        self.bass_plan: dict = {}  # step in the bar -> (MIDI note, length in steps, strength; and a genres.Play, if it says how)
        self.melodist.reset()
        self.harmonist.reset()
        self.shape = self.shaped_for = None  # where the rhythm guitar's hand is, and for which chord
        if self.band is not None:
            self.band.reset()
        if self.breaker is not None:
            self.breaker.reset()
            self.breaker.first_pass = 0

    def reset(self) -> None:
        self.ramp: TempoRamp | None = None
        self.tempo_queue = deque(maxlen=64)  # scheduled tempi still ahead of the listener
        if self.after_bar is not None:
            self.state, self.after_bar = self.after_bar, None
            self.sync_band()
            self.sync_break()
        self.events.clear()  # a fresh clock must not replay the previous take's last notes
        self.next_step = self.engine.time() + 0.1
        self.from_the_top()
        self.chord_end = self.next_step  # when the sounding chord gives way
        self.next_melody = self.next_step
        self.fingers: Hand | None = None  # on a melody voice played by string (the dobro)
        self.hand = random.Random(0)  # how a note is played (slides): its own dice, so the notes stay the same
        self.change_now = False
        self.root: int | None = None  # the chord root's slot
        self.voicing: list[int] = []  # the notes the chords part plays
        self.full: list[int] = []  # the whole chord, voiced (for the arpeggio)
        self.pitches: dict = {}  # slot -> (label, cents), for the sounding chord
        self.pcs: list[int] | None = None  # the harmony's chord: pitch classes, root first
        self.scale: list[int] = []  # the scale while this chord sounds (with a borrowed chord's notes)
        self.retune = False
        self.texture: int | None = None
        self.mel_note: int | None = None
        self.arp_i = 0
        self.acid: list = []
        self.stabs, self.comp = STABS[4][0], None
        self.bass_last: int | None = None
        self.now: dict | None = None  # the chord most recently started
        self.written = 0  # how long what is being played is written, in sixteenths
        self.gen = 0
        self.swelling: dict[str, int] = {}  # part -> the chord number that a band last laid its held notes for (ambient/ambient.py)
        self.sticks: Counter = Counter()  # how many strokes each drum of a recorded kit has had
        self.engine.set("gen", 0)

    # The dice: here one set, thrown for one thing after another. In a performance that others are compared with every
    # decision has its own, and says what became of it (ambient/players.py).

    def throw(self, what: str, k: int | None = None, rng: random.Random | None = None) -> Throw:
        """The dice for a decision, about this step or another of the bar's."""
        return Throw(rng or self.rng)

    def luck(self, what: str, which: int | str = "") -> random.Random:
        """The dice for what no one decides: how much a hand wavers."""
        return self.rng

    # Settings

    def apply(self, state: dict) -> None:
        sounding = self.state
        old, self.state, self.after_bar = self.after_bar or sounding, state, None
        e, sh, L, B = self.engine, state["shape"], state["layers"], state["beat"]
        top = old is not None and restarts(old["harmony"], state["harmony"])
        # The lead and the genre players have already planned this bar.
        # Keep those plans until the next downbeat, including on Undo.
        pending = speed = False
        revised = old and (self.next_bar or old["melody"].get("line") or state["melody"].get("line"))
        if old and (top or revised):
            here, there = tunes.playing(old), tunes.playing(state)
            if here and there and here.name == there.name and (revised or here.k != there.k):
                speed = self.band is not None and self.band.k != there.k
                top = False
                pending = (self.next_bar or old["melody"]["line"] != state["melody"]["line"]
                           or here.loop != there.loop)
        self.next_bar = bool(pending and self.steps % self.steps_in_bar() and self.engine.running)
        if (not old or top or old["key"] != state["key"]
                or old["layers"]["melody"]["voice"] != L["melody"]["voice"]
                or any(old["melody"].get(k) != state["melody"].get(k) for k in ("style", "line"))
                or old["harmony"]["loop"] != state["harmony"]["loop"]):
            self.edition += 1
        if speed and self.next_bar:
            # Hold back only the chart. Keep the kit's step and bar count and
            # let other controls, including tempo and volume, work immediately.
            self.after_bar = state
            self.state = state = {**state, "harmony": sounding["harmony"]}
        if not self.next_bar:
            self.on_stage = self.edition
        e.set("volume", state["volume"])
        for k in ("bright", "motion", "space", "echo", "pump", "drive"):
            e.set(k, sh[k])
        # Reapplying a volume, voice or arrangement must not send a future
        # tempo to the synth early. A new tempo by hand takes over at once.
        if self.ramp and (sh["tempo"] != self.ramp.target or (top and self.ramp.steps)):
            self.ramp = None
        if not self.ramp:
            if top or (old and old["shape"]["tempo"] != sh["tempo"]):
                self.tempo_queue.clear()
            self.send_tempo()
        for layer, lc in L.items():
            silent = lc["voice"] == OFF or (layer in ("drums", "pulse") and B[layer] == OFF)
            e.set(layer, 0.0 if silent else lc["level"])
        if not self.next_bar:
            self.sync_band()
        right = (self.band or genres.Band).echo_right
        if right != self.echo_right:
            self.echo_right = right
            e.set("echo_r", right)
        if top:
            self.from_the_top()
        if not self.next_bar:
            self.sync_break()
        if old is None:
            return
        # A new key, scale, tuning, chord voice or chord rhythm is heard at
        # once: the sounding chord fades in 2 s and the next one starts on
        # the next step. New pitches for the same tones, or adaptive on or
        # off, repeat the same chord, so the two can be compared.
        new_notes = old["key"] != state["key"] or music.slots_of(old["tones"]) != music.slots_of(state["tones"])
        retune = old["adaptive"] != state["adaptive"] or old["tones"] != state["tones"]
        # a new loop, or a chord in it changed, is heard at once, unless the
        # chord sounding is already the loop's (as when the chords heard are kept)
        h0, h1 = sounding["harmony"], state["harmony"]
        new_form = speed and not self.next_bar
        if h1["style"] == "Loop" and (h0["style"] != "Loop" or h0["loop"] != h1["loop"]) and self.pcs:
            want = self.harmonist.peek(state, self.slot, self.root)
            new_form = new_form or want != self.root
        new_form = new_form or h0["plain"] != h1["plain"] or abs(h0["size"] - h1["size"]) > 0.15
        changed = (top or new_notes or retune or new_form
                   or any(old["layers"][x]["voice"] != L[x]["voice"] for x in ("pad", "bass"))
                   or any(old["beat"][x] != B[x] for x in ("chords", "bass")))
        if changed:
            self.gen += 1
            e.set("gen", self.gen)
            self.retune = retune and not new_notes and not top
            self.change_now = True
        if old["melody"]["style"] != state["melody"]["style"]:
            self.melodist.reset()
        if old["shape"]["notes"] < sh["notes"]:
            self.next_melody = min(self.next_melody, self.engine.time() + 0.5)

    def _written_for(self):
        line = self.state["melody"].get("line")
        h = self.state["harmony"]
        return (line, h["loop"], h["size"], h["plain"]) if line else None

    def sync_band(self) -> None:
        """The band of the genre that the tune was put in, if it was: made again when the tune, the key or the lead's voice
        changes."""
        s = self.state
        tune = tunes.playing(s)
        self.in_two = bool(tune and tune.k == 2)
        self.jig = bool(tune and tune.jig and tune.genre in (None, irish.NAME))
        genre = genres.of(tune) if self.bands else None
        if genre is None:
            self.band, self.band_for = None, None
            return
        made_for = (tune.name, tune.k, self._written_for(), s["key"], tuple(music.slots_of(s["tones"])), s["layers"]["melody"]["voice"])
        if made_for != self.band_for:
            if self.band is None:
                self.bass_seed = self.rng.getrandbits(32)
            idiom = breaks.IDIOMS.get(made_for[-1], breaks.ANY)
            self.band = genre.band(genres.within_reach(tune.in_key(s["key"], idiom), idiom), *tunes.by_beat(s, tune, genre.band.grain), s["melody"]["pull"], self.bass_seed, tune.k)
            self.band_for = made_for
        self.band.pull, self.band.density = s["melody"]["pull"], breaks.density_of(s["melody"]["density"])

    def sync_break(self) -> None:
        """The Tune line's break, over a tune whose melody is here (ambient/tunes.py): made again when the tune, the
        key, the chords or the voice change; a new pull or note density taken up from its next phrase. Over any other
        harmony, the Tune line is the free line (Phrases)."""
        s = self.state
        tune = tunes.playing(s) if s["melody"]["style"] == "Tune" else None
        if tune is None:
            self.breaker, self.break_for = None, None
            return
        if self.band is not None:  # which plays its own way
            self.breaker, self.break_for = self.band, None
            return
        if self.break_for is None:
            self.breaker = None
        h, voice, pull = s["harmony"], s["layers"]["melody"]["voice"], s["melody"]["pull"]
        made_for = (tune.name, self._written_for(), s["key"], tuple(music.slots_of(s["tones"])), h["size"], h["plain"], voice)
        density = breaks.density_of(s["melody"]["density"])
        if made_for == self.break_for:
            self.breaker.pull, self.breaker.density = pull, density
            return
        rest = self.breaker.plan if self.breaker is not None and self.break_for[:-1] == made_for[:-1] else {}
        idiom = breaks.IDIOMS.get(voice, breaks.ANY)
        self.breaker = breaks.Break(tune.in_key(s["key"], idiom), *tunes.by_beat(s, tune), pull, self.break_seed,
                                    tune.k, idiom, density)
        self.breaker.plan = rest  # another voice finishes the bar the last one began
        pos = self.chart_bar()
        self.breaker.first_pass = max(0, self.bar) // pos[1] if pos else 0
        self.break_for = made_for

    def melody_state(self) -> dict:
        """The settings the melodist plays by: the Tune line's free line is its Phrases."""
        s = self.state
        if s["melody"]["style"] != "Tune":
            return s
        return {**s, "melody": {**s["melody"], "style": "Phrases"}}

    # A genre's band

    def laid_in(self) -> int:
        """The tune's bars to one here: 2 for a tune laid in two."""
        tune = tunes.playing(self.state)
        return tune.k if tune is not None else 1

    def place_in_tune(self, k: int) -> tuple[int, float]:
        """Step k of this bar: which time through the tune, and the beat of it (before the first, in an introduction, less than 0)."""
        n, pos = self.steps_in_bar(), self.chart_bar()
        if self.bar < 0 or pos is None:
            return 0, (self.bar * n + k) * self.laid_in() / 4
        return self.bar // pos[1], (pos[0] * n + k) * self.laid_in() / 4

    def next_bar_chord(self) -> list[int] | None:
        """The chord that the next bar begins with, in a loop."""
        h = self.state["harmony"]
        if h["style"] != "Loop":
            return None
        step = (self.bar + 1) * self.steps_in_bar()
        return loop_chord(self.state["key"], self.slots(), h, at_step(h, step if self.over_the_end() else max(0, step))[1])[0]

    def trim_of(self, layer: str) -> float:
        return trim(layer, self.voice(layer))

    def pattern_gain(self, part: str) -> float:
        return gain(part, self.pattern(part))

    def plan_band(self) -> None:
        """This bar of the band's two lines."""
        pos = self.chart_bar()
        if pos is not None:
            self.band.plan_bar(self.bar // pos[1] if self.bar >= 0 else 0, pos[0] if self.bar >= 0 else self.bar, self.steps)

    def plan_break(self) -> None:
        """This bar of the Tune line: the break's notes, or the free line's (the melodist's, as just planned) where
        the break takes it."""
        pos = self.chart_bar()
        if pos is None:
            return
        free = {st: self.melodist.plan.pop(st) for st in range(self.steps, self.steps + self.steps_in_bar())
                if st in self.melodist.plan}
        self.breaker.plan_bar(max(0, self.bar) // pos[1], pos[0], self.steps, free)

    def tempo(self):
        return self.ramp.tempo() if self.ramp else self.state["shape"]["tempo"]

    def changing_tempo(self):
        return self.ramp is not None and self.ramp.done < self.ramp.steps

    def move_tempo(self, target):
        self.ramp = TempoRamp(self.tempo(), target)

    def heard_tempo(self):
        """The Wheel follows the listener, a second behind the planner."""
        heard = self.engine.time() - self.engine.latency()
        while len(self.tempo_queue) > 1 and self.tempo_queue[1][0] <= heard:
            self.tempo_queue.popleft()
        if not self.ramp and self.tempo_queue and self.tempo_queue[-1][0] <= heard:
            self.tempo_queue.clear()
        return self.tempo_queue[0][1] if self.tempo_queue else self.tempo()

    def beat(self) -> float:
        return 60.0 / bpm(self.tempo())

    def send_tempo(self):
        self.engine.set("beat", self.beat())
        self.engine.set("echo_s", 0.75 * self.beat())

    def follow_tempo(self):
        r = self.ramp
        if not r.steps:
            span = musical(self.after_bar or self.state).tempo_bars(self.bar + 1)
            r.steps = span * self.steps_in_bar()
        self.tempo_queue.append((self.next_step, r.tempo()))
        with self.engine.controls_at(self.next_step):
            self.send_tempo()
        if r.done == r.steps:
            self.ramp = None

    def seconds_for_steps(self, steps):
        return self.ramp.seconds(steps) if self.ramp else steps * self.step_s()

    def metre(self) -> int:
        """Beats to the bar: three, four, five or seven."""
        return self.state["harmony"]["metre"]

    def steps_in_bar(self) -> int:
        return bar_steps(self.state["harmony"])

    def step_s(self) -> float:
        return self.beat() / 4

    def center(self) -> float:
        return center(self.state["shape"]["height"])

    def slots(self) -> list[int]:
        return music.slots_of(self.state["tones"])

    def tuned(self, pcs) -> dict:
        """Where the tones are over a chord: slot -> (label, cents). A genre's band goes by half steps, so there all twelve are somewhere."""
        s = self.state
        return music.resolve_pitches(s["key"], s["tones"], list(pcs), s["adaptive"], every=self.band is not None)

    def hz(self, midi: int, over: tuple | None = None) -> float:
        """A note's frequency over the chord that sounds, or over another that it belongs to."""
        return music.freq(midi, self.state["key"], self.tuned(over) if over else self.pitches)

    def voice(self, layer: str) -> str:
        return self.state["layers"][layer]["voice"]

    def pattern(self, part: str) -> str:
        return self.state["beat"][part]

    def emit(self, t: float, kind: str, lead: tuple | None = None, **data) -> None:
        # The wheel needs the attack and length in the score, before swing, a player's
        # lateness or the ring of the instrument. Only a lead has a line to compare.
        if lead and self.breaker is not None and self.bar >= 0:
            midi, length, _, offset = lead[:4]
            by = getattr(lead[5], "by", None) if len(lead) > 5 else "free"
            data["line"] = {"edition": self.on_stage, "bar": self.bar, "in_two": self.in_two,
                            "k": self.steps % self.steps_in_bar() + offset,
                            "length": length, "midi": midi, "by": by}
            if len(lead) > 4 and lead[4] == "double":
                data["line"]["double"] = True  # the second string is heard but doesn't replace the lead
        self.seq += 1
        self.events.append({"seq": self.seq, "t": round(t, 4), "kind": kind, **data})

    def pitch_of(self, midi: int, over: tuple | None = None) -> dict:
        """Where a note is on the wheel: its slot, pitch label, cents; and how many octaves above the home note under middle C."""
        octave, slot = divmod(midi - 48 - music.KEYS.index(self.state["key"]), 12)
        label, cents = (self.tuned(over) if over else self.pitches).get(slot, (music.ET, 100.0 * slot))
        return {"slot": slot, "pitch": label, "at": round(cents, 2), "octave": octave}

    def scale_notes(self, lo: int, hi: int) -> list[int]:
        """The notes of the scale as it is while this chord sounds (a borrowed chord's notes in)."""
        return music.scale_notes(self.state["key"], self.scale or self.slots(), lo, hi)

    # The grid

    def compass(self, wide: float = 0.5) -> tuple[int, int]:
        """The lowest and the highest note that a line of its own may have."""
        return melody_range(self.state["shape"]["height"], wide)

    def realign(self, now: float) -> None:
        """Resume at the next unplayed sixteenth without restarting the band."""
        self.next_step = now + 0.05
        self.chord_end = self.next_melody = self.next_step
        self.change_now = True
        self.tempo_queue.clear()
        self.events.clear()  # old timestamps are no longer in this clock's range

    def tick(self, on_bar=None) -> None:
        now = self.engine.time()
        # We plan at most LOOKAHEAD plus one sixteenth (at most .3 s).
        # Leave room for small clock corrections, but never wait indefinitely
        # for a step left far in the future by a transient clock jump.
        if not self.next_step <= now + LOOKAHEAD + 1:
            self.realign(now)
        elif self.next_step < now:  # after a pause: catch up instead of piling notes
            self.next_step = now + 0.05
        while self.next_step <= now + LOOKAHEAD:
            try:
                if self.step == 0 and (on_bar or self.before_bar):
                    # Evolve and the band's own variations can both touch a
                    # control on the same downbeat. Schedule them together.
                    with self.engine.controls_at(self.next_step) if on_bar else nullcontext():
                        if on_bar:
                            on_bar()
                        if self.before_bar:
                            self.before_bar()
                if self.ramp:
                    self.follow_tempo()
                self.do_step(self.next_step, self.step)
            except Exception as e:  # skip the step, keep the music going, report it
                self.error = f"{type(e).__name__}: {e}"
            self.next_step += self.seconds_for_steps(1)
            if self.ramp:
                self.ramp.done += 1
            self.step = (self.step + 1) % self.steps_in_bar()
        self.sync_texture(now)

    def over_the_end(self) -> bool:
        """Whether this is an introduction over the chords that the tune ends with, not over its first one."""
        return self.bar < 0 and self.band is not None and self.band.over_the_end

    def loop_step(self, k: int) -> int:
        """The sixteenths since the start, at step k of this bar: where a loop is."""
        return (self.bar if self.over_the_end() else max(0, self.bar)) * self.steps_in_bar() + k

    def chart_bar(self) -> tuple[int, int] | None:
        """For a loop that is a whole number of bars: (this bar's place in it, its bars)."""
        h = self.state["harmony"]
        if h["style"] != "Loop":
            return None
        total, n = timeline(h)[1], bar_steps(h)
        if total % n:
            return None
        return (max(0, self.bar) * n % total) // n, total // n

    def chord_due(self, k: int) -> bool:
        """A new chord starts at step k of this bar: on a bar line every so many
        bars, or where a loop's next chord starts (a chart's may be mid-bar)."""
        h = self.state["harmony"]
        if h["style"] == "Loop":
            step = self.loop_step(k)
            return step == 0 or at_step(h, step)[0] != at_step(h, step - 1)[0]
        return k == 0 and self.bar % chord_bars(h["rhythm"]) == 0

    def begins(self, k: int) -> bool:
        """Whether a bar begins here."""
        return k == 0

    def do_step(self, t: float, k: int) -> None:
        step = self.step_s()
        top = self.begins(k)
        if top and self.next_bar:
            self.next_bar = False
            if self.after_bar is not None:
                self.state, self.after_bar = self.after_bar, None
                self.change_now = True
            self.on_stage = self.edition
            self.sync_band()
            self.sync_break()
        s = self.state
        shaped = s["melody"]["style"] != "Scattered"
        ms = self.melody_state()
        leads = self.band is not None and self.breaker is self.band
        if top:
            self.bar += 1
            if self.band is not None:
                self.plan_band()
            # a phrase may start (with a chart, at its top): the chord can lean to its cadence
            if not leads:
                self.melodist.begin_bar(max(0, self.bar), ms, self.chart_bar())
        new_chord = self.change_now or self.pcs is None or self.chord_due(k)
        if new_chord:
            self.chord(t, k)
        if top or new_chord:
            self.plan_bass(k)
            if new_chord and self.pattern("bass") != "Held" and self.voice("bass") != OFF:
                self.written_bass(t, k)
        if top and shaped and not leads:  # this bar's melody, against the chords sounding in it
            notes = self.scale_notes(*self.compass(s["melody"]["range"]))
            self.melodist.plan_bar(max(0, self.bar), self.steps, ms, notes, self.chord_in_bar, self.lead_in_bar,
                                   self.respell_in_bar)
            if self.breaker is not None:  # the Tune line: the break's bar, or the free line's
                self.plan_break()
        tp = t + self.swung(k)
        # A change of chart speed can be on the page before the preceding
        # bar has finished sounding. Each event keeps its own reading.
        self.emit(t, "step", k=k, bar=self.bar, edition=self.on_stage, in_two=self.in_two)
        self.drums(tp, k)
        self.bass_line(tp, k)
        self.chords(tp, k, new_chord)
        self.pulse(t, tp, k)
        if not shaped:
            if t >= self.next_melody:
                self.melody(tp)
        elif leads:
            genres.play_line(self, "melody", self.band.at(self.steps), tp, 0.09 * phrase_trim(self.voice("melody")), 0.45, self.swung(k))
        else:
            self.shaped_melody(tp)
        self.steps += 1

    def swung(self, k: int) -> float:
        """How late the swing makes a sixteenth of the bar, s."""
        return SWUNG[self.metre()][k % 4] * swing_delay(self.state["shape"]["swing"], self.step_s())

    def jig_timing(self, frac, length):
        """The delay at both ends of a fiddle note, in steps. The guitar uses the same dotted beat."""
        per = 4 // self.laid_in()
        swing = self.state["shape"]["swing"]
        here = (self.steps + frac) / per
        start = irish.lilt(here, swing) * per
        end = irish.lilt(here + length / per, swing) * per
        return frac + start - self.swung(self.steps) / self.step_s(), length + end - start

    # Harmony

    def chord_span(self, t: float, k: int) -> tuple[int, float]:
        """Which chord starts now, and when it gives way."""
        h = self.state["harmony"]
        if h["style"] == "Loop":  # where the loop is: its chords have their own lengths
            slot, _, left = at_step(h, self.loop_step(k))
            return slot, t + self.seconds_for_steps(left)
        # chords fall on bar lines counted from the start, cb bars apart
        cb = chord_bars(h["rhythm"])
        left = (cb - max(0, self.bar) % cb) * self.steps_in_bar() - k
        return max(0, self.bar) // cb, t + self.seconds_for_steps(left)

    def chord(self, t: float, k: int) -> None:
        s = self.state
        changed_now, self.change_now = self.change_now, False
        early = self.pcs is not None and t < self.chord_end - 0.05
        if early and not changed_now:  # the harmonic rhythm quickened: let the old chord go
            self.gen += 1
            self.engine.set("gen", self.gen)
        self.slot, self.chord_end = self.chord_span(t, k)
        hold = self.chord_end - t
        key = music.KEYS.index(s["key"])
        if self.retune and self.pcs:
            pcs = self.pcs  # the same chord, retuned
        else:
            # under a phrase's last bar, wandering leans to a cadence: home (I) for an answer, V or IV for a question
            wish = self.melodist.cadence_wish(self.bar, chord_bars(s["harmony"]["rhythm"]))
            self.root, pcs, n = self.harmonist.next(s, self.slot, self.root, wish, self.luck("size").random())
            self.voicing = music.voice(played(pcs, n), self.center(), self.voicing or None) if n else []
            self.full = music.voice(pcs, self.center(), self.full or None)
            self.acid = self.acid_line(pcs)
            throw = self.throw("stabs")
            self.stabs = throw.pick(STABS[self.metre()])
            throw.settle(self.stabs)
        if self.pcs is None or pcs[0] != self.pcs[0]:
            self.root_bar = max(0, self.bar)
        self.pcs = pcs
        self.scale = chord_scale(self.slots(), [(p - key) % 12 for p in pcs])
        self.pitches = self.tuned(pcs)
        pad = self.voice("pad")
        att = clamp(hold * 0.35 * ATTACK.get(pad, 1.0), 0.03, 7)
        if self.retune:
            att = min(att, 1.5)
        rel = clamp(hold * 0.5, 0.3, 10)
        self.retune = False
        if pad != OFF and self.pattern("chords") == "Held" and kind("pad", pad) == HELD and self.voicing:
            amp = 0.11 * trim("pad", pad) * (4 / len(self.voicing)) ** 0.5
            spread = min(1.5, hold * 0.1)
            for i, n in enumerate(self.voicing):
                self.engine.note(t + self.luck("spread", i).uniform(0, spread), instr("pad", pad), hold + rel,
                                 self.hz(n), amp * self.luck("level", i).uniform(0.85, 1.1), att, rel, self.gen)
        bass = self.voice("bass")
        held_bass = bass != OFF and self.pattern("bass") == "Held"
        low = self.slash_bass(self.slot)
        bass_midi = music.bass_note(pcs[0] if low is None else low)
        if held_bass:
            self.engine.note(t, instr("bass", bass), hold + rel, self.hz(bass_midi),
                             0.25 * trim("bass", bass), att, rel, self.gen, 0.5)
        self.now = {"t": t, "hold": hold, "pcs": pcs, "voicing": list(self.voicing),
                    "bass": bass_midi if bass != OFF else None}
        self.show_chord(t, hold, bass if held_bass else None)

    def chord_details(self, key: str, slots, names: dict[int, str]) -> dict:
        """The Wheel needs the name, bass and tuning for every chord, even one between two status reports."""
        n = self.now
        root = music.KEYS.index(key)
        notes = []
        for midi in n["voicing"]:
            octave, rel = divmod(midi - 48 - root, 12)
            label, c_above = self.pitches.get(rel, (music.ET, 100.0 * rel))
            notes.append({
                "name": music.note_name(midi, names),
                "slot": rel, "octave": octave,
                "at": round(c_above, 2),  # cents above the home note, for placing it on the wheel
                "pitch": label,
                "interval": music.RATIO_NAMES.get(label, ""),
                # how far the note sits from the piano's (equal-tempered) pitch
                "cents": round(c_above - 100 * rel, 1),
            })
        return {
            "numeral": music.numeral(key, slots, n["pcs"]),
            "root": (n["pcs"][0] - root) % 12,  # the chord's lowest stacked note, as a slot
            "chord": music.chord_symbol(n["pcs"], names, self.slash_bass(self.slot)),
            "notes": notes,
            "bass": music.note_name(n["bass"], names) if n["bass"] is not None else None,
        }

    def show_chord(self, t: float, hold: float, bass: str | None) -> None:
        """For the page: the chord as it is heard, and a held bass under it."""
        s, slots = self.state, self.slots()
        degs, pos = self.harmonist.view(s, self.slot)
        key = music.KEYS.index(s["key"])
        self.emit(t, "chord", dur=round(hold, 3), key=key,
                  **self.chord_details(s["key"], slots, music.spell(s["key"], slots)),
                  # the progression it belongs to: items, numerals, roots, where this chord is; and of a loop of whole bars, this bar's place in it, and its bars
                  slot=self.slot, degs=degs, pos=pos, style=s["harmony"]["style"],
                  prog=[degree_numeral(s["key"], slots, d) for d in degs], roots=[item_slot(slots, d) for d in degs],
                  tones=[item_tones(slots, d) for d in degs], form=self.chart_bar())
        if bass:
            self.emit(t, "bassheld", dur=round(hold, 3), voice=bass, **self.pitch_of(self.now["bass"]))

    def acid_line(self, pcs: list[int]) -> list:
        """A bar of acid bass for this chord: (semitones above the bass note,
        accent) per step, or None for a rest."""
        throw, dens = self.throw("acid"), self.state["shape"]["notes"]
        rng, line = throw.rng, []
        for k in range(self.steps_in_bar()):
            if k and rng.random() > 0.5 + 0.35 * dens:
                line.append(None)
                continue
            r = rng.random()
            third = (pcs[1] - pcs[0]) % 12 if len(pcs) > 1 else 12
            off = 0 if r < 0.5 or not k else 12 if r < 0.7 else 7 if r < 0.85 else third
            line.append((off, 1.0 if rng.random() < 0.3 else 0.3))
        throw.settle(" ".join("." if hit is None else str(hit[0]) for hit in line))
        return line

    # Bass

    def chord_in_bar(self, onset: int) -> list[int]:
        """The chord sounding at a sixteenth of this bar (a chart can change chord mid-bar)."""
        s = self.state
        h = s["harmony"]
        if h["style"] != "Loop" or onset == 0:
            return self.pcs or []
        _, i, _ = at_step(h, self.loop_step(onset))
        return loop_chord(s["key"], self.slots(), h, i)[0]

    def respell_in_bar(self, onset: float, midi: int) -> int:
        """A note from the bar's scale (as it is under the bar's first chord), as the scale is under
        the chord sounding at this sixteenth: the same letter, altered as that chord has it (under G7
        after G, F for F#)."""
        if onset == 0 or self.state["harmony"]["style"] != "Loop":
            return midi
        first, now = self.chord_in_bar(0), self.chord_in_bar(int(onset))
        if not first or not now or first == now:
            return midi
        key = music.KEYS.index(self.state["key"])
        before = chord_scale(self.slots(), [(p - key) % 12 for p in first])
        after = chord_scale(self.slots(), [(p - key) % 12 for p in now])
        pc = (midi - key) % 12
        if pc in after or pc not in before:
            return midi
        names = music.degree_names(after)
        letter = int(music.degree_names(before)[pc].strip("b#"))
        same = [x for x in after if int(names[x].strip("b#")) == letter]
        if not same:
            return midi
        return midi + (same[0] - pc + 6) % 12 - 6

    def lead_in_bar(self, onset: int) -> str | None:
        """When the harmony has a form, it leads the melody's cadences: over the
        home chord an answer, else a question."""
        if self.state["harmony"]["style"] == "Wander":
            return None
        c = self.chord_in_bar(onset)
        return "answer" if c and (c[0] - music.KEYS.index(self.state["key"])) % 12 == 0 else "question"

    def turn(self) -> bool:
        """Whether this is every other bar of the same chord: where a waltz's bass takes the fifth."""
        return (max(0, self.bar) - self.root_bar) % 2 == 1

    def _tone(self, name: str, root: int) -> int:
        """A chord tone above (or, -5, below) the bass root, as a MIDI note."""
        pcs = self.pcs
        if name == "~":
            name = "-5" if self.turn() else "R"
        rel = [(p - pcs[0]) % 12 for p in pcs]
        fifth = rel[2] if len(rel) > 2 else 7
        return root + {"R": 0, "3": rel[1] if len(rel) > 1 else fifth, "5": fifth,
                       "7": rel[3] if len(rel) > 3 else 12, "8": 12, "-5": fifth - 12}[name]

    def slash_bass(self, slot: int) -> int | None:
        h = self.state["harmony"]
        if h["style"] == "Loop":
            return loop_bass(self.state["key"], h["loop"][slot % len(h["loop"])])
        return None

    def written_bass(self, t: float, k: int) -> None:
        """Sound a slash bass even between the pattern's beats. Leave room for it and its resolution."""
        bass = self.slash_bass(self.slot)
        resolving = self.slash_bass(self.slot - 1) is not None
        if bass is None and not resolving and self.slash_bass(self.slot + 1) is None:
            return
        length = max(1, round((self.chord_end - t) / self.step_s()))
        if bass is not None or resolving:
            until = min((j - k for j in self.bass_plan if j > k), default=length)
            self.bass_plan[k] = (self.now["bass"], min(until, length), 1.0)
        for j, (note, dur, *rest) in self.bass_plan.items():
            if 0 <= j - k < length and j + dur > k + length:
                self.bass_plan[j] = (note, k + length - j, *rest)

    def plan_bass(self, k0: int) -> None:
        """The bass line's notes from step k0 to the bar's end, against the chord now sounding."""
        line = self.pattern("bass")
        for k in [k for k in self.bass_plan if k >= k0]:
            del self.bass_plan[k]
        if self.pcs is None or line == "Held" or self.voice("bass") == OFF:
            return
        if line in BAND_BASS:
            BAND_BASS[line](self, k0, music.bass_note(self.pcs[0]))
            return
        root, dens = music.bass_note(self.pcs[0]), self.state["shape"]["notes"]
        if line == "Acid line":
            for k in range(k0, self.steps_in_bar()):
                hit = self.acid[k] if k < len(self.acid) else None
                if hit:
                    self.bass_plan[k] = (root + hit[0], 1, hit[1])
            return
        if line == "Walking":
            self.walking(k0, root)
            return
        if line == "Walk-ups":
            self.walk_ups(k0, root)
            return
        for k, tone, length, v in BASS_LINES[self.metre()][line]:
            if k < k0:
                continue
            if line == "Funk" and v < 0.6 and (throw := self.throw("rest", k)).chance(0.5 * (1 - dens)):
                throw.settle(True, k)
                continue  # fewer ghost notes when the music is sparse
            if k == k0 and k0 > 0:
                tone = "R"  # a chord that starts mid-bar starts with its root
            self.bass_plan[k] = (self._tone(tone, root), length, v)

    def bar_ahead(self) -> tuple[bool, int | None]:
        """Whether a new chord comes on the next bar's first beat, and the pitch class of the root there (None: no one knows
        yet)."""
        s = self.state
        h = s["harmony"]
        key = music.KEYS.index(s["key"])
        if h["style"] == "Loop":
            here, _, left = at_step(h, self.loop_step(0))
            nxt, i, _ = at_step(h, self.loop_step(self.steps_in_bar()))
            return nxt != here, (key + item_slot(self.slots(), h["loop"][i])) % 12
        if (max(0, self.bar) + 1) % chord_bars(h["rhythm"]):
            return False, None
        nxt = self.harmonist.peek(s, self.slot + 1, self.root)
        return True, None if nxt is None else (key + nxt) % 12

    def root_due(self, k0: int) -> bool:
        """Whether a walking bass has the chord's root here: where the chord starts."""
        return max(0, self.bar) % chord_bars(self.state["harmony"]["rhythm"]) == 0 or k0 > 0

    def walk_ups(self, k0: int, root: int) -> None:
        """Root on 1, the fifth below on 3 (in three, the root or the fifth on 1); in a bar before a new
        chord (one chord the whole bar), the last two beats walk by step into the new root."""
        three, beats = self.metre() == 3, self.metre()
        for k, tone, length, v in BASS_LINES[self.metre()]["Root–fifth"]:
            if k >= k0:
                self.bass_plan[k] = (self._tone("R" if k == k0 and not (three and k0 == 0) else tone, root), length, v)
        walk_at = (4 * beats - 8, 4 * beats - 4)
        if k0 > 0 or any(self.chord_in_bar(k) != self.pcs for k in ((8, 4) if three else (8,) if beats == 4 else range(4, 4 * beats, 4))):
            return
        new, nxt = self.bar_ahead()
        if not new or nxt is None or nxt == self.pcs[0] % 12:
            return
        throw = self.throw("walk-up")
        if not throw.chance(0.8):
            return
        scale = self.scale_notes(28, 55)
        target = min((n for n in range(28, 56) if n % 12 == nxt), key=lambda n: abs(n - root))
        below = [n for n in scale if n < target][-2:]
        above = [n for n in scale if n > target][:2][::-1]
        walk = below if target >= root else above  # up into a higher root, down into a lower one
        if len(walk) == 2:
            if three:
                self.bass_plan[0] = (root, 4, 1.0)
            last = max(k for k in self.bass_plan if k < walk_at[0])
            if last + self.bass_plan[last][1] > walk_at[0]:  # what is there lets go
                self.bass_plan[last] = (self.bass_plan[last][0], walk_at[0] - last, self.bass_plan[last][2])
            self.bass_plan[walk_at[0]] = (walk[0], 4, 0.8)
            self.bass_plan[walk_at[1]] = (walk[1], 4, 0.85)
            throw.settle(True, *([0] if three else []), *walk_at)

    def walking(self, k0: int, root: int) -> None:
        """Jazz bass: a note each beat. Beat 1 on the chord (its root when the
        chord starts), then by step or chord tone toward a note a half or
        whole step from where the next bar begins."""
        throw = self.throw("walking", k0)
        rng, lo, hi = throw.rng, 28, 55
        scale = self.scale_notes(lo, hi)
        pcs = set(self.pcs)
        prev = self.bass_last if self.bass_last is not None else root
        near = lambda pc, ref: min((n for n in range(lo, hi + 1) if n % 12 == pc), key=lambda n: abs(n - ref))
        first = near(self.pcs[0] if self.root_due(k0) else rng.choice(sorted(pcs)), prev)
        new, target_pc = self.bar_ahead()
        if new and target_pc is None:
            target_pc = self.pcs[0]
        elif target_pc is None:  # the chord goes on
            target_pc = rng.choice(sorted(pcs))
        target = near(target_pc, first + rng.choice([-5, 5]))
        # the last beat leads into the target: a half step (chromatic), or the scale note a step away
        steps = [n for n in scale if 1 <= abs(n - target) <= 2]
        approach = target + rng.choice([-1, 1]) if rng.random() < 0.6 or not steps else rng.choice(steps)
        # between: on the way from the first note to the approach, chord tones preferred
        notes, a = [first], first
        for frac in (i / (self.metre() - 1) for i in range(1, self.metre() - 1)):
            goal = first + (approach - first) * frac
            choices = [n for n in scale if n not in (a, approach)] or scale
            a = min(choices, key=lambda n: abs(n - goal) + (0 if n % 12 in pcs else 0.7) + rng.random() * 0.6)
            notes.append(a)
        notes.append(approach)
        for beat, n in enumerate(notes):
            k = 4 * beat
            if k >= k0:
                self.bass_plan[k] = (n, 4, 1.0 if beat == 0 else 0.8)
        self.bass_last = approach
        throw.settle(" ".join(map(str, notes)), *(4 * beat for beat in range(len(notes)) if 4 * beat >= k0))

    def bass_line(self, t: float, k: int) -> None:
        hit = self.bass_plan.pop(k, None)
        v = self.voice("bass")
        if not hit or v == OFF:
            return
        note, length, strength, *how = hit
        self.written = length
        line = self.pattern("bass")
        dur = length * self.step_s() * BASS_SHORT.get(line, 0.92)
        amp = 0.27 * trim("bass", v) * gain("bass", line) * (0.55 + 0.45 * strength)
        over = how[0].over if how else None
        if how and self.bands and how[0].turn and v in genres.TOLD:  # a 303, step by step: as long as it is written, to the next one if it is held
            genres.play(self, "bass", t, length * self.step_s(), note, amp, how[0], 0.5)
        elif how and self.bands and samples.sampled("bass", v):  # a genre's band says how
            genres.play(self, "bass", t, dur + 0.05, note, amp, how[0], 0.5)
        else:
            desk, (up, down) = how[0].desk if how and self.bands else None, how[0].swell if how and how[0].swell else (0.004, 0.05)
            self.engine.note(t, instr("bass", v), dur + 0.05, *genres.through(desk, self.hz(note, over), amp, up, down, self.gen, strength))
        self.emit(t, "bass", dur=round(dur, 3), v=round(strength, 2), **self.pitch_of(note, over))

    # Chords in a rhythm

    def chords(self, t: float, k: int, new_chord: bool) -> None:
        """The chords part when it plays a rhythm, or a struck voice held:
        once when the chord starts, again each bar."""
        v, pat = self.voice("pad"), self.pattern("chords")
        if v == OFF or not self.voicing:
            return
        if pat in BAND_CHORDS:
            BAND_CHORDS[pat](self, t - self.swung(k), k)
            return
        held = kind("pad", v) == HELD
        if pat == "Held":
            if held or not (new_chord or k == 0):
                return
            h, length = (1.0 if new_chord else 0.8), self.steps_in_bar()
        elif pat in ("Boom-chick", "Travis"):
            self.picked(t, k, v, held, pat)
            return
        elif pat == "Strum":
            strum = STRUM[self.metre()]
            if k not in strum:
                return
            h, way = strum[k]
            nxt = min([x for x in strum if x > k] or [self.steps_in_bar()])
            length = nxt - k
        else:
            if pat == "Comp" and (k == 0 or self.comp is None):  # (the first bar can have lost its beginning)
                throw = self.throw("comp")
                self.comp = throw.pick(COMPS[self.metre()])
                throw.settle(self.comp)
            row = {"Stabs": self.stabs, "Comp": self.comp}.get(pat) or CHORD_HITS[self.metre()][pat]
            h = hits(row, k)
            if not h:
                return
            length = CHORD_LEN[pat]
        step, self.written = self.step_s(), length
        dur = length * step * 0.9
        notes = list(self.voicing)
        delay = 0.0
        short = pat in ("Offbeat", "Stabs", "Chop")
        if short and self.bands and (key := samples.chop("pad", v, self.pcs, self.sticks)) is not None:  # all of it is in one recording
            self.engine.note(t, instr("pad", v), samples.CHOP_S, self.hz(key), 0.11 * trim("pad", v) * gain("chords", pat) * h * 10 ** (samples.CHOPS["pad", v][1] / 20),
                             LEVEL["pad"], 0)
            self.emit(t, "stab", v=round(h, 2))
            return
        shape = self.guitar_chord() if v in GUITARS and not held else None
        if shape:  # a guitar: its chord's strings, strummed down; a chop or a stab damped short
            notes = shape[1:] if short else shape
            delay = STRUM_S
            if short:
                dur = CHICK_S
        damped = bool(shape) or short and self.bands and ("pad", v) in samples.CHOPS and samples.sampled("pad", v) is not None
        if damped and not shape:  # a chord that the recording has no chop of: string by string, and as short
            delay, dur = STRUM_S, CHICK_S
        amp = 0.11 * trim("pad", v) * (4 / len(notes)) ** 0.5 * gain("chords", pat) * h * (STRUM_GAIN if shape else 1)
        if pat == "Strum":  # down: low to high; up: the top notes, high to low
            notes = notes if way == "down" else notes[::-1][:3]
            delay = (STRUM_S if shape else 0.012) if way == "down" else 0.008
        for i, n in enumerate(notes):
            at = t + i * delay
            if held:
                self.engine.note(at, instr("pad", v), dur + 0.08, self.hz(n), amp, 0.006, 0.08, self.gen)
            else:
                self.engine.note(at, instr("pad", v), max(dur, 0.1 if damped else 0.25), self.hz(n), amp, LEVEL["pad"],
                                 dur * 0.5)
        self.emit(t, "stab", v=round(h, 2))

    def guitar_chord(self) -> list[int] | None:
        """The sounding chord as a guitar plays it, low to high (music.guitar_shape); None where
        no open shape has it (the patterns then use the chords' own voicing)."""
        return music.guitar_shape(self.pcs) if self.pcs else None

    def picked(self, t: float, k: int, v: str, held: bool, pat: str) -> None:
        """A guitar's own bass and chord: boom-chick (a low root, a strum on
        2, the fifth on 3, a strum on 4; in three, a low note and two strums)
        or Travis picking (the thumb alternating root and fifth on the beats,
        fingers between)."""
        if k not in PICKED[self.metre()][pat]:
            return
        shape = self.guitar_chord() if v in GUITARS else None
        rel = [(p - self.pcs[0]) % 12 for p in self.pcs]
        f = rel[2] if len(rel) > 2 else 7
        if shape:  # the root on its string; the alternate bass a fifth below on the string under it, or above
            chord, low = shape[1:], shape[0]
            fifth = low + f - 12 if low + f - 12 >= music.GUITAR[0] else low + f
        else:
            chord = sorted(self.voicing)
            low = min(chord) - 12
            while low % 12 != self.pcs[0] % 12:  # the root, below the chord
                low += 1
            fifth = low + f - 12 if low + f - 12 >= 36 else low + f  # the fifth below the root, unless that is too low
        which, h, length = PICKED[self.metre()][pat][k]
        self.written = length or 1
        if which == "chord" and shape:  # the chick: the strings above the bass, strummed down and damped
            notes, h, length = [n for n in chord if n > max(low, fifth)] or chord, h - 0.05, CHICK_S / self.step_s()
        elif which == "chord":
            notes, length = chord, 1.5
        else:
            strings = {"low": low, "fifth": fifth, "~": fifth if self.turn() else low, "top": chord[-1],
                       "mid": chord[-2] if len(chord) > 1 else chord[-1]}
            notes = [strings[x] for x in which.split("+")]
        dur = length * self.step_s() * 0.9
        amp = 0.11 * trim("pad", v) * gain("chords", pat) * h
        if shape and len(notes) > 2:
            amp *= STRUM_GAIN * (3 / len(notes)) ** 0.5  # a strum of four or five strings: as loud as the old three
        for i, n in enumerate(notes):
            at = t + i * ((STRUM_S if shape else 0.01) if len(notes) > 2 else 0)
            if held:
                self.engine.note(at, instr("pad", v), dur + 0.08, self.hz(n), amp, 0.006, 0.08, self.gen)
            else:
                self.engine.note(at, instr("pad", v), max(dur, 0.1 if shape else 0.25), self.hz(n), amp, LEVEL["pad"],
                                 dur * 0.5)
        self.emit(t, "stab", v=round(h, 2))

    # Parts on the grid

    def drums(self, t: float, k: int) -> None:
        style = self.pattern("drums")
        if style == OFF:
            return
        if style in BAND_DRUMS:
            BAND_DRUMS[style](self, t - self.swung(k), k)
            return
        dens = self.state["shape"]["notes"]
        for part, pattern in DRUMS[self.metre()][style].items():
            v = hits(pattern, k)
            if not v and part == "hat" and (throw := self.throw("ghost")).chance(0.25 * dens):
                v = 0.25  # ghost hats, more as Notes goes up
                throw.settle(True)
            if not v:
                continue
            self.strike(t, k, part, v * self.luck("level", part).uniform(0.9, 1.0))

    def strike(self, t: float, k: int, part: str, v: float, hz: float = 0.0, desk: genres.Desk | None = None, seconds: float = 0.0) -> None:
        """A stroke on the kit, `v` how hard. A kick at another pitch (Hz) is a tom. `seconds`: how long, if it is a roll."""
        kit, seen = self.voice("drums"), TRAPS[part][-1] if part in TRAPS else "tom" if hz else part
        recorded = samples.sampled("drums", kit) if self.bands else None
        its = samples.stroke(recorded, part, v, hz, self.sticks, self.pattern("drums"), seconds) if recorded else None
        if its:
            length, (level, *how) = its
            g = gain("drums", self.pattern("drums")) * trim("drums", kit)
            self.engine.note(t, samples.KIT + samples.INDEX[recorded], length, *genres.through(desk, level * g, *how))
            self.emit(t, "drum", part=seen, v=round(v, 2), k=k)
            return
        g = gain("drums", self.pattern("drums")) * 10 ** (LAYERS["drums"][kit][1] / 20)
        if part in TRAPS:
            i, level, length, decay, pitch, _ = TRAPS[part]
            self.engine.note(t, i, seconds + 0.05 if seconds else length, *genres.through(desk, level * v * g, seconds or decay, hz or pitch))
            self.emit(t, "drum", part=seen, v=round(v, 2), k=k)
            return
        i, level, length, decay, pitch = KITS[kit][part]
        self.engine.note(t, i, length, *genres.through(desk, level * v * g, decay, hz or pitch))
        self.emit(t, "drum", part=seen, v=round(v, 2), k=k)

    def pulse(self, t: float, tp: float, k: int) -> None:
        pat = self.pattern("pulse")
        if pat == OFF:
            return
        s, v = self.state, self.voice("pulse")
        amp = 0.1 * trim("pulse", v) * gain("pulse", pat)
        if pat == "Second line":
            if self.band is not None:
                genres.play_line(self, "pulse", self.band.second.pop(self.steps, []), tp, 0.1 * gain("pulse", pat), 0.58, self.swung(k))
                genres.play_line(self, "pulse", self.band.thirds.pop(self.steps, []), tp, 0.1 * gain("pulse", pat), 0.32, self.swung(k), self.band.third)
                return
            pat = "Arp"  # (no one has written one)
        dens, beat, i = s["shape"]["notes"], self.beat(), instr("pulse", v)
        lvl = LEVEL["pulse"]
        if pat == "Heartbeat":
            if k % 4 == 0 and self.pcs:
                f = 50 if v == "Thump" else self.hz(music.bass_note(self.pcs[0]) + 12)
                self.engine.note(t, i, 0.5, f, amp, lvl)
                self.engine.note(t + 0.28 * beat, i, 0.5, f, amp * 0.7, lvl)
                self.emit(t, "drum", part="heart", v=0.8, k=k)
                self.emit(t + 0.28 * beat, "drum", part="heart", v=0.5, k=k)
        elif pat in ("Arp", "Arp 16ths"):
            every = 2 if pat == "Arp" else 1
            chord = self.full or self.voicing
            if k % every == 0 and chord and (throw := self.throw("play")).chance(0.5 + 0.5 * dens):
                self.written = every
                throw.settle(True)
                up = [n + 12 for n in chord]
                seq = up + up[-2:0:-1]
                n = seq[self.arp_i % len(seq)]
                self.arp_i += 1
                self.engine.note(tp, i, max(0.15, self.step_s() * every * 1.5), self.hz(n), amp, lvl)
                self.emit(tp, "arp", dur=round(self.step_s() * every, 3), **self.pitch_of(n))
        elif pat in ROLLS[self.metre()]:
            chord = self.full or self.voicing
            if not chord:
                return
            # a five-string banjo's: the chord's notes from G3 to A4 (its D, G, B and D strings, low
            # frets), the thumb's drone the home note near its short fifth string's G4
            pcs = {n % 12 for n in chord}
            up = [n for n in range(55, 70) if n % 12 in pcs] or sorted({n + 12 for n in chord})
            low, mid, top = up[0], up[len(up) // 2], up[-1]
            key = music.KEYS.index(s["key"])
            drone = min((n for n in range(62, 74) if n % 12 == key), key=lambda n: abs(n - 67))
            roll = ROLLS[self.metre()][pat]
            at = k % len(roll)
            finger = roll[at]
            if finger == ".":
                return
            if finger == "T":
                n = drone if roll[:at + 1].count("T") % 2 else low
            else:
                n = mid if finger == "I" else top
            self.written = 1
            self.engine.note(tp, i, max(0.2, self.step_s() * 3), self.hz(n), amp * (1.0 if k % 4 == 0 else 0.75), lvl)
            self.emit(tp, "arp", dur=round(self.step_s(), 3), **self.pitch_of(n))
        elif (throw := self.throw("glint")).chance(0.08 + 0.3 * dens):
            c = self.center()
            n = throw.pick(self.scale_notes(int(c + 24), int(c + 36)) or [int(c + 24)])
            if n is None:
                return
            self.written = 1
            throw.settle(n)
            self.engine.note(tp, i, 0.4, self.hz(n), amp * 0.5, lvl)
            self.emit(tp, "glint", **self.pitch_of(n))

    def shaped_melody(self, t: float) -> None:
        """Motifs and phrases (ambient/melody.py), or the Tune line's break (ambient/breaks.py), as planned bar by
        bar. A break's note may say how it is played (the fifth item): see play_strung, and a struck voice's grace
        note into a note slid into."""
        v = self.voice("melody")
        source = self.breaker if self.breaker is not None else self.melodist
        for item in source.at(self.steps):
            note, length, vel, frac = item[:4]
            self.written, how = length, item[4] if len(item) > 4 else None
            if v == OFF:
                continue
            if self.jig and self.breaker is not None:
                frac, length = self.jig_timing(frac, length)
            at = t + frac * self.step_s()  # a thirty-second falls between the sixteenths
            amp = 0.09 * trim("melody", v) * phrase_trim(v) * (0.55 + 0.45 * vel)
            if self.strung(v):
                dur = length * self.step_s()
                self.play_strung(at, note, dur, amp, how)
                self.emit(at, "melody", lead=item, dur=round(dur, 3), **self.pitch_of(note))
                continue
            dur = max(length * self.step_s() * 0.95, MELODY_RING.get(v, 0.06))
            if how and how.startswith("slide-in"):  # a grace note from below, just before
                bend = int(how.split(":")[1]) if ":" in how else 2
                self.engine.note(max(0.0, at - GRACE_S), instr("melody", v), GRACE_S * 1.2, self.hz(note - bend),
                                 amp * 0.6, LEVEL["melody"])
            self.engine.note(at, instr("melody", v), dur, self.hz(note), amp, LEVEL["melody"])
            self.emit(at, "melody", lead=item, dur=round(dur, 3), **self.pitch_of(note))

    def strung(self, voice: str) -> tuple[int, tuple[int, ...]] | None:
        """The melody's instrument that plays a voice by string, and its strings; None: it is not played so."""
        return samples.strung("melody", voice)

    def hand_on(self) -> tuple[int, Hand]:
        """The melody's instrument that is played by string, and the hand on it."""
        inst, strings = self.strung(self.voice("melody"))
        if self.fingers is None or self.fingers.strings != strings:
            self.fingers = Hand(strings)
        return inst, self.fingers

    def play_strung(self, at: float, note: int, length_s: float, amp: float, how: str | None = None) -> None:
        """A melody note on a string of the voice's (the dobro's): it rings until that string is picked again (or
        samples.RING_S). `how` (the Tune line's): slid from the note the string holds, hammered on or pulled off from it (no
        pick: HAMMER_S to the new pitch), picked below and slid up (slide-in:N), a double stop's added note (on another
        string), or picked; what the string cannot do is picked (ambient/strings.py). None: the hand's own habits. Now and
        then it slides from the string's last note instead of a new pick, or is picked below its pitch and slid up (SLIDE,
        SLIDE_IN)."""
        inst, hand = self.hand_on()
        if how is None:
            k = hand.pick(note)
            legato = (hand.live(k, at) and 0 < abs(note - hand.held[k][0]) <= 4
                      and self.throw("slide", rng=self.hand).chance(SLIDE))
            bend = 0
            if not legato and length_s >= 0.2 and (throw := self.throw("slide-in", rng=self.hand)).chance(SLIDE_IN):
                bend = throw.pick([1, 2])
        else:
            k, legato = hand.take(at, note, how)
            bend = int(how.split(":")[1]) if how.startswith("slide-in") and ":" in how else 0
        p1, held = inst + (k + 1) / 10, hand.held.get(k)  # held per string: a new note on it replaces, or ties to, the last
        if legato:
            glide = HAMMER_S if how in ("hammer", "pull") else SLIDE_S * abs(note - held[0])
            start = max(held[1] + 0.03, at - glide)  # hold, then slide, arriving on the beat
            self.engine.note(start, p1, -1, self.hz(note), amp, LEVEL["melody"], 0, at - start)
        else:
            # before a pick on a string: stop the note it holds if that may still sound (else Csound ties the pick into
            # it). A stop for a note that has already ended does nothing (Csound says it found none)
            if held is not None and at - held[1] < samples.RING_S + STOP_MARGIN_S:
                self.engine.note(at, -p1, 0)
            self.engine.note(at, p1, -1, self.hz(note), amp, LEVEL["melody"], bend, SLIDE_S * bend)
        hand.held[k] = (note, held[1] if legato else at)

    def melody(self, t: float) -> None:
        s = self.state
        self.next_melody = t + max(0.15, self.luck("gap").expovariate(1 / melody_gap(s["shape"]["notes"])))
        v = self.voice("melody")
        if v == OFF:
            return
        notes = self.scale_notes(*self.compass())
        if not notes:
            return
        chord, throw = self.full or self.voicing, self.throw("pitch")
        rng = throw.rng
        if throw.told in notes:
            note = throw.told
        elif chord and rng.random() < 0.3:
            tones = [n for n in notes if n % 12 in {m % 12 for m in chord}]
            ref = self.mel_note if self.mel_note is not None else notes[len(notes) // 2]
            note = min(tones or notes, key=lambda n: abs(n - ref))
        elif self.mel_note in notes:
            i = notes.index(self.mel_note) + rng.choice([-3, -2, -1, -1, 1, 1, 2, 3])
            note = notes[int(clamp(i, 0, len(notes) - 1))]
        else:
            note = rng.choice(notes)
        self.mel_note = note
        throw.settle(note)
        if v in MELODY_STEPS:
            dur = self.step_s() * self.luck("length").randint(*MELODY_STEPS[v])
        else:
            dur = self.luck("length").uniform(*MELODY_DUR[v])
        self.written = dur / self.step_s()
        amp = 0.09 * trim("melody", v) * self.luck("level").uniform(0.6, 1)
        if self.strung(v):
            self.play_strung(t, note, dur, amp)
        else:
            self.engine.note(t, instr("melody", v), dur, self.hz(note), amp, LEVEL["melody"])
        self.emit(t, "melody", dur=round(dur, 3), **self.pitch_of(note))

    # Texture: a held note, changed when its voice changes

    def sync_texture(self, now: float) -> None:
        v = self.state["layers"]["texture"]["voice"]
        want = None if v == OFF else instr("texture", v)
        if want == self.texture:
            return
        if self.texture is not None:
            self.engine.note(now, -(self.texture + 0.1), 1)
        if want is not None:
            self.engine.note(now, want + 0.1, -1)
        self.texture = want

    def silence_texture(self) -> None:
        """Release the held texture (on stop)."""
        if self.texture is not None:
            self.engine.note(self.engine.time(), -(self.texture + 0.1), 1)
            self.texture = None
