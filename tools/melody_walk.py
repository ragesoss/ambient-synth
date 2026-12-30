#!/usr/bin/env python3
"""Take a reproducible melody walk, keep the edits, check every step back.

python3 tools/melody_walk.py 'Red Wing' --steps 20 --fork 10 --out /tmp/walk
python3 tools/melody_walk.py --all --steps 100 --out /tmp/all-tunes
"""

import argparse
import json
from collections import Counter, deque
from pathlib import Path
import random
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ambient import alter, edits, material, mutations, tunes, variation
from ambient.state import Invalid


def observation(score, chords=False):
    """Only what the future recognizer gets. Keep credits and the key separately."""
    out = {"notes": [[n["beat"], n["beats"], n["midi"]] for n in score["notes"] if n["how"] != "double"]}
    if chords:
        out["chords"] = [[c["beat"], c["beats"], c["pitches"]] for c in score["chords"]]
    return out


def load(name):
    if tunes.named(name):
        score = variation._source(name)[0]
        if tunes.named(name).of == "Cedar Point Reel" and "No licence" not in score["credit"]["text"]:
            score = {**score, "credit": {**score["credit"], "text": score["credit"]["text"] + ". No licence was given"}}
        return score
    return material.inspect(json.loads(Path(name).read_text()))


def harmony(score, seed):
    """An independent control. Move one chord by a fifth without moving its boundaries."""
    rng = random.Random(seed)
    chords = list(score["chords"])
    i = rng.randrange(len(chords))
    by = rng.choice((5, 7))
    before = chords[i]
    chords[i] = {**before, "pitches": [(p + by) % 12 for p in before["pitches"]]}
    after = material.inspect({**score, "chords": chords})
    return after, {"index": i, "before": before, "after": after["chords"][i]}


def apply(score, step, back=False):
    """The harmony, then the lead. Undo them in the reverse order."""
    chord, edit = step["chord"], step["edit"]
    if back and edit:
        score = mutations.apply_edit(score, mutations.invert_edit(edit))
    if chord:
        i, chords = chord["index"], list(score["chords"])
        if chords[i] != chord["after" if back else "before"]:
            raise ValueError("The chord has changed since this step.")
        chords[i] = chord["before" if back else "after"]
        score = {**score, "chords": chords}
    if not back and edit:
        score = mutations.apply_edit(score, edit)
    return score


def measured(a, b):
    """Affected attacks, occupied time and corresponding phrases, including insertions."""
    old, new = edits.groups(a), edits.groups(b)
    same = old.keys() & new.keys()
    changed = {i for i in old.keys() | new.keys() if old.get(i) != new.get(i)}
    touched, notes = set(), []
    for score, groups in ((a, old), (b, new)):
        for i in groups.keys() & changed:
            n = groups[i][0]
            notes.append(n)
            touched.add(next(j for j, p in enumerate(score["phrases"]) if n["beat"] < p["beat"] + p["beats"]))
    before, after = a["chords"], b["chords"]
    def count(f):
        return sum(f(old[i][0]) != f(new[i][0]) for i in same)
    return {"attacks": len(changed), "beats": edits.spans_of(notes), "occurrences": len(touched),
            "pitches": count(lambda n: n["midi"]), "onsets": count(lambda n: n["beat"]),
            "releases": count(lambda n: round(n["beat"] + n["beats"], 6)),
            "additions": len(new.keys() - old.keys()), "removals": len(old.keys() - new.keys()),
            "chords": sum(x != y for x, y in zip(before, after))}


def health(score):
    notes = [n for n in score["notes"] if n["how"] != "double"]
    pitches = [n["midi"] for n in notes]
    return {"notes": len(notes), "range": max(pitches) - min(pitches),
            "attacks_per_beat": round(len(notes) / score["beats"], 4), "sounding_beats": edits.spans_of(notes)}


