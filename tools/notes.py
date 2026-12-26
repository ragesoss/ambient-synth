"""The orchestra and the voices for single notes (web/notes.js), made at build time from the synth's own.

The synth's instruments are for music: each note lands somewhere in the stereo, follows controls that glide, and
shares its chance and its reverb with whatever else sounds. A single note here depends on its own values and nothing
else. So of each instrument, as ambient/orc/ambient.orc and ambient/samples.py write it, this keeps what makes the
sound and changes the rest:

- the controls it follows are the note's own values, fixed for as long as it lasts;
- its chance is drawn from the note's own seed, and the opcodes that draw from Csound's common stock (jspline, dust2,
  pluck) or go on from the note before (wgbow's vibrato) get stand-ins or a table of noise of their own;
- it comes out dry and in mono, silent from the end of its length, and is then moved within its block to the sample
  it was asked for, and given its gain on each side.

Every note carries the instrument's own values in p4 to p9, and in p10 to p16: how many samples into its block it
begins, its gain left and right, its brightness, its motion, its seed, and how many stops had been asked for when it
was sent.
"""

import re

from ambient import samples, sounds
from ambient.engine import ORC

DRIVE = 0.1  # the synth's own setting, for the one instrument (808) that has it in its sound
KITS = {"Kick": (61, "An electronic kick: a sine that drops fast to its pitch."),
        "Snare": (62, "An electronic snare: two tones and a burst of noise."),
        "Clap": (63, "Handclaps: a few bursts of noise and their tail."),
        "Hat": (64, "A closed electronic hi-hat."),
        "Rim": (66, "A rim knock: short and woody."),
        "Acoustic kick": (91, "A bass drum with a beater's click."),
        "Acoustic snare": (92, "A snare drum: the head, and the wires under it."),
        "Acoustic hat": (94, "A closed hi-hat, played with a stick."),
        "Cross-stick": (96, "The stick laid across the snare drum, on its rim.")}
LOWEST = {"Fiddle (model)": 60}  # Hz: wgbow plays anything lower at 60
# Voices of one name in two parts of the synth
RENAMED = {("pad", "Strings"): "String section", ("bass", "Synth"): "Synth bass", ("bass", "Electric"): "Electric bass",
           ("pulse", "Pluck"): "Short pluck"}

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
  schedule p5, max(0, p4 - 1 - timek:i()) / kr, p6, p7, p8, p9, p10, p11, p12, p13, p14, p15, p16, p17, p18, p19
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

opcode Place, aa, ai  ; a note's own place comes last
  aS, iPan xin
  aL = aS
  aR = aS
  xout aL, aR
endop
"""

FIRST = """  seed p15
  xtratim 1.5 / kr
  iBright = p13
  iMotion = p14
"""

LAST = """  aOut = aOut * linseg:a(1, max(p3 - 0.005, 0.001), 1, 0.005, 0)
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
  gaL += aOut * p11
  gaR += aOut * p12
