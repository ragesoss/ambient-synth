"""What is different between two performances, and the whole account of one (ambient/perform.py).

Things are the same if they have the same name. A place is compared by its name too: a bar that is put in moves all that comes
after it, and changes nothing in it. How much it moves is said apart (`moved`).
"""

import json
from collections import Counter

from . import articulation, curves, form, timing
from .form import EPS
from .samples import VOICES
from .voices import EVEN, swell

WHEN = ("beat", "start", "at", "until", "decided")  # told by where a thing is, not by the clock
BLOCK_S = 128 / 48000  # what changes as a note sounds does so from one block of samples to the next
HEARD = ("voice", "frequency", "start", "duration", "gain", "pan", "brightness", "motion", "attack", "release", "vibrato")
RECORDED = {v for _, v in VOICES}
OF_STRING = {"Dobro (string)": ("string", "open", "pick")}  # and these only with a voice that has strings
# And its seed only with a voice that has chance in its sound: the others are the same with any (tests/test_offline.py listens to them all)
BY_CHANCE = {"Pluck", "Flute", "Felt", "Harp", "Guitar", "Fiddle (model)", "Banjo (model)", "Acoustic guitar (model)", "Electric guitar (model)", "Dobro (model)", "Harmonica (model)",
             "Warm", "Glass", "Choir", "Air", "String section", "Upright (model)", "Short pluck", "Wind", "Rain", "Vinyl", "Kick", "Snare", "Clap", "Hat", "Rim",
             "Acoustic kick", "Acoustic snare", "Acoustic hat", "Cross-stick", "Press roll", "Woodblock", "Cymbal",
             "Dobro (string)"}


def compare(one: dict, other: dict, voices: dict) -> dict:
    one, other = ({**p, "events": [{**e, "voice": voices.get(e["voice"], e["voice"])} for e in p["events"]]} for p in (one, other))
    a, b = Seen(one), Seen(other)
    out = {k: differences(a.layer(k), b.layer(k)) for k in ("bars", "phrases", "chords", "melody", "decisions", "notes", "gestures", "events")}
    beats = {"added": [x for x in b.beats if x not in a.at], "gone": [x for x in a.beats if x not in b.at]}
    form_ = {"beats": beats, **{k: out.pop(k) for k in ("bars", "phrases", "chords", "melody")}}
    out["notes"]["because"] = Causes(a, b, form_, out).all()
    if "reactions" in one or "reactions" in other:  # what each heard, and did about it: the first that is not the same is where they part
        out["reactions"] = differences(a.layer("reactions"), b.layer("reactions"))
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
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(map(alike, x, y))
    return x == y


def gesture(g: dict) -> dict:
    """What a hand does, its times from when it begins."""
    since = lambda x: {k: round(v - g["at"], 6) if k in ("leaves", "arrives", "from", "until") and ("path" not in x or k != "from") else v for k, v in x.items()}
    return {**{k: g[k] for k in ("string", "open", "by", "pick", "place", "damp", "ended") if k in g}, "lasts": round(g["until"] - g["at"], 6),
            **{k: [since(x) for x in g[k]] for k in ("moves", "vibrato") if k in g},
            "notes": [n["id"] + (f" at fret {n['fret']}" if "fret" in n else "") for n in g["notes"]]}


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
            return {i: {"beat": self.place(n["beat"]), **{k: v for k, v in n.items() if k not in ("id", "part", "chord", "because", *WHEN)}}
                    for i, n in self.notes.items()}
        if which == "gestures":
            return {g["id"]: gesture(g) for g in p["gestures"]}
        if which == "reactions":
            return {r["id"]: {k: v for k, v in r.items() if k not in ("id", "who", "note")} for r in p.get("reactions", ())}
        return {e["id"]: {**{k: e[k] for k in (*heard(e), "cut") if k in e}, "start": self.since(e["start"], self.notes[e["note"]])} for e in p["events"]}


def heard(e: dict) -> tuple[str, ...]:
    """What of a single note there is to hear."""
    return HEARD + OF_STRING.get(e["voice"], ()) + (("seed",) if e["voice"] in BY_CHANCE else ()) + (("meant",) if e["voice"] not in EVEN else ())


