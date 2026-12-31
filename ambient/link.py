"""A link to what is set: a preset or a tune by its name, and what is different from it.

The page has it in its address (web/page.js), so that whoever opens it starts from the same. What is changed the most is in words, as
key=D and tempo=96 are; the rest is one code, `set`. The volume and the locks are nobody else's, and are not in it. Nor is a score that
somebody brought: it is only in their browser.
"""

import base64
import copy
import json
import zlib

from . import tunes
from .music import FAMILIES, default_tones, slots_of
from .presets import ASPECTS
from .state import DEFAULT, MOODS, Invalid, family_of, get_path, merge, whole

FLATS = {"C#": "Db", "F#": "Gb"}  # a # would end the address
SHARPS = {**{v: k for k, v in FLATS.items()}, "D#": "Eb", "G#": "Ab", "A#": "Bb"}
SHARED = [p for _, paths in ASPECTS.values() for p in paths]
LONGEST = 40_000  # of what a code holds, in bytes: it is somebody else's
HALF = 3  # a preset with so many of the five aspects the same gives its name


def of(state: dict) -> dict | None:
    """{preset: its name or None, settings: {name: text}}. None: there is no link to it, as it plays a score of somebody's own."""
    tune = tunes.playing(state)
    if (tune and tune.of in tunes.OWN) or (not tune and state["melody"].get("line")):
        return None
    settings = {}
    if tune:
        name = f"{tune.of}, {tune.genre}" if tune.genre else tune.of
        if name != tune.name:
            settings["metre"] = str(tune.metre)
        if (speed := tunes.chart_speed(tune)) and speed != tunes.named(tune.name).k:
            settings["chart"] = str(speed)
    else:
        name = _nearest(state)
    now, _ = read(name, settings)
    if state["harmony"]["metre"] != now["harmony"]["metre"]:
        settings["metre"] = str(state["harmony"]["metre"])
    if state["key"] != now["key"]:
        settings["key"] = FLATS.get(state["key"], state["key"])
    if _close(state["shape"]["tempo"]) != _close(now["shape"]["tempo"]):
        settings["tempo"] = f"{50 + 100 * _close(state['shape']['tempo']):.10g}"
    family = family_of(state["tones"])
    if family != family_of(now["tones"]) and state["tones"] == default_tones(slots_of(state["tones"]), family):
        settings["tuning"] = family
    if state["evolve"]["rate"] > 0 or not state["evolve"]["form"]:
        settings["evolve"] = f"{100 * _close(state['evolve']['rate']):.10g}"
    now, _ = read(name, settings)
    if rest := _differs(_shared(now), _shared(state)):
        if len(json.dumps(rest, ensure_ascii=False, separators=(",", ":")).encode()) > LONGEST:
            return None
        settings["set"] = _packed(rest)
    return {"preset": name, "settings": settings}


def read(name: str | None, settings: dict, state: dict = DEFAULT) -> tuple[dict, int]:
    """The whole state that a link is to, and how many of its settings are not known here: they are left out, and the rest is as it says. What no link has
    is as in `state`."""
    s = copy.deepcopy(whole(name) if name is not None and whole(name) else DEFAULT)
    for k in ("volume", "locks", "evolve", "adaptive"):
        s[k] = copy.deepcopy(state[k])
    lost = 0

    def put(change) -> None:
        nonlocal s, lost
        try:
            s = merge(s, change())
        except (Invalid, ValueError, TypeError, KeyError, AttributeError, RecursionError):
            lost += 1

    if "metre" in settings:
        put(lambda: {"harmony": {"metre": int(settings["metre"])}})
        if tune := tunes.playing(s):  # its players strike as that metre has it
            s = {**copy.deepcopy(whole(tune.name)), **{k: s[k] for k in ("volume", "locks", "evolve", "adaptive")}}
    if "chart" in settings:
        put(lambda: {"harmony": {"chart_speed": {"1": 1, "2": 2}[settings["chart"]]}})
    if "tuning" in settings:
        put(lambda: {"family": settings["tuning"]})
    if "key" in settings:
        put(lambda: {"key": SHARPS.get(settings["key"], settings["key"])})
    if "tempo" in settings:
        put(lambda: {"shape": {"tempo": round((_number(settings["tempo"]) - 50) / 100, 4)}})
    if "evolve" in settings:
        s["evolve"] = copy.deepcopy(DEFAULT["evolve"])
        put(lambda: {"evolve": {"rate": round(_number(settings["evolve"]) / 100, 4)}})
    if "set" in settings:
        try:
            rest = _unpacked(settings["set"])
        except (ValueError, zlib.error, RecursionError):
            return s, lost + 1
        for change in _each(rest):
            put(lambda: change)
    return s, lost


