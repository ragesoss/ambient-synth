"""The orchestra and the voices for single notes (web/notes.js), made at build time from the synth's own.

The synth's instruments are for music: each note lands somewhere in the stereo, follows controls that glide, and
shares its chance and its reverb with whatever else sounds. A single note here depends on its own values and nothing
else. So of each instrument, as ambient/orc/ambient.orc and ambient/samples.py write it, this keeps what makes the
sound and changes the rest:

- the controls it follows are the note's own values; its pitch, its gain and its brightness can follow a curve;
- its chance is drawn from the note's own seed, and the opcodes that draw from Csound's common stock (jspline, dust2,
  pluck) or go on from the note before (wgbow's vibrato) get stand-ins or a table of noise of their own;
- it comes out dry and in mono, silent from the end of its length, and is then moved within its block to the sample
  it was asked for, and given its gain on each side.

Every note carries the instrument's own values in p4 to p9, and in p10 to p16: how many samples into its block it
begins, its gain left and right, its brightness, its motion, its seed, and how many stops had been asked for when it
was sent. In p17 to p20 is how it changes as it sounds: how many points there are to the curves of its pitch, its gain and
its brightness, and how many vibratos it has. The points come after that, a time and a value each, and then the vibratos:
how deep, how fast, from when on, in what time it grows, and until when. Pitch is in half steps from p4.

The last value is for a note that ends sooner or later than it was meant to when it began: how long it was to be, or 0. Most voices
take their shape from their length, and it has the shape of a note so long; only how it ends goes by its real length. So until
shortly before its end it sounds the same, whenever that is.
"""

import json
import math
import re
from pathlib import Path

from ambient import samples
from ambient import voices as synth
from ambient.engine import ORC
from ambient.state import Invalid

