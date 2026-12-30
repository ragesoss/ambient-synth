"""The recorded instruments: real ones, from recordings/ (made by tools/cut_recordings.py).

A recorded voice keeps its name and plays the same patterns as any other. Its recording is fetched when the voice is
chosen; until it is in, and if it cannot be fetched, the voice plays its synthesized model (ambient/sounds.py).

A note plays the sample nearest in pitch at its exact frequency, so just intonation works as for every voice. Each
recording gets up to three instrument numbers, one per way of calling it: struck notes (melody, rhythm part, struck
chords) at 200 + n, bass notes at 300 + n, and, for one that slides (the dobro), the melody's notes at 400 + n: held by
string (a fraction of the number), tied to slide. n is its place in SAMPLES. At 600 + n is a struck note that says how it
is played, for a genre's band (ambient/genres.py), at 700 + n one that says how it is blown, for the horns, at 800 + n a string of
an electric guitar that goes into one amplifier with the others of its part, and at 900 + n a stroke on a drum kit.
"""

import json
import math
from collections import Counter
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Horn:
    """What a horn's player does to its recording, when somebody says how a note is blown (the instrument at 700 + n). It was recorded
    at one loudness, and each of its samples is as loud as it happened to be."""
    shakes: float  # how fast its vibrato goes, Hz
    partials: tuple[float, float]  # up to which of its partials it is heard, blown as softly and as hard as can be
    even: tuple[float, ...]  # dB, for each sample: with these it is about as loud on every key


@dataclass(frozen=True)
class Sample:
    about: str
    # seconds to fade 60 dB, for a plucked recording that settles into a quiet loop; None: as recorded
    decay: float | None = None
    # the melody plays it by string: notes ring until their string is picked again, and slide
    # (ambient/conductor.py, Strings); the strings' open notes, highest first
    strings: tuple[int, ...] | None = None
    horn: Horn | None = None
    kit: bool = False  # drums: each sample is a stroke, and says which and how hard (recordings/recordings.json)
    wired: bool = False  # an electric one: it was recorded by itself, and is heard through an amplifier (Speaker, and instr 7, in ambient/orc/ambient.orc)


# name -> what it is; its sound is recordings/<name>.flac
SAMPLES = {
    "fiddle": Sample("Recorded: a fiddle (FluidR3 GM)."),
    "banjo": Sample("Recorded: a five-string banjo."),
    "guitar": Sample("Recorded: a steel-string acoustic guitar."),
    "nylon": Sample("Recorded: a nylon-string classical guitar (FluidR3 GM).", 3.5),
    "harmonica": Sample("Recorded: a chromatic harmonica in C."),
    "dobro": Sample("Recorded: a squareneck resonator guitar, in open G.", strings=(62, 59, 55, 50, 47, 43)),
    "upright": Sample("Recorded: an upright bass, plucked."),
    "trumpet": Sample("Recorded: a trumpet (FluidR3 GM).", horn=Horn(5.7, (3.5, 24), (5.5, 3, 3.3, 2.2, 2, 2))),
    "clarinet": Sample("Recorded: a clarinet (FluidR3 GM).", horn=Horn(6.1, (4.5, 20), (3.5, 3.5, 1.8, 0, 3.2, 1, 1.9, -2, -1.2, -1.6, -3.2, -2.2, -0.5, -3.5))),
    "trombone": Sample("Recorded: a trombone (FluidR3 GM).", horn=Horn(5.2, (4, 30), (8, 1.7, 3, 0.2, 0, 0.5, -2.4, -1, -1.9, -1.6, -1.3, -1.5, -1.5))),
    "tuba": Sample("Recorded: a tuba (FluidR3 GM).", horn=Horn(4.8, (4, 16), (4, 3.9, 2.6, 0.5, 0.3, -3.5, -2, -2))),
    "electric": Sample("Recorded: an electric guitar (FreePats), through a clean amplifier's loudspeaker.", wired=True),
    "kit": Sample("Recorded: a jazz drum kit, played with sticks (Virtuosity Drums).", kit=True),
    "mandolin": Sample("Recorded: a mandolin."),
}
INDEX = {name: n for n, name in enumerate(SAMPLES)}
# How long each sample of a recording that begins slowly takes to speak, ms: to 70% of its level a quarter of a second on
SPEAKS = {"fiddle": (110, 123, 101, 136, 89, 160, 55, 150, 104, 51, 160, 160, 109, 160), "harmonica": (23, 40, 20, 18, 37, 40, 16, 21, 18, 24, 40, 31),
          "trumpet": (10, 12, 7, 4, 4, 2), "clarinet": (75, 59, 61, 46, 26, 33, 51, 33, 25, 26, 11, 22, 17, 18),
          "trombone": (28, 50, 41, 87, 46, 39, 53, 88, 32, 62, 47, 46, 38), "tuba": (26, 20, 33, 40, 59, 27, 26, 15),
          "electric": (14,) * 14}  # (this one speaks at once: it is how long its pick is heard, which a string that is hammered does not have)

