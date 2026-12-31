"""A tune that keeps its melody when the chords move.

The source is the arrangement, before the player's octave and key. Keep a
bounded difference from that source, never the route taken to get there.
Only the experiment and the room's Undo list need to keep the route.
"""

import json
from dataclasses import replace
from functools import lru_cache

from . import compose, edits, harmony, material, music, tunes
from .evolution_timing import Boundary
from .state import Invalid, merge, whole

LIMIT = 128_000
LOCK = "melody.line"


def _json(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


@lru_cache(maxsize=24)
def _source(name):
    t = tunes.named(name)
    if t is None:
        raise Invalid("The source of this melody is missing.")
    # The editor keeps one identity for both speeds, in the original
    # arrangement's written beats, even when the band starts in double time.
    state = whole(name)
    if tunes.chart_speed(t) == 2:
        t = tunes.at_speed(t, 1)
        state = {**state, "harmony": {**state["harmony"], "loop": t.loop}}
    return _edition(t, state)


def _edition(t, state):
    data = compose._written(state, t, t.melody)
    # The editor counts written beats. A few bands double a waltz too,
    # outside the supplied-score reader's 'in_two' convention.
    if t.metre != 4:
        data["in_two"] = False
    score = material.inspect(data)
    return score, "1-" + edits.fingerprint(score)[:16]


def clear():
    """Forget copies of an imported tune, including its other arrangements."""
    _source.cache_clear()
    _read.cache_clear()


def start(state):
    t = tunes.playing(state)
    if t is None:
        raise Invalid("Choose a tune first.")
    return {"source": t.name, "version": _source(t.name)[1], "generation": 0, "patch": ""}


def fits(h, t):
    """An explicit chart on the written half-beat grid, still the length of the tune."""
    loop = h["loop"]
    t = tunes.reading(t, loop)
    return (h["style"] == "Loop" and t.metre == h["metre"]
            and all(isinstance(e, dict) and e.get("tune", t.name) == t.name
                    and e.get("beats") and (e["beats"] * 2 * t.k) % 1 == 0 for e in loop)
            and harmony.timeline(h)[1] * t.k == t.melody.beats * 4)


def checked(state, explicit):
    """Validate on entry, including on reload. Never fit a saved edit to a new source."""
    line = state["melody"]["line"]
    if line is True:
        if state["melody"]["style"] != "Tune":
            raise Invalid("Set the melody style to Tune first.")
        line = start({**state, "melody": {**state["melody"], "line": None}})
    if not (isinstance(line, dict) and set(line) == {"source", "version", "generation", "patch"}
            and all(isinstance(line[k], str) for k in ("source", "version", "patch"))
            and len(line["patch"]) <= LIMIT and type(line["generation"]) is int
            and 0 <= line["generation"] < 2**53 and (line["generation"] or not line["patch"])):
        raise Invalid("Invalid or oversized melody.")
    t = tunes.named(line["source"])
    if t and line["version"] != _source(t.name)[1]:
        # Only migrate a verified earlier chart division. The score, including every melody note, must still match.
        base = whole(t.name)
        for loop in tunes.earlier_charts(t):
            earlier = {**base, "harmony": {**base["harmony"], "loop": loop}}
            if line["version"] == _edition(t, earlier)[1]:
                line = {**line, "version": _source(t.name)[1]}
                break
    if not t or line["version"] != _source(t.name)[1]:
        raise Invalid("This melody was made from a different version of the tune.")
    chosen = tunes.on_chart(state["harmony"])
    if not fits(state["harmony"], t) or (chosen and chosen.name != t.name):
        if not explicit and LOCK not in state["locks"]:
            return None
        raise Invalid("This melody needs its own metre and a loop of the same length. Unlock it to change the form.")
    if line["patch"]:
        try:
            _read(t.name, line["patch"])
        except (ValueError, TypeError, AttributeError, KeyError, IndexError, OverflowError, RecursionError):
            raise Invalid("This melody cannot be restored.") from None
    return dict(line)


def _phrases(score):
    return [[p["beat"], p["arrival"], p["repeats"]] for p in score["phrases"]]


def _difference(source, current):
    a, b = edits.groups(source), edits.groups(current)
    gone = [i for i in a if i not in b]
    put = [n for i, group in b.items() if a.get(i) != group for n in group]
    cuts = _phrases(current)
    if cuts == _phrases(source):
        cuts = []
    rows = [[n.get("id"), n["beat"], n["beats"], n["midi"], n["how"], n.get("bend")] for n in put]
    found = current["found"] if current["found"] != source["found"] else None
    return _json([gone, rows, cuts, found]) if gone or put or cuts or found is not None else ""


@lru_cache(maxsize=24)
def _read(name, patch):
    """Only computed on score changes. No mutable settings or dice in this cache."""
    source = _source(name)[0]
    gone, rows, cuts, found = json.loads(patch)
    put = [{"beat": b, "beats": d, "midi": p, "how": h, **({"id": i} if i else {}), **({"bend": bend} if bend else {})}
           for i, b, d, p, h, bend in rows]
    if put and put[0]["how"] == "double":
        raise Invalid("Missing lead note")
    notes = edits.groups(source)
    for i in gone:
        del notes[i]
    notes.update(edits.groups({"notes": put}))
    new = {**source, "notes": [n for group in notes.values() for n in group]}
    if found is not None:
        new["found"] = found
    if cuts:
        new["phrases"] = [{"beat": b, "arrival": a, "repeats": r} for b, a, r in cuts]
    score = material.inspect(new)
    if (tunes.named(name).k == 2 and any((a["bar"] - b["bar"]) % 2 for a, b in zip(source["phrases"], score["phrases"]))
            or [p["phrases"] for p in score["parts"]] != [p["phrases"] for p in source["parts"]]
            or any(a["arrival"] is not None and b["arrival"] is None for a, b in zip(source["phrases"], score["phrases"]))
            or patch != _difference(source, score)):
        raise Invalid("Invalid melody difference")
    m = material.read(score).melody
    if m.lead:  # Live loops, like the built-ins, play the pickup on the way round.
        m = replace(m, notes=m.into_another(), lead=[])
        for j, landing in enumerate(m.lands):
            if landing is not None and not any(abs(n.t - landing) < 1e-6 for n in m.melody):
                raise Invalid("The pickup displaces an arrival")
    return score, replace(m, cycle=tunes.named(name).melody.cycle)


def playing(line, loop):
    t = tunes.named(line["source"])
    if not t or _source(t.name)[1] != line["version"]:
        return None
    t = tunes.reading(t, loop)
    melody = _read(t.name, line["patch"])[1] if line["patch"] else t.melody
    credit = t.credit
    if line["generation"]:
        from .mutations import credit_text
        credit = credit_text(credit)
    if loop != t.loop:
        credit += " (chords varied by Mode Collapse)"
    return replace(t, melody=melody, loop=loop, credit=credit)


def scores(state, line):
    """Current and original, over today's harmony, in the source's key."""
    name, patch = line["source"], line["patch"]
    t, original = tunes.named(name), _source(name)[0]
    slots, h = music.slots_of(state["tones"]), state["harmony"]
    t = tunes.reading(t, h["loop"])
    at, chords = 0, []
    for i, e in enumerate(h["loop"]):
        pcs = harmony.loop_chord(t.key, slots, h, i)[0]
        bass = harmony.loop_bass(t.key, e)
        chords.append({"beat": at, "beats": e["beats"] * t.k, "pitches": pcs, **({"bass": bass} if bass is not None else {})})
        at += e["beats"] * t.k
    both = {"chords": chords, "scale": material.scale_name(slots)}
    current = _read(name, patch)[0] if patch else original
    return {**current, **both}, {**original, **both}


def change(state, rng, size, *, reset=False, boundary=Boundary.TOP):
    """An explicit action or one step in the mix. No playback or performance dice."""
    from .figures import CHOICES
    from .mutations import mutate
    if LOCK in state["locks"]:
        raise Invalid("Unlock the written melody first.")
    line = state["melody"]["line"] or start(state)
    if reset:
        return merge(state, {"melody": {"line": start(state)}}), "Returned to the original melody"
    if state["melody"]["style"] != "Tune":
        raise Invalid("Set the melody style to Tune first.")
    ev = state["evolve"]
    now, original = scores(state, line)
    exclude = None
    if boundary == Boundary.BAR:
        # Small changes to individual notes and pairs remain available even
        # when the full mix includes operations on whole figures.
        exclude = [k for k, choice in CHOICES.items() if not choice.gentle or not 0 < choice.most <= 2]
    elif boundary == Boundary.PHRASE:
        exclude = ["boundary", "resemble", "cadence"]
    result = mutate(now, seed=rng.getrandbits(32), size=size, mix=ev["mix"], original=original, exclude=exclude,
                    attachment=ev["attachment"], arrivals=ev["arrivals"], repeats="linked" if ev["linked"] else "one")
    if not result["edit"]:
        return None, result["reason"]
    new = {**line, "generation": line["generation"] + 1, "patch": _difference(original, result["tune"])}
    try:
        after = merge(state, {"melody": {"line": new}})
    except Invalid as exc:
        return None, str(exc)
    if not state["melody"]["line"]:
        after["evolve"]["melody"] = 0.0  # one by hand on a new tune never starts an automatic walk
    return after, result["edit"]["description"]