DRIVE = 0.1  # the synth's own setting, for the one instrument (808) that has it in its sound
HEAD = """
sr = 48000
ksmps = 128
nchnls = 3
0dbfs = 1

giSine ftgen 0, 0, 16384, 10, 1
giOrgSoft ftgen 0, 0, 16384, 10, 1, 0.35, 0.1, 0.05
giOrgBright ftgen 0, 0, 16384, 10, 1, 0.6, 0.45, 0.3, 0.2, 0.15, 0.1, 0.08
giWaves vco2init 1 + 8 + 16  ; before the first note, not during it

; plucked strings begin as noise: eight fillings, chosen by a note's seed
giNoise[] init 8
seed 1
iT = 0
while iT < 8 do
  giNoise[iT] ftgen 0, 0, 4096, 2, 0
  iN = 0
  while iN < 4096 do
    tabw_i random:i(-1, 1), iN, giNoise[iT]
    iN += 1
  od
  iT += 1
od

gaL init 0
gaR init 0
gkStops init 0
chn_k "ready", 3
chnset 1, "ready"
schedule 1000, 0, -1

instr 3 ; the relay: p4 the block a note begins in, p5 its instrument, p6 its length, from p7 its values. Messages arrive
  ; whenever they do; the blocks are counted
  iNote[] passign 4
  iNote[0] = p5
  iNote[1] = max(0, p4 - 1 - timek:i()) / kr
  schedule iNote
endin

instr 5 ; stop: every note sent before this one is let go, or never begins
  gkStops init p4
endin

instr 1000 ; out, after every note: left, right, and the number of this block
  aBlock upsamp timek:k()
  outch 1, gaL, 2, gaR, 3, aBlock
  clear gaL, gaR
endin

; a slow random curve, as jspline draws it, from numbers of the note's own
opcode Drift, k, kkk
  kAmp, kMin, kMax xin
  iState random 1, 2147483646
  kState init int(iState)
  k0 init random:i(-1, 1)
  k1 init random:i(-1, 1)
  k2 init random:i(-1, 1)
  kAt init random:i(0, 1)
  kStep init -1
  if kStep < 0 || kAt >= 1 then
    if kAt >= 1 then
      kAt = kAt - 1
      k0 = k1
      k1 = k2
      kState = (kState * 16807) % 2147483647
      k2 = kState / 1073741823.5 - 1
    endif
    kState = (kState * 16807) % 2147483647
    kStep = (kMin + (kMax - kMin) * kState / 2147483647) / kr
  endif
  ; a curve through the points, level at each
  kX = kAt * kAt * (3 - 2 * kAt)
  xout kAmp * (k0 + (k1 - k0) * kX)
  kAt += kStep
endop

; clicks at random, as dust2 makes them, from noise of the note's own
opcode Dust, a, kk
  kAmp, kDensity xin
  aWhen rand 0.5, random:i(0, 1), 1, 0.5
  aHow rand kAmp, random:i(0, 1), 1
  xout aHow * ceil(kDensity / sr - aWhen)
endop

; a plucked string in tune: pluck steps through its buffer in whole 256ths of a point, which can leave a note 6.8 cents
; flat. Of the buffers about as long as it would take, the one in which the note's step is nearest to whole
opcode Tuned, ii, ii
  iHz, iAbout xin
  iFrom = max(64, int(sr / iAbout) - 16)
  iPoints = iFrom
  iLeast = 1
  iN = iFrom
  while iN <= iFrom + 32 do
    iStep = iHz * (256 * iN + 128) / sr
    iOff = abs(iStep - round(iStep)) / iStep
    if iOff < iLeast then
      iLeast = iOff
      iPoints = iN
    endif
    iN += 1
  od
  iUnit = sr / (256 * iPoints + 128)
  xout sr / (iPoints + 0.5), (round(iHz / iUnit) + 0.5) * iUnit
endop

; how a note changes, from its values from p17 on: its pitch as a ratio to p4, and its brightness, as they are halfway through
; this block; and its pitch and its gain at the end of it, for what goes straight from there to there. A curve goes on a straight
; line between two points, is level before the first and after the last, and of two at one time the later counts.
; (All in one: in the browser, Csound hangs after a few notes that hand an array to an opcode)
opcode Changes, kkkk, i
  iBright xin
  iP[] passign 17
  iVibrato = 4 + 2 * (iP[0] + iP[1] + iP[2])  ; where they begin
  kBend, kBends, kGain init 1
  kTone init iBright
  if iVibrato + iP[3] > 4 then
    kP[] passign 17
    kFrom[] fillarray 4, 4, 4 + 2 * iP[0], 4 + 2 * (iP[0] + iP[1])  ; where the points of each begin, and how many there are
    kMany[] fillarray iP[0], iP[0], iP[1], iP[2]
    kBack[] fillarray 0.5, 0, 0, 0.5  ; when: so many blocks before the end of this one
    kNext[] init 4
    kIs[] fillarray 0, 0, 1, iBright
    kWhich = 0
    while kWhich < 4 do
      kT = (timeinstk() - kBack[kWhich]) / kr
      kN = kMany[kWhich]
      if kN > 0 then
        kI = kNext[kWhich]
        while kI < kN && kP[kFrom[kWhich] + 2 * min(kI, kN - 1)] <= kT do
          kI += 1
        od
        kNext[kWhich] = kI
        kA = kFrom[kWhich] + 2 * max(kI - 1, 0)
        kB = kFrom[kWhich] + 2 * min(kI, kN - 1)
        kX = kP[kA + 1]
        if kP[kB] > kP[kA] then
          kX += (kP[kB + 1] - kX) * (kT - kP[kA]) / (kP[kB] - kP[kA])
        endif
        kIs[kWhich] = kX
      endif
      if kWhich < 2 && iP[3] > 0 then
        kX = (kN > 0 ? kIs[kWhich] : 0)
        kV = iVibrato
        while kV < iVibrato + 5 * iP[3] do
          kLate = kT - kP[kV + 2]
          if kLate > 0 && kT < kP[kV + 4] then
            kX += kP[kV] * (kLate < kP[kV + 3] ? kLate / kP[kV + 3] : 1) * sin(2 * $M_PI * kP[kV + 1] * kLate)
          endif
          kV += 5
        od
        kIs[kWhich] = kX
      endif
      kWhich += 1
    od
    kBend = 2 ^ (kIs[0] / 12)
    kBends = 2 ^ (kIs[1] / 12)
    kGain = kIs[2]
    kTone = kIs[3]
  endif
  xout kBend, kTone, kBends, kGain
endop

; a recording that is made duller or brighter than it is (0.5), by up to 12 dB in what lies well above four times its pitch
opcode Tone, a, akii
  aS, kBright, iHz, iPoints xin
  if iPoints > 0 then
    aLow tone aS, min(4 * iHz, 6000)
    aS = aLow + (aS - aLow) * interp(ampdb(24 * kBright - 12), 0, 1)
  endif
  xout aS
endop

opcode Place, aa, ai  ; a note's own place comes last
  aS, iPan xin
  aL = aS
  aR = aS
  xout aL, aR
endop
"""