def _nearest(state: dict) -> str | None:
    """The preset that this is still like, if there is one. None is what there is at first, too."""
    best = None
    for name, mood in ((None, DEFAULT), *MOODS.items()):
        if tunes.playing(mood):  # a tune is still that one with most of its chords
            its, here = mood["harmony"]["loop"], state["harmony"]["loop"]
            if state["harmony"]["style"] != "Loop" or 2 * sum(a == b for a, b in zip(its, here)) <= max(len(its), len(here)):
                continue
        same = sum(all(get_path(mood, p) == get_path(state, p) for p in paths) for _, paths in ASPECTS.values())
        if same >= HALF and (best is None or same > best[0]):
            best = same, name
    return best and best[1]


def _close(x):
    """As near as anybody can hear: then a link is short."""
    return round(x, 3) if isinstance(x, float) else x


def _shared(state: dict) -> dict:
    """What a link has of a state, but for what is in words by now."""
    out = {}
    for path in SHARED:
        *over, last = path.split(".")
        d = out
        for k in over:
            d = d.setdefault(k, {})
        d[last] = get_path(state, path)
    out["adaptive"] = state["adaptive"]
    if state["evolve"]["rate"] > 0:
        out["evolve"] = state["evolve"]
    elif not state["evolve"]["form"]:
        out["evolve"] = {"form": False}
    chart = out["harmony"]["loop"]
    if isinstance(chart[0], dict) and "tune" in chart[0]:
        # A changed chart can outlive the import, including its arrangements.
        t = tunes.named(chart[0]["tune"])
        if not t or t.of in tunes.OWN:
            out["harmony"]["loop"] = [{k: v for k, v in chart[0].items() if k not in ("tune", "double")}, *chart[1:]]
    return out


WHOLE = ("tones", "loop", "target", "line")  # these are one setting each


def _differs(a: dict, b: dict) -> dict:
    """What there is to change in `a` for it to be `b`."""
    out = {}
    for k, v in b.items():
        if isinstance(v, dict) and k not in WHOLE:
            if deeper := _differs(a.get(k, {}), v):
                out[k] = deeper
        elif _close(v) != _close(a.get(k)):
            out[k] = _close(v)
    return out


def _each(change, over: tuple = ()):
    """A change, setting by setting: then one that is not known here does not lose the others."""
    for k, v in change.items():
        if isinstance(v, dict) and k not in WHOLE and len(over) < 3:
            yield from _each(v, (*over, k))
        else:
            yield _in((*over, k), v)


def _in(over: tuple, v) -> dict:
    for k in reversed(over):
        v = {k: v}
    return v


def _number(text) -> float:
    x = float(text)
    if x != x or abs(x) > 1e6:
        raise ValueError(f"{text} is no number")
    return x


def _packed(change: dict) -> str:
    text = json.dumps(change, ensure_ascii=False, separators=(",", ":")).encode()
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return base64.urlsafe_b64encode(c.compress(text) + c.flush()).decode().rstrip("=")


def _unpacked(code: str) -> dict:
    code = str(code)
    data = base64.b64decode(code + "=" * (-len(code) % 4), altchars=b"-_", validate=True)
    d = zlib.decompressobj(-15)
    text = d.decompress(data, LONGEST)
    if not d.eof:
        raise ValueError("not a code of ours")
    change = json.loads(text)
    if not isinstance(change, dict):
        raise ValueError("not a code of ours")
    return change
