"""The synth's voices by name, for single notes (web/notes.js; tools/notes.py makes their orchestra): one name to a sound.

A voice that several parts play is here once, under its name in the melody if it has one there. A recorded instrument has
its name, and "(model)" after it is its synthesized version.
"""

import math
from functools import lru_cache

from . import samples, sounds

KITS = {"Kick": (61, "An electronic kick: a sine that drops fast to its pitch."),
        "Snare": (62, "An electronic snare: two tones and a burst of noise."),
        "Clap": (63, "Handclaps: a few bursts of noise and their tail."),
        "Hat": (64, "A closed electronic hi-hat."),
        "Rim": (66, "A rim knock: short and woody."),
        "Acoustic kick": (91, "A bass drum with a beater's click."),
        "Acoustic snare": (92, "A snare drum: the head, and the wires under it."),
        "Acoustic hat": (94, "A closed hi-hat, played with a stick."),
        "Cross-stick": (96, "The stick laid across the snare drum, on its rim."),
        "Press roll": (93, "Both sticks pressed into a snare drum's head: a buzz that grows to its end."),
        "Woodblock": (95, "A hollow block of wood, struck with a stick."),
        "Cymbal": (97, "A thin cymbal, struck with a stick, and choked when the note ends.")}
LOWEST = {"Fiddle (model)": 60}  # Hz: wgbow plays anything lower at 60
# Voices of one name in two parts of the synth
RENAMED = {("pad", "Strings"): "String section", ("bass", "Synth"): "Synth bass", ("bass", "Electric"): "Electric bass",
           ("pulse", "Pluck"): "Short pluck"}
# In what time a note that is held grows, and in what time it dies away, s, if it does not say so: no more than a quarter, and a third, of its length
SWELLS = {"held": (0.3, 0.6), "texture": (0.3, 0.6), "bass": (0.004, 0.05)}
# So long before its end one of the others begins to fade out, s. Those that are not here do in the last moment
FADES = {"Flute": 0.6, "Strings": 0.4, "Voice": 0.35, "Lead": 0.3, "Brass": 0.2, "Harp": 0.15, "Pluck": 0.1, "Guitar": 0.1, "Dobro (model)": 0.1,
         **dict.fromkeys(("Dobro", "Dobro (string)", "Banjo", "Acoustic guitar", "Acoustic guitar (model)", "Nylon guitar", "Fiddle", "Fiddle (model)",
                          "Harmonica", "Sync lead", "Trumpet", "Clarinet", "Trombone", "Electric guitar", "Electric guitar (model)", "Mandolin"), 0.08),
         "Trumpet (model)": 0.09, "Clarinet (model)": 0.09, "Harmonica (model)": 0.07, "Saw stack": 0.06, "Organ lead": 0.06, "Chip": 0.05, "Mandolin (model)": 0.05, "Short pluck": 0.05, "Banjo (model)": 0.04}
LAST_S = 0.005
# Before that these sound the same however long they last. The others have a shape that hangs on their length: on the one that they were
# meant to have, if a note says that (`meant`)
EVEN = {"Dobro", "Dobro (model)", "Dobro (string)", "Banjo", "Mandolin", "Acoustic guitar", "Acoustic guitar (model)", "Nylon guitar", "Fiddle", "Harmonica",
        "Trumpet", "Clarinet", "Trombone", "Tuba", "Electric guitar", "Electric guitar (model)", "Guitar", "Pluck", "Short pluck", "Flute", "Lead", "Organ lead", "Upright", "Sub", "Soft", "Fifths", "Reese",
        "Warm", "Glass", "Choir", "Organ", "Air", "Supersaw", "String section", "Wind", "Rain", "Waves", "Vinyl", "Stream"}
MODELS = "", " (model)", " (string)"  # what else can play what a voice plays: one of these after its name
BLOCKS_S = 0.008  # the sound is made in blocks of samples: what changes in it at one moment can do so from up to this long before


def voices() -> dict[str, dict]:
    """name -> its instrument, how it is played, what it is, and the recording it plays, if it does."""
    found: dict[str, dict] = {}
    known: set[int] = set()
    for part in ("melody", "pad", "bass", "pulse", "texture"):
        for voice, (number, _, about, *_) in sounds.LAYERS[part].items():
            others = [p for p in sounds.LAYERS if p != part and voice in sounds.LAYERS[p] and (p, voice) not in sounds.FOR_BANDS]
            if (part, voice) in sounds.FOR_BANDS and others:  # it plays what a band tells it; as single notes there is what it is made of
                continue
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


@lru_cache
def most(voice: str) -> tuple[float, float] | None:
    """SWELLS, by the name of a voice; None: it is not held."""
    v = voices().get(voice)
    return SWELLS.get(v["kind"]) if v else None


def swell(e: dict) -> tuple[float, float]:
    """In what time a single note grows, and in what time it dies away, s (web/notes.js, `check`)."""
    if not (longest := most(e["voice"])):
        return 0.0, FADES.get(e["voice"], LAST_S)
    long = e.get("meant", e.get("duration", math.inf))
    return e.get("attack", min(longest[0], long / 4)), e.get("release", min(longest[1], long / 3))


def fades(e: dict) -> float:
    """How long before its end a single note begins to fade out, s."""
    return swell(e)[1]


def lets_go(voice: str, out: dict | None = None) -> float:
    """How long before a single note is over its player lets go of it, s: before that whoever listens cannot know when that will be. `out`: what
    else is known of how it sounds."""
    return BLOCKS_S + max(fades({**(out or {}), "voice": voice + x}) for x in MODELS)
