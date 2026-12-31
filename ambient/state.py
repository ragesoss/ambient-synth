"""What the room hears: the shared settings, presets, moods, and "surprise me".

The settings fall into four parts (ambient/presets.py): harmony, melody,
beat and sound. A preset for a part sets that part's settings and nothing
else, so a song (harmony and melody) can be played in any style (beat and
sound).
"""

import copy
import functools
import random

from . import harmony, tunes
from .harmony import LONGEST, METRES, PRESETS as LOOPS, STYLES as HARMONY_STYLES, parse_chart, valid_chord
from .melody import STYLES as MELODY_STYLES
from .music import ET, FAMILIES, KEYS, SCALES, check_tones, default_tones, preset_slots, slots_of
from .presets import BY_PART, IN_GENRES, PARTS, WHOLE, tune_parts
from .sounds import FOR_BANDS, LAYERS, OFF, PATTERN_OFF, PATTERNS

SHAPE = ["bright", "motion", "space", "echo", "notes", "tempo", "height", "swing", "pump", "drive"]
NO_OFF = {"pulse", "drums"}  # these parts go quiet by their pattern, not their voice

DEFAULT = {
    "key": "D",
    # the scale: semitones above the key note, each with its pitches: just
    # ratios, or "ET" (equal-tempered)
    "tones": default_tones(preset_slots("major_pentatonic")),
    "adaptive": False,  # retune each chord pure around its root
    "volume": 0.6,
    # the band: who plays each part, and how loud (the Sound part)
    "layers": {
        "pad": {"voice": "Warm", "level": 0.7},
        "bass": {"voice": "Sub", "level": 0.5},
        "melody": {"voice": "Bell", "level": 0.5},
        "texture": {"voice": "Wind", "level": 0.3},
        "pulse": {"voice": "Pluck", "level": 0.4},
        "drums": {"voice": "Electronic", "level": 0.6},
    },
    # what the parts in time play (the Beat part, with tempo, swing and pump)
    "beat": {"drums": OFF, "bass": "Held", "chords": "Held", "pulse": OFF},
    # evolution: how often a setting changes by itself (0: never), and how far
    "evolve": {"rate": 0.0, "form": True, "size": 0.3, "count": 0.0,
               # a direction: [energy, brightness] to head toward (None: wander), and how strongly
               "target": None, "pull": 0.5,
               # chance of a written edit per step, and how to choose it
               "melody": 0.0, "mix": "gentle", "arrivals": True, "linked": True, "attachment": 0.0},
    # settings that only change by hand: never by evolution, a mood or a preset
    "locks": ["volume"],
    # the metre: beats to the bar; and the chords' form: wandering, functional
    # cycles ending in cadences, or a loop of scale degrees (or borrowed chords: "♭VII"); chords per cycle,
    # how often a cycle comes home, the harmonic rhythm (0: 16 bars a chord
    # ... 1: one bar), how many notes the chords play (0 to 1: none to five),
    # major and minor triads only, and how often a chord comes from outside
    # the scale
    "harmony": {"metre": 4, "style": "Wander", "loop": [1, 5, 6, 4], "length": 0.5, "resolve": 0.5, "rhythm": 0.25,
                "size": 0.88, "plain": False, "borrow": 0.0},
    # how the melody is shaped
    "melody": {"style": "Scattered", "phrase": 0.55, "variation": 0.35, "range": 0.5, "leaps": 0.35,
               "syncopation": 0.25, "pickups": 0.4,
               # the Tune line's pull (ambient/breaks.py): 1 the tune as written, 0 free over the chords; and its note
               # density, the break's notes against the tune's (breaks.density_of: 0 a quarter of them, 0.5 as the
               # pull plays it, 1 twice them)
               "pull": 0.5, "density": 0.5, "line": None},
    "shape": {"bright": 0.4, "motion": 0.3, "space": 0.6, "echo": 0.2,
              "notes": 0.3, "tempo": 0.21, "height": 0.5,
              "swing": 0.0, "pump": 0.4, "drive": 0.1},
}


def get_path(state: dict, path: str):
    v = state
    for k in path.split("."):
        v = v[k]
    return v


def set_path(state: dict, path: str, value) -> None:
    keys = path.split(".")
    d = state
    for k in keys[:-1]:
        d = d[k]
    d[keys[-1]] = copy.deepcopy(value)