FIRST = """  seed p15
  xtratim 1.5 / kr
  iEnd = p3
  iMeant = pindex(21 + 2 * (p17 + p18 + p19) + 5 * p20)
  iOther = (iMeant > 0 ? 1 : 0)  ; whether it was meant to end at another time
  if iOther == 1 then
    p3 = iMeant
  endif
  iHz = p4
  iBright = p13
  iMotion = p14
  kBend, kBright, kBends, kGain Changes iBright
"""

LAST = """  p3 = iEnd  ; (Csound goes by what it is in the end)
  aOut = aOut * linseg:a(1, max(p3 - 0.005, 0.001), 1, 0.005, 0)
  if release() == 1 then
    clear aOut
  endif
  kLeft init (i(gkStops) > p16 ? 0 : 1)
  if gkStops > p16 then
    kLeft = max(kLeft - 0.25, 0)
    aOut = aOut * interp(kLeft, 0, 1, i(kLeft))
    if kLeft == 0 then
      turnoff
    endif
  endif
  if p10 > 0 then
    aOut delay aOut, p10 / sr
  endif
  if p18 > 0 then  ; (multiplied in this order, a gain that stays for a while is meanwhile the same to the last bit as one that never changes)
    aGain = interp(kGain, 0, 0, pindex:i(22 + 2 * p17))
    if p10 > 0 then
      aGain delay aGain, p10 / sr
    endif
    gaL += aOut * (aGain * p11)
    gaR += aOut * (aGain * p12)
  else
    gaL += aOut * p11
    gaR += aOut * p12
  endif
"""

