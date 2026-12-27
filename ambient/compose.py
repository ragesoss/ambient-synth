"""The composer, a call at a time, for other pages (web/compose.js; README.md, "Composition from your own page").

A call is a function of what it is given: a state (ambient/state.py: every setting, as plain JSON), a seed, and what it
is asked for. Nothing is kept from one call to the next, so a path through the music can be taken again, and another
begun from anywhere along it. What a call is given it leaves as it was.
"""

import copy
import inspect
import json
import random

from . import breaks, evolve as evolution, harmony, music, score, tunes
from .conductor import bpm
from .presets import CREDITS, WHOLE
from .state import DEFAULT, MOODS, Invalid, merge

OWN = object()  # an option left out: the state's own setting
FURTHEST = 999  # the last phrase to ask for where no tune plays: everything before it is composed first


# The calls. What stands after the * is an option, by name.

def preset(name) -> dict:
    """A preset's state."""
    if not isinstance(name, str) or name not in MOODS:
        raise Invalid(f"there is no preset {_said(name)}: there are {', '.join(MOODS)}")
    return copy.deepcopy(MOODS[name])


def position(state) -> dict:
    """Where a state is on the map: calm (0) to energetic (1), dark (0) to bright (1)."""
    energy, brightness = evolution.position(_checked(state))
    return {"energy": energy, "brightness": brightness}


def evolve(state, *, seed, size=OWN, changes=OWN, target=OWN, pull=OWN, locks=OWN) -> dict:
    """One step of Evolve, as the page's: the new state, what changed, and where that is on the map."""
    state = _checked(state)
    own = state["evolve"]
    size = own["size"] if size is OWN else _number(size, "size", 0, 1)
    pull = own["pull"] if pull is OWN else _number(pull, "pull", 0, 1)
    target = own["target"] if target is OWN else _place(target)
    most = len(evolution.weights())
    count = evolution.changes_at_once(own["count"]) if changes is OWN else _whole(changes, "changes", 1, most)
    held = state["locks"] if locks is OWN else merge(state, {"locks": _list(locks, "locks")})["locks"]
    new, items = evolution.step_detailed({**state, "locks": held}, random.Random(f"evolve {_seed(seed)}"), size, count, target, pull)
    new = {**(new or state), "locks": state["locks"]}
    return {"state": new, "position": position(new),
            "changes": [{"path": path, "from": evolution.get(state, path), "to": evolution.get(new, path), "text": text}
                        for path, text in items]}


def tune(state) -> dict | None:
    """The tune whose chords a state plays, in the state's key and at its tempo: whose it is, its parts and phrases, its
    chords and its melody as written. Places and lengths are in its beats and bars, from 0, and in seconds. None: the
    state plays no tune."""
    state = _checked(state)
    t = tunes.playing(state)
    if t is None:
        return None
    here, beat = _melody(state, t), 60 / (bpm(state["shape"]["tempo"]) * t.k)

    def stretch(b0: int, b1: int) -> dict:
        return {"bar": b0, "bars": b1 - b0, "beat": b0 * t.metre, "beats": (b1 - b0) * t.metre,
                "start": _s(b0 * t.metre * beat), "duration": _s((b1 - b0) * t.metre * beat)}

    parts, phrases, letters = here.part_bars(), here.phrases(), []
    for i in range(len(parts)):
        same = here.again(parts, i)
        letters.append("ABCDEFGH"[len(set(letters))] if same is None else letters[same])
    slots, names, at, chords = music.slots_of(state["tones"]), _names(state), 0, []
    for i, e in enumerate(state["harmony"]["loop"]):
        pcs = harmony.loop_chord(state["key"], slots, state["harmony"], i)[0]
        chords.append({"beat": at, "beats": e["beats"] * t.k, "name": music.chord_symbol(pcs, names), "pitches": pcs})
        at += e["beats"] * t.k
    return {
        "name": t.name, "credit": CREDITS[t.name], "key": state["key"], "metre": t.metre,
        "tempo": round(60 / beat, 3), "swing": state["shape"]["swing"],
        "bars": here.bars, "beats": here.beats, "duration": _s(here.beats * beat),
        "parts": [{"name": letters[i], **stretch(*p), "repeats": here.again(parts, i),
                   "phrases": [j for j, (b0, _) in enumerate(phrases) if p[0] <= b0 < p[1]]} for i, p in enumerate(parts)],
        "phrases": [{"part": next(i for i, p in enumerate(parts) if p[0] <= b0 < p[1]), **stretch(b0, b1),
                     "repeats": here.repeats(j), "arrival": here.arrival(j).t} for j, (b0, b1) in enumerate(phrases)],
        "chords": chords,
        "notes": [{"beat": n.t, "beats": n.dur, "midi": n.midi, "how": n.how} for n in here.notes],
    }


