"""How likely each of the players' moves is, one by one (ambient/perform.py).

It follows from the fidelity (ambient/breaks.py, BreakParams) or from how many notes there are to be (ambient/conductor.py). `moves`
gives a move a chance of its own instead, each time that it could be made: { fill: 0.5 }. Or some of its kinds, and the others keep
theirs: { ornament: { "slide-in": 0.3 } }. The dice are the same (ambient/dice.py): at a higher chance it is made wherever it was
made before, and in more places.
"""

from . import asked
from .asked import said
from .state import Invalid

KINDS = {"fill": ("arpeggio", "run", "neighbour", "roll"), "approach": ("above", "below", "chromatic"),
         "ornament": ("slide-in", "hammer", "pull", "double", "triplet")}
MOVES = {"melody": ("substitute", "anticipate", "passing", "octave", "fill", "free", "approach", "lick", "ornament", "slide", "slide-in"),
         "bass": ("walk-up", "rest"), "drums": ("ghost",), "pulse": ("play", "glint")}
ALL = tuple(x for own in MOVES.values() for x in own)


def read(given) -> dict | None:
    """Moves with their chances, checked. None for one of them, or for a kind, takes back what was asked for before; None for the
    whole of it, everything."""
    if given is None:
        return None
    if not isinstance(given, dict):
        raise Invalid(f'moves is an object, such as {{ fill: 0.5, ornament: {{ "slide-in": 0.3 }} }}, not {said(given)}')
    return {move: v if v is None else chance(move, v) for move, v in given.items()}


def chance(move: str, v) -> float | dict:
    if move not in ALL:
        raise Invalid(f"moves has no {move}: there are {', '.join(ALL)}")
    if not isinstance(v, dict):
        return asked.number(v, f"the chance of {move}", 0, 1)
    if move not in KINDS:
        raise Invalid(f"{move} has no kinds: its chance is a number from 0 to 1, not {said(v)}")
    for kind in v:
        if kind not in KINDS[move]:
            raise Invalid(f"{move} has no kind {kind}: there are {', '.join(KINDS[move])}")
    return {kind: x if x is None else asked.number(x, f"the chance of {move}'s {kind}", 0, 1) for kind, x in v.items()}


def merged(before: dict, new: dict | None) -> dict:
    """What was asked for, with this put into it."""
    out = dict(before) if new is not None else {}
    for move, v in (new or {}).items():
        if isinstance(v, dict):
            v = {**(out[move] if isinstance(out.get(move), dict) else {}), **v}
            v = {kind: x for kind, x in v.items() if x is not None} or None
            if v and sum(v.values()) > 1 + 1e-9:
                raise Invalid(f"the kinds of {move} have a chance of 1 at most, all together, not {said(v)}")
        if v is None:
            out.pop(move, None)
        else:
            out[move] = v
    return out


def asked_in(p: dict) -> dict:
    """What was asked for in a performance, from its beginning on."""
    v = p["provenance"]
    out = merged({}, v["options"].get("moves"))
    for e in v["interventions"]:
        if "moves" in e:
            out = merged(out, e["moves"])
    return out
