"""Reversible edits to a canonical tune. Store the changed fragments, with their unchanged neighbours.

Both directions run the same checks. No musical decisions, key-dependent calculations or dice are needed
to play an edit back. An edit belongs to one particular parent, even when several songs share a passage.
"""

import hashlib
import json
from bisect import bisect_right
from copy import deepcopy

from . import asked, material
from .figures import CHOICES, FAMILY
from .state import Invalid


def fingerprint(value):
    """Catch stale input and damaged records across a JSON round trip, including through JavaScript."""
    data = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(data.encode()).hexdigest()


def groups(score):
    """One entry per attack. Added voices travel inside the entry, never on their own."""
    out = {}
    for n in score["notes"]:
        if n["how"] != "double":
            name = n["id"] + ("@0" if n["beat"] < 0 else "")
            out[name] = []
        out[name].append(n)
    return out


def fragments(a, b):
    """Changes cannot reorder retained identities. Each unchanged attack ends the preceding fragment."""
    old, new = list(a), list(b)
    i = j = 0
    left = None
    out = []
    for name in [*(k for k in old if b.get(k) == a[k]), None]:
        x = old.index(name, i) if name is not None else len(old)
        y = new.index(name, j) if name is not None else len(new)
        if i < x or j < y:
            out.append({"left": left, "right": name, "before": [n for k in old[i:x] for n in a[k]],
                        "after": [n for k in new[j:y] for n in b[k]]})
        i, j, left = x + 1, y + 1, name
    return out


def spans_of(notes):
    """Length of the union. Count a sounding beat just once, even when two notes overlap."""
    total, until = 0, -16
    for n in sorted(notes, key=lambda n: n["beat"]):
        start = n["beat"]
        end = start + n["beats"]
        total += max(0, end - max(start, until))
        until = max(end, until)
    return round(total, 6)


def changes(a, b, line):
    """Name notes, not their positions. Include the intervals on both edges and across an insertion or deletion."""
    old, new = ({k: v[0] for k, v in side.items()} for side in (a, b))
    both = [k for k in old if k in new]
    attacks = [k for k in dict.fromkeys([*old, *new]) if a.get(k) != b.get(k)]
    def end(n):
        return round(n["beat"] + n["beats"], 6)
    def within(n):
        return n["midi"] % 12 in line.chord(n["beat"])
    def steps(ns):
        return {(k, j): ns[j]["midi"] - ns[k]["midi"] for k, j in zip(ns, list(ns)[1:])}
    was, now = steps(old), steps(new)
    return {
        "attacks": attacks,
        "beats": spans_of([side[k] for side in (old, new) for k in attacks if k in side]),
        "pitches": [k for k in both if old[k]["midi"] != new[k]["midi"]],
        "onsets": [k for k in both if old[k]["beat"] != new[k]["beat"]],
        "releases": [k for k in both if end(old[k]) != end(new[k])],
        "additions": [k for k in new if k not in old], "removals": [k for k in old if k not in new],
        "chords": [k for k in attacks if k in old and k in new and within(old[k]) != within(new[k])],
        "intervals": [{"ids": list(pair), "before": was.get(pair), "after": now.get(pair)}
                      for pair in dict.fromkeys([*was, *now]) if was.get(pair) != now.get(pair)],
    }


def describe(line, move, sites, params):
    parts = line.score["parts"]
    part = line.score["phrases"][sites[0].phrase]["part"]
    name = parts[part]["name"]
    matching = [i for i, p in enumerate(parts) if p["name"] == name]
    touched = sorted({line.score["phrases"][s.phrase]["part"] for s in sites})
    order = ["first", "second", "third", "fourth", "fifth", "sixth"]
    if len(matching) > 1 and len(matching) <= len(order) and all(i in matching for i in touched):
        where = " and ".join(order[matching.index(i)] for i in touched).capitalize() + " " + name
    else:
        where = " and ".join(dict.fromkeys(parts[i]["name"] for i in touched))
    bar = bisect_right(line.laid.lines, sites[0].start) - parts[part]["bar"]
    mode = params.get("mode")
    label = {
        ("interval", "expand"): "widen an interval", ("interval", "contract"): "narrow an interval",
        ("repeat", "repeat"): "repeat a pitch", ("repeat", "break"): "break a repetition",
        ("pair", "long-short"): "play a long note then a short one", ("pair", "short-long"): "play a short note then a long one",
        ("pair", "even"): "even out two notes", ("rhythm", "borrow"): "borrow a rhythm", ("rhythm", "exchange"): "exchange rhythms",
        ("neighbour", "add"): "visit a neighbour and come back", ("neighbour", "remove"): "simplify a turn",
        ("pickup", "add"): "add a pickup", ("pickup", "remove"): "remove a pickup",
        ("elide", "previous"): "hold the preceding note", ("elide", "next"): "bring in the next note",
        ("elide", "carve"): "carve a note out of a hold", ("arpeggiate", "add"): "arpeggiate a chord",
        ("arpeggiate", "sustain"): "sustain a chord tone", ("space", "leave"): "leave space", ("space", "fill"): "fill a rest with a motif",
        ("resemble", "closer"): "bring two phrases closer", ("resemble", "further"): "give a repeat its own turn",
    }.get((move, mode), CHOICES[move].label.lower())
    if move == "split":
        label += " into " + ("two" if params["count"] == 2 else str(params["count"]))
    elif move in ("diatonic", "chromatic", "octave"):
        label += " up" if params["direction"] > 0 else " down"
    elif move in ("anticipate", "delay"):
        amount = params["amount"]
        label += " by " + {1: "a beat", 0.5: "half a beat", 0.25: "a quarter beat"}.get(amount, f"{amount:g} beats")
    elif move == "boundary":
        label += " later" if params["direction"] > 0 else " earlier"
    return f"{where}, {'bar ' + str(bar) if bar > 0 else 'pickup'}, {label}"


