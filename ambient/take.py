"""A performance while it is made or edited (ambient/perform.py): what is played, who plays it, their decisions and their notes.

Interventions are done one after another, each in one of two ways.

As an edit (`Take.edit`): what it says is done to what was played, and to nothing else. For a decision, or a chord, the players
are asked: they play twice, everything decided as it was, once with that one thing changed; and what is different is taken over.

With its consequences (`Take.answer`): it is done to the composition, or told to the players. What they play of themselves with it
is compared with what they play of themselves without it, each decision with the same dice; and all that is different is taken
over. What was edited by hand before stays, but where they play something else now.
"""

import copy

from . import articulation, breaks, form, material, moves, music, samples, timing, tunes
from .articulation import HAND, STRUNG
from .asked import said
from .conductor import MELODY_RING
from .dice import Decisions
from .form import EPS, place, position
from .interventions import ABOUT, NOTE, formal, harmonic
from .players import Players, strings_of
from .samples import RING_S
from .score import BALANCE, PARTS, VOICES, recorded
from .sounding import Sounding, sound
from .sounds import instr, phrase_trim, trim
from .state import Invalid
from .strings import OPEN
from .timing import PLACED, Time

BACKING = ("pad", "bass", "pulse")
CHOSEN = ("name", "pitches", "voices", "item")  # what a chord is, wherever it is
LIKELY = ("chance", "from", "odds")  # what a decision could have come to