"""

OWN = [  # the synth's shared things, and what a note has instead
    (r"i\(gkBright\)|gkBright", "iBright"),
    (r"i\(gkMotion\)|gkMotion", "iMotion"),
    (r"gkDrive", f"{DRIVE:g}"),
    (r"gk(Pad|Bass|Mel|Tex|Pulse|Drums)\b", "1"),
    (r"Lvl\(p6\)|Cut\(p8\)", "1"),
    (r"  if kE == 0 && timeinsts\(\) > 1 then\n    turnoff\n  endif\n", ""),
    (r"linsegr 0, 4, 1, 4, 0", "Env p6, max(p3 - p6 - p7, 0.01), p7"),
    (r"\bjspline\b", "Drift"),
    (r"\bdust2\b", "Dust"),
    (r"^  aP pluck 1, (kF|p4), (p4(?: \* 0\.9)?), 0, 1$",
     r"  iSize, iRate Tuned p4, \2\n  aP pluck 1, iRate * \1 / p4, iSize, giNoise[p15 % 8], 1"),
    # wgbow's vibrato goes on from wherever its last note left it: this one begins with the note
    (r"wgbow 1, p4, (.*), 5\.6, kVibA, ", r"wgbow 1, p4 * (1 - kVibA * oscili:k(1, 5.6, giSine)), \1, 5.6, 0, "),
    (r"  gaWet[LR] \+= .*\n|  gkKick init .*\n", ""),
    (r"gaDrumL \+= (.*)$", r"aOut = (\1) * 0.5"),
    (r"gaDrumR \+= (.*)$", r"aOut += (\1) * 0.5"),
    (r"Send ([^,\n]+), ([^,\n]+), [^,\n]+, [^,\n]+, [^,\n]+$", r"aOut = (\1 + \2) * 0.5"),
]


def voices() -> dict[str, dict]:
    """name -> its instrument, how it is played, what it is, and the recording it plays, if it does."""
    found: dict[str, dict] = {}
    known: set[int] = set()
    for part in ("melody", "pad", "bass", "pulse", "texture"):
        for voice, (number, _, about, *_) in sounds.LAYERS[part].items():
            name = RENAMED.get((part, voice), voice)
            kind = {"bass": "bass", "texture": "texture"}.get(part) or ("held" if sounds.kind(part, voice) == sounds.HELD else "struck")
            if (part, voice) in samples.VOICES and name not in found:
                recording = samples.VOICES[(part, voice)][0]
                base = samples.BASS if part == "bass" else samples.STRUCK
                found[name] = {"instrument": base + samples.INDEX[recording], "kind": kind,
                               "about": samples.SAMPLES[recording].about, "recording": recording}
                name += " (model)"
            if number not in known:
                known.add(number)
                found[name] = {"instrument": number, "kind": "stab" if number == 16 else kind, "about": about}
    for name, low in LOWEST.items():
        found[name]["low"] = low
    for name, (number, about) in KITS.items():
        found[name] = {"instrument": number, "kind": "drum", "about": about}
    return found


def values(kind: str, hz: float, seconds: float) -> list[float]:
    """p4 to p9 of a note at level 1, as web/notes.js gives them (its `values`)."""
    long = [hz, 1, min(0.3, seconds / 4), min(0.6, seconds / 3), 0, 0]
    return {"held": long, "texture": long, "bass": [hz, 1, min(0.004, seconds / 4), min(0.05, seconds / 3), 0, 0.5],
            "stab": [hz, 1, 0, max(seconds - 0.02, 0.01), 0, 0],
            "drum": [1, max(seconds - 0.01, 0.01), hz, 0, 0, 0]}.get(kind, [hz, 1, 0, 0, 0, 0])


def tables(recording: str) -> str:
    """Csound code: room for a recording's samples, which the page fills."""
    return "".join(f"giRoom{n} ftgen {n}, 0, -{length}, -2, 0\n" for n, _, length in samples.parts(recording))


def orchestra() -> str:
    source = ORC.read_text() + samples.orchestra()
    wanted = {v["instrument"] for v in voices().values()}
    env = re.search(r"^opcode Env,.*?^endop\n", source, re.M | re.S)[0]
    recorded = source[source.index("giT"):]
    parts = [HEAD, env, re.sub(r"^instr .*?^endin\n", "", recorded, flags=re.M | re.S)]
    for numbers, body in re.findall(r"^instr ([\d, ]+)(?:;[^\n]*(?:\n  ;[^\n]*)*)?\n(.*?)^endin\n", source, re.M | re.S):
        numbers = [int(n) for n in numbers.split(",") if int(n) in wanted]
        if not numbers:
            continue
        for old, new in OWN:
            body = re.sub(old, new, body, flags=re.M)
        shared = re.findall(r"\bg[ak][A-Z]\w*|\bSend\b|\blinsegr\b", body)
        if shared or "aOut" not in body:
            raise SystemExit(f"instrument {numbers}: still shares {shared}, or makes no aOut")
        parts.append(f"instr {', '.join(map(str, numbers))}\n{FIRST}{body}{LAST}endin\n")
        wanted -= set(numbers)
    if wanted:
        raise SystemExit(f"no instrument {sorted(wanted)}")
    return "\n".join(parts)