# where each sample is in its file (samples from its start, at 48000 a second), the keys it is for, the frequency it
# sounds at when read as it is, its gain, and its loop, if it has one
PARTS = json.loads((Path(__file__).parent.parent / "recordings" / "recordings.json").read_text())
KEYMAP, FACTS, SOUND = 1000, 1100, 2000  # Csound's table numbers: a recording's sample for each key; each sample's
#   root, gain, loop start and loop length; each sample's sound

# Which voices are recorded: (part, voice) -> the recording, and its loudness trim in dB, to the synthesized
# voices' levels
VOICES = {
    ("melody", "Fiddle"): ("fiddle", 7.6), ("melody", "Banjo"): ("banjo", 23.5),
    ("melody", "Acoustic guitar"): ("guitar", 28.4), ("melody", "Nylon guitar"): ("nylon", 25.0),
    ("melody", "Harmonica"): ("harmonica", 20.7), ("melody", "Dobro"): ("dobro", 27.4),
    ("pad", "Acoustic guitar"): ("guitar", 29.1), ("pad", "Nylon guitar"): ("nylon", 23.1),
    ("pad", "Banjo"): ("banjo", 26.8),
    ("pulse", "Banjo"): ("banjo", 23.5), ("pulse", "Acoustic guitar"): ("guitar", 21.0), ("pulse", "Harmonica"): ("harmonica", 17.9),
    ("bass", "Upright"): ("upright", 23.4),
    ("melody", "Trumpet"): ("trumpet", 16.0), ("melody", "Clarinet"): ("clarinet", 11.0), ("melody", "Trombone"): ("trombone", 13.0),
    ("pulse", "Clarinet"): ("clarinet", 11.0), ("pulse", "Trombone"): ("trombone", 13.0), ("bass", "Tuba"): ("tuba", 11.0),
    ("melody", "Electric guitar"): ("electric", 36.2), ("pulse", "Electric guitar"): ("electric", 29.2), ("pulse", "Dobro"): ("dobro", 22.0), ("pad", "Electric guitar"): ("electric", 37.3),
    ("drums", "Jazz kit"): ("kit", 16.5),
    ("melody", "Mandolin"): ("mandolin", 32.3), ("pad", "Mandolin"): ("mandolin", 29.0), ("pulse", "Mandolin"): ("mandolin", 28.3),
}
# A mandolin's chop is one stroke over all its strings, damped at once, and was recorded as that, three times for each chord. These lie below the keys that it has, by
# the chord's root (tools/cut_mandolin.py). They are major chords; whatever else there is to be chopped is struck string by string. How loud one is, dB beside a chord of four strings
CHOPS = {("pad", "Mandolin"): (3, 5.2)}
CHOP_S = 0.4

# Melody voices playing phrases, against their scattered level (dB), as PHRASE in ambient/sounds.py
PHRASE: dict[str, float] = {"Fiddle": 9.1, "Banjo": 1.6, "Acoustic guitar": -1.1, "Nylon guitar": 0.1,
                            "Harmonica": 4.7, "Dobro": -2.1, "Trumpet": 4.7, "Clarinet": 4.7, "Trombone": 4.7, "Electric guitar": -1.0}