class Take:
    def __init__(self, state: dict, seed: str, options: dict, foreign: str | None = None):
        """`foreign`: the version of the composer that played it, if that is another."""
        self.state, self.seed, self.options, self.foreign = copy.deepcopy(state), seed, options, foreign
        brought, plays = options.get("tune"), self.state["melody"]["style"] == "Tune"
        self.tune = material.read(brought) if brought else tunes.playing(self.state) if plays else None  # the tune that they play
        self.told: dict[str, object] = {}  # what the players are told of a decision: how it comes out
        self.again: dict[str, str] = {}  # ... or the seed to throw for it with
        self.moves: dict = options.get("moves") or {}  # ... or, of all of one kind, how likely they are (ambient/moves.py)
        self.untouched = True  # it is what they play of themselves
        self.composition: dict = {}
        self.spec: dict = {}  # the timing that is asked for (ambient/timing.py)
        self.time: Time | None = None  # and as it lies on the beats
        self.hands: dict | None = None  # the articulation that is asked for (ambient/articulation.py); None: every note is by itself
        self.notes: dict[str, dict] = {}
        self.decisions: dict[str, dict] = {}

    @classmethod
    def of(cls, p: dict, version: str) -> "Take":
        """A performance, to be edited."""
        v = p["provenance"]
        t = cls(v["state"], v["seed"], v["options"], v["composer"] if v["composer"] != version else None)
        t.composition = copy.deepcopy(p["composition"])
        for n in p["notes"]:
            n = copy.deepcopy({k: x for k, x in n.items() if k != "start"})
            for which in PLACED.keys() & n.keys():  # what it has from where it is, it is given again
                n[which] = {k: x for k, x in n[which].items() if k not in PLACED[which]}
            if not n.get("dynamics", True):
                del n["dynamics"]
            t.notes[n["id"]] = n
        t.moves, t.spec, t.time, t.hands = moves.asked_in(p), timing.asked_in(p), Time.given(p), articulation.asked_in(p)
        t.decisions = {d["id"]: copy.deepcopy(d) for d in p["decisions"]}
        t.untouched = not v["interventions"]
        for e in v["interventions"]:
            if "voice" in e:
                t.state["layers"][e["change"]]["voice"] = e["voice"]
            elif "decide" in e and e["propagate"]:
                t.tell(e)
        return t

    def begin(self, given: dict | None = None, hands: dict | None = None) -> "Take":
        """The players play what the state says, for the first time. `given`, `hands`: the timing and the articulation that are asked
        for. It is the same notes on the same strings, whatever they are."""
        dice = Decisions(self.seed, moves=self.moves)
        with self.recorded():
            self.composition = form.compose(self.state, dice, self.options["phrases"], self.tune, self.options.get("range"))
        self.time = Time(self.composition)
        self.notes, self.decisions = self.play(dice)
        self.settle()
        if given is not None:
            self.options["timing"] = spec = timing.merged({}, timing.read(given, self.composition, self.options["parts"]))
            self.retime(spec)
        if hands is not None:
            self.options["articulation"] = spec = articulation.merged(None, articulation.read(hands, self.voice()))
            self.rehand(spec)
            self.settle()
        return self

    # Playing

    def recorded(self):
        return recorded(samples.SAMPLES if self.options["recordings"] else ())

    def dice(self) -> Decisions:
        """The players' own dice, and what they are told."""
        return Decisions(self.seed, dict(self.told), dict(self.again), form.thrown_with(self.composition), moves=self.moves)

    def ours(self) -> None:
        """Whether this composer can play it again."""
        if self.foreign:
            raise Invalid(f"this performance is by another version of the composer, {self.foreign}, and only that one can play it again: "
                          "its notes and its form can be edited, but no decision or chord, and nothing with its consequences")

    def play(self, dice: Decisions) -> tuple[dict, dict]:
        """The notes and the decisions of the parts there are, by name."""
        self.ours()
        parts = self.options["parts"]
        with self.recorded():
            notes = [n for n in Players(self.composition, self.state, dice).play() if n["part"] in parts]
        notes = {n["id"]: self.by_hand(n, dice) for n in timing.struck(notes, self.composition, self.spec, dice)}
        return notes, {name: d.recorded(notes) for name, d in dice.made.items()
                       if d.record["part"] in (*parts, "harmony") and d.record["beat"] < len(self.composition["beats"]) - EPS}

    def replay(self, told: dict | None = None, again: dict | None = None, asked: str | None = None) -> tuple[dict, dict]:
        """The same once more, everything decided as it was but for the one that is asked about: what it is told, or its seed."""
        was = {name: d for name, d in self.decisions.items() if name not in (again or {})}
        return self.play(Decisions(
            self.seed, {name: d["outcome"] for name, d in was.items()} | (told or {}),
            {name: d.get("seed", self.seed) for name, d in was.items()} | (again or {}), form.thrown_with(self.composition),
            {name: d["gone"] for name, d in was.items()}, asked, self.moves))

    def of_themselves(self) -> tuple[dict, dict]:
        """What the players play of themselves, as things are."""
        if self.untouched:
            return ({i: {k: x for k, x in n.items() if k not in ("string", "fret")} for i, n in self.notes.items()},
                    {i: d for i, d in self.decisions.items() if d["part"] != "harmony"})
        return self.play(self.dice())

    def take_over(self, was: tuple[dict, dict], now: tuple[dict, dict], which=lambda note: True) -> None:
        """What is different between two playings, done to this one: the decisions, and these notes."""
        for name in {**was[1], **now[1]}:
            a, b = was[1].get(name), now[1].get(name)
            if b is None:
                self.decisions.pop(name, None)
            elif a is None or any(a.get(k) != b.get(k) for k in ("outcome", "seed", "notes", "gone")):
                self.decisions[name] = b
            elif name in self.decisions and any(a.get(k) != b.get(k) for k in LIKELY):
                self.decisions[name] = {k: x for k, x in self.decisions[name].items() if k not in LIKELY} | {k: b[k] for k in LIKELY if k in b}
        for name in {**was[0], **now[0]}:
            a, b, mine = was[0].get(name), now[0].get(name), self.notes.get(name)
            if a == b or not which(name):
                continue
            if b is None:  # gone, and what was made of it with it
                self.notes.pop(name, None)
                for i in [i for i, n in self.notes.items() if i.startswith(name + ":") and n.get("by") != "asked" and i not in now[0]]:
                    del self.notes[i]
            elif a is None:
                self.notes[name] = dict(b)
            elif mine is not None:
                self.notes[name] = taken_over(mine, a, b)
                if any(a.get(k) != b.get(k) for k in ("midi", "how")):
                    off_its_string(self.notes[name])

    def settle(self) -> None:
        """Every note that is played on a string has one, from now on: whatever is done later, the rest stay on theirs. It is the one
        that it would have in perfect time."""
        if self.strung() and any(n["part"] == "melody" and "string" not in n for n in self.notes.values()):
            plain = [{**{k: x for k, x in n.items() if k != "missed"}, "timing": {}} for n in self.notes.values()]
            for n in self.sound(plain, Time(self.composition), {})[0]:
                if "string" in n:
                    self.notes[n["id"]] |= {"string": n["string"], "fret": n["fret"]}

    def sound(self, notes=None, time: Time | None = None, spec: dict | None = None) -> tuple[list, list, list]:
        return sound(self.composition, self.state["shape"], self.seed, list(self.notes.values()) if notes is None else notes, strings_of(self.voice()),
                     time or self.time, self.spec if spec is None else spec, self.player())

    def sounding(self) -> Sounding:
        """What comes of notes that start when they say (ambient/musician.py)."""
        return Sounding(self.state["shape"], self.seed, strings_of(self.voice()), self.player())

    def player(self) -> articulation.Player | None:
        """Who plays the melody in strokes, if that is asked for."""
        s = self.state
        home = music.resolve_pitches(s["key"], s["tones"], [])
        return None if self.hands is None else articulation.player(self.hands, self.voice(), lambda midi: music.freq(midi, s["key"], home))

    def voice(self) -> str:
        return self.state["layers"]["melody"]["voice"]

    def strung(self) -> bool:
        """Whether the melody is played by string."""
        return self.voice() in OPEN if self.hands is not None else bool(strings_of(self.voice()))

    # Interventions

    def do(self, e: dict) -> None:
        if "branch" in e:
            self.branch(e)
        elif "timing" in e:
            self.retime(timing.merged(self.spec, e["timing"]))
        elif "articulation" in e:
            self.rehand(articulation.merged(self.hands, e["articulation"]))
        elif "moves" in e:
            self.play_otherwise(moves.merged(self.moves, e["moves"]))
        elif e["propagate"]:
            self.answer(e)
        else:
            self.edit(e)
        self.untouched = False
        self.settle()

    def edit(self, e: dict) -> None:
        about = next(k for k in ABOUT if k in e)
        if about == "decide":
            self.decide(e)
        elif formal(e):
            self.reform(e)
        elif harmonic(e):
            self.rechord(form.rechorded(self.composition, self.state, e))
        elif "voice" in e:
            self.revoice(e["change"], e["voice"])
        elif about == "insert":
            self.insert(e)
        elif about == "omit":
            self.note(e["omit"])
            del self.notes[e["omit"]]
        else:
            self.change(e)

    def answer(self, e: dict) -> None:
        """An intervention, and what the players make of it."""
        c, name = self.composition, e.get("decide") or e.get("change") or e.get("omit") or e.get("id")
        written = c["melody"] is not None and (e.get("insert", {}).get("part") == "melody" if "id" in e else any(n["id"] == name for n in c["melody"])
                                               and ("omit" in e or any(k in e for k in ("midi", "beat", "beats", "how", "bend"))))
        if not (formal(e) or harmonic(e) or "decide" in e or "voice" in e or written):
            return self.edit(e)  # a note that nobody goes by
        was = self.of_themselves()
        if formal(e):
            own = copy.copy(self)
            (own.notes, own.decisions), own.time = was, self.laid(self.spec)
            own.reform(e)
            was = own.notes, own.decisions
            self.reform(e)
            self.time = self.time.changed(own.time, self.laid(self.spec), self.composition)
        elif harmonic(e):
            self.rechosen(lambda: setattr(self, "composition", form.rechorded(c, self.state, e)))
        elif "voice" in e:
            if e["change"] == "melody" and e["voice"] != self.voice():
                for n in self.notes.values():
                    off_its_string(n)
            self.on(e["change"], e["voice"])
        elif "decide" in e and name.endswith(":choice"):
            self.rechosen(lambda: self.tell(e))
        elif "decide" in e:
            self.tell(e)
        else:
            self.composition = {**c, "melody": self.asked_for(e)}
        now = self.play(self.dice())
        if "decide" in e and not name.endswith(":choice"):
            came_out(e, now[1], self.decisions)
        self.take_over(was, now)
        self.under_its_chords()
        # and whatever was done by hand before, now it is as asked
        if "voice" in e:
            self.like_the_others(e["change"], was[0], now[0])
        elif "decide" in e:
            if self.decisions[name]["outcome"] != self.of_the_players(name, now[1]):
                self.decide({"decide": name, "as": now[1][name]["outcome"]})
            self.decisions[name]["asked"] = True
        elif written and "id" in e and e["id"] not in self.notes:
            self.insert(e)
        elif written and name in self.notes:
            self.change({"change": name, **{k: x for k, x in (e.get("insert") or e).items() if k in (*NOTE, "missed", *HAND, *STRUNG)}})

    def of_the_players(self, name: str, made: dict):
        return made[name]["outcome"] if name in made else self.decisions[name]["outcome"]

    def branch(self, e: dict) -> None:
        """From a beat on they play as if they threw for it all for the first time. The form stays, and what they were told."""
        c, before, decided = self.composition, self.notes, self.decisions
        at = c["beats"].index(e["branch"])
        seeds = [s["seed"] for s in c["seeds"] for _ in range(s["beats"])]
        self.composition = {**c, "seeds": form.seeded(seeds[:at] + [e["seed"]] * (len(seeds) - at))}
        dice = self.dice()
        new = form.harmonised(self.composition, self.state, dice)
        chosen = {x["id"]: x for x in form.chords_of(new) if x["beat"] >= at - EPS}
        self.choose(chosen, dice)
        notes, made = self.play(self.dice())
        self.time = self.time.until(at, self.laid(self.spec), self.composition)
        self.notes = {i: n for i, n in before.items() if n["beat"] < at - EPS}  # nothing decided after it can change that any more
        for i, n in notes.items():
            if n["beat"] >= at - EPS:
                self.notes.setdefault(i, n)
            elif n.get("by") == "anticipate" and n["beat"] + n["beats"] > at + EPS:  # pushed to before it: on its beat instead
                self.notes.setdefault(i, {**n, "beat": at, "beats": round(n["beat"] + n["beats"] - at, 6)})
        self.decisions = {**{i: d for i, d in decided.items() if d["beat"] < at - EPS},
                          **{i: d for i, d in self.decisions.items() if d["beat"] >= at - EPS and d["part"] == "harmony"},
                          **{i: d for i, d in made.items() if d["beat"] >= at - EPS}}

    def play_otherwise(self, chances: dict) -> None:
        """Other chances for their moves, and the same dice: what they play otherwise for it, and nothing else."""
        was, self.moves = self.of_themselves(), chances
        self.take_over(was, self.play(self.dice()))
        self.under_its_chords()

    # Its time

    def laid(self, spec: dict) -> Time:
        """What a timing puts on the beats that there are."""
        return Time.laid(self.composition, spec, self.dice())

    def retime(self, spec: dict) -> None:
        """Another timing for the same notes: what is different in it, and nothing else."""
        if self.spec:
            self.ours()
        was, now = ((timing.struck(self.notes.values(), self.composition, s, dice := self.dice()), dice, self.laid(s)) for s in (self.spec, spec))
        self.spec, self.time = spec, self.time.changed(was[2], now[2], self.composition)
        self.take_over(*(({n["id"]: n for n in notes}, {i: d.recorded({n["id"] for n in notes}) for i, d in dice.made.items()})
                         for notes, dice, _ in (was, now)))

    def in_time(self, n: dict) -> dict:
        """A note that is put in, as its musician comes to it there. It is neither missed nor hesitated at."""
        nothing_else = Decisions(self.seed, seeds=form.thrown_with(self.composition), gone={})
        n, how = timing.struck([n], self.composition, self.spec, nothing_else)[0], timing.of(self.spec, n["part"])
        before = [d for d in self.decisions.values() if (d["part"], d["what"]) == (n["part"], "hesitate") and d["outcome"] and d["beat"] <= n["beat"]]
        late = sum(timing.still_late(d["outcome"], n["beat"] - d["beat"], how["hesitate"]["recover"]) for d in before if "hesitate" in how)
        return n | {"timing": {**n["timing"], "hesitate": round(late, 6)}} if late > EPS else n

    # How it is played by hand

    def by_hand(self, n: dict, dice: Decisions | None = None) -> dict:
        """A note with the articulation that is asked for."""
        return articulation.given(n, self.composition, self.hands, dice or self.dice(), self.voice())

    def rehand(self, spec: dict | None) -> None:
        """Another articulation for the same notes: what is different in it, and nothing else."""
        if self.hands:
            self.ours()
        dice, plain = self.dice(), {i: {k: x for k, x in n.items() if k != "articulation"} for i, n in self.notes.items()}
        was = {i: self.by_hand(n, dice) for i, n in plain.items()}
        self.hands = spec
        self.take_over((was, {}), ({i: self.by_hand(n, dice) for i, n in plain.items()}, {}))
        if spec is None:
            for n in self.notes.values():
                n.pop("articulation", None)
                if "string" in n and not self.strung():
                    off_its_string(n)

    # What the players go by

    def tell(self, e: dict) -> None:
        name = e["decide"]
        self.told.pop(name, None), self.again.pop(name, None)
        if "as" in e:
            self.told[name] = e["as"]
        else:
            self.again[name] = e["seed"]

    def rechosen(self, change) -> None:
        """A change of a chord, and of the chords that the players choose otherwise for it, where they have no chart."""
        before = {x["id"]: x for x in form.chords_of(form.harmonised(self.composition, self.state, self.dice()))}
        change()
        dice = self.dice()
        after = {x["id"]: x for x in form.chords_of(form.harmonised(self.composition, self.state, dice))}
        self.choose({i: x for i, x in after.items() if i not in before or any(before[i][k] != x[k] for k in CHOSEN)}, dice)

    def choose(self, chords: dict, dice: Decisions) -> None:
        """These chords, instead of those there."""
        c = self.composition
        put = lambda x: {**x, **{k: chords[x["id"]][k] for k in CHOSEN}} if x["id"] in chords else x
        self.composition = {**c, "chords": [put(x) for x in c["chords"]], "after": {**c["after"], "chord": put(c["after"]["chord"])}}
        there = {x["id"] for x in c["chords"]}
        for name, d in dice.made.items():
            if name.rpartition(":")[0] in chords.keys() & there:
                self.decisions[name] = d.recorded(())

    def asked_for(self, e: dict) -> list[dict]:
        """The melody as written, with a note changed, omitted or put in."""
        c, new = self.composition, e.get("insert") or e
        what = {k: position(c, new[k]) if k == "beat" else new[k] for k in ("midi", "beat", "beats", "how", "bend") if k in new}
        line = [dict(n) for n in c["melody"] if n["id"] != e.get("omit")]
        if "insert" in e:
            line.append({"id": e["id"], "beats": 1, "how": "pick", **what, "asked": ["beat", "beats", "how", "midi"]})
        for n in line:
            if n["id"] == e.get("change"):
                n |= {**what, "asked": sorted({*n.get("asked", ()), *(k for k in ("midi", "beat", "beats", "how") if k in e)})}
            if n["how"] == "slide-in":
                n.setdefault("bend", 2)
        return sorted(line, key=lambda n: n["beat"])

    def on(self, part: str, voice: str) -> None:
        """Another instrument for a part. A tune goes to the octave that it is played in there."""
        old, self.state = self.state, copy.deepcopy(self.state)
        self.state["layers"][part]["voice"] = voice
        if part == "melody" and self.composition["melody"] is not None:
            c = self.composition
            lies = [self.tune.in_key(c["key"], form.idiom(c, s["layers"]["melody"]["voice"])).notes[0].midi for s in (old, self.state)]
            by = lies[1] - lies[0]
            self.composition = {**c, "melody": [{**n, "midi": n["midi"] + by} for n in c["melody"]], "range": [m + by for m in c["range"]],
                                "after": {**c["after"], "midi": c["after"]["midi"] + by}}

    # What is done by hand

    def note(self, name: str) -> dict:
        if name not in self.notes:
            part, _, at = name.partition(":")
            try:
                beat = position(self.composition, at.partition(":")[0])
                near = sorted((n for n in self.notes.values() if n["part"] == part), key=lambda n: abs(n["beat"] - beat))[:4]
            except Invalid:
                near = []
            beside = ", ".join(n["id"] for n in sorted(near, key=lambda n: n["beat"]))
            raise Invalid(f"there is no note {name} in this performance" + (f": near it are {beside}" if beside else ""))
        return self.notes[name]

    def reform(self, e: dict) -> None:
        """Its form, and all that is played there with it."""
        c, pieces = self.composition, form.pieces(self.composition, e)
        self.composition, notes, decisions = form.spliced(pieces, c, list(self.notes.values()), self.decisions.values())
        self.time = self.time.spliced(pieces, self.composition)
        self.notes, self.decisions = {n["id"]: n for n in notes}, {d["id"]: d for d in decisions}
        self.under_its_chords()

    def under_its_chords(self) -> None:
        """Every note says which chord it is played over."""
        for n in self.notes.values():
            if "chord" in n:
                n["chord"] = form.chord_at(self.composition, n["beat"])["id"]

    def rechord(self, c: dict) -> None:
        stretches, chords = form.other_chords(self.composition, c)
        was = self.replay()[0]
        self.composition = c
        now = self.replay()[0]
        both = {**was, **now}
        self.take_over((was, {}), (now, {}), lambda i: both[i]["part"] in BACKING and (
            both[i]["chord"] in chords if "swell" in both[i]["sounds"] else any(t0 - EPS <= both[i]["beat"] < t1 - EPS for t0, t1 in stretches)))
        self.under_its_chords()

    def decide(self, e: dict) -> None:
        name = e["decide"]
        if name.endswith(":choice"):  # a chord that the players chose: the one that it comes out as
            dice = Decisions(self.seed, None, {**self.again, name: e["seed"]}, form.thrown_with(self.composition))
            new = {x["id"]: x for x in form.harmonised(self.composition, self.state, dice)["chords"]}.get(name.rpartition(":")[0])
            if name not in dice.made or new is None:
                raise Invalid(f"there is no decision {name} in this performance")
            c = self.composition
            self.rechord({**c, "chords": [{**x, **{k: new[k] for k in CHOSEN}} if x["id"] == new["id"] else x for x in c["chords"]]})
            self.decisions[name] = {**dice.made[name].recorded(()), "asked": True}
            return
        was = self.replay()
        now = self.replay({name: e["as"]} if "as" in e else None, {name: e["seed"]} if "seed" in e else None, name)
        came_out(e, now[1], self.decisions)
        # what it does itself, and the decisions that come up only with it or only without it. (Another that can no longer come out
        # as it did, now that the note next to it is another, stays as it is: that is what an edit is.)
        its_own = {name, *(i for i in {**was[1], **now[1]} if (i in was[1]) != (i in now[1]) or i in was[1] and Decisions.brought(name, i))}
        was, now = ((notes, {i: d for i, d in made.items() if i in its_own}) for notes, made in (was, now))
        about = {i for made in (self.decisions, was[1], now[1]) for d in its_own & made.keys() for i in [*made[d]["notes"], *made[d]["gone"]]}
        only = lambda i, k: i in was[0] and i in now[0] and {x for x in {**was[0][i], **now[0][i]} if was[0][i].get(x) != now[0][i].get(x)} == {k}
        self.take_over(was, now, lambda i: i in about or only(i, "beats"))  # and a note that is held until the next is as long as that takes
        self.decisions[name] = {**now[1][name], "asked": True}

    def revoice(self, part: str, voice: str) -> None:
        """Another voice for a part. The melody's line stays as it is, but for notes that the instrument does not have: the line, or
        else the note, is an octave or more away. The others play what they play on it."""
        if part == "melody":
            old, self.state = self.state, copy.deepcopy(self.state)
            self.state["layers"][part]["voice"] = voice
            return self.transfer([n for n in self.notes.values() if n["part"] == part], voice, old)
        was = self.replay()[0]
        self.on(part, voice)
        now = self.replay()[0]
        self.take_over((was, {}), (now, {}), lambda i: (was.get(i) or now[i])["part"] == part)
        self.like_the_others(part, was, now)

    def transfer(self, line: list[dict], voice: str, old: dict) -> None:
        """Notes of the melody, played on another instrument."""
        with self.recorded():
            louder = loudness(voice, self.state) / loudness(old["layers"]["melody"]["voice"], old)
            name, idiom = VOICES[instr("melody", voice)]["name"], breaks.IDIOMS.get(voice)
        away = 0
        if idiom and line:
            away = 12 * min((0, 1, -1, 2, -2), key=lambda o: (sum(not idiom.lo <= n["midi"] + 12 * o <= idiom.hi for n in line), abs(o)))
        for n in line:
            midi = n["midi"] + away
            while idiom and midi < idiom.lo:
                midi += 12
            while idiom and midi > idiom.hi:
                midi -= 12
            if midi != n["midi"]:
                n |= {"midi": midi, "frequency": self.tuned(midi, n)}
            n |= {"voice": name, "gain": round(n["gain"] * louder, 6), "sounds": manner(voice, n["sounds"])}
            off_its_string(n)
            self.notes[n["id"]] = self.by_hand(n)

    def like_the_others(self, part: str, was: dict, now: dict) -> None:
        """The notes of a part that were put in by hand, once it has another voice."""
        a, b = ([n for n in x.values() if n["part"] == part] for x in (was, now))
        for n in self.notes.values():
            if n["part"] == part and n["id"] not in now and a and b:
                before, after = (min(x, key=lambda x: abs(x["beat"] - n["beat"])) for x in (a, b))
                n |= {"voice": after["voice"], "gain": round(n["gain"] * after["gain"] / before["gain"], 6), "sounds": after["sounds"]}
                off_its_string(n)
        for i, n in self.notes.items():
            if n["part"] == part and (n["id"] not in now or "asked" in n.get("articulation", {})):
                self.notes[i] = self.by_hand(n)

    def change(self, e: dict) -> None:
        n = self.note(e["change"])
        if e.get("midi", n.get("midi")) != n.get("midi") or e.get("how", n.get("how")) != n.get("how") or "string" in e:
            off_its_string(n)
        if e.get("string"):
            n["string"] = e["string"]
        if "midi" in e:
            n |= {"midi": e["midi"], "frequency": self.tuned(e["midi"], n)}
        if "beat" in e:
            n["beat"] = position(self.composition, e["beat"])
            self.under_its_chords()
        if "beats" in e:
            n |= {"beats": e["beats"], "sounds": as_long_as_asked(n["sounds"])}
        if "how" in e:
            n["how"] = e["how"]
            n.pop("bend", None)
        if n.get("how") == "slide-in":
            n["bend"] = e.get("bend", n.get("bend", 2))
        if "gain" in e:
            n["gain"] = e["gain"]
        if "late" in e:
            n["timing"] = {**{k: x for k, x in n["timing"].items() if k != "asked"}, **({"asked": round(e["late"], 6)} if e["late"] else {})}
        if "missed" in e:
            n.pop("missed", None)
            n |= {"missed": True} if e["missed"] else {}
        own = {k: e[k] for k in (*HAND, "rings", "damp", "pick") if k in e}
        if "how" in e:  # another slide, or none
            own.setdefault("slide", None)
        self.notes[n["id"]] = self.by_hand(articulation.asked_of(n, own))

    def insert(self, e: dict) -> None:
        """A note: in all that it does not say, like the one before it in its part."""
        new, c = e["insert"], self.composition
        beat = position(c, new["beat"])
        same = [n for n in self.notes.values() if n["part"] == new["part"] and new.get("voice", n["voice"]) == n["voice"]]
        if not same:
            raise Invalid(f"the {new['part']} plays nothing here that a new note could be like"
                          + (f" on {new['voice']}" if "voice" in new else ""))
        like = max((n for n in same if n["beat"] <= beat + EPS), key=lambda n: n["beat"], default=min(same, key=lambda n: n["beat"]))
        n = {"id": e["id"], "part": new["part"], "voice": like["voice"], "beat": beat, "beats": new.get("beats", like["beats"])}
        if "midi" in new:
            n |= {"midi": new["midi"], "chord": form.chord_at(c, beat)["id"]}
            n["frequency"] = self.tuned(n["midi"], n)
        elif "frequency" in like:
            n["frequency"] = like["frequency"]
        if new["part"] == "melody":
            n["how"] = new.get("how", "pick")
            if n["how"] == "slide-in":
                n["bend"] = new.get("bend", 2)
        sounds = as_long_as_asked(like["sounds"]) if "beats" in new else like["sounds"]
        late = {"asked": round(new["late"], 6)} if new.get("late") else {}
        n |= {"by": "asked", "gain": new.get("gain", like["gain"]), "timing": late, "sounds": sounds, **({"string": new["string"]} if new.get("string") else {})}
        self.notes[n["id"]] = self.by_hand(articulation.asked_of(self.in_time(n), {k: new[k] for k in (*HAND, "rings", "damp", "pick") if k in new}))

    def new_name(self, kind: str, at: str) -> str:
        """The name of a note or a chord to put in."""
        c, name = self.composition, f"{kind}:{place(self.composition['beats'], position(self.composition, at))}:new"
        taken = {*self.notes, *(x["id"] for x in [*c["chords"], *(c["melody"] or ())])}
        return next(x for x in (name, *(f"{name}:{i}" for i in range(2, 1000))) if x not in taken)

    def tuned(self, midi: int, n: dict) -> float:
        """The frequency of a note, as the scale has it over its chord."""
        chord = next((x for x in self.composition["chords"] if x["id"] == n["chord"]), None) or form.chord_at(self.composition, n["beat"])
        s = self.state
        return round(music.freq(midi, s["key"], music.resolve_pitches(s["key"], s["tones"], chord["pitches"], s["adaptive"])), 6)

    # What it comes to

    def whole(self) -> dict:
        """The notes, the gestures and the single notes, and what else a performance has besides where it comes from."""
        c, (notes, gestures, events) = self.composition, self.sound()
        heard, laid = {e["voice"] for e in events}, self.time.as_given()
        clocks = {part: {"clock": own} for part in self.options["parts"] if (own := self.time.clock(part))}
        order = lambda d: (d["beat"], ("harmony", *PARTS).index(d["part"]), d["id"])
        return {"composition": c, "clock": self.time.clock(), **({"timing": laid} if laid else {}),
                "musicians": {part: {"voice": self.state["layers"][part]["voice"], **clocks.get(part, {})}
                              for part in self.options["parts"] if any(n["part"] == part for n in notes)},
                "decisions": sorted(self.decisions.values(), key=order), "notes": notes, "gestures": gestures, "events": events,
                "voices": [v["name"] for v in VOICES.values() if "recording" in v and v["name"] in heard]}