OWN = [  # the synth's shared things, and what a note has instead
    (r"^(.*\bexpseg\b.*)i\(gkBright\)", r"\1iBright"),  # (an envelope is as bright as the note begins)
    (r"i\(gkBright\)|gkBright", "kBright"),
    (r"i\(gkMotion\)|gkMotion", "iMotion"),
    (r"gkDrive", f"{DRIVE:g}"),
    (r"gk(Pad|Bass|Mel|Tex|Pulse|Drums)\b", "1"),
    (r"Lvl\(p6\)|Cut\(p8\)", "1"),
    (r"  if kE == 0 && timeinsts\(\) > 1 then\n    turnoff\n  endif\n", ""),
    (r"linsegr 0, 4, 1, 4, 0", "Env p6, max(p3 - p6 - p7, 0.01), p7"),
    (r"\bjspline\b", "Drift"),
    (r"\bdust2\b", "Dust"),
    (r"^  aP pluck 1, (kF|p4), (p4(?: \* 0\.9)?), 0, 1$",
     r"  iSize, iRate Tuned p4, \2\n  aP pluck 1, iRate * \1 / iHz, iSize, giNoise[p15 % 8], 1"),
    # wgbow's vibrato goes on from wherever its last note left it: this one begins with the note
    (r"wgbow 1, p4, (.*), 5\.6, kVibA, ", r"wgbow 1, p4 * (1 - kVibA * oscili:k(1, 5.6, giSine)), \1, 5.6, 0, "),
    (r"  gkKick init .*\n", ""),
    (r"Hit ([^,\n]+), ([^,\n]+), [^,\n]+$", r"aOut = (\1) * 0.5\n  aOut += (\2) * 0.5"),
    (r"Send ([^,\n]+), ([^,\n]+), [^,\n]+, [^,\n]+, [^,\n]+$", r"aOut = (\1 + \2) * 0.5"),
]
ENDS = [  # how it ends goes by its real length: from a level that it keeps until then, or from one that has a shape of its own
    (r"^  kE Env .*$|^.*\blinseg 1, max\(p3 - [\w.]+, 0\.01\), 1, [\w.]+, 0$", lambda m: re.sub(r"\bp3\b", "iEnd", m[0])),
    (r"^  kE linseg 0, ([\d.]+), 1, max\(p3 - (.+), 0\.01\), ([\d.]+), ([\w.]+), 0$",
     r"  kE linseg 0, \1, 1, max(p3 - \2, 0.01), \3, \4, (iOther == 1 ? \3 : 0)" "\n"
     r"  kE = kE * linseg:k(1, \1, 1, max(iEnd - \2, 0.01), 1, \4, 1 - iOther)"),
    (r"^  iRel = min\(0\.08, p3 \* 0\.3\)$", r"\g<0>" "\n  iOut = min(0.08, iEnd * 0.3)"),
    (r"^.*\biEnd - .*$", lambda m: re.sub(r"\biRel\b", "iOut", m[0])),
]
BENDS = [  # and its pitch, p4, where it can change; what is laid out as a note begins stays, and bends as a whole
    (r"^(\s*iKey = .*|\s*iSize, iRate Tuned .*)$", lambda m: re.sub(r"\bp4\b", "iHz", m[0])),
    (r"^\s*(k\w+) expseg p4.*$", lambda m: re.sub(r"\bp4\b", "iHz", m[0]) + f"\n  {m[1]} = {m[1]} * kBend"),
    (r"^(\s*)aS = p5 \* Recording\(p4, iKey, iP\)$",
     r"\1aS = p5 * Tone(Recording(iHz * interp(kBends, 0, 0, 1), iKey, iP), kBright, iHz, p19)"),
    (r"\bp4\b", "(iHz * kBend)"),
]


RECORDED = [  # a recording is read as fast as its pitch says, sample by sample
    ("opcode Recording, a, kii\n  kHz, iKey, iP xin", "opcode Recording, a, aii\n  aHz, iKey, iP xin"),
    ("aStep upsamp kHz / table(iN, ", "aStep = aHz / table(iN, "),
]