class Causes:
    """Why each note is different: what it hangs on that is itself different. That is `asked`, `timing`, `articulation`, `musicians` (what
    they go by who hear each other), or the name of a decision, of a chord, a beat or a phrase, of a musician's reaction, of the branch
    that it comes after, or of the note beside it."""

    def __init__(self, a: Seen, b: Seen, composition: dict, out: dict):
        self.both, self.composition, self.notes = (a, b), composition, names(out["notes"])
        mine, theirs = (Counter(json.dumps(e, sort_keys=True) for e in p.p["provenance"]["interventions"]) for p in (a, b))
        only = [json.loads(e) for e in [*(mine - theirs), *(theirs - mine)]]
        self.asked = {e[k] for e in only for k in ("change", "omit", "id") if isinstance(e.get(k), str)}
        self.branches = sorted((e["branch"] for e in only if "branch" in e), key=lambda x: max(p.at.get(x, 0) for p in (a, b)))
        self.retimed = timing.asked_in(a.p) != timing.asked_in(b.p)
        self.rehanded = articulation.asked_in(a.p) != articulation.asked_in(b.p)
        self.together = a.p["provenance"]["options"].get("ensemble") != b.p["provenance"]["options"].get("ensemble")
        self.reacted = [reacted(p.p) for p in (a, b)]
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
            out[i] = beside[:1] if beside and self.same_pitch(i) else self.around(i) or [x for x in self.leads_to(i) if out.get(x)]
        while True:  # what is left follows from the note beside it, and that from the one beside it; or from beats that only the other has
            more = ({i: beside[:1] for i in out if not out[i] and (beside := [x for x in self.beside(i) if out.get(x)])}
                    or {i: missing for i in out if not out[i] and (missing := self.missing(i))})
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

    def leads_to(self, i: str) -> list[str]:
        """The note of the tune that a bar of the free line leads to, or a filled note, if that is a different one: however far away."""
        for p in self.both:
            n = p.notes.get(i, {})
            if n.get("part") == "melody" and n["by"] in ("free", "fill"):
                later, own = p.lines["melody"][p.nth[i] + 1:], i.rpartition(":")[0]
                after = next((x for x in later if p.notes[x]["by"] != "free" and x.rpartition(":")[0] != own), None)
                return [after] if after in self.changed else []
        return []

    def same_pitch(self, i: str) -> bool:
        return len({p.notes[i].get("midi") for p in self.both if i in p.notes}) == 1

    def copied(self, i: str) -> list[str]:
        """A copy inherits the notes. Only when replayed does it get decisions of its own.
        Declining a move can then erase its mark without naming any notes in the new decision."""
        copy = i.split(":")[1].partition("@")[2]
        if not copy.isdigit():
            return []
        a, b = self.both
        for original, replay in ((a, b), (b, a)):
            n = original.notes[i]
            if "repeats" not in n:
                continue
            for d in original.decisions.values():
                if d["what"] == n.get("by") and n["repeats"] in d["notes"]:
                    name = form.renamed(d["id"], int(copy))
                    if name not in original.decisions and name in replay.decisions:
                        return [name]
        return []

    def near(self, i: str) -> list[str]:
        found = [(p, p.notes[i]) for p in self.both if i in p.notes]
        n = found[0][1]
        out = ["asked"] if i in self.asked or n["part"] in self.asked or "swell" in n["sounds"] and "pad" in self.asked else []
        out += self.deciding.get(i, [])
        if not out and len(found) == 2 and found[0][1].get("by") != found[1][1].get("by"):
            out += self.copied(i)
        if self.retimed and len(found) == 2 and any(not alike(found[0][1].get(k), found[1][1].get(k)) for k in ("timing", "dynamics", "missed")):
            out.append("timing")
        if self.rehanded and len(found) == 2 and any(not alike(found[0][1].get(k), found[1][1].get(k)) for k in ("articulation", "string", "fret")):
            out.append("articulation")
        if self.together:
            out += self.reactions(i, found)
            if not alike(*(x.get("timing", {}).get("reacts", 0) for _, x in found)) if len(found) == 2 else not out:
                out.append("musicians")
        elsewhere = len({n.get("chord") for _, n in found}) == 2  # over another chord than there, though both have it
        out += sorted({n["chord"] for _, n in found if n.get("chord") in (self.held if elsewhere or "swell" in n["sounds"] else self.chords)})
        out += [f"beat:{x}" for x in dict.fromkeys(form.beat_of(p.place(n["beat"])) for p, n in found) if x in self.beats]
        minds = {p.p["musicians"].get(n["part"], {}).get("plan") for p in self.both}  # (another plan than the others have, from the beginning on)
        return out or ["musicians"] * (self.together and len(minds) == 2)

    def reactions(self, i: str, found: list) -> list[str]:
        """What a musician did about what they heard that has made it another note, or why there is none."""
        here, there = ({*p.notes.get(i, {}).get("because", ())} for p in self.both)
        out = [x for x in [*here, *there] if x in here ^ there or not alike(*(did.get(x) for did in self.reacted))]
        if len(found) == 1 and not out:
            (p, n), did = found[0], self.reacted[found[0][0] is self.both[0]]  # it is the other that does not have it
            what, own = f"{n['part']}:{p.place(n['beat'])}", [(x, r) for x, r in did.items() if r["who"] == player(p.p, n)]
            out = ([x for x, r in own if r["what"] in LEFT and r["note"] == what] or [x for x, r in own if r["what"] == "goes along" and r["chord"] == n.get("chord")]
                   or [x for x, r in own if r["what"] == "varies"])[-1:]
        return sorted(out)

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
        chord = self.led(found)
        if part != "melody" and chord:
            return chord
        # what goes on from beat to beat, on after another: the last that was put in before it, or taken out
        before = [(p.at[x], x) for p, n in found for x in self.beats if x in p.at and p.at[x] <= n["beat"] + EPS]
        # or what was done to it by hand before a branch with the same dice, that has none of it
        return [f"beat:{max(before)[1]}"] if before else chord or [f"branch:{x}" for x in self.branches if form.position(b.p["composition"], x) <= found[0][1]["beat"]][-1:]

    def missing(self, i: str) -> list[str]:
        """The last beat before a note's place that was taken out of the performance that has the note, or never put in."""
        place = next(form.beat_of(p.place(p.notes[i]["beat"])) for p in self.both if i in p.notes)
        before = [(p.at[x], x) for p in self.both if place in p.at for x in self.beats if x in p.at and p.at[x] <= p.at[place]]
        return [f"beat:{max(before)[1]}"] if before else []

    def led(self, found: list) -> list[str]:
        """The chord that a note is over, the one before, that leads to it, or the one after, that it leads to: one that is not as it was."""
        for p, n in found:
            order = [x["id"] for x in form.chords_of(p.p["composition"])]
            at = order.index(n["chord"]) if n.get("chord") in order else 0
            near = [x for x in order[max(0, at - 1):at + 2] if x in self.held]
            if near:
                return near[:1]
        return []