def family_of(tones: dict) -> str:
    """How a scale is tuned: "equal" if every tone but the home note is equal-tempered."""
    return "equal" if all(p == ET for k, ps in tones.items() if k != "0" for p in ps) else "just"


def preset_values(part: str, name: str, family: str | None = None) -> dict:
    """A part preset's settings, path by path: every setting of the part, a
    scale in this tuning or, if none is given, in its own. Shared: copy
    before changing."""
    return _preset_values(part, name, family)


@functools.lru_cache(maxsize=None)
def _preset_values(part: str, name: str, family: str | None) -> dict:
    change = dict(BY_PART[part][name][1])
    if "scale" in change:
        change["family"] = family or change.get("family", "just")
    s = merge(DEFAULT, change)
    return {path: copy.deepcopy(get_path(s, path)) for path in PARTS[part][1]}


def matching(state: dict) -> dict:
    """For each part, the preset its settings match now (None: none)."""
    family = family_of(state["tones"])
    out = {}
    for part, presets in BY_PART.items():
        here = {p: get_path(state, p) for p in PARTS[part][1]}
        out[part] = next((n for n in presets if preset_values(part, n, family) == here), None)
    return out


def apply_values(state: dict, values: dict) -> dict:
    """`state` with these settings, except the locked ones."""
    s = copy.deepcopy(state)
    for path, v in values.items():
        if path not in state["locks"]:
            set_path(s, path, v)
    return _check_line(s, "melody.line" in values and "melody.line" not in state["locks"])


def _compose(key, harmony, melody, beat, sound, extra) -> dict:
    s = copy.deepcopy(DEFAULT)
    s["key"] = key
    # Tunes supply their actual score. Other presets choose a named progression.
    parts = [("melody", melody), ("beat", beat), ("sound", sound)]
    if isinstance(harmony, dict):
        s = merge(s, {"family": "just", **harmony})
    else:
        parts.insert(0, ("harmony", harmony))
    for part, name in parts:
        for path, v in preset_values(part, name).items():
            set_path(s, path, v)
    return merge(s, extra)


class Invalid(ValueError):
    pass