INSTRUMENT = 500  # what plays the voices of kind "string"
STRINGS = json.loads(Path(__file__).with_name("strings.json").read_text())  # measured by tools/measure_strings.py
STRING = """
giSine2 ftgen 0, 0, 131072, 10, 1  ; (adsynt2 takes the nearest point)
giBody ftgen 0, 0, -{steps}, -2, {body}
giModes ftgen 0, 0, -{many}, -2, {modes}
giOpen[] fillarray {open}
giStiff[] fillarray {stiffness}
giFast[] fillarray {fast}
giSlow[] fillarray {slow}

instr {number} ; a plucked string, and the body that it is on: the sum of their partials. p4 Hz, p5 level, p6 which string, p7 what
  ; that sounds when it is open, Hz, p8 where it is picked, as a share of the whole string from the bridge
{first}  iString = p6 - 1
  ; stiffness goes with the square of the frequency, wherever the string is stopped, and with the tension that it is tuned to
  iStiff = giStiff[iString] * (giOpen[iString] / p7) ^ 4
  iPick = min(p8 * iHz / p7, 0.97)
  iSlow random {slowest}, {slowmost}  ; how much of it swings in the slower of two directions: as the pick went
  iMany = limit(int({high} / iHz), 1, {partials})
  iModes = {many} / 5
  iTop = min({high}, 0.46 * sr)
  iF ftgentmp 0, 0, -(iMany + iModes), -2, 0
  iA ftgentmp 0, 0, -(iMany + iModes), -2, 0
  iAt[] init iMany
  iApart[] init iMany
  iN = 0
  while iN < iMany do
    iAt[iN] = 2 / ((iN + 1) * $M_PI) * sqrt(sin((iN + 1) * $M_PI * iPick) ^ 2 + {least} ^ 2)
    iApart[iN] = 2 * $M_PI * {apart} * sin(12.9898 * (iN + 1) + 78.233 * p6)
    iN += 1
  od
  iN = 0
  while iN < iModes do
    tabw_i table:i(5 * iN, giModes), iMany + iN, iF
    iN += 1
  od
  kFast[] init iMany  ; how much of each partial is gone by now in each direction, dB
  kSlow[] init iMany
  kT = timeinstk() / kr  ; the end of this block: loudness goes straight from one to the next
  kUp = (1 - exp(-kT / {rise})) * kBend  ; (a string that is made shorter as it swings pulls harder)
  kHz = iHz * kBend
  kB = iStiff * kHz * kHz
  kShort = kHz / giOpen[iString]  ; what its ends take, they take each time that its motion comes by
  kN = 0
  while kN < iMany do
    kM = kN + 1
    kF = kM * kHz * sqrt((1 + kB * kM * kM) / (1 + kB))
    kG = 0
    if kF < iTop && kSlow[kN] < 120 then
      kK = kF * kF / 1000000
      kFast[kN] = kFast[kN] + (giFast[2 * iString] * kShort + giFast[2 * iString + 1] * kK) / kr
      kSlow[kN] = kSlow[kN] + (giSlow[2 * iString] * kShort + giSlow[2 * iString + 1] * kK) / kr
      kU = (1 - iSlow) * ampdb(-kFast[kN])
      kW = iSlow * ampdb(-kSlow[kN])
      kX = kF * kF / (16 * kHz * kHz)
      kDb = tablei:k(log(kF / {low}) * {per}, giBody) + 24 * (kBright - 0.5) * kX / (1 + kX)
      kG = kUp * iAt[kN] * ampdb(kDb) * sqrt(kU * kU + kW * kW + 2 * kU * kW * cos(iApart[kN] * kT))
    endif
    tablew kF, kN, iF
    tablew kG, kN, iA
    kN += 1
  od
  kN = 0
  while kN < iModes do  ; the body's own ringing
    kG = table:k(5 * kN + 1, giModes) * ampdb(-table:k(5 * kN + 2, giModes) * kT) + table:k(5 * kN + 3, giModes) * ampdb(-table:k(5 * kN + 4, giModes) * kT)
    tablew kG, iMany + kN, iA
    kN += 1
  od
  aS adsynt2 1, 1, giSine2, iF, iA, iMany + iModes, 0
  aClick rand 1, random:i(0, 1), 1
  aClick tone atone(aClick, 2500), 5000
  kClick = {click0} * ampdb(-{click1} * kT) + {click2} * ampdb(-{click3} * kT)
  iRel = min(0.08, iEnd * 0.3)
  aOut = p5 * (aS + aClick * interp(kClick, 0, 0, {click0} + {click2})) * linseg:a(1, max(iEnd - iRel, 0.01), 1, iRel, 0)
{last}endin
"""


def string() -> str:
    """Csound code: the instrument that plays the voices of kind "string", from what was measured."""
    v = STRINGS
    listed = lambda x: ", ".join(f"{y:g}" for row in x for y in (row if isinstance(row, list) else [row]))
    out = STRING
    for k, x in {"first": FIRST, "last": LAST, "number": INSTRUMENT, "steps": len(v["body"]), "many": 5 * len(v["modes"]),
                 "per": f"{(len(v['body']) - 1) / math.log(v['high'] / v['low']):.9g}",
                 "slowest": f"{0.5 * v['share']:g}", "slowmost": f"{1.5 * v['share']:g}", **{f"click{i}": x for i, x in enumerate(v["click"])},
                 **{k: v[k] for k in ("rise", "low", "high", "partials", "least", "apart")},
                 **{k: listed(v[k]) for k in ("body", "modes", "open", "stiffness", "fast", "slow")}}.items():
        out = out.replace(f"{{{k}}}", str(x))
    return out


