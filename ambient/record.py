"""What musicians have played who heard each other, as a performance (ambient/ensemble.py)."""

from . import score
from .perform import named, version


def recorded(plan, musicians: list, seed: str, given: dict, until: float | None = None, alone=()) -> dict:
    """`plan`: what they played from (ambient/musician.py), each with what it `given` went by. `alone`: the parts that nobody played, which are
    as in the plan."""
    p, v = plan.p, plan.p["provenance"]
    notes, gestures, events = ([x for x in p[layer] if x["part"] in alone] for layer in ("notes", "gestures", "events"))
    who = {part: dict(p["musicians"][part]) for part in alone if part in p["musicians"]}
    decisions, ends = [d for d in p["decisions"] if d["part"] in (*alone, "harmony")], [p["clock"][-1]] if alone else []
    for m in musicians:
        its, clock, same = m.sounded(), m.clock(), m.plan.p["provenance"]["id"] == v["id"]
        ends.append(m.now if clock[-1] is None else clock[-1])
        if not same:  # what it has in mind has places of its own
            its = [n | {"beat": found(plan.c, m.plan, n["beat"])} for n in its[0]], *its[1:]
            clock = [dict(zip([*m.plan.beats, "end"], clock)).get(beat) for beat in [*plan.beats, "end"]]
        for all_, some in zip((notes, gestures, events), its):
            all_ += some
        decisions += [d | {"beat": found(plan.c, m.plan, d["beat"])} for d in m.plan.p["decisions"] if d["part"] in m.plays]
        for part in m.plays:
            who[part] = {**m.plan.p["musicians"][part], "clock": clock, **({"by": m.name} if m.name != part else {}),
                         **({} if same else {"plan": m.plan.p["provenance"]["id"]}), **({} if m.ended() else {"ended": False})}
    by_hand = "melody" if plan.take.hands is not None else None  # its strokes come first (ambient/sounding.py)
    notes.sort(key=lambda n: (n["start"], n["part"], n["id"])), gestures.sort(key=lambda g: g["at"])
    events.sort(key=lambda e: (e["start"], e["part"] != by_hand, e["part"], e["note"]))
    decisions.sort(key=lambda d: (d["beat"], ("harmony", *score.PARTS).index(d["part"]), d["id"]))
    voices = dict.fromkeys(x for q in [p, *(m.plan.p for m in musicians)] for x in q["voices"])
    return named({"provenance": {"parent": v["id"], "composer": version(), "seed": v["seed"], "state": v["state"],
                                 "options": {**v["options"], "ensemble": {"seed": seed, "musicians": given, **({} if until is None else {"until": until})}},
                                 "interventions": v["interventions"]},
                  **{k: p[k] for k in ("composition", "clock", "timing") if k in p}, "musicians": {part: who[part] for part in score.PARTS if part in who},
                  "decisions": decisions, "notes": notes, "gestures": gestures, "events": events, "voices": [x for x in voices if any(e["voice"] == x for e in events)],
                  "reactions": sorted((r for m in musicians for r in m.reactions), key=lambda r: (r["at"], r["who"])), "duration": max(ends)})


def found(c: dict, mind, beat: float) -> float:
    """Where a place is that is known from another plan: if this one does not have it, on the last beat before it that it has."""
    inside = beat % 1
    for i in range(min(len(mind.beats) - 1, int(beat + 1e-6)), -1, -1):
        if mind.beats[i] in c["beats"]:
            return c["beats"].index(mind.beats[i]) + inside
    return inside