# The recordings that are in: the page says so as each arrives (ambient/app.py)
LOADED: set[str] = set()

STRUCK, BASS, STRUNG, SAID, BREATH, WIRED, KIT = 200, 300, 400, 600, 700, 800, 900
RING_S = 4.0  # a note held by string sounds at most this long

# A recorded kit's drums: how loud one is that is struck as hard as can be, dB beside the snare drum; where it stands, 0 (left) to 1; and how much brighter
# than it was recorded it is made, dB above 3 kHz, as whoever mixes a rock band does
DRUMS = {"kick": (1, 0.5, 12), "snare": (0, 0.46, 3), "rim": (-9, 0.42, 0), "hat": (-13, 0.68, 0), "ohat": (-9, 0.68, 0), "ride": (-14, 0.3, 0),
         "crash": (-4, 0.62, 0), "high tom": (0, 0.6, 3), "low tom": (0, 0.36, 3), "roll": (-2, 0.46, 0), "block": (-9, 0.38, 0), "boom": (1, 0.5, 0)}
# In a genre whose drummer plays otherwise (its pattern for the drums) that is another mix: each drum is as loud as the modelled kit's that the genre was made with, and none is
# brightened. None: not from this kit, which was played with sticks
MIXED: dict[str, dict[str, tuple | None]] = {
    "Riddim": {"kick": (2, 0.5, 0), "snare": (-7.5, 0.46, 0), "rim": (-18.3, 0.42, 0), "hat": (-23, 0.68, 0), "ohat": (-14, 0.68, 0), "high tom": (4, 0.6, 0), "low tom": (3, 0.36, 0)},
    "New Orleans": {"boom": (2.5, 0.5, 0), "snare": (-7.7, 0.46, 0), "rim": (-18.5, 0.42, 0), "roll": (-0.5, 0.46, 0), "block": (-13.5, 0.38, 0), "crash": (-6.7, 0.62, 0),
                    "high tom": (3.6, 0.6, 0), "low tom": (3.8, 0.36, 0)},
    "Bossa nova": {"snare": None, "rim": (-18.4, 0.42, 0)},  # brushes: the modelled snare drum, struck very softly, is nearer to them
}
BIG = 0.6  # a parade's bass drum is the kit's, read so much slower
TOMS = {"high tom": 183.0, "low tom": 117.0}  # Hz
CHOKED = 0.25  # s: a cymbal that a hand takes hold of at once