LEFT = "leaves room", "leaves out"  # what a musician does with an attack that is not to be heard then
ABOUT = "who", "what", "note", "chord", "to", "beat", "softer", "interventions", "propagate"


def reacted(p: dict) -> dict[str, dict]:
    """What musicians did that made what they play another thing, but for when, and how sure they were."""
    return {r["id"]: {k: r[k] for k in ABOUT if k in r} for r in p.get("reactions", ()) if r["what"] in ("goes along", "varies", *LEFT)}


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
    """The stretches of time, [from, to] in seconds, that single notes sound in which the other does not have, or not from then on:
    outside of them the two are the same sound. And the first of these notes. What they are called does not count."""
    key = lambda e: tuple(str(x) if isinstance(x := e.get(k), list) else x for k in heard(e))
    there, only = [Counter(key(e) for e in p["events"]) for p in (one, other)], []
    for i, p in enumerate((one, other)):
        more = there[i] - there[1 - i]
        only.append([])
        for e in reversed(p["events"]):
            if more[key(e)] > 0:
                more[key(e)] -= 1
                only[i].append(e)
    together: dict = {}  # those that begin at once on one voice
    for i in (0, 1):
        for e in only[i]:
            together.setdefault((e["start"], e["voice"]), ([], []))[i].append(e)
    alone = []
    for these in together.values():
        while all(these):  # two of them are the same until they part: first the two that are so for the longest
            t, _, x, y = max(((apart(e, f), e["id"] == f["id"], -x, -y) for x, e in enumerate(these[0]) for y, f in enumerate(these[1])))
            alone += [(e["start"] + t, e["start"] + e["duration"], e["id"]) for e in (these[0].pop(-x), these[1].pop(-y))]
        alone += [(e["start"], e["start"] + e["duration"], e["id"]) for own in these for e in own]
    alone.sort()
    out: list = []
    for t0, t1, _ in alone:
        if out and t0 <= out[-1][1]:
            out[-1][1] = max(out[-1][1], t1)
        else:
            out.append([t0, max(t0, t1)])
    if not alone:
        return [], None
    at = alone[0][0]
    return out, {"start": at, "events": list(dict.fromkeys(i for t0, _, i in alone if t0 < at + 2e-6))}