def phrase(state, *, seed, index=0, fidelity=OWN, density=OWN, parts=("melody",), recordings=True) -> dict:
    """A phrase of what a state plays (ambient/score.py): its notes, as web/notes.js takes them, from the phrase's start, each
    with why it is there; and how it was played."""
    state = _checked(state)
    t = tunes.playing(state)
    line = t is not None and state["melody"]["style"] == "Tune"
    for name, given, setting in (("fidelity", fidelity, "pull"), ("density", density, "density")):
        if given is not OWN:
            if not line:
                raise Invalid(f"{name} is for a line that plays a tune, and this state's does not: melody.style has to be Tune, "
                              "and harmony.style and harmony.loop the tune's own")
            state["melody"][setting] = _number(given, name, 0, 1)
    parts = _list(list(parts) if isinstance(parts, tuple) else parts, "parts", score.PARTS)
    if not isinstance(recordings, bool):
        raise Invalid(f"recordings is true or false, not {_said(recordings)}")
    found = score.phrase(state, _seed(seed), _whole(index, "index", 0, 10 ** 9 if t else FURTHEST), parts, recordings)
    events = found.pop("events")
    heard, played = {e["voice"] for e in events}, state["melody"] if line else {}
    return {**found, "fidelity": played.get("pull"), "density": played.get("density"), "tune": t and t.name, "credit": _credit(state),
            "voices": [v["name"] for v in score.VOICES.values() if "recording" in v and v["name"] in heard], "events": events}


CALLS = {f.__name__: f for f in (preset, position, evolve, tune, phrase)}


# What needs no asking: the site is built with it (tools/build.py)

def presets() -> list[dict]:
    """The presets, calm to energetic: where each is on the map, whether it plays a tune, and whose."""
    return sorted(({"name": name, "about": WHOLE[name][0], **position(state), "tune": name in tunes.TUNES,
                    "credit": CREDITS.get(name)} for name, state in MOODS.items()), key=lambda p: p["energy"])


def settings() -> list[dict]:
    """Every setting that can be locked, and whether Evolve ever changes it."""
    moves = evolution.weights()
    return [{"path": path, "name": name, "evolves": path in moves} for path, name in evolution.lockable().items()]


class App:
    """What the worker calls (web/worker.js)."""

    def __init__(self, kept=None):
        pass

    def answer(self, call: str) -> str:
        """`call`: [its name, [what it is given], {its options}]. The answer: {"answer"}, or {"error"} in words."""
        name, given, options = json.loads(call)
        try:
            out = {"answer": CALLS[name](*given, **_options(CALLS[name], options))}
        except Invalid as e:
            out = {"error": str(e)}
        return json.dumps(out, ensure_ascii=False)


# What the calls share

def _melody(state: dict, t: tunes.Tune) -> breaks.Tune:
    """A tune's melody where the state's lead plays it."""
    return t.in_key(state["key"], breaks.IDIOMS.get(state["layers"]["melody"]["voice"], breaks.ANY))


def _credit(state: dict) -> dict | None:
    """Whose tune or chords a state plays, if they are a credited preset's."""
    form = lambda s: [s["harmony"][k] for k in ("style", "metre", "loop")]
    return next((credit for name, credit in CREDITS.items() if form(MOODS[name]) == form(state)), None)


def _names(state: dict) -> dict[int, str]:
    return music.spell(state["key"], music.slots_of(state["tones"]))


def _s(seconds: float) -> float:
    """To the microsecond, a twentieth of a sample: the same number in any browser."""
    return round(seconds, 6)


# What a call is given, checked

def _options(call, options: dict) -> dict:
    takes = [p for p in inspect.signature(call).parameters.values() if p.kind is p.KEYWORD_ONLY]
    names = [p.name for p in takes]
    for name in options:
        if name not in names:
            raise Invalid(f"{call.__name__} has no option {name!r}: there are {', '.join(names)}")
    for p in takes:
        if p.default is p.empty and p.name not in options:
            raise Invalid(f"{call.__name__} needs a {p.name}")
    return options


def _checked(state) -> dict:
    """A state, whole: what it does not say is as in the first one (state.DEFAULT)."""
    if not isinstance(state, dict):
        raise Invalid(f"a state is an object, as preset() gives, not {_said(state)}")
    try:
        return merge(DEFAULT, state)
    except Invalid:
        raise
    except Exception as e:  # a value of a kind that no setting has
        raise Invalid(f"that is not a state: {e}")


def _seed(x) -> str:
    if isinstance(x, bool) or not isinstance(x, (int, float, str)):
        raise Invalid(f"a seed is a number or a string, not {_said(x)}")
    return str(int(x) if isinstance(x, float) and x.is_integer() else x)


def _number(x, name: str, low: float, high: float) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not low <= x <= high:
        raise Invalid(f"{name} is a number from {low} to {high}, not {_said(x)}")
    return float(x)


def _whole(x, name: str, low: int, high: int) -> int:
    if _number(x, name, low, high) % 1:
        raise Invalid(f"{name} is a whole number, not {_said(x)}")
    return int(x)


def _place(x) -> tuple[float, float] | None:
    if x is None:
        return None
    if not isinstance(x, dict) or set(x) != {"energy", "brightness"}:
        raise Invalid(f"a target is {{ energy, brightness }}, as position() gives, or null, not {_said(x)}")
    return _number(x["energy"], "a target's energy", 0, 1), _number(x["brightness"], "a target's brightness", 0, 1)


def _list(x, name: str, known=None) -> list:
    if not isinstance(x, list) or not all(isinstance(v, str) for v in x):
        raise Invalid(f"{name} is a list of {'names' if known else "settings' paths"}, not {_said(x)}")
    for v in x:
        if known and v not in known:
            raise Invalid(f"there is no part {_said(v)}: there are {', '.join(known)}")
    return x


def _said(x) -> str:
    """A value as whoever gave it wrote it, near enough."""
    text = json.dumps(x, ensure_ascii=False)
    return text if len(text) < 80 else text[:77] + "..."