_BODIES = f"""
; ---- the recorded instruments (ambient/samples.py): p1 - {STRUCK}, - {BASS} or - {STRUNG} is the recording ----

; the sample nearest a key, at a frequency: read with a cubic curve between its points, round its loop if it has one
opcode Recording, a, kii
  kHz, iKey, iP xin
  iN = table(iKey, {KEYMAP} + iP)
  iFrom = table(iN, {FACTS} + 2)
  iLoop = table(iN, {FACTS} + 3)
  aStep upsamp kHz / table(iN, {FACTS}) * (48000 / sr)
  aAt integ aStep
  if iLoop > 0 then
    aOver limit aAt - iFrom, 0, 1e12
    aAt = aAt - aOver + aOver % iLoop
  endif
  aS table3 aAt, {SOUND} + iN
  xout aS * table(iN, {FACTS} + 1)
endop

; a plucked recording's fade: 60 dB over its decay time (giDecay; 0: as recorded)
opcode Fade, k, i
  iP xin
  iDec = giDecay[iP]
  kD expseg 1, max(iDec, 0.01), 0.001
  xout (iDec > 0 ? kD : 1)
endop

instr {{struck}} ; a struck note: p4 Hz, p5 level, p6 whose level (Lvl)
  iP = int(p1) - {STRUCK}
  iKey = limit(round(69 + 12 * log2(p4 / 440)), 0, 127)
  iRel = min(0.08, p3 * 0.3)
  kE linseg 1, max(p3 - iRel, 0.01), 1, iRel, 0
  kE = kE * Fade(iP)
  aS = p5 * Recording(p4, iKey, iP)
  if giWired[iP] > 0 then
    aS Speaker aS, 0.5, 0, 0
  endif
  aL, aR Place aS * kE * Lvl(p6), random:i(0.3, 0.7)
  Send aL, aR, 0.85, 0.6, 0.35
endin

; the same, from further on: iOn of the recording's slow beginning (0 to 1) left out
opcode RecordingOn, a, kiii
  kF, iKey, iP, iOn xin
  iN = table(iKey, {KEYMAP} + iP)
  iFrom = table(iN, {FACTS} + 2)
  iLoop = table(iN, {FACTS} + 3)
  aStep upsamp kF / table(iN, {FACTS}) * (48000 / sr)
  aAt integ aStep
  aAt = aAt + iOn * table(iN, {FACTS} + 4)
  if iLoop > 0 then
    aOver limit aAt - iFrom, 0, 1e12
    aAt = aAt - aOver + aOver % iLoop
  endif
  aS table3 aAt, {SOUND} + iN
  xout aS * table(iN, {FACTS} + 1)
endop

instr {{said}} ; a struck note that says how it is played: p4 Hz, p5 level, p6 whose level (Lvl), and after the point its
  ; place (0: anywhere), p7 how much of its recording's slow beginning is left out, 0 to 1, p8 the semitones that it
  ; comes from (0: none), p9 its vibrato, cents
  iP = int(p1) - {SAID}
  iKey = limit(round(69 + 12 * log2(p4 / 440)), 0, 127)
  iRel = min(0.08, p3 * 0.3)
  kE linseg (p7 > 0 ? 0 : 1), 0.012, 1, max(p3 - iRel - 0.012, 0.01), 1, iRel, 0
  kE = kE * Fade(iP)
  if p3 > 0.8 && giDecay[iP] == 0 && table:i(table:i(iKey, {KEYMAP} + iP), {FACTS} + 3) > 0 then  ; a bow, or breath: a long note swells and lets go
    kSwell linseg 0.72, 0.4 * p3, 1, 0.6 * p3, 0.62
    kE = kE * kSwell
  endif
  kFrom linseg 1, 0.03 + 0.025 * abs(p8), 0, 1, 0
  kVib linseg 0, 0.15, 0, 0.25, 1, 1, 1
  kSemis = p8 * kFrom * kFrom * (3 - 2 * kFrom) + p9 / 100 * kVib * sin(2 * $M_PI * 5.6 * timeinsts:k())
  aS = p5 * RecordingOn(p4 * 2 ^ (kSemis / 12), iKey, iP, p7)
  if giWired[iP] > 0 then
    aS Speaker aS, gkBright, 0, 0
  endif
  iPlace = frac(p6)
  aL, aR Place aS * kE * Lvl(int(p6)), (iPlace > 0 ? iPlace : random:i(0.3, 0.7))
  Send aL, aR, 0.85, 0.6, 0.35
endin

instr 90, {{wired}} ; an electric guitar's string, when somebody says how it is struck (an Amp, in ambient/genres.py). It goes into its part's amplifier (instr 7) and sets
  ; that: p4 Hz, p5 the level that is to come out, p6 whose level (Lvl), and after the point its place, p7 how much of the pick is left out, 0 to 1 (a string that is hammered
  ; or tapped has none), p8 the semitones that it comes from, p9 its vibrato, cents; and after the desk's four p14 how hard it is struck, 0 to 1, p15 how much of a hand
  ; lies on it, p16 how far the amplifier is turned up, 0 to 1, p17 1: it is only touched, over half its length, and has a harmonic's few partials, p18 1: the other
  ; guitar. 90 has no recording: it plucks a string of its own
  iWho = int(p6)
  iRow = 10 * iWho
  tabw_i p5, iRow, giRig
  tabw_i (frac(p6) > 0 ? frac(p6) : 0.5), iRow + 1, giRig
  iKnob = 0
  while iKnob < 4 do
    tabw_i pindex(10 + iKnob), iRow + 2 + iKnob, giRig
    iKnob += 1
  od
  tabw_i p16, iRow + 6, giRig
  tabw_i p18, iRow + 7, giRig
  tabw_i max(tab_i(iRow + 8, giRig), times:i() + p3 + 2), iRow + 8, giRig
  if active:i(7 + iWho) == 0 then
    schedule 7 + iWho, 0, -1
  endif
  iHard = limit(p14, 0.05, 1.4)
  iRel = min(0.04, 0.3 * p3)
  aE linseg (p7 > 0 ? 0 : 1), 0.003, 1, max(p3 - iRel - 0.003, 0.005), 1, iRel, 0
  kFrom linseg 1, 0.02 + 0.02 * abs(p8), 0, 1, 0
  kVib linseg 0, 0.25, 0, 0.35, 1, 1, 1
  kF = p4 * 2 ^ ((p8 * kFrom * kFrom * (3 - 2 * kFrom) + p9 / 100 * kVib * sin(2 * $M_PI * 5.2 * timeinsts:k())) / 12)
  if p1 < 100 then
    aS pluck 0.9, kF, p4, 0, 1
  else
    ; the other guitar has the samples of other keys: no string of one sounds like one of the other. And what is hammered has its own key's or a neighbour's, for
    ; it comes again and again, and no two strokes are the same
    iKey = round(69 + 12 * log2(p4 / 440)) + 3 * p18 + (p7 > 0 ? floor(random:i(-2, 3)) : 0)
    aS = 14 * RecordingOn(kF, limit(iKey, 0, 127), int(p1) - {WIRED}, max(p7, p17))
  endif
  aS butterlp aS, 600 * 16 ^ iHard  ; the softer, the duller
  if p15 > 0 then
    aS butterlp aS, 4500 - 3300 * p15
    aS = aS * expseg:a(1, 0.1, 0.3, max(p3, 0.1), 0.05)
  endif
  if p17 > 0 then
    aS butterlp aS, 2.2 * p4
    aS butterlp aS, 3.5 * p4
  endif
  aS = aS * aE * iHard
  if iWho == 1 then
    gaWire1 += aS
  elseif iWho == 2 then
    gaWire2 += aS
  else
    gaWire0 += aS
  endif
endin

instr {{kit}} ; a stroke on a recorded drum or cymbal: p4 level, p5 which sample, p6 how fast it is read (1: as it was), p7 where it stands, p8 how much brighter
  ; than it was, dB above 3 kHz, p9 1: a kick, 2: a hi-hat, which the next stroke on it cuts off, 3: a roll, which grows until it stops
  aS = p4 * Recording(p6, p5, int(p1) - {KIT}) * gkDrums * linseg:a(1, max(p3 - 0.03, 0.001), 1, 0.03, 0)
  if p8 != 0 then
    aS rbjeq aS, 3000, ampdb(p8), 0.7, 1, 12
  endif
  if p9 == 1 then
    gkKick init i(gkKick) + 1
  elseif p9 == 2 then
    gkHat init i(gkHat) + 1
    iMine = i(gkHat)
    kOpen lineto (gkHat > iMine ? 0 : 1), 0.02
    aS = aS * interp(kOpen, 1)
  elseif p9 == 3 then
    aS = aS * linseg:a(0.55, p3, 1)
  endif
  aL, aR Place aS, p7
  Hit aL, aR, 0.2
endin

instr {{breath}} ; a horn, when somebody says how it is blown (a Breath, in ambient/genres.py): p4 Hz, p5 level, p6 whose level (Lvl), and
  ; after the point its place, p7 how much of its recording's slow beginning is left out, 0 to 1, p8 the semitones that it comes from,
  ; p9 its vibrato where that is widest, cents; and after the desk's four p14 how hard it is blown, 0 to 1, p15 1: on from the note before,
  ; with no tongue, p16 how long it takes to come from p8, s (0: it is quick about it), p17 the semitones that it falls off as it ends, p18
  ; how much it growls, 0 to 1
  iP = int(p1) - {BREATH}
  iKey = limit(round(69 + 12 * log2(p4 / 440)), 0, 127)
  iLong = min(p3, 1)
  ; the breath. A note that lasts is leant on, let go of a little, and grows again to its end
  iUp = (p15 > 0 ? 0.03 : 0.007)
  iFalls = (p17 > 0 ? min(0.32, 0.6 * p3) : 0)
  iRel = (p17 > 0 ? iFalls : min(0.045, 0.3 * p3))
  kE linseg 0, iUp, 1, max(p3 - iUp - iRel, 0.005), 1, iRel, 0
  kE = sin(kE * $M_PI_2)  ; (so that two notes of one breath are together as loud as one)
  kSwell linseg 1, 0.05, 1, 0.25 * iLong, 1 - 0.22 * iLong, max(0.85 * p3 - 0.05 - 0.25 * iLong, 0.01), 1, max(0.15 * p3, 0.01), 0.88
  ; the pitch: where it comes from, the lips that find it, a vibrato that comes late and is widest at the end, and where it falls
  kFrom linseg 1, (p16 > 0 ? p16 : 0.03 + 0.02 * abs(p8)), 0, 1, 0
  kFind linseg (p15 > 0 ? 0 : 0.3), 0.035, 0, 1, 0
  kWide linseg 0, 0.3 * iLong, 0, max(p3 - 0.3 * iLong, 0.01), 1, 1, 1
  kShake = kWide * sin(2 * $M_PI * giShakes[iP] * random:i(0.95, 1.06) * timeinsts:k())
  kFall linseg 0, max(p3 - iFalls, 0.005), 0, max(iFalls, 0.01), 1
  kSemis = p8 * kFrom * kFrom * (3 - 2 * kFrom) - kFind + p9 / 100 * kShake - p17 * kFall * kFall + jspline:k(0.05, 1.5, 4)
  aS = p5 * RecordingOn(p4 * 2 ^ (kSemis / 12), iKey, iP, p7)
  ; the harder, the brighter; and it takes a moment to open
  iOpen = giDull[iP] * (giBrightest[iP] / giDull[iP]) ^ limit(p14, 0, 1)
  kOpens linseg (p15 > 0 ? 0.8 : 0.4), 0.05, 1, 1, 1
  aS butterlp aS, limit(p4 * iOpen * kOpens * kSwell * (0.6 + 0.8 * gkBright) * (1 + p9 / 250 * kShake), 300, 16000)
  if p18 > 0 then
    aS = aS * (1 - 0.4 * p18 * (1 + sin(2 * $M_PI * 27 * timeinsts:k() + 2 * jspline:k(1, 5, 11))))
  endif
  kLoud = kE * kSwell * (1 + p9 / 500 * kShake) * ampdb(table:i(table:i(iKey, {KEYMAP} + iP), {FACTS} + 5))
  iPlace = frac(p6)
  aL, aR Place aS * kLoud * Lvl(int(p6)), (iPlace > 0 ? iPlace : random:i(0.3, 0.7))
  Send aL, aR, 0.85, 0.55, 0.25
endin

instr {{strung}} ; a note held on a string (p1's fraction): p4 Hz, p5 level, p6 whose level (Lvl), p7 slide-in
  ; (semitones below, 0: none), p8 slide time (s). Held (p3 < 0) until the string is picked again (-p1) or {RING_S:g} s
  ; have passed; a note tied to it (the same p1) slides there from wherever the string is, with no new pick
  iStart = p4 * 2 ^ (-p7 / 12)
  kTarget = p4
  iHalf = max(p8, 0.005) / 3
  tigoto Sounding
  iP = int(p1) - {STRUNG}
  iKey = limit(round(69 + 12 * log2(p4 / 440)), 0, 127)
  iPan random 0.3, 0.7
  kF portk kTarget, iHalf, iStart
  kE linsegr 1, 3600, 1, 0.04, 0
  kAge timeinsts
  aS = p5 * Recording(kF, iKey, iP)
Sounding:
  if kAge > {RING_S:g} then
    turnoff
  endif
  aL, aR Place aS * kE * Lvl(p6), iPan
  Send aL, aR, 0.85, 0.6, 0.35
endin

instr {{bass}} ; a bass note: p4 Hz, p5 level, p6 attack, p7 release, p8 chord, p9 accent
  iP = int(p1) - {BASS}
  iKey = limit(round(69 + 12 * log2(p4 / 440)), 0, 127)
  kE Env min(p6, 0.02), max(p3 - min(p6, 0.02) - p7, 0.01), p7
  kE = kE * Cut(p8) * Fade(iP)
  if kE == 0 && timeinsts() > 1 then
    turnoff
  endif
  aS = p5 * Recording(p4, iKey, iP)
  aS = aS * kE * gkBass
  Send aS * 0.7, aS * 0.7, 1, 0.15, 0
endin
"""