def walk(tune, steps, *, seed=1, attempts=None, every=10, fork=None, delay=3, chords="fixed", **options):
    """Fork the remaining steps with different dice and a copy of the pending schedule."""
    original = material.inspect(tune)
    if not original["notes"]:
        raise ValueError("Choose a score with a melody.")
    if steps < 1 or every < 1 or delay < 0 or (fork is not None and not 0 <= fork < steps):
        raise ValueError("Use positive steps and checkpoint spacing, and a fork within the walk.")

    def branch(start, at, dice, pending):
        score, tape, hashes = start, [], [edits.fingerprint(start)]
        checkpoints, skips, accepted = {str(at): start}, Counter(), Counter()
        attempts_made = stalls = longest = 0
        alternate = None
        metrics = [health(score)]
        while at < steps and attempts_made < (attempts if attempts is not None else 4 * steps):
            if at == fork and dice == seed and alternate is None:
                alternate = branch(score, at, f"{seed} fork", pending.copy())
            attempts_made += 1
            next_score, chord, edit = score, None, None
            if chords != "fixed":
                next_score, chord = harmony(score, f"{dice} chords {at}")
            if chords != "only":
                if pending and pending[0][0] <= at:
                    result = mutations.spread(next_score, pending.popleft()[1])
                else:
                    result = mutations.mutate(next_score, seed=f"{dice} melody {attempts_made}", original=original, **options)
                edit = result["edit"]
                if not edit:
                    skips[result["reason"]] += 1
                    stalls += 1
                    longest = max(longest, stalls)
                    continue
                next_score = result["tune"]
                if edit.get("later"):
                    pending.append((at + 1 + delay, edit["later"]))
            accepted[edit["move"] if edit else "chord"] += 1
            at += 1
            stalls = 0
            metrics.append(health(next_score))
            step = {"generation": at, "edit": edit, "chord": chord, "parent": measured(score, next_score),
                    "original": measured(original, next_score), "health": metrics[-1]}
            step = json.loads(json.dumps(step))
            if apply(score, step) != next_score:
                raise AssertionError(f"Replay failed at {at}")
            tape.append(step)
            score = next_score
            hashes.append(edits.fingerprint(score))
            if at % every == 0:
                checkpoints[str(at)] = score
        checkpoints[str(at)] = score
        try:
            likeness = {k: v["share"] for k, v in alter.likeness(original, score).items()}
        except Invalid as exc:
            if "no note in common" not in str(exc):
                raise
            likeness = None
        for i in reversed(range(len(tape))):
            score = apply(score, tape[i], back=True)
            if edits.fingerprint(score) != hashes[i]:
                raise AssertionError(f"Undo failed at {tape[i]['generation']}")
        summary = {"attempts": attempts_made, "accepted": len(tape), "shortfall": steps - at,
                   "moves": dict(accepted), "skips": dict(skips), "longest_stall": longest, "pending": len(pending),
                   "initial": metrics[0], "final": metrics[-1], "likeness": likeness,
                   "bounds": {k: [min(m[k] for m in metrics), max(m[k] for m in metrics)] for k in metrics[0]}}
        return {"summary": summary, "checkpoints": checkpoints, "steps": tape, "fork": alternate}

    return {"settings": {"seed": seed, "steps": steps, "attempts": attempts, "every": every, "fork": fork,
                         "delay": delay, "chords": chords, **options}, **branch(original, 0, seed, deque())}


def save(folder, result, with_chords):
    folder.mkdir(parents=True, exist_ok=True)
    def write(path, data):
        path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")) + "\n")
    write(folder / "walk.json", result)
    observations, key = folder / "observations", {}
    observations.mkdir(exist_ok=True)
    for which in ("main", "fork"):
        branch = result if which == "main" else result["fork"]
        if branch:
            for at, score in branch["checkpoints"].items():
                obs = observation(score, with_chords)
                code = edits.fingerprint(obs)[:16]
                write(observations / f"{code}.json", obs)
                key.setdefault(code, []).append([which, int(at)])
    write(folder / "key.json", key)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", nargs="?", default="Mode Collapse", help="tune name or score.json")
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--steps", type=int, default=20)
    p.add_argument("--attempts", type=int)
    p.add_argument("--seed", default="1")
    p.add_argument("--every", type=int, default=10)
    p.add_argument("--fork", type=int)
    p.add_argument("--mix", choices=["gentle", "full"], default="gentle")
    p.add_argument("--family", choices=["pitch", "rhythm", "count", "figure"])
    p.add_argument("--move")
    p.add_argument("--repeats", choices=["one", "linked", "related", "spread"], default="linked")
    p.add_argument("--delay", type=int, default=3)
    p.add_argument("--attachment", type=float, default=0)
    p.add_argument("--size", type=float, default=0.5)
    p.add_argument("--free-arrivals", action="store_true")
    p.add_argument("--chords", choices=["fixed", "both", "only"], default="fixed")
    p.add_argument("--observe-chords", action="store_true")
    p.add_argument("--all", action="store_true", help="both mixes on all the built-ins")
    p.add_argument("--paired", action="store_true", help="compare families, protections, attachment, repeats and harmony")
    args = p.parse_args()
    options = {k: getattr(args, k) for k in ("steps", "attempts", "seed", "every", "fork", "delay", "size")}
    cases = {"": dict(mix=args.mix, chords=args.chords, arrivals=not args.free_arrivals, attachment=args.attachment,
                      repeats=args.repeats, move=args.move, families={args.family: 1} if args.family else None)}
    if args.all:
        cases = {"gentle": {"mix": "gentle"}, "full": {"mix": "full"}}
    elif args.paired:
        cases = {"mixed": {}, "close": {"attachment": 0.9}, "free": {"arrivals": False},
                 "both": {"chords": "both"}, "chords": {"chords": "only"},
                 **{k: {"families": {k: 1}} for k in ("pitch", "rhythm", "count", "figure")},
                 **{k: {"repeats": k} for k in ("one", "related", "spread")}}
    for name in (tunes.TUNES if args.all else [args.source]):
        score = load(name)
        for tag, changes in cases.items():
            result = walk(score, **{**options, "mix": args.mix, **changes})
            folder = args.out / name if args.all else args.out
            save(folder / tag, result, args.observe_chords)
            print(json.dumps({"name": name, "case": tag, **result["summary"]}), flush=True)


if __name__ == "__main__":
    main()