def voices() -> dict[str, dict]:
    """The synth's own (ambient/voices.py), and the string."""
    return synth.voices() | {"Dobro (string)": {
        "instrument": INSTRUMENT, "kind": "string", "strings": STRINGS["open"], "pick": STRINGS["pick"],
        "about": "A model of the recorded Dobro's six strings, each with its own stiffness and losses, on its body: which string, and where it is picked."}}


def strung(note: dict, hz: float, v: dict) -> tuple[int, float, float]:
    """Which string a note is on, what that sounds when it is open, and where it is picked: as it says, or on the highest that has it."""
    string = note.get("string") or next((k for k, x in enumerate(v["strings"], 1) if x <= hz * 1.03), len(v["strings"]))
    if string not in range(1, len(v["strings"]) + 1):
        raise Invalid(f"a note's string is a whole number from 1 to {len(v['strings'])}, not {string}")
    return string, note.get("open") or min(v["strings"][string - 1], hz), note.get("pick", v["pick"])  # (lower than open: it is tuned down)


def values(kind: str, hz: float, seconds: float) -> list[float]:
    """p4 to p9 of a note at level 1, as web/notes.js gives them (its `values`)."""
    if kind == "string":
        return [hz, 1, *strung({}, hz, voices()["Dobro (string)"]), 0]
    long = [hz, 1, min(0.3, seconds / 4), min(0.6, seconds / 3), 0, 0]
    return {"held": long, "texture": long, "bass": [hz, 1, min(0.004, seconds / 4), min(0.05, seconds / 3), 0, 0.5],
            "stab": [hz, 1, 0, max(seconds - 0.02, 0.01), 0, 0],
            "drum": [1, max(seconds - 0.01, 0.01), hz, 0, 0, 0]}.get(kind, [hz, 1, 0, 0, 0, 0])


def tables(recording: str) -> str:
    """Csound code: room for a recording's samples, which the page fills."""
    return "".join(f"giRoom{n} ftgen {n}, 0, -{length}, -2, 0\n" for n, _, length in samples.parts(recording))


def orchestra() -> str:
    source = ORC.read_text() + samples.orchestra()
    wanted = {v["instrument"] for v in synth.voices().values()}
    kept = "\n".join(re.search(rf"^opcode {name},.*?^endop\n", source, re.M | re.S)[0] for name in ("Env", "Speaker"))
    recorded = source[source.index("giT"):]
    for old, new in RECORDED:
        if old not in recorded:
            raise SystemExit(f"the recorded instruments have no {old!r}")
        recorded = recorded.replace(old, new)
    parts = [HEAD, kept, re.sub(r"^instr .*?^endin\n", "", recorded, flags=re.M | re.S)]
    drums = {v["instrument"] for v in synth.voices().values() if v["kind"] == "drum"}
    for numbers, body in re.findall(r"^instr ([\d, ]+)(?:;[^\n]*(?:\n  ;[^\n]*)*)?\n(.*?)^endin\n", source, re.M | re.S):
        numbers = [int(n) for n in numbers.split(",") if int(n) in wanted]
        if not numbers:
            continue
        for old, new in OWN + ENDS + ([] if set(numbers) & drums else BENDS):  # (a drum's p4 is its level)
            body = re.sub(old, new, body, flags=re.M)
        shared = re.findall(r"\bg[ak][A-Z]\w*|\bSend\b|\blinsegr\b", body)
        if shared or "aOut" not in body:
            raise SystemExit(f"instrument {numbers}: still shares {shared}, or makes no aOut")
        parts.append(f"instr {', '.join(map(str, numbers))}\n{FIRST}{body}{LAST}endin\n")
        wanted -= set(numbers)
    if wanted:
        raise SystemExit(f"no instrument {sorted(wanted)}")
    return "\n".join([*parts, string()])
