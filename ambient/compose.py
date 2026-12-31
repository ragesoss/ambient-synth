"""The composer, a call at a time, for other pages (web/compose.js; README.md, "Composition from your own page").

A call is a function of what it is given: a state (ambient/state.py: every setting, as plain JSON), a seed, and what it
is asked for. Nothing is kept from one call to the next, so a path through the music can be taken again, and another
begun from anywhere along it. What a call is given it leaves as it was.
"""

import copy
import random

from . import asked, breaks, evolve as evolution, harmony, material, music, score, tunes
from .asked import OWN
from .conductor import bpm
from .presets import CREDITS, WHOLE, credit as tune_credit
from .state import MOODS, Invalid, merge, whole

FURTHEST = 999  # the last phrase to ask for where no tune plays: everything before it is composed first


# The calls. What stands after the * is an option, by name.

def preset(name) -> dict:
    """A preset's state."""
    if not isinstance(name, str) or whole(name) is None:
        raise Invalid(f"there is no preset {asked.said(name)}: there are {', '.join(MOODS)}")
    return copy.deepcopy(whole(name))


def position(state) -> dict:
    """Where a state is on the map: calm (0) to energetic (1), dark (0) to bright (1)."""
    energy, brightness = evolution.position(asked.whole_state(state))
    return {"energy": energy, "brightness": brightness}


def evolve(state, *, seed, size=OWN, changes=OWN, target=OWN, pull=OWN, locks=OWN) -> dict:
    """One step of Evolve, as the page's: the new state, what changed, and where that is on the map."""
    state = asked.whole_state(state)
    own = state["evolve"]
    size = own["size"] if size is OWN else asked.number(size, "size", 0, 1)
    pull = own["pull"] if pull is OWN else asked.number(pull, "pull", 0, 1)
    target = own["target"] if target is OWN else asked.place(target)
    most = len(evolution.weights())
    count = evolution.changes_at_once(own["count"]) if changes is OWN else asked.whole(changes, "changes", 1, most)
    held = state["locks"] if locks is OWN else merge(state, {"locks": asked.names(locks, "locks")})["locks"]
    new, items = evolution.step_detailed({**state, "locks": held}, random.Random(f"evolve {asked.seed(seed)}"), size, count, target, pull)
    new = {**(new or state), "locks": state["locks"]}
    return {"state": new, "position": position(new),
            "changes": [{"path": path, "from": evolution.get(state, path), "to": evolution.get(new, path), "text": text}
                        for path, text in items]}


def tune(state) -> dict | None:
    """The tune whose chords a state plays, in the state's key and at its tempo: whose it is, its parts and phrases, its
    chords and its melody as written. Places and lengths are in its beats and bars, from 0, and in seconds. None: the
    state plays no tune."""
    state = asked.whole_state(state)
    t = tunes.playing(state)
    if t is None:
        return None
    return _written(state, t, _melody(state, t))


def _written(state, t, here) -> dict:
    """The same layout for a player's copy and for editing before fitting it to an instrument."""
    beat = 60 / (bpm(state["shape"]["tempo"]) * t.k)

    def stretch(b0: int, b1: int) -> dict:
        return {"bar": b0, "bars": b1 - b0, "beat": b0 * t.metre, "beats": (b1 - b0) * t.metre,
                "start": _s(b0 * t.metre * beat), "duration": _s((b1 - b0) * t.metre * beat)}

    parts, phrases, letters = here.part_bars(), here.phrases(), here.letters()
    slots, names, at, chords = music.slots_of(state["tones"]), _names(state), 0, []
    for i, e in enumerate(state["harmony"]["loop"]):
        pcs = harmony.loop_chord(state["key"], slots, state["harmony"], i)[0]
        chords.append({"beat": at, "beats": e["beats"] * t.k, **music.written_chord(pcs, names, harmony.loop_bass(state["key"], e))})
        at += e["beats"] * t.k
    return {
        "name": t.name, "credit": tune_credit(t), "key": state["key"], "scale": material.scale_name(slots), "metre": t.metre,
        "tempo": round(60 / beat, 3), "swing": state["shape"]["swing"], "in_two": t.k == 2,
        "bars": here.bars, "beats": here.beats, "duration": _s(here.beats * beat),
        "parts": [{"name": letters[i], **stretch(*p), "repeats": here.again(parts, i),
                   "phrases": [j for j, (b0, _) in enumerate(phrases) if p[0] <= b0 < p[1]]} for i, p in enumerate(parts)],
        "phrases": [{"part": next(i for i, p in enumerate(parts) if p[0] <= b0 < p[1]), **stretch(b0, b1),
                     "repeats": here.repeats(j), "arrival": land.t if (land := here.arrival(j)) else None} for j, (b0, b1) in enumerate(phrases)],
        "chords": chords,
        "notes": [{**({"id": n.id} if n.id and n.how != "double" else {}), "beat": n.t, "beats": n.dur, "midi": n.midi, "how": n.how, **({"bend": n.bend} if n.bend else {})} for n in here.notes],
    }