def _rows() -> list[tuple[str, dict]]:
    """Every sample of every recording, in the order of their numbers."""
    return [(name, part) for name in SAMPLES for part in PARTS[name]]


def orchestra() -> str:
    """The Csound code for the recorded instruments. Their sound comes later, a recording at a time (`parts`)."""
    def table(n: int, values: list) -> str:
        return f"giT{n} ftgen {n}, 0, -{len(values)}, -2, " + ", ".join(f"{v:.9g}" for v in values)

    def nums(base: int, names) -> str:
        return ", ".join(str(base + INDEX[n]) for n in names)

    rows, lines = _rows(), []
    for name, n in INDEX.items():
        own = [(i, part["keys"]) for i, (of, part) in enumerate(rows) if of == name]
        lines.append(table(KEYMAP + n, [min(own, key=lambda o: max(o[1][0] - key, key - o[1][1]))[0] for key in range(128)]))
    loops = [part.get("loop", [0, 0]) for _, part in rows]
    lines += [table(FACTS, [part["root"] for _, part in rows]), table(FACTS + 1, [part["gain"] for _, part in rows]),
              table(FACTS + 2, [a for a, _ in loops]), table(FACTS + 3, [b - a for a, b in loops]),
              table(FACTS + 4, [48 * ms for name in SAMPLES for ms in SPEAKS.get(name, [0] * len(PARTS[name]))]),
              table(FACTS + 5, [dB for name, s in SAMPLES.items() for dB in (s.horn.even if s.horn else [0] * len(PARTS[name]))])]
    horns = [s.horn or Horn(1, (1, 1), ()) for s in SAMPLES.values()]
    for array, values in (("giShakes", [h.shakes for h in horns]), ("giDull", [h.partials[0] for h in horns]), ("giBrightest", [h.partials[1] for h in horns])):
        lines.append(f"{array}[] fillarray " + ", ".join(f"{x:g}" for x in values))
    lines.append("giDecay[] fillarray " + ", ".join(f"{s.decay or 0:g}" for s in SAMPLES.values()))
    lines += ["giWired[] fillarray " + ", ".join(f"{s.wired:d}" for s in SAMPLES.values()), "gkHat init 0"]
    pitched = [name for name, s in SAMPLES.items() if not s.kit]
    bass = [s for (layer, _), (s, _) in VOICES.items() if layer == "bass"]
    bodies = _BODIES.replace("{struck}", nums(STRUCK, pitched)).replace("{bass}", nums(BASS, bass)).replace("{said}", nums(SAID, pitched))
    bodies = bodies.replace("{breath}", nums(BREATH, [n for n, s in SAMPLES.items() if s.horn])).replace("{wired}", nums(WIRED, [n for n, s in SAMPLES.items() if s.wired]))
    bodies = bodies.replace("{kit}", nums(KIT, [n for n, s in SAMPLES.items() if s.kit]))
    return "\n".join(lines) + "\n" + bodies.replace("{strung}", nums(STRUNG, [n for n, s in SAMPLES.items() if s.strings]))


