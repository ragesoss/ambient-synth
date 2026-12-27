"""What the calls for other pages are given, checked (ambient/compose.py, ambient/perform.py). What makes no sense is refused
in words (Invalid)."""

import inspect
import json

from .state import DEFAULT, Invalid, merge

OWN = object()  # an option left out: the state's own setting


def options(call, given: dict) -> dict:
    """A call's options: what stands after the * in its definition."""
    takes = [p for p in inspect.signature(call).parameters.values() if p.kind is p.KEYWORD_ONLY]
    names = [p.name for p in takes]
    for name in given:
        if name not in names:
            raise Invalid(f"{call.__name__} has no option {name!r}: there are {', '.join(names)}")
    for p in takes:
        if p.default is p.empty and p.name not in given:
            raise Invalid(f"{call.__name__} needs {'a seed' if p.name == 'seed' else p.name}")
    return given


def whole_state(state) -> dict:
    """A state, whole: what it does not say is as in the first one (state.DEFAULT)."""
    if not isinstance(state, dict):
        raise Invalid(f"a state is an object, as preset() gives, not {said(state)}")
    try:
        return merge(DEFAULT, state)
    except Invalid:
        raise
    except Exception as e:  # a value of a kind that no setting has
        raise Invalid(f"that is not a state: {e}")


def seed(x) -> str:
    if isinstance(x, bool) or not isinstance(x, (int, float, str)):
        raise Invalid(f"a seed is a number or a string, not {said(x)}")
    return str(int(x) if isinstance(x, float) and x.is_integer() else x)


def number(x, name: str, low: float, high: float) -> float:
    if isinstance(x, bool) or not isinstance(x, (int, float)) or not low <= x <= high:
        raise Invalid(f"{name} is a number from {low} to {high}, not {said(x)}")
    return float(x)


def whole(x, name: str, low: int, high: int) -> int:
    if number(x, name, low, high) % 1:
        raise Invalid(f"{name} is a whole number, not {said(x)}")
    return int(x)


def place(x) -> tuple[float, float] | None:
    if x is None:
        return None
    if not isinstance(x, dict) or set(x) != {"energy", "brightness"}:
        raise Invalid(f"a target is {{ energy, brightness }}, as position() gives, or null, not {said(x)}")
    return number(x["energy"], "a target's energy", 0, 1), number(x["brightness"], "a target's brightness", 0, 1)


def names(x, name: str, known=None) -> list:
    if not isinstance(x, list) or not all(isinstance(v, str) for v in x):
        raise Invalid(f"{name} is a list of {'names' if known else "settings' paths"}, not {said(x)}")
    for v in x:
        if known and v not in known:
            raise Invalid(f"there is no part {said(v)}: there are {', '.join(known)}")
    return x


def parts_of(x, name: str, known) -> dict:
    """What is said of each part, by its name."""
    if x is not None and not isinstance(x, dict):
        raise Invalid(f"{name} is an object, each part by its name, not {said(x)}")
    names(list(x or ()), name, known)
    return x or {}


def span(x, name: str, low: int, high: int, least: int) -> list[int]:
    """From one whole number to another, at least so much higher."""
    if not isinstance(x, list) or len(x) != 2:
        raise Invalid(f"{name} is [its lowest, its highest], not {said(x)}")
    lo, hi = (whole(v, name, low, high) for v in x)
    if hi - lo < least:
        raise Invalid(f"{name} goes at least {least} higher, not from {lo} to {hi}")
    return [lo, hi]


def yes_or_no(x, name: str) -> bool:
    if not isinstance(x, bool):
        raise Invalid(f"{name} is true or false, not {said(x)}")
    return x


def plain(x):
    """The same in any browser, and when it was kept as JSON: with 6 decimals, and a whole number is one."""
    if isinstance(x, float):
        return int(x) if x.is_integer() else round(x, 6)
    if isinstance(x, dict):
        return {k: plain(v) for k, v in x.items()}
    return [plain(v) for v in x] if isinstance(x, (list, tuple)) else x


def said(x) -> str:
    """A value as whoever gave it wrote it, near enough."""
    text = json.dumps(x, ensure_ascii=False)
    return text if len(text) < 80 else text[:77] + "..."