def merge(state: dict, change: dict) -> dict:
    """A copy of `state` with `change` applied, checked. Raises Invalid."""
    s = copy.deepcopy(state)
    family = change.get("family", family_of(s["tones"]))  # how to tune the scale: as it is now, if the change does not say
    if family not in FAMILIES:
        raise Invalid(f"unknown tuning {family!r}")
    for k, v in change.items():
        if k == "family":  # by itself: the tones that there are, tuned that way
            if "scale" not in change and "tones" not in change:
                s["tones"] = default_tones(slots_of(s["tones"]), family)
            continue
        if k == "key":
            if v not in KEYS:
                raise Invalid(f"unknown key {v!r}")
            s["key"] = v
        elif k == "scale":  # sets the tones, at their usual just ratios or equal-tempered
            if v not in SCALES:
                raise Invalid(f"unknown scale {v!r}")
            s["tones"] = default_tones(preset_slots(v), family)
        elif k == "tones":
            try:
                s["tones"] = check_tones(v)
            except ValueError as e:
                raise Invalid(str(e))
        elif k == "harmony":
            v = dict(_dict(v, k))
            if "chart_speed" in v:
                speed = v.pop("chart_speed")
                tune = tunes.playing(s)
                if v or type(speed) is not int or speed not in (1, 2) or not tunes.chart_speed(tune):
                    raise Invalid("Choose 1× or 2× on an electronic arrangement.")
                v["loop"] = tunes.at_speed(tune, speed).loop
            metre = v.pop("metre", s["harmony"]["metre"])
            if isinstance(metre, bool) or metre not in METRES:
                raise Invalid(f"the metre is {harmony.SAID} beats to the bar")
            if metre != s["harmony"]["metre"]:
                was = None if "loop" in v or "chart" in v else tunes.playing(s)
                if tune := tunes.in_metre(was, metre):  # the tune that plays goes on, in that metre, and as much faster or slower than it is played by itself
                    s["harmony"]["loop"] = [dict(e) for e in tune.loop]
                    much = (50 + 100 * s["shape"]["tempo"]) / (50 + 100 * was.tempo)
                    s["shape"]["tempo"] = tune.tempo if s["shape"]["tempo"] == was.tempo else max(0.0, min(1.0, round((much * (50 + 100 * tune.tempo) - 50) / 100, 4)))
                elif "loop" not in v and "chart" not in v:  # the loop keeps its bars
                    s["harmony"]["loop"] = [_in_metre(e, metre / s["harmony"]["metre"]) for e in s["harmony"]["loop"]]
                s["harmony"]["metre"] = metre
            for name, x in v.items():
                if name == "style":
                    if x not in HARMONY_STYLES:
                        raise Invalid(f"unknown progression style {x!r}")
                    s["harmony"]["style"] = x
                elif name == "loop":
                    if isinstance(x, str) and x in LOOPS:  # a preset's name
                        x = LOOPS[x][0]
                    if not isinstance(x, list) or not 1 <= len(x) <= LONGEST or not all(_entry_ok(e) for e in x):
                        raise Invalid(f"a loop is 1 to {LONGEST} chords: scale degrees 1 to 7, borrowed chords or "
                                      "Roman numerals, each alone or as {chord, beats}")
                    s["harmony"]["loop"] = [dict(e) if isinstance(e, dict) else e for e in x]
                elif name == "chart":  # a chart in letter names, read in the key: the loop
                    try:
                        loop = parse_chart(str(x), s["key"], [int(t) for t in s["tones"]], metre)
                    except ValueError as e:
                        raise Invalid(str(e))
                    if len(loop) > LONGEST:
                        raise Invalid(f"a chart has {LONGEST} chords at most; this one has {len(loop)}")
                    s["harmony"]["loop"], s["harmony"]["style"] = loop, "Loop"
                elif name in ("length", "resolve", "rhythm", "size", "borrow"):
                    s["harmony"][name] = _unit(x, name)
                elif name == "plain":
                    if not isinstance(x, bool):
                        raise Invalid("plain must be true or false")
                    s["harmony"]["plain"] = x
                else:
                    raise Invalid(f"unknown harmony setting {name!r}")
        elif k == "beat":
            for name, x in _dict(v, k).items():
                if name not in PATTERNS:
                    raise Invalid(f"unknown part {name!r}")
                if x not in PATTERNS[name] and not (x == OFF and name in PATTERN_OFF):
                    raise Invalid(f"unknown {name} pattern {x!r}")
                s["beat"][name] = x
        elif k == "melody":
            for name, x in _dict(v, k).items():
                if name == "style":
                    if x not in MELODY_STYLES:
                        raise Invalid(f"unknown melody style {x!r}")
                    s["melody"]["style"] = x
                elif name == "line":
                    continue  # resolve it below, after the harmony, regardless of key order
                elif name in ("phrase", "variation", "range", "leaps", "syncopation", "pickups", "pull",
                              "density"):
                    s["melody"][name] = _unit(x, name)
                else:
                    raise Invalid(f"unknown melody setting {name!r}")
        elif k == "evolve":
            for name, x in _dict(v, k).items():
                if name == "target":
                    if x is not None and (not isinstance(x, list) or len(x) != 2):
                        raise Invalid("target must be [energy, brightness] or null")
                    s["evolve"]["target"] = None if x is None else [_unit(x[0], "energy"), _unit(x[1], "brightness")]
                    continue
                if name in ("arrivals", "linked", "mix", "form"):
                    if name == "mix":
                        if x not in ("gentle", "full"):
                            raise Invalid("mix must be gentle or full")
                    elif not isinstance(x, bool):
                        raise Invalid(f"{name} must be true or false")
                    s["evolve"][name] = x
                    continue
                if name not in ("rate", "size", "count", "pull", "melody", "attachment"):
                    raise Invalid(f"unknown evolution setting {name!r}")
                s["evolve"][name] = _unit(x, name)
        elif k == "locks":
            from .evolve import lockable
            names = lockable()
            if isinstance(v, list):  # the whole set (saved settings, moods)
                v = {path: True for path in v}
                locks = set()
            else:  # {path: on or off} from the page
                locks = set(s["locks"])
            for path, on in _dict(v, k).items():
                if path not in names:
                    raise Invalid(f"cannot lock {path!r}")
                (locks.add if on else locks.discard)(path)
            s["locks"] = sorted(locks)
        elif k == "adaptive":
            if not isinstance(v, bool):
                raise Invalid("adaptive must be true or false")
            s["adaptive"] = v
        elif k == "volume":
            s["volume"] = _unit(v, k)
        elif k == "shape":
            for name, x in _dict(v, k).items():
                if name not in SHAPE:
                    raise Invalid(f"unknown control {name!r}")
                s["shape"][name] = _unit(x, name)
        elif k == "layers":
            for layer, lc in _dict(v, k).items():
                if layer not in LAYERS:
                    raise Invalid(f"unknown layer {layer!r}")
                for f, x in _dict(lc, layer).items():
                    if f == "voice":
                        if x not in LAYERS[layer] and not (x == OFF and layer not in NO_OFF):
                            raise Invalid(f"unknown {layer} voice {x!r}")
                        s["layers"][layer]["voice"] = x
                    elif f == "level":
                        s["layers"][layer]["level"] = _unit(x, f"{layer} level")
                    else:
                        raise Invalid(f"unknown setting {f!r}")
        else:
            raise Invalid(f"unknown setting {k!r}")
    explicit = "line" in change.get("melody", {})
    if explicit:
        s["melody"]["line"] = change["melody"]["line"]
    return _check_line(s, explicit)