def parts(name: str) -> list[list[int]]:
    """Where a recording's sound goes, once its file is decoded: [Csound's table, from, length] for each sample."""
    return [[SOUND + i, part["at"], part["length"]] for i, (of, part) in enumerate(_rows()) if of == name]


def slow(name: str, midi: int) -> float:
    """How long a recording's sample for a key takes to speak, s."""
    return next((ms / 1000 for ms, part in zip(SPEAKS.get(name, ()), PARTS[name]) if part["keys"][0] <= midi <= part["keys"][1]), 0.0)


def stroke(name: str, part: str, v: float, hz: float, turns: Counter, genre: str = "", seconds: float = 0.0) -> tuple[float, tuple] | None:
    """A stroke on a recorded kit, `v` how hard: how long it sounds, s, and the values of its note. It has the sample that was struck about as hard, and of those that
    were each in its turn (`turns`: whose it was, for each drum), so that no two that follow each other are the same. A kick at another pitch (Hz) is a tom.
    `genre`: the pattern that it is in (MIXED). `seconds`: how long, if it is a roll. None: there is no such drum, or not for this."""
    drum = min(TOMS, key=lambda t: abs(math.log(hz / TOMS[t]))) if part == "kick" and hz else {"choke": "crash", "clap": "snare"}.get(part, part)
    how = MIXED.get(genre, {}).get(drum, DRUMS.get(drum))
    its = [(i, *p["stroke"], p["length"]) for i, p in enumerate(PARTS[name]) if p["stroke"][0] == ("kick" if drum == "boom" else drum)]
    if not its or not how:
        return None
    as_hard = min({hard for _, _, hard, _ in its}, key=lambda x: abs(x - v))
    its = [x for x in its if x[2] == as_hard]
    turns[drum] += 1
    i, _, _, length = its[turns[drum] % len(its)]
    level, place, brighter = how
    fast = hz / TOMS[drum] if drum in TOMS else BIG if drum == "boom" else 1.0
    whole = length / 48000 / fast
    return CHOKED if part == "choke" else min(seconds or whole, whole), (
        10 ** (level / 20) * v, i, fast, place, brighter, {"kick": 0 if hz else 1, "boom": 1, "hat": 2, "ohat": 2, "roll": 3}.get(part, 0))


