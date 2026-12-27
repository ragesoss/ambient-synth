"""What is different between two performances, and the whole account of one (ambient/perform.py).

Things are the same if they have the same name. A place is compared by its name too: a bar that is put in moves all that comes
after it, and changes nothing in it. How much it moves is said apart (`moved`).
"""

from . import form, timing
from .form import EPS

WHEN = ("beat", "start", "at", "until")  # told by where a thing is, not by the clock
HEARD = ("voice", "frequency", "start", "duration", "gain", "pan", "brightness", "motion", "seed", "attack", "release")


def compare(one: dict, other: dict) -> dict:
    a, b = Seen(one), Seen(other)
    out = {k: differences(a.layer(k), b.layer(k)) for k in ("bars", "phrases", "chords", "melody", "decisions", "notes", "gestures", "events")}
    beats = {"added": [x for x in b.beats if x not in a.at], "gone": [x for x in a.beats if x not in b.at]}
    form_ = {"beats": beats, **{k: out.pop(k) for k in ("bars", "phrases", "chords", "melody")}}
    out["notes"]["because"] = Causes(a, b, form_, out).all()
    sound, first = sounding_differently(one, other)
    return {"same": not (sound or any(x for k in form_.values() for x in k.values()) or any(out["notes"].values())),
            "first": first, "sound": sound, "moved": moved(a, b), "composition": form_, **out}


def differences(mine: dict, theirs: dict) -> dict:
    """The names of what only one of them has, and what is not the same of the others: [here, there]."""
    both = [(i, x, theirs[i]) for i, x in mine.items() if i in theirs]
    changed = [{"id": i, **{k: [x.get(k), y.get(k)] for k in {**x, **y} if not alike(x.get(k), y.get(k))}} for i, x, y in both]
    return {"added": [i for i in theirs if i not in mine], "gone": [i for i in mine if i not in theirs], "changed": [x for x in changed if len(x) > 1]}


def alike(x, y) -> bool:
    if isinstance(x, (int, float)) and isinstance(y, (int, float)) and not isinstance(x, bool) and not isinstance(y, bool):
        return abs(x - y) < 2e-6
    if isinstance(x, dict) and isinstance(y, dict):
        return all(alike(x.get(k, 0), y.get(k, 0)) for k in {**x, **y})  # (what makes a note 0 seconds late is not there)
    return x == y


def names(d: dict) -> list[str]:
    return [*d["added"], *d["gone"], *(x["id"] for x in d["changed"])]


class Seen:
    """A performance, to be laid beside another."""

    def __init__(self, p: dict):
        c = p["composition"]
        self.p, self.beats, self.clock, self.at = p, c["beats"], p["clock"], {x: i for i, x in enumerate(c["beats"])}
        self.notes, self.decisions, self.seeds = {n["id"]: n for n in p["notes"]}, {d["id"]: d for d in p["decisions"]}, form.thrown_with(c)
        self.lines: dict[str, list[str]] = {}  # each part's notes, one after another
        for n in sorted(p["notes"], key=lambda n: n["beat"]):
            self.lines.setdefault(n["part"], []).append(n["id"])
        self.nth = {i: k for line in self.lines.values() for k, i in enumerate(line)}

    def place(self, beat: float) -> str:
        return form.place(self.beats, beat)

    def since(self, seconds: float, note: dict) -> float:
        """A time, from when the beat begins that its note is written on."""
        return round(seconds - self.clock[min(len(self.beats) - 1, int(note["beat"] + EPS))], 6)

    def layer(self, which: str) -> dict:
        c, p = self.p["composition"], self.p
        if which in c or which == "melody":
            said = ("beats", "part", "name", "pitches", "midi", "how", "bend")
            return {x["id"]: {"beat": self.place(x["beat"]), **{k: x[k] for k in said if k in x}} for x in c[which] or ()}
        if which == "decisions":
            return {i: {"outcome": d["outcome"]} for i, d in self.decisions.items()}
        if which == "notes":
            return {i: {"beat": self.place(n["beat"]), **{k: v for k, v in n.items() if k not in ("id", "part", "chord", "string", "fret", *WHEN)}}
                    for i, n in self.notes.items()}
        if which == "gestures":
            return {g["id"]: {"string": g["string"], "ended": g["ended"], "lasts": round(g["until"] - g["at"], 6),
                              "notes": [f"{n['id']} at fret {n['fret']}" for n in g["notes"]]} for g in p["gestures"]}
        return {e["id"]: {**{k: e[k] for k in (*HEARD, "cut") if k in e}, "start": self.since(e["start"], self.notes[e["note"]])} for e in p["events"]}


