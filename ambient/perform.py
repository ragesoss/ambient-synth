"""Performances to compare, for other pages and programs (web/perform.js; README.md, "Performances to compare").

    one = perform(state, seed=42)
    other = vary(one, interventions=[{"change": "melody:24", "midi": 62}])
    compare(one, other)
    trace(other, "melody:24")

A performance is several phrases of what a state plays, whole: its composition, every decision of the players and what came of
it, every note, what the strings did, the single notes (web/notes.js) that make its sound, and where it comes from. It is
plain JSON. Everything in it has a name, and keeps it in what is made of it.

It is played by the rules of the synth (ambient/players.py) but with other dice, a set for each decision, so it is not what
`phrase` gives for the same seed.
"""

import hashlib
import itertools
import json
from functools import lru_cache
from pathlib import Path

from . import asked, compose, material, moves as chances, score, tunes
from .asked import OWN, plain, said
from .interventions import read, voice_of
from .sounds import OFF, PATTERN_OFF
from .state import Invalid
from .take import Take

MOST, LONGEST = 100, 4096  # phrases to ask for; beats in a performance, whatever is put into it
LAYERS = ("provenance", "composition", "clock", "musicians", "decisions", "notes", "gestures", "events", "voices", "duration")


def perform(state, *, seed, tune=None, key=None, musicians=None, range=None, phrases=OWN, fidelity=OWN, density=OWN, moves=None,
            parts=score.PARTS, recordings=True, timing=None, articulation=None) -> dict:
    """The first phrases of what a state plays: once through its tune, or four, if it is not said how many. `tune`: another than its
    own (ambient/material.py); `key`: another than the tune's. `musicians`: other instruments for its parts, and `range`: the lowest and
    the highest note of the melody. `moves`: how likely what they do with the tune is, one by one, where that is not to follow from the
    fidelity (ambient/moves.py). `timing`: the clock, and how each musician goes by it, if they are not to keep perfect time
    (ambient/timing.py). `articulation`: how the melody is played by hand, if it is to be more than notes by themselves
    (ambient/articulation.py)."""
    state, key, options = asked.whole_state(state), key and material.key_of(key), {}
    if tune is not None:
        options["tune"] = plain(tune)
        brought = material.read(options["tune"])
        state = material.stated(state, brought, key)
    elif key:
        state["key"] = key
    for part, voice in asked.parts_of(musicians, "musicians", score.PARTS).items():
        if voice == OFF and part in PATTERN_OFF:
            state["beat"][part] = OFF
        else:
            state["layers"][part]["voice"] = OFF if voice == OFF else voice_of(part, voice)
    state = plain(state)  # as it will be in the performance
    t = tunes.playing(state) if tune is None else brought
    compose.set_line(state, fidelity, density, t if t and t.melody.notes else None)
    if tune is None and state["melody"]["style"] != "Tune":
        t = None  # they play its chords, and a line of their own
    phrases = (len(t.melody.phrases()) if t else 4) if phrases is OWN else asked.whole(phrases, "phrases", 1, MOST)
    lasts = [t.melody.span(j) for j, _ in enumerate(t.melody.phrases())] if t else []
    if t and sum(end - beat for beat, end in itertools.islice(itertools.cycle(lasts), phrases)) > LONGEST:
        raise Invalid(f"a performance has at most {LONGEST} beats, and {phrases} phrases of this tune have more")
    parts = asked.names(list(parts) if isinstance(parts, tuple) else parts, "parts", score.PARTS)
    options |= {"phrases": phrases, "parts": [p for p in score.PARTS if p in parts], "recordings": asked.yes_or_no(recordings, "recordings")}
    if range is not None:
        options["range"] = asked.span(range, "range", 12, 120, 12)
    if moves is not None:
        options["moves"] = plain(chances.merged({}, chances.read(plain(moves))))
    return finished(Take(state, asked.seed(seed), options).begin(plain(timing), plain(articulation)), state, None, [])


def vary(performance, *, interventions, propagate=False) -> dict:
    """The performance with these interventions in it, one after another (ambient/interventions.py): as edits that change
    nothing else or, with `propagate`, with all that the players make of them."""
    p = whole(performance)
    if "reactions" in p:
        raise Invalid("musicians who heard each other played this: change the plan, or what they go by, and let them play again")
    history, t = list(p["provenance"]["interventions"]), Take.of(p, version())
    asked.yes_or_no(propagate, "propagate")
    for x in interventions if isinstance(interventions, list) else [interventions]:
        history.append(read(plain(x), t, propagate))
        t.do(history[-1])
        if len(t.composition["beats"]) > LONGEST:
            raise Invalid(f"a performance has at most {LONGEST} beats, and with {said(x)} it would have {len(t.composition['beats'])}")
    return finished(t, p["provenance"]["state"], p["provenance"]["id"], history)


def finished(t: Take, state: dict, parent: str | None, history: list) -> dict:
    """A performance, as it is given."""
    p = {"provenance": {"parent": parent, "composer": t.foreign or version(), "seed": t.seed, "state": state, "options": t.options,
                        "interventions": history}, **t.whole()}
    p["composition"] = {"credit": compose.credit(state), **p["composition"]}
    return named(p | {"duration": p["clock"][-1]})


def named(p: dict) -> dict:
    """A performance as it is given, with its name."""
    p = plain(p)
    p["provenance"] = {"id": name_of(p), **p["provenance"]}
    return p


def compare(one, other, *, voices=None) -> dict:
    """What is different between two performances, layer by layer, and where it can be heard (ambient/compare.py). `voices`: others
    that they are rendered with, {"Dobro": "Dobro (string)"}: what is heard, and from when on, depends on them."""
    from .compare import compare
    if voices is not None and not (isinstance(voices, dict) and all(isinstance(v, str) for v in voices.values())):
        raise Invalid(f'voices is an object, which voice instead of which, {{ "Dobro": "Dobro (string)" }}, not {said(voices)}')
    return plain(compare(whole(one), whole(other), voices or {}))


def trace(performance, of=None) -> dict:
    """The whole account of a performance by its layers, from what is composed to what is rendered; or what there is in them about
    one thing in it, by its name (ambient/compare.py)."""
    from .compare import trace
    return plain(trace(whole(performance), of))


CALLS = {f.__name__: f for f in (perform, vary, compare, trace)}


# What they share

@lru_cache
def version() -> str:
    """Which composer this is: a hash of all that it plays by, the same wherever it runs."""
    root, h = Path(__file__).parent, hashlib.sha256()
    for path in sorted([*root.glob("*.py"), root / "balance.json", *tunes.FOLDER.glob("*.json"), root.parent / "recordings" / "recordings.json"],
                       key=lambda p: (p.parent.name, p.name)):
        h.update(f"{path.name}\n".encode() + path.read_bytes())
    return h.hexdigest()[:12]


def whole(p) -> dict:
    """A performance, if that is one."""
    if not isinstance(p, dict) or any(k not in p for k in LAYERS):
        raise Invalid(f"a performance is an object, as perform() gives, not {said(p)}")
    return p


def name_of(p: dict) -> str:
    """A performance's name: a hash of all that is in it."""
    return hashlib.sha256(json.dumps(p, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:12]