def came_out(e: dict, made: dict, known: dict) -> None:
    """Whether a decision came out as it was told to: else it cannot."""
    name = e["decide"]
    if name not in made:
        about = name.rpartition(":")[0]
        others = [d["what"] for d in known.values() if d["id"].rpartition(":")[0] == about]
        raise Invalid(f"there is no decision {name} in this performance" + (f": about {about} there are {', '.join(others)}" if others else ""))
    want, got = e.get("as"), made[name]["outcome"]
    if "as" in e and not (got not in (False, None) if want is True else type(got) is type(want) and got == want):
        can = made[name].get("from")
        raise Invalid(f"{name} cannot come out as {said(want)} here" + (f": it can be {', '.join(map(said, can))}" if can else ""))


def taken_over(mine: dict, was: dict, now: dict) -> dict:
    """A note, with what is different between two others."""
    def put(mine, was, now):
        return {k: x for k, x in mine.items() if k in now or k not in was} | {k: x for k, x in now.items() if was.get(k) != x}

    out = put(mine, was, now)
    for which in (*PLACED, "articulation"):  # one by one, what it is late by and what it is loud by, and what the hand does but for what it is asked to
        asked = mine.get(which, {}).get("asked", ()) if which == "articulation" else ()
        out[which] = put(mine.get(which, {}), *({k: x for k, x in n.get(which, {}).items() if k not in asked} for n in (was, now)))
    return {k: x for k, x in out.items() if x or k not in ("dynamics", "articulation")}


def off_its_string(n: dict) -> None:
    """A note's string is to be chosen again."""
    n.pop("string", None), n.pop("fret", None)


def loudness(voice: str, state: dict) -> float:
    """How loud a melody's voice is made for the same line."""
    own = 1 if state["melody"]["style"] == "Scattered" else phrase_trim(voice)
    return trim("melody", voice) * own * 10 ** (BALANCE["melody"][VOICES[instr("melody", voice)]["name"]] / 20)


def manner(voice: str, before: dict) -> dict:
    """How a melody's note sounds on another voice (ambient/sounding.py)."""
    if strings_of(voice):
        return {"ring": RING_S} | {k: x for k, x in before.items() if k == "damped"}
    if "ring" not in before and before.get("share") == 1:  # single notes, as long as they are
        return before
    ring = MELODY_RING.get(voice)
    return {"share": 0.95, "least": ring} if ring else {"share": 0.95, "least": 0.06, "alone": True}


def as_long_as_asked(sounds: dict) -> dict:
    """A note whose length was asked for: it is not left to ring."""
    if "ring" in sounds:
        return {**sounds, "damped": True}
    return {"share": 1, **{k: x for k, x in sounds.items() if k != "least"}} if "swell" not in sounds else sounds