def chop(layer: str, voice: str, pcs: list[int], turns: Counter) -> int | None:
    """The key that has a voice's chop of a chord (CHOPS), one after the other in turn. None: it has none, or its recording is not in."""
    third, fifth = ((pcs[0] + x) % 12 in pcs for x in (4, 7))
    if not (sampled(layer, voice) and (layer, voice) in CHOPS and third and fifth):
        return None
    turns["chop"] += 1
    return pcs[0] % 12 + 12 * (turns["chop"] % CHOPS[layer, voice][0])


def wanted(layers: dict, others: tuple = ()) -> list[str]:
    """The recordings these layers' voices play, and those of `others` (a part and a voice each), that are not in yet."""
    those = [*((k, v["voice"]) for k, v in layers.items()), *others]
    names = {VOICES[x][0] for x in those if x in VOICES}
    return sorted(names - LOADED)


def sampled(layer: str, voice: str) -> str | None:
    """The recording a voice plays now, if it has one and its font is in."""
    v = VOICES.get((layer, voice))
    return v[0] if v and v[0] in LOADED else None


def instrument(layer: str, voice: str) -> int | None:
    s = sampled(layer, voice)
    if s is None:
        return None
    return (BASS if layer == "bass" else STRUCK) + INDEX[s]


def strung(layer: str, voice: str) -> tuple[int, tuple[int, ...]] | None:
    """For a melody voice played by string (the dobro): its held instrument and its strings."""
    s = sampled(layer, voice)
    if layer != "melody" or s is None or not SAMPLES[s].strings:
        return None
    return STRUNG + INDEX[s], SAMPLES[s].strings


def trim_db(layer: str, voice: str) -> float:
    return VOICES[(layer, voice)][1]