class Causes:
    """Why each note is different: what it hangs on that is itself different. That is `asked`, `timing`, or the name of a decision,
    of a chord, a beat or a phrase, of the branch that it comes after, or of the note beside it."""

    def __init__(self, a: Seen, b: Seen, composition: dict, out: dict):
        self.both, self.composition, self.notes = (a, b), composition, names(out["notes"])
        mine, theirs = (p.p["provenance"]["interventions"] for p in (a, b))
        self.asked = {e[k] for e in [*(e for e in mine if e not in theirs), *(e for e in theirs if e not in mine)] for k in ("change", "omit", "id")
                      if isinstance(e.get(k), str)}
        self.retimed = timing.asked_in(a.p) != timing.asked_in(b.p)
        others = {x["id"] for x in composition["chords"]["changed"] if "pitches" in x}
        self.chords = {*composition["chords"]["added"], *composition["chords"]["gone"], *others}  # another chord than there
        self.held = {*self.chords, *(x["id"] for x in composition["chords"]["changed"])}  # ... or for longer
        self.phrases = set(names(composition["phrases"]))
        self.beats = {*composition["beats"]["added"], *composition["beats"]["gone"]}
        self.changed = set(self.notes)
        self.deciding: dict[str, list[str]] = {}  # a note -> the decisions about it that came out otherwise, or did it to another
        for d in {**a.decisions, **b.decisions}:
            x, y = a.decisions.get(d), b.decisions.get(d)
            here, there = ({*z["notes"], *z["gone"]} if z else set() for z in (x, y))
            for i in here | there if x is None or y is None or x["outcome"] != y["outcome"] else here ^ there:
                self.deciding.setdefault(i, []).append(d)

    def all(self) -> dict[str, list[str]]:
        out = {i: self.near(i) for i in self.notes}
        for i in [i for i in out if not out[i]]:
            beside = [x for x in self.beside(i) if out.get(x)]
            out[i] = beside[:1] if beside and self.same_pitch(i) else self.around(i)
        while True:  # what is left follows from the note beside it, and that from the one beside it
            more = {i: beside[:1] for i in out if not out[i] and (beside := [x for x in self.beside(i) if out.get(x)])}
            if not more:
                return out
            out |= more

    def beside(self, i: str) -> list[str]:
        """The last different note before it in its part, no more than a bar away or as far as it lasts, and the first after it."""
        out = []
        for by in (-1, 1):
            for p in self.both:
                if i in p.notes:
                    line, k, n = p.lines[p.notes[i]["part"]], p.nth[i] + by, p.notes[i]
                    while 0 <= k < len(line) and abs(p.notes[line[k]]["beat"] - n["beat"]) <= max(p.p["composition"]["metre"], n["beats"]):
                        if line[k] in self.changed:
                            out.append(line[k])
                            break
                        k += by
        return list(dict.fromkeys(out))

    def same_pitch(self, i: str) -> bool:
        return len({p.notes[i].get("midi") for p in self.both if i in p.notes}) == 1

    def near(self, i: str) -> list[str]:
        found = [(p, p.notes[i]) for p in self.both if i in p.notes]
        n = found[0][1]
        out = ["asked"] if i in self.asked or n["part"] in self.asked or "swell" in n["sounds"] and "pad" in self.asked else []
        out += self.deciding.get(i, [])
        if self.retimed and len(found) == 2 and any(not alike(found[0][1].get(k), found[1][1].get(k)) for k in ("timing", "dynamics", "missed")):
            out.append("timing")
        elsewhere = len({n.get("chord") for _, n in found}) == 2  # over another chord than there, though both have it
        out += sorted({n["chord"] for _, n in found if n.get("chord") in (self.held if elsewhere or "swell" in n["sounds"] else self.chords)})
        return out + [f"beat:{x}" for x in dict.fromkeys(form.beat_of(p.place(n["beat"])) for p, n in found) if x in self.beats]

    def around(self, i: str) -> list[str]:
        found = [(p, p.notes[i]) for p in self.both if i in p.notes]
        part = found[0][1]["part"]
        if part == "texture":  # it is there from the first beat to the last
            return [f"beat:{x}" for x in sorted(self.beats, key=form.beat_of)[:1]]
        for p, n in found:
            phrase = next((x["id"] for x in reversed(p.p["composition"]["phrases"]) if x["beat"] <= n["beat"] + EPS), None)
            if part == "melody" and phrase in self.phrases:
                return [phrase]
        place = form.beat_of(found[0][0].place(found[0][1]["beat"]))
        a, b = self.both
        if a.seeds.get(place) != b.seeds.get(place):
            thrown = b if b.seeds.get(place) != b.p["provenance"]["seed"] else a
            stretch = next(s for s in reversed(thrown.p["composition"]["seeds"]) if s["beat"] <= thrown.at.get(place, 0))
            return [f"branch:{thrown.beats[stretch['beat']]}"]
        if part != "melody":  # led to it from the chord before, or on to the one after
            for p, n in found:
                order = [x["id"] for x in form.chords_of(p.p["composition"])]
                at = order.index(n["chord"]) if n.get("chord") in order else 0
                near = [x for x in order[max(0, at - 1):at + 2] if x in self.held]
                if near:
                    return near[:1]
        # what goes on from beat to beat, on after another: the last that was put in before it, or taken out
        before = [(p.at[x], x) for p, n in found for x in self.beats if x in p.at and p.at[x] <= n["beat"] + EPS]
        return [f"beat:{max(before)[1]}"] if before else []