def _check_line(s, explicit=False):
    if s["melody"]["line"] is not None:
        from . import variation
        s["melody"]["line"] = variation.checked(s, explicit)
    return s


def keep_locked(new: dict, old: dict) -> dict:
    """`new`, with every locked setting (and the locks and evolution
    settings themselves) as in `old`. For moods and surprises."""
    s = copy.deepcopy(new)
    for path in old["locks"]:
        if "." in path:
            group, name = path.split(".", 1)
            s[group][name] = copy.deepcopy(old[group][name])
        else:
            s[path] = copy.deepcopy(old[path])
    s["locks"] = list(old["locks"])
    s["evolve"] = dict(old["evolve"])
    return _check_line(s)


def surprise(state: dict, rng: random.Random, family: str | None = None) -> dict:
    """Something new that still sounds fine: a preset for each part, at
    random, in a random key; now and then a part's voice swapped. In this
    tuning or, if none is given, in the harmony's own. (The chart of a tune
    in another genre is for its band, and there are more of those than of
    all the others.)"""
    s = copy.deepcopy(state)
    s["key"] = rng.choice(KEYS)
    for part, presets in BY_PART.items():
        for path, v in preset_values(part, rng.choice([n for n in presets if n not in IN_GENRES]), family).items():
            set_path(s, path, v)
    for layer in ("pad", "bass", "melody"):
        if rng.random() < 0.3:
            s["layers"][layer]["voice"] = rng.choice([v for v in LAYERS[layer] if (layer, v) not in FOR_BANDS])
    return s


def _in_metre(e, by: float):
    """A loop's chord as long in bars when the bar is `by` times as long."""
    return {**e, "beats": min(64, max(0.25, round(e["beats"] * by, 3)))} if isinstance(e, dict) and e.get("beats") else e


def _entry_ok(e) -> bool:
    if isinstance(e, dict):
        b = e.get("beats")
        return (set(e) <= {"chord", "beats", "tune", "bass", "double"}
                and ("double" not in e or (e["double"] is True and "tune" in e))
                and ("bass" not in e or type(e["bass"]) is int and 0 <= e["bass"] < 12)
                and valid_chord(e.get("chord")) and isinstance(e.get("tune", ""), str)
                and (b is None or (isinstance(b, (int, float)) and not isinstance(b, bool) and 0.25 <= b <= 64)))
    return valid_chord(e)


def _unit(x, name) -> float:
    try:
        x = float(x)
    except (TypeError, ValueError):
        raise Invalid(f"{name} must be a number")
    return min(1.0, max(0.0, x))


def _dict(v, name) -> dict:
    if not isinstance(v, dict):
        raise Invalid(f"{name} must be an object")
    return v


# The presets, each a whole state (ambient/presets.py WHOLE)
MOODS = {name: _compose(*parts[1:]) for name, parts in WHOLE.items()}


def whole(name: str) -> dict | None:
    """A whole state by its name: a preset's; or a tune's, as it was written or in a genre, that is no preset. Shared: copy before changing."""
    if name in MOODS:
        return MOODS[name]
    t = tunes.named(name)
    if t is None:
        return None
    if name not in _COMPOSED or _COMPOSED[name][0] is not t:
        _COMPOSED[name] = t, _compose(t.key, *tune_parts(t))
    return _COMPOSED[name][1]


_COMPOSED: dict[str, tuple] = {}  # a tune's name -> the tune, its whole state
