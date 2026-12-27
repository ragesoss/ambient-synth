"""The synth's voices by name, for single notes (web/notes.js; tools/notes.py makes their orchestra): one name to a sound.

A voice that several parts play is here once, under its name in the melody if it has one there. A recorded instrument has
its name, and "(model)" after it is its synthesized version.
"""

from . import samples, sounds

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