def moved(a: Seen, b: Seen) -> list[dict]:
    """From which beat on the other is how much later, s."""
    out: list[dict] = []
    for i, x in enumerate(a.beats):
        if x in b.at:
            by = round(b.clock[b.at[x]] - a.clock[i], 6)
            if abs(by - (out[-1]["seconds"] if out else 0)) > 2e-6:
                out.append({"from": x, "beats": b.at[x] - i, "seconds": by})
    return out


def sounding_differently(one: dict, other: dict) -> tuple[list, dict | None]:
    """The stretches of time, [from, to] in seconds, that single notes sound in which the other does not have: outside of them the
    two are the same sound. And the first of these notes."""
    key = lambda e: tuple(e.get(k) for k in HEARD)
    mine, theirs = {key(e) for e in one["events"]}, {key(e) for e in other["events"]}
    alone = sorted([e for e in one["events"] if key(e) not in theirs] + [e for e in other["events"] if key(e) not in mine], key=lambda e: e["start"])
    out: list = []
    for e in alone:
        t0, t1 = e["start"], e["start"] + e["duration"]
        if out and t0 <= out[-1][1]:
            out[-1][1] = max(out[-1][1], t1)
        else:
            out.append([t0, t1])
    if not alone:
        return [], None
    at = alone[0]["start"]
    return out, {"start": at, "events": list(dict.fromkeys(e["id"] for e in alone if e["start"] < at + 2e-6))}


# The whole account

def trace(p: dict, of: str | None = None) -> dict:
    c = p["composition"]
    if of is None:
        performed = {k: p[k] for k in ("musicians", "clock", "timing", "duration", "notes") if k in p}
        return {"composition": c, "interpretation": p["decisions"], "performance": performed,
                "gestures": p["gestures"], "rendering": {"voices": p["voices"], "events": p["events"]}, "provenance": p["provenance"]}
    seen, named = Seen(p), lambda items: next((x for x in items if x["id"] == of), None)
    asked = [e for e in p["provenance"]["interventions"] if of in (e.get("id"), *(e.get(k) for k in ("change", "omit", "repeat", "decide")))]
    if of in seen.decisions:
        d = seen.decisions[of]
        return {"decision": d, "notes": [seen.notes[i] for i in d["notes"] if i in seen.notes], "interventions": asked}
    if of in seen.notes:
        n = seen.notes[of]
        where = lambda items: next((x for x in reversed(items) if x["beat"] <= n["beat"] + EPS), None)
        return {
            "composition": {"beat": seen.place(n["beat"]), "bar": where(c["bars"]), "phrase": where(c["phrases"]), "chord": where(c["chords"]),
                            "written": named(c["melody"] or ())},
            "interpretation": [d for d in p["decisions"] if of in d["notes"] or d["id"].rpartition(":")[0] == of],
            "performance": n, "gestures": [g for g in p["gestures"] if any(x["id"] == of for x in g["notes"])],
            "rendering": [e for e in p["events"] if e["note"] == of], "provenance": asked}
    t0, t1 = form.span(c, of)
    within = lambda x: t0 - EPS <= x["beat"] < t1 - EPS
    second = lambda beat: round(timing.Time.given(p).at(beat), 6)
    return {"composition": named(c.get(f"{of.partition(':')[0]}s") or ()) if not of.startswith("beat:") else {"id": of, "beat": t0, "beats": 1},
            "seconds": [second(t0), second(t1)], "interpretation": [d for d in p["decisions"] if within(d)],
            "performance": [n for n in p["notes"] if within(n)], "provenance": asked}
