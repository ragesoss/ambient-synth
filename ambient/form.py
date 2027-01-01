"""What a performance plays: a composition, laid out from its first beat to its last.

`beats` are the beats that it is played on, in order, each by its name: its number in the tune, "17", and "17@2" for the second
time that it is played. Where there is no tune they count from the top. On them lie the bars, the phrases, the chords and, if a
tune is played, the melody as written. Each of these has a name too: what it is and the beat it began on when it was laid out,
"chord:16", "bar:16@2", "melody:41.5". It keeps that name wherever it goes. `seeds` says which stretch of beats is thrown for
with which seed.

A tune that was brought (ambient/material.py) can have more to it. `once` is how many beats one time through it has. `lines`, if its
bars are not all alike: [the beat that a bar begins on, where in the band's bar that is] each. The beats of a pickup into its first
bar are of the time before the first, "127@0", and there the melody is alone. `compass` is the lowest and the highest note that the
melody may have, if that was asked for.

An edit of the form is a list of pieces, from where to where each is taken (`spliced`): what lies on the beats goes along, a
copy under a name of its own.
"""

import math
import random
import re
from bisect import bisect_right
from dataclasses import replace

from . import asked, harmony, music, tunes
from .breaks import EPS, IDIOMS, ANY, Idiom
from .conductor import bpm
from .dice import Decisions, beat_of
from .melody import FORMS, Melodist
from .state import Invalid

SCATTERED = 4  # bars to a phrase where the line has none
HELD = re.compile(r"\+")  # in the name of a beat that is not the tune's: "15+1" is held after the 15th


# Names

def number(x: float) -> str:
    """A beat as a name has it: 41.5"""
    return f"{x:.4f}".rstrip("0").rstrip(".")


def place(beats: list[str], t: float) -> str:
    """The name of a time, in beats from the first."""
    i = min(len(beats) - 1, max(0, math.floor(t + EPS)))
    base, _, time = beats[i].partition("@")
    whole, plus, more = base.partition("+")
    late = t - i
    if late > EPS:
        base = f"{whole}+{number(float(more) + late)}" if plus else number(float(whole) + late)
    return base + ("@" + time if time else "")


def source(beat: str) -> int | None:
    """Which of the tune's beats a beat is. None: one held between them."""
    base = beat.partition("@")[0]
    return None if HELD.search(base) else int(base)


def renamed(name: str, time: int) -> str:
    """The same thing, another time: chord:16 -> chord:16@3"""
    kind, at, *rest = name.split(":")
    return ":".join([kind, f"{at.partition('@')[0]}@{time}", *rest])


# Laying it out

def compose(state: dict, dice: Decisions, phrases: int, t: tunes.Tune | None = None, compass: list[int] | None = None) -> dict:
    """The first `phrases` phrases of what a state plays: of its tune `t`, time after time through it, or of what the synth makes
    up."""
    k = t.k if t else 1
    c = {"tune": t and t.name, "key": state["key"], "metre": state["harmony"]["metre"], "in_two": k == 2,
         "tempo": round(bpm(state["shape"]["tempo"]) * k, 6), "times": 1,
         "beats": [], "bars": [], "phrases": [], "chords": [], "melody": None, **({"compass": compass} if compass else {})}
    if t is None:
        _made_up(c, state, dice, phrases)
    else:
        if not isinstance(t, tunes.Tune):
            _brought(c, t)
        _of_a_tune(c, state, t, dice, phrases)
    return {**c, "seeds": seeded([dice.seed] * len(c["beats"]))}


def idiom(c: dict, voice: str) -> Idiom:
    """What an instrument does with a melody's note, and the notes that it may have."""
    own, compass = IDIOMS.get(voice, ANY), c.get("compass")
    return replace(own, lo=max(own.lo, compass[0]), hi=min(own.hi, compass[1])) if compass else own


def _brought(c: dict, t) -> None:
    """What only a tune has that was brought: whose it is, its own tempo, and where its bars are."""
    c |= {"credit": t.credit, "tempo": t.bpm or c["tempo"], "once": t.melody.beats}
    bars = t.melody.lines
    # With regular bars the backing keeps counting in two across phrase boundaries, just as in the player.
    if all(end - beat == t.metre for beat, end in zip(bars, bars[1:])):
        return
    lines = []
    for b, (beat, end) in enumerate(zip(bars, bars[1:])):
        before = lines[-1][1] if lines and bars[b - 1] + t.metre == beat else None  # laid in two, a bar goes on from the one before
        begins = any(b == b0 for b0, _ in t.melody.phrases())
        lines.append([beat, t.metre if t.k == 2 and before == 0 and not begins else 0])
    if any(beat % (t.metre * t.k) != at for beat, at in lines):
        c["lines"] = lines