def seal(edit):
    return {**edit, "checksum": fingerprint(edit)}


def record(line, child, move, seed, options, sites, details, ancestry, later):
    score = line.score
    a, b = groups(score), groups(child)
    metadata = {k: {"before": score[k], "after": child[k]} for k in ("phrases", "credit", "found") if score[k] != child[k]}
    delta = changes(a, b, line)
    phrases = {s.phrase for s in sites}
    for k in delta["attacks"]:
        for side in (a, b):
            if k in side:
                phrases.add(line.phrase(side[k][0]["beat"]))
    return seal(asked.plain({
        "version": 1, "move": move, "family": FAMILY[move], "seed": seed, "options": options, "details": details,
        "description": describe(line, move, sites, details[0]), "occurrences": sorted(phrases), "changes": delta,
        "ancestry": ancestry, "inverse": False, "later": later,
        "parent": fingerprint(score), "child": fingerprint(child), "fragments": fragments(a, b), "metadata": metadata,
    }))


def checked(edit):
    if not isinstance(edit, dict) or edit.get("version") != 1 or not isinstance(edit.get("move"), str) or edit["move"] not in CHOICES:
        raise Invalid("a melody edit needs a known version and move")
    body = {k: v for k, v in edit.items() if k != "checksum"}
    try:
        expected = fingerprint(body)
    except (TypeError, ValueError) as e:
        raise Invalid("the melody edit is not a JSON record") from e
    if edit.get("checksum") != expected or not isinstance(body.get("fragments"), list) or not body["fragments"]:
        raise Invalid("the melody edit is incomplete or has changed")
    return body


def invert_edit(edit):
    """The same transaction in the other direction. Ancestry and options always describe how it was made."""
    body = deepcopy(checked(edit))
    try:
        body["inverse"] = not body["inverse"]
        body["parent"], body["child"] = body["child"], body["parent"]
        delta = body["changes"]
        delta["additions"], delta["removals"] = delta["removals"], delta["additions"]
        for pair in [*body["fragments"], *body["metadata"].values(), *delta["intervals"]]:
            pair["before"], pair["after"] = pair["after"], pair["before"]
        return seal(body)
    except (KeyError, TypeError, AttributeError) as e:
        raise Invalid("the melody edit is malformed") from e


def apply_edit(tune, edit):
    """Validate all sites against the same parent. Only then assemble the child, in one pass."""
    body = checked(edit)
    score = material.inspect(tune)
    if body.get("parent") != fingerprint(score):
        raise Invalid("stale melody edit: the parent tune has changed")
    try:
        side = groups(score)
        keys = list(side)
        positions = {k: i for i, k in enumerate(keys)}
        spans = []
        for part in body["fragments"]:
            i = positions[part["left"]] + 1 if part["left"] is not None else 0
            j = positions[part["right"]] if part["right"] is not None else len(keys)
            if i > j or (spans and spans[-1][1] >= i) or part["before"] != [n for k in keys[i:j] for n in side[k]]:
                raise Invalid("a melody fragment or its neighbours have changed")
            spans.append((i, j, part["after"]))
        updated = {}
        for k, pair in body["metadata"].items():
            if k not in ("phrases", "credit", "found") or score[k] != pair["before"]:
                raise Invalid("the tune's phrases or credit have changed")
            updated[k] = pair["after"]
        notes, start = [], 0
        for i, j, replacement in spans:
            notes.extend(n for k in keys[start:i] for n in side[k])
            notes.extend(replacement)
            start = j
        notes.extend(n for k in keys[start:] for n in side[k])
        child = material.inspect({**score, **updated, "notes": notes})
        if fingerprint(child) != body["child"]:
            raise Invalid("the melody edit gives an unexpected tune")
        return child
    except (KeyError, TypeError, IndexError, AttributeError) as e:
        raise Invalid("the melody edit is malformed") from e