def apart(e: dict, f: dict) -> float:
    """From when on two single notes of one voice that begin together do not sound the same, s."""
    if swell(e) != swell(f) or any(e.get(k) != f.get(k) for k in heard(e) if k not in ("duration", "meant", "attack", "release", "frequency", "gain", "brightness", "vibrato")):
        return 0
    if e["voice"] not in EVEN and e.get("meant", e["duration"]) != f.get("meant", f["duration"]):  # they have another shape
        return 0
    out = [min(e["duration"], f["duration"]) - swell(e)[1]] if e["duration"] != f["duration"] else []
    for k in ("frequency", "gain", "brightness"):
        a, b = (curves.points(x, k) for x in (e, f))
        if a != b:
            another = k == "brightness" and (len(a) > 1) != (len(b) > 1) and e["voice"] in RECORDED  # (it changes only by a curve, from its beginning on)
            out.append(0 if another else parting(a, b))
    a, b = (curves.vibratos(x) for x in (e, f))
    for i in range(max(len(a), len(b))):
        x, y = a[i:i + 1], b[i:i + 1]
        if x != y:
            out.append(min(x[0][4], y[0][4]) if x and y and x[0][:4] == y[0][:4] else min(v[0][2] for v in (x, y) if v))
    return max(0, min(out, default=0) - BLOCK_S)


def parting(a: list, b: list) -> float:
    """Until when two curves are the same: the last of their points before one where they are not."""
    last = 0
    for t in sorted({t for t, _ in [*a, *b]}):
        if abs(curves.value(a, t, just_before=True) - curves.value(b, t, just_before=True)) > 1e-9:
            return last
        if abs(curves.value(a, t) - curves.value(b, t)) > 1e-9:
            return t
        last = t
    return last


# The whole account

def trace(p: dict, of: str | None = None) -> dict:
    c = p["composition"]
    if of is None:
        performed = {k: p[k] for k in ("musicians", "clock", "timing", "duration", "reactions", "notes") if k in p}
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
            "performance": n, **({"reactions": around(p, n)} if "reactions" in p else {}),
            "gestures": [g for g in p["gestures"] if any(x["id"] == of for x in g["notes"])],
            "rendering": [e for e in p["events"] if of in (e["note"], *e.get("notes", ()))], "provenance": asked}
    if reaction := named(p.get("reactions", ())):
        its = [n for n in p["notes"] if n.get("decided", -1) >= reaction["at"] and player(p, n) == reaction["who"]]
        soon = min((n["decided"] for n in its), default=None)
        return {"reaction": reaction, "note": seen.notes.get(reaction.get("note")), "next": [n for n in its if n["decided"] == soon]}
    minds = {part: who["chords"] for part, who in p["musicians"].items() if "chords" in who} if of.startswith("chord:") else {}  # who had others in mind
    own = next((x for its in minds.values() for x in its if x["id"] == of), None)
    t0, t1 = (own["beat"], own["beat"] + own["beats"]) if own and not named(c["chords"]) else form.span(c, of)
    within = lambda x: t0 - EPS <= x["beat"] < t1 - EPS
    second = lambda beat: round(timing.Time.given(p).at(beat), 6)
    return {"composition": named(c.get(f"{of.partition(':')[0]}s") or ()) if not of.startswith("beat:") else {"id": of, "beat": t0, "beats": 1},
            **({"minds": {part: [x for x in its if x["beat"] < t1 - EPS and x["beat"] + x["beats"] > t0 + EPS] for part, its in minds.items()}} if minds else {}),
            "seconds": [second(t0), second(t1)], "interpretation": [d for d in p["decisions"] if within(d)],
            "performance": [n for n in p["notes"] if within(n)], "provenance": asked}


def player(p: dict, n: dict) -> str:
    """Whose note it is, of those who hear each other."""
    return p["musicians"].get(n["part"], {}).get("by", n["part"])


def around(p: dict, n: dict) -> dict:
    """What its player heard and did since they decided on the note before (`since`), what they did earlier that made it what it is (`because`),
    and what the others made of it (`to`)."""
    who, at = player(p, n), n.get("decided")
    if at is None:
        since = []
    else:
        before = max((x["decided"] for x in p["notes"] if x.get("decided", at) < at and player(p, x) == who), default=-1e9)
        since = [r for r in p["reactions"] if r["who"] == who and before < r["at"] <= at]
    return {"since": since, **({"because": [r for r in p["reactions"] if r["id"] in n["because"]]} if "because" in n else {}), "to": [r for r in p["reactions"] if r.get("note") == n["id"] and r["who"] != who]}