def _of_a_tune(c: dict, state: dict, t, dice: Decisions, count: int) -> None:
    here = t.in_key(state["key"], idiom(c, state["layers"]["melody"]["voice"]))
    spans, once, lead = [here.span(j) for j in range(len(here.phrases()))], here.beats, getattr(here, "lead", [])
    parts = [name for name, (b0, b1) in zip(here.letters(), here.part_bars()) for _ in range(b0, b1)]
    named, bars = {}, Bars(c)  # a note of the tune's -> its name the first time through
    for n in here.notes:
        name = f"melody:{n.id or number(n.t)}" + (":double" if n.how == "double" and not n.id else "")
        named[id(n)] = name if name not in named.values() else name + ":2"
    if here.notes:
        c["melody"], c["range"] = [], list(here.range())
    into = _pickup(c, here, bars) if lead else 0  # its pickup's beats: they come first
    for q in range(count):
        again, j = divmod(q, len(spans))
        (b0, b1), (l0, l1), at = spans[j], here.phrases()[j], len(c["beats"])
        name = (lambda x: x) if not again else lambda x, time=again + 1: renamed(x, time)
        top = 0 if q == 0 else at  # the first phrase has the pickup with it
        c["beats"] += [name(f"beat:{b}")[5:] for b in range(b0, b1)]
        c["bars"] += [{"id": name(f"bar:{here.line(b)}"), "beat": at + here.line(b) - b0, "beats": here.line(b + 1) - here.line(b)} for b in range(l0, l1)]
        notes, repeats, arrival = here.between(b0, b1, here.notes), here.repeats(j), here.arrival(j)
        if lead and b1 == once and q + 1 < count:  # another time through follows: there it leads into that
            notes = here.between(b0, b1, here.into_another())
            named |= {id(n): f"melody:{n.id}" for n in notes}
            arrival = next((n for n in notes if arrival and n.id == arrival.id), max((n for n in notes if n.how != "double"), key=lambda n: n.dur, default=None))
        c["phrases"].append({
            "id": name(f"phrase:{b0}"), "beat": top, "beats": at + b1 - b0 - top, "part": parts[l0], "time": again + 1,
            "repeats": None if repeats is None else name(f"phrase:{spans[repeats][0]}"), "arrival": arrival and name(named[id(arrival)]),
            "approach": [name(named[id(n)]) for n in here.between(arrival.t - 2, arrival.t, notes) if n.how != "double"][-2:] if arrival else []})
        if here.notes:
            c["melody"] += [{"id": name(named[id(n)]), "beat": round(at + n.t - b0, 6), "beats": round(n.dur, 6), "midi": n.midi,
                             "how": n.how, **({"bend": n.bend} if n.bend else {})} for n in notes]
    c["times"] = 1 + (count - 1) // len(spans)
    # the chords, on past the end to the one that comes next
    end, chart = len(c["beats"]), _chart(state, t)
    for x in chart if into else ():
        if x["beat"] + x["beats"] > once - into + EPS:
            begins = max(x["beat"], once - into)
            _lay(c, f"chord:{number(begins)}@0", {**x, "beat": begins - once + into, "beats": x["beat"] + x["beats"] - begins}, end)
    for i in range(((end - into) // once + 1) * len(chart)):
        again, i = divmod(i, len(chart))
        x = chart[i]
        name = f"chord:{number(x['beat'])}"
        _lay(c, renamed(name, again + 1) if again else name, {**x, "beat": round(into + again * once + x["beat"], 6)}, end)
    if here.notes:
        after = spans[count % len(spans)][0]
        c["after"]["midi"] = next((n.midi for n in here.melody if n.t >= after - EPS), here.melody[0].midi)
    elif state["melody"]["style"] != "Scattered":
        _shaped(c, state, dice, bars)


def _pickup(c: dict, here, bars: "Bars") -> int:
    """The beats of a pickup, at the beginning: those that would lead there from the time before."""
    into, once = -math.floor(here.lead[0].t + EPS), here.beats
    first = once - into
    c["beats"] += [f"{b}@0" for b in range(first, once)]
    c["bars"].append({"id": f"bar:{first}@0", "beat": 0, "beats": into, "from": bars.place(first)})
    c["melody"] += [{"id": renamed(f"melody:{n.id}", 0), "beat": round(n.t + into, 6), "beats": round(n.dur, 6), "midi": n.midi, "how": n.how,
                     **({"bend": n.bend} if n.bend else {})} for n in here.lead]
    return into


def _shaped(c: dict, state: dict, dice: Decisions, bars: "Bars") -> None:
    """Over chords that have no melody the free line's phrases are as long as the tune's: what each bar of one is (melody.FORMS), and
    whether it asks or answers. It answers where it ends at home."""
    home, motif = music.KEYS.index(state["key"]), state["melody"]["style"] == "Motif"
    for p in c["phrases"]:
        own = [b for b in c["bars"] if p["beat"] <= b["beat"] < p["beat"] + p["beats"]]
        tops = [b for b in own if bars.in_band(source(c["beats"][b["beat"]])) == 0]
        rng, form = dice.dice(f"melody:{c['beats'][p['beat']]}:form", c["beats"][p["beat"]]), []
        while (left := len(tops) - len(form)) > 0:
            form += [*rng.choice(FORMS[min(x for x in FORMS if x >= min(left, 8))])[:min(left, 8) - 1], "cad"]
        for b in own:
            b["form"] = "a" if motif else form[max(0, sum(x["beat"] <= b["beat"] for x in tops) - 1)]
        if not motif:
            p["kind"] = "answer" if chord_at(c, p["beat"] + p["beats"] - 0.5)["pitches"][0] == home else "question"


def _chart(state: dict, t) -> list[dict]:
    """The chords of one time through a tune."""
    if not isinstance(t, tunes.Tune):
        return t.chart(state)
    at, out = 0, []
    for i, e in enumerate(state["harmony"]["loop"]):
        out.append(_chord(state, i, at, e["beats"] * t.k))
        at += out[-1]["beats"]
    return out


class Bars:
    """Where the beats of a composition's tune lie, by their numbers in it: in its own bar, and in the band's, which has two of the
    tune's bars where it is laid in two. Both are in beats, and in a bar that is longer than others they begin again."""

    def __init__(self, c: dict):
        self.bar, self.band, self.lines = c["metre"], c["metre"] * (2 if c["in_two"] else 1), c.get("lines") or [[0, 0]]
        self.at = [beat for beat, _ in self.lines]

    def line(self, b: int) -> list[int]:
        return self.lines[bisect_right(self.at, b) - 1]

    def place(self, b: int) -> int:
        return (b - self.line(b)[0]) % self.bar

    def in_band(self, b: int) -> int:
        beat, begins = self.line(b)
        return (begins + b - beat) % self.band


def _made_up(c: dict, state: dict, dice: Decisions, count: int) -> None:
    h, metre = state["harmony"], state["harmony"]["metre"]
    line, song = Free(dice, lambda bar: str(bar * metre)), state
    if state["melody"]["style"] == "Tune":  # with no tune to play it is the free line's phrases
        song = {**state, "melody": {**state["melody"], "style": "Phrases"}}
    scattered, bar = song["melody"]["style"] == "Scattered", 0
    starts, whole = harmony.timeline(h) if h["style"] == "Loop" else ([], 0)
    round_ = whole / (4 * metre)  # the loop, in bars
    while True:
        if not scattered:
            line.begin_bar(bar, song, (bar % int(round_), int(round_)) if round_ and round_ == int(round_) else None)
        if bar % SCATTERED == 0 if scattered else line.phrase["start"] == bar:
            if len(c["phrases"]) == count:
                break
            c["phrases"].append({"id": f"phrase:{bar * metre}", "beat": bar * metre, "beats": 0, "time": 1, "repeats": None,
                                 **({"kind": line.phrase["kind"]} if not scattered and line.phrase["kind"] else {})})
        c["beats"] += [str(bar * metre + b) for b in range(metre)]
        c["bars"].append({"id": f"bar:{bar * metre}", "beat": bar * metre, "beats": metre,
                          **({} if scattered else {"form": line.phrase["form"][bar - line.phrase["start"]]})})
        c["phrases"][-1]["beats"] += metre
        bar += 1
    end, at, i = len(c["beats"]), 0, 0
    while at <= end + EPS:
        if starts:
            item = _chord(state, i % len(starts), at, starts[i % len(starts)][1] / 4)
        else:
            item = {"id": f"chord:{at}", "beat": at, "beats": harmony.chord_bars(h["rhythm"]) * metre}
        _lay(c, item["id"], item, end)
        at, i = at + item["beats"], i + 1
    if not starts:
        c |= harmonised(c, state, dice)


def harmonised(c: dict, state: dict, dice: Decisions) -> dict:
    """The composition with the chords that the players choose where they have no chart: each from those before it, as its own
    dice fall. One that was asked for stays as it is."""
    if state["harmony"]["style"] == "Loop":
        return c
    slots, players = music.slots_of(state["tones"]), harmony.Harmonist(random.Random())
    root, seed, out = None, None, []
    for slot, x in enumerate(chords_of(c)):
        if "asked" in x:
            root, players.played[slot] = harmony.item_slot(slots, x["item"]), x["item"]
        else:
            place = x["id"].partition(":")[2]
            throw = dice.throw(f"{x['id']}:choice", "harmony", "choice", x["beat"], place)
            if dice.seed_of(throw.record["id"], place) != seed:  # what was planned with other dice is not gone on with
                seed, players.cycle_at = dice.seed_of(throw.record["id"], place), None
            players.rng = throw.rng
            root, pcs, n = players.next(state, slot, root, _wish(c, x), dice.dice(f"{x['id']}:size", place).random())
            x = {**x, **_named(state, pcs), "voices": n, "item": players.played[slot]}
            throw.settle(x["name"])
        out.append(x)
    n = len(c["chords"])
    after = out[n] if len(out) > n else {**out[-1], "beat": c["after"]["chord"]["beat"], "beats": c["after"]["chord"]["beats"]}
    return {**c, "chords": out[:n], "after": {**c["after"], "chord": after}}


def _wish(c: dict, x: dict) -> str | None:
    """How the line's phrase ends, for the chord under its last bar to end that way too."""
    p = next(p for p in reversed(c["phrases"]) if p["beat"] <= x["beat"] + EPS)
    last = max((b["beat"] for b in c["bars"] if p["beat"] <= b["beat"] < p["beat"] + p["beats"]), default=p["beat"])
    return p.get("kind") if p["beat"] + EPS < x["beat"] <= last + EPS < x["beat"] + x["beats"] else None


def chords_of(c: dict) -> list[dict]:
    """The chords, and the one that comes next where they end."""
    after = c["after"]["chord"]
    return [*c["chords"], *([after] if after["id"] != c["chords"][-1]["id"] else [])]


def thrown_with(c: dict) -> dict[str, str]:
    """A beat -> the seed of all dice that are thrown there."""
    seeds = [s["seed"] for s in c["seeds"] for _ in range(s["beats"])]
    return {**dict(zip(c["beats"], seeds)), **{beat_of(x["id"].partition(":")[2]): seeds[-1] for x in chords_of(c)[len(c["chords"]):]}}


def seeded(seeds: list[str]) -> list[dict]:
    """The seed that each beat has, as stretches of beats."""
    out: list[dict] = []
    for i, seed in enumerate(seeds):
        if out and out[-1]["seed"] == seed:
            out[-1]["beats"] += 1
        else:
            out.append({"beat": i, "beats": 1, "seed": seed})
    return out


def _chord(state: dict, i: int, at: float, lasts: float) -> dict:
    """A loop's chord, where it comes."""
    pcs, n = harmony.loop_chord(state["key"], music.slots_of(state["tones"]), state["harmony"], i)
    entry = state["harmony"]["loop"][i]
    return {"id": f"chord:{number(at)}", "beat": round(at, 6), "beats": round(lasts, 6), "voices": n,
            "item": harmony.chord_of(entry), **_named(state, pcs, harmony.loop_bass(state["key"], entry))}


def _named(state: dict, pcs: list[int], bass=None) -> dict:
    return music.written_chord(pcs, music.spell(state["key"], music.slots_of(state["tones"])), bass)


def _lay(c: dict, name: str, item: dict, end: int) -> None:
    """A chord, as far as the end; and what sounds there when it comes."""
    if item["beat"] < end - EPS:
        c["chords"].append({**item, "id": name, "beats": min(item["beats"], end - item["beat"])})
    if item["beat"] <= end + EPS < item["beat"] + item["beats"]:
        c["after"] = {"chord": {**item, "id": name}}


class Free(Melodist):
    """The free line, with dice of its own for each phrase's idea and for each bar."""

    def __init__(self, dice: Decisions, name, laid: dict[int, dict] | None = None):
        """`name`: a bar -> the name of its first beat. `laid`: the bar that a phrase starts in -> what its bars are (FORMS) and
        which kind it is, where that is laid out."""
        self.dice, self.name, self.laid = dice, name, laid
        self.into = 0  # how far into a bar the one being planned begins, in sixteenths
        super().__init__(random.Random())

    def begin_bar(self, bar, s, cycle=None):
        if self.laid is None:
            self.rng = self.dice.dice(f"melody:{self.name(bar)}:idea", self.name(bar))
            super().begin_bar(bar, s, cycle)
            return
        self.bar = bar
        if bar in self.laid:
            self.rng = self.dice.dice(f"melody:{self.name(bar)}:idea", self.name(bar))
            self.phrase = None
            super().begin_bar(bar, s, cycle)
            self.phrase |= {**self.laid[bar], "end": bar + len(self.laid[bar]["form"])}

    def plan_bar(self, bar, step0, *against):
        self.plan.clear()  # what a bar that was cut short had left
        self.rng = self.dice.dice(f"melody:{self.name(bar)}:bar", self.name(bar))
        super().plan_bar(bar, step0 - self.into, *against)


# Where things are

def position(c: dict, name: str) -> float:
    """The beat, from the first, of a place by its name ("17.5@2"), or of the beginning of what has a name ("bar:16"). "end":
    after the last."""
    if name == "end":
        return len(c["beats"])
    if ":" in name:
        return span(c, name)[0]
    try:
        beat = beat_of(name)
        inside = float(name.partition("@")[0].rpartition("+")[2]) % 1
    except ValueError:
        raise Invalid(f"there is no beat {name!r}: a place is a number of beats from the start, or a beat's name, \"17.5\" or \"17.5@2\"")
    if beat not in c["beats"]:
        raise Invalid(f"there is no beat {beat} in this performance: its beats go from {c['beats'][0]} to {c['beats'][-1]}")
    return c["beats"].index(beat) + inside


def named(c: dict, x, what: str, end: bool = False, whole: bool = False) -> str:
    """A place that is asked for, by its name: from a number of beats from the start, or from a name. `end`: it can be after the
    last beat. `whole`: it is where a beat begins."""
    last = len(c["beats"])
    at = position(c, x) if isinstance(x, str) else asked.number(x, what, 0, last)
    if at >= last - EPS:
        if end:
            return "end"
        raise Invalid(f"{what} is before the performance's end, beat {last}")
    if whole and abs(at - round(at)) > EPS:
        raise Invalid(f"{what} is a whole beat, not {asked.said(x)}")
    return place(c["beats"], at)


def span(c: dict, name: str) -> tuple[float, float]:
    """The beats, from the first, that a beat, a bar, a phrase or a chord takes: from and to."""
    kind, _, which = name.partition(":")
    if kind == "beat":
        at = position(c, which)
        return at, at + 1
    found = next((x for x in c.get(f"{kind}s", ()) if x["id"] == name), None) if kind in ("bar", "phrase", "chord") else None
    if found is None:
        raise Invalid(f"there is no {name} in this performance")
    return found["beat"], found["beat"] + found["beats"]


def chord_at(c: dict, beat: float) -> dict:
    return next((x for x in reversed(c["chords"]) if x["beat"] <= beat + EPS), c["chords"][0])


# Its chords, edited

def chord(state: dict, name, voices: int) -> dict:
    """What a chord is, from its name. As a chart has it, "F#m" or "D7", it is these notes and no more; as the synth does, 4 or
    "♭VII", it has as many as the one that it replaces (`voices`: how many of a chord's notes are played)."""
    slots, item, exact, bass = music.slots_of(state["tones"]), name, False, None
    try:
        entry = harmony.chord_entry(name, state["key"], slots)
        item, exact, bass = entry["chord"], True, harmony.loop_bass(state["key"], entry)
    except (ValueError, AttributeError, TypeError):
        if not harmony.valid_chord(name):
            raise Invalid(f"there is no chord {name!r}: a chord is named as in a chart, \"F#m\" or \"D7\", or by its place in the "
                          "key, 4 or \"♭VII\"")
    plain = state["harmony"]["plain"]
    voices = max(voices, 4) if voices >= 3 and harmony.written_seventh(item) else min(voices, 3) if plain or exact else voices
    pcs = harmony.build(state["key"], slots, item, voices, plain, random.Random(f"{item}:{voices}"))
    return {**_named(state, pcs, bass), "voices": voices, "item": item}


def rechorded(c: dict, state: dict, e: dict) -> dict:
    """The composition with one of its chords changed, omitted or put in, as an intervention says (ambient/take.py)."""
    c = {**c, "chords": [dict(x) for x in c["chords"]]}
    chords = c["chords"]
    if "insert" in e:
        new = e["insert"]
        t0 = position(c, new["beat"])
        there = chord_at(c, t0)
        t1 = min(len(c["beats"]), t0 + new["beats"] if "beats" in new else there["beat"] + there["beats"])
        out, names = [], {x["id"] for x in chords}
        for x in chords:
            a, b = x["beat"], x["beat"] + x["beats"]
            if a < t0 - EPS:
                out.append({**x, "beats": min(b, t0) - a})
            if b > t1 + EPS:  # what is left of it after the new one
                rest = f"chord:{place(c['beats'], t1)}"
                out.append(x if a >= t1 - EPS else {**x, "id": rest if rest not in names else rest + ":rest", "beat": t1, "beats": b - t1})
        out.append({"id": e["id"], "beat": t0, "beats": t1 - t0, **chord(state, new["chord"], there["voices"]), "asked": True})
        c["chords"] = sorted(out, key=lambda x: x["beat"])
        return c
    name = e.get("change") or e["omit"]
    span(c, name)  # it is there
    i = next(i for i, x in enumerate(chords) if x["id"] == name)
    this, before = chords[i], chords[i - 1] if i else None
    if "omit" in e:
        if before is None:
            raise Invalid(f"{name} is the first chord: there is none before it to go on instead")
        before["beats"] += this["beats"]
        del chords[i]
        this = before
    if "to" in e:
        this.pop("bass", None)
        this |= {**chord(state, e["to"], this["voices"]), "asked": True}
    if "beat" in e:
        t0, end = position(c, e["beat"]), this["beat"] + this["beats"]
        if before is None:
            raise Invalid(f"{name} is the first chord: there is none before it to go on until it comes")
        if not before["beat"] + EPS < t0 < end - EPS:
            raise Invalid(f"{name} can begin after beat {number(before['beat'])} and before beat {number(end)}, not at {number(t0)}")
        before["beats"], this["beat"], this["beats"] = t0 - before["beat"], t0, end - t0
    if c["after"]["chord"]["id"] == name:  # it goes on past the end
        c["after"] = {**c["after"], "chord": {**this, **{k: c["after"]["chord"][k] for k in ("beat", "beats")}}}
    return c


def other_chords(c: dict, d: dict) -> tuple[list, set]:
    """Two compositions on the same beats: where a different chord sounds, [from, to] each, and the chords that are not the
    same in both, in what they are or where."""
    ends = sorted({x["beat"] for y in (c, d) for x in y["chords"]} | {len(c["beats"])})
    stretches = []
    for t0, t1 in zip(ends, ends[1:]):
        a, b = chord_at(c, t0), chord_at(d, t0)
        if (a["pitches"], a["voices"]) != (b["pitches"], b["voices"]):
            if stretches and abs(stretches[-1][1] - t0) < EPS:
                stretches[-1][1] = t1
            else:
                stretches.append([t0, t1])
    mine, others = ({x["id"]: x for x in y["chords"]} for y in (c, d))
    return stretches, {i for i in {**mine, **others} if mine.get(i) != others.get(i)}


# Its form, edited

def pieces(c: dict, e: dict) -> list:
    """What of a composition comes after what, as an intervention about its form says (ambient/take.py): see `spliced`."""
    n = len(c["beats"])
    if "insert" in e:
        at, what = position(c, e["at"]), e["insert"]
        if at % 1:
            raise Invalid(f"beats are put in between two others, not at {number(at)}")
        return [(0, at), (None, what["beats"], True) if isinstance(what, dict) else (*span(c, what), True), (at, n)]
    b0, b1 = span(c, e.get("change") or e.get("omit") or e["repeat"])
    if "repeat" in e:
        return [(0, b1), *[(b0, b1, True)] * e.get("times", 1), (b1, n)]
    return [(0, b0), *([(*span(c, e["to"]), True)] if "to" in e else []), (b1, n)]


def spliced(pieces: list, c: dict, notes: list[dict] = (), decisions: list[dict] = ()) -> tuple[dict, list, list]:
    """The composition made of these pieces of it, in this order, and what was played with it. A piece is (from, to), or that
    and True for a copy, or (None, beats, True) for beats on which nothing new begins."""
    pieces = [(*p, False)[:3] for p in pieces if p[0] is None or p[1] - p[0] > EPS]
    if not any(b0 is not None for b0, _, _ in pieces):
        raise Invalid("nothing would be left of the performance")
    c, s = dict(c), Splice(pieces, c["times"], len(c["beats"]))
    c["beats"], c["seeds"] = s.beats(c["beats"]), seeded(s.each([x["seed"] for x in c["seeds"] for _ in range(x["beats"])]))
    c["bars"] = s.spans(c["bars"], whole=True)
    c["phrases"] = s.spans(c["phrases"], whole=True)
    c["chords"] = s.spans(c["chords"])
    if c["melody"] is not None:
        c["melody"] = s.struck(c["melody"])
        there = {x["id"] for x in [*c["melody"], *c["phrases"]]}
        c["phrases"] = [{**p, "arrival": p["arrival"] if p["arrival"] in there else None, "approach": [n for n in p["approach"] if n in there],
                         "repeats": p["repeats"] if p["repeats"] in there else None} for p in c["phrases"]]
    played = []
    for part in dict.fromkeys(n["part"] for n in notes):
        own = [n for n in notes if n["part"] == part]
        if part == "texture":
            played += [{**n, "beats": len(c["beats"])} for n in own]
        else:
            own.sort(key=lambda n: (n["beat"], n["id"]))
            played += s.held([n for n in own if "swell" in n["sounds"]]) + s.struck([n for n in own if "swell" not in n["sounds"]])
    c["times"] = s.times
    return c, played, s.points(decisions)


class Splice:
    """Pieces of a performance, in their new order, and where what lies on the beats goes."""

    def __init__(self, pieces: list, times: int, whole: int):
        self.pieces, self.times, self.whole, self.starts, self.end = pieces, times, whole, [], 0
        self.numbers: dict = {}  # (a piece, a time that something is there in it) -> the time that its copy is
        for b0, b1, _ in pieces:
            self.starts.append(self.end)
            self.end += b1 if b0 is None else b1 - b0

    def name(self, name: str, i: int | str) -> str:
        """The name that something has in a copy, piece i; or as the rest of what was split."""
        key = (i, name.split(":")[1].partition("@")[2])
        if key not in self.numbers:
            self.times += 1
            self.numbers[key] = self.times
        return renamed(name, self.numbers[key])

    def each(self, old: list) -> list:
        """What every beat has."""
        out: list = []
        for b0, b1, _ in self.pieces:
            out += [out[-1] if out else old[0]] * int(b1) if b0 is None else old[int(b0):int(b1)]
        return out

    def beats(self, old: list[str]) -> list[str]:
        out: list[str] = []
        for i, (b0, b1, copied) in enumerate(self.pieces):
            if b0 is None:  # held after the beat before
                base, at, time = (out[-1] if out else old[0]).partition("@")
                whole, _, more = base.partition("+")
                new = [f"{whole}+{int(more or 0) + n + 1}{at}{time}" for n in range(int(b1))]
                out += new if not set(new) & {*old, *out} else [self.name(f"beat:{b}", i)[5:] for b in new]
            else:
                own = old[int(b0):int(b1)]
                out += [self.name(f"beat:{b}", i)[5:] for b in own] if copied else own
        return out

    def copy(self, item: dict, i: int | str) -> dict:
        """The same thing under a name of its own; what it speaks of goes by the names it has there."""
        out = {**item, "id": self.name(item["id"], i), "repeats": item["id"]}
        if "approach" in item:  # a phrase
            out |= {"arrival": item["arrival"] and self.name(item["arrival"], i), "approach": [self.name(n, i) for n in item["approach"]]}
        return out

    def spans(self, items: list[dict], whole: bool = False, gaps: list | None = None) -> list[dict]:
        """What lasts, one after another: bars, phrases, chords. It goes on through what is put in the middle of it, if that
        is of its own, and is there twice if it begins twice. `whole`: only if the whole of it does; a part of it goes to
        what it is put into."""
        runs = []  # [from, to, what, how far into it, the piece it is a copy in (None: it is itself)]
        for item in items:
            s, e = item["beat"], item["beat"] + item["beats"]
            for i, (b0, b1, copied) in enumerate(self.pieces):
                if b0 is None or min(e, b1) - max(s, b0) <= EPS or (whole and copied and (s < b0 - EPS or e > b1 + EPS)):
                    continue
                at = self.starts[i] - b0
                runs.append([at + max(s, b0), at + min(e, b1), item, max(0.0, b0 - s), i if copied else None])
        if whole and not runs:  # nothing but a part of one is left
            return self.spans(items, False, gaps)
        runs.sort(key=lambda r: r[0])
        if gaps is None:  # where none of them is: what came before goes on
            gaps, at = [], 0
            for r in runs:
                if r[0] > at + EPS:
                    gaps.append((at, r[0]))
                at = max(at, r[1])
            if at < self.end - EPS:
                gaps.append((at, self.end))
        for g0, g1 in gaps:
            before = [r for r in runs if abs(r[1] - g0) < EPS]
            for r in before:
                r[1] = g1
            for r in runs if not before and g0 < EPS else ():
                if abs(r[0] - g1) < EPS:
                    r[0] = g0
        out, last = [], {}
        for r in runs:
            t0, t1, item, into, i = r
            before = last.get(item["id"])
            if before is not None and into > EPS and abs(before["beat"] + before["beats"] - t0) < EPS:
                before["beats"] = round(t1 - before["beat"], 6)
                continue
            new = {**item, "beat": round(t0, 6), "beats": round(t1 - t0, 6)}
            if i is None and before is not None:  # the rest of it, after something else
                i = "rest"
            out.append(new if i is None else {**self.copy(item, i), "beat": new["beat"], "beats": new["beats"]})
            last[item["id"]] = out[-1]
        return out

    def held(self, notes: list[dict]) -> list[dict]:
        """Notes that are held as long as their chord lasts: each as a span of its own."""
        holds = [(self.starts[i], self.starts[i] + b1) for i, (b0, b1, _) in enumerate(self.pieces) if b0 is None]
        return [n for note in notes for n in self.spans([note], gaps=holds)]

    def struck(self, notes: list[dict]) -> list[dict]:
        """Notes: they are where they begin, and last as long as what they are held over is there."""
        out = []
        for note in notes:
            for i, (b0, b1, copied) in enumerate(self.pieces):
                if b0 is None or not b0 - EPS <= note["beat"] < b1 - EPS:
                    continue
                new = self.copy(note, i) if copied else dict(note)
                new["beat"] = round(note["beat"] - b0 + self.starts[i], 6)
                new["beats"] = round(self.lasting(note["beat"], note["beat"] + note["beats"], i), 6)
                out.append(new)
        return sorted(out, key=lambda n: n["beat"])

    def lasting(self, s: float, e: float, i: int) -> float:
        """How long a note from s to e is, begun in piece i."""
        at = self.pieces[i][1]
        if e <= at + EPS:
            return e - s
        lasts = at - s
        for b0, b1, copied in self.pieces[i + 1:]:
            if b0 is None:
                lasts += b1
            elif copied or b0 < at - EPS:  # something else: it rings into it
                return lasts + e - at
            else:
                at = max(at, b0)
                if e <= at + EPS:
                    return lasts
                lasts, at = lasts + min(e, b1) - at, min(e, b1)
                if e <= at + EPS:
                    return lasts
        return lasts + (e - at if at >= self.whole - EPS else 0)  # past the end it rings on

    def points(self, items) -> list[dict]:
        """Decisions: gone with their beat. A copy plays what was decided."""
        return [{**d, "beat": round(d["beat"] - b0 + self.starts[i], 6)} for i, (b0, b1, copied) in enumerate(self.pieces)
                if b0 is not None and not copied for d in items if b0 - EPS <= d["beat"] < b1 - EPS]