def phrase(state, *, seed, index=0, fidelity=OWN, density=OWN, parts=("melody",), recordings=True) -> dict:
    """A phrase of what a state plays (ambient/score.py): its notes, as web/notes.js takes them, from the phrase's start, each
    with why it is there; and how it was played."""
    state = asked.whole_state(state)
    t = tunes.playing(state)
    line = set_line(state, fidelity, density, t)
    parts = asked.names(list(parts) if isinstance(parts, tuple) else parts, "parts", score.PARTS)
    found = score.phrase(state, asked.seed(seed), asked.whole(index, "index", 0, 10 ** 9 if t else FURTHEST), parts,
                         asked.yes_or_no(recordings, "recordings"))
    events = found.pop("events")
    heard, played = {e["voice"] for e in events}, state["melody"] if line else {}
    return {**found, "fidelity": played.get("pull"), "density": played.get("density"), "tune": t and t.name, "credit": credit(state),
            "voices": [v["name"] for v in score.VOICES.values() if "recording" in v and v["name"] in heard], "events": events}


CALLS = {f.__name__: f for f in (preset, position, evolve, tune, phrase)}


# What needs no asking: the site is built with it (tools/build.py)

def presets() -> list[dict]:
    """The presets, calm to energetic: where each is on the map, whether it plays a tune, in which genre if not as it was
    written, and whose."""
    return sorted(({"name": name, "about": WHOLE[name][0], **position(state), "tune": (plays := tunes.playing(state)) is not None,
                    "genre": plays and plays.genre, "credit": CREDITS.get(name)} for name, state in MOODS.items()), key=lambda p: p["energy"])


def settings() -> list[dict]:
    """Every setting that can be locked, and whether Evolve ever changes it."""
    moves = evolution.weights()
    return [{"path": path, "name": name, "evolves": path in moves or path == "melody.line"} for path, name in evolution.lockable().items()]


# What the calls share

def set_line(state: dict, fidelity, density, t) -> bool:
    """How a state's line plays the tune `t`, if that is asked for; and whether it plays one."""
    line = state["melody"]["style"] == "Tune" and t is not None
    for name, given, setting in (("fidelity", fidelity, "pull"), ("density", density, "density")):
        if given is not OWN:
            if not line:
                raise Invalid(f"{name} is for a line that plays a tune, and this state's does not: melody.style has to be Tune, "
                              "and harmony.style and harmony.loop the tune's own")
            state["melody"][setting] = asked.number(given, name, 0, 1)
    return line


def _melody(state: dict, t: tunes.Tune) -> breaks.Tune:
    """A tune's melody where the state's lead plays it."""
    return t.in_key(state["key"], breaks.IDIOMS.get(state["layers"]["melody"]["voice"], breaks.ANY))


def credit(state: dict) -> dict | None:
    """Whose tune or chords a state plays, if they are a credited preset's."""
    form = lambda s: [s["harmony"][k] for k in ("style", "metre", "loop")]
    t = tunes.playing(state)
    if t and state["melody"].get("line"):
        return tune_credit(t)
    return next((credit for name, credit in CREDITS.items() if form(MOODS[name]) == form(state)), tune_credit(t) if t else None)


def _names(state: dict) -> dict[int, str]:
    return music.spell(state["key"], music.slots_of(state["tones"]))


def _s(seconds: float) -> float:
    """To the microsecond, a twentieth of a sample: the same number in any browser."""
    return round(seconds, 6)
