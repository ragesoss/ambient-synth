"""The recorded instruments: real ones, from recordings/ (made by tools/cut_recordings.py).

A recorded voice keeps its name and plays the same patterns as any other. Its recording is fetched when the voice is
chosen; until it is in, and if it cannot be fetched, the voice plays its synthesized model (ambient/sounds.py).

A note plays the sample nearest in pitch at its exact frequency, so just intonation works as for every voice. Each
recording gets up to three instrument numbers, one per way of calling it: struck notes (melody, rhythm part, struck
chords) at 200 + n, bass notes at 300 + n, and, for one that slides (the dobro), the melody's notes at 400 + n: held by
string (a fraction of the number), tied to slide. n is its place in SAMPLES. At 600 + n is a struck note that says how it
is played, for a genre's band (ambient/genres.py).
"""

import json
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Sample:
    about: str
    # seconds to fade 60 dB, for a plucked recording that settles into a quiet loop; None: as recorded
    decay: float | None = None
    # the melody plays it by string: notes ring until their string is picked again, and slide
    # (ambient/conductor.py, Strings); the strings' open notes, highest first
    strings: tuple[int, ...] | None = None


# name -> what it is; its sound is recordings/<name>.flac
SAMPLES = {
    "fiddle": Sample("Recorded: a fiddle (FluidR3 GM)."),
    "banjo": Sample("Recorded: a five-string banjo."),
    "guitar": Sample("Recorded: a steel-string acoustic guitar."),
    "nylon": Sample("Recorded: a nylon-string classical guitar (FluidR3 GM).", 3.5),
    "harmonica": Sample("Recorded: a harmonica (FluidR3 GM)."),
    "dobro": Sample("Recorded: a squareneck resonator guitar, in open G.", strings=(62, 59, 55, 50, 47, 43)),
    "upright": Sample("Recorded: an upright bass, plucked."),
}
INDEX = {name: n for n, name in enumerate(SAMPLES)}
# How long each sample of a recording that begins slowly takes to speak, ms: to 70% of its level a quarter of a second on
SPEAKS = {"fiddle": (110, 123, 101, 136, 89, 160, 55, 150, 104, 51, 160, 160, 109, 160), "harmonica": (66, 22, 25, 29, 11, 10, 10, 21)}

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
    ("melody", "Harmonica"): ("harmonica", 20.2), ("melody", "Dobro"): ("dobro", 27.4),
    ("pad", "Acoustic guitar"): ("guitar", 29.1), ("pad", "Nylon guitar"): ("nylon", 23.1),
    ("pad", "Banjo"): ("banjo", 26.8),
    ("pulse", "Banjo"): ("banjo", 23.5), ("pulse", "Acoustic guitar"): ("guitar", 21.0), ("pulse", "Harmonica"): ("harmonica", 19.0),
    ("bass", "Upright"): ("upright", 23.4),
}

# Melody voices playing phrases, against their scattered level (dB), as PHRASE in ambient/sounds.py
PHRASE: dict[str, float] = {"Fiddle": 9.1, "Banjo": 1.6, "Acoustic guitar": -1.1, "Nylon guitar": 0.1,
                            "Harmonica": 4.7, "Dobro": -2.1}

# The recordings that are in: the page says so as each arrives (ambient/app.py)
LOADED: set[str] = set()

STRUCK, BASS, STRUNG, SAID = 200, 300, 400, 600
RING_S = 4.0  # a note held by string sounds at most this long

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
  iPlace = frac(p6)
  aL, aR Place aS * kE * Lvl(int(p6)), (iPlace > 0 ? iPlace : random:i(0.3, 0.7))
  Send aL, aR, 0.85, 0.6, 0.35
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
              table(FACTS + 4, [48 * ms for name in SAMPLES for ms in SPEAKS.get(name, [0] * len(PARTS[name]))])]
    lines.append("giDecay[] fillarray " + ", ".join(f"{s.decay or 0:g}" for s in SAMPLES.values()))
    bass = [s for (layer, _), (s, _) in VOICES.items() if layer == "bass"]
    bodies = _BODIES.replace("{struck}", nums(STRUCK, SAMPLES)).replace("{bass}", nums(BASS, bass)).replace("{said}", nums(SAID, SAMPLES))
    return "\n".join(lines) + "\n" + bodies.replace("{strung}", nums(STRUNG, [n for n, s in SAMPLES.items() if s.strings]))


def parts(name: str) -> list[list[int]]:
    """Where a recording's sound goes, once its file is decoded: [Csound's table, from, length] for each sample."""
    return [[SOUND + i, part["at"], part["length"]] for i, (of, part) in enumerate(_rows()) if of == name]


def wanted(layers: dict) -> list[str]:
    """The recordings these layers' voices play that are not in yet."""
    names = {VOICES[(k, v["voice"])][0] for k, v in layers.items() if (k, v["voice"]) in VOICES}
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
