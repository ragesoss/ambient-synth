"""Chance, as the players throw for it.

In the synth a player throws one set of dice again and again: one throw more, and all that come after it fall otherwise
(`Throw`). In a performance that others are compared with (ambient/perform.py) every decision has dice of its own, known by
what is decided and where (`Decided`): whatever becomes of one, the rest fall as they did, and any of them can be told how to
come out.
"""

import hashlib
import math
import random


class Throw:
    """The dice for one decision: here, the next numbers of a set that all share."""
    told = None  # how it is to come out, if it was told
    chances = None  # what it is given instead of its usual chance: a number, or some of its kinds with a number each (ambient/moves.py)

    def __init__(self, rng: random.Random):
        self.rng = rng

    def chance(self, p: float) -> bool:
        """Whether something with this chance happens."""
        return self.rng.random() < p

    def beyond(self, p: float) -> bool:
        """The same, of something that has all the chance but this."""
        return self.rng.random() > p

    def pick(self, options, weights=None, also=()):
        """One of the options, the likelier the heavier. `also`: what it can be told to be and never comes to by itself. None:
        it was told to be something that it cannot be here."""
        return self.rng.choice(options) if weights is None else self.rng.choices(options, weights)[0]

    def settle(self, outcome, *notes, gone=()) -> None:
        """How it came out, the notes that it made or changed, and those that it took away. Not called: nothing came of it."""


class Own(random.Random):
    """Dice for one address: their numbers are a hash of it. (Seeding a random.Random takes ten times as long, and there are
    hundreds of decisions to a phrase.)"""

    def __init__(self, address: str):
        self.address, self.thrown, self.left = address, 0, []

    def random(self) -> float:
        if not self.left:
            digest = hashlib.sha256(f"{self.address} {self.thrown}".encode()).digest()
            self.left = [int.from_bytes(digest[i:i + 8], "big") >> 11 for i in (24, 16, 8, 0)]
            self.thrown += 1
        return self.left.pop() / 2 ** 53


def normal(rng: random.Random) -> float:
    """A number that is thrown for: normally distributed, but never beyond 3."""
    return min(3.0, max(-3.0, math.sqrt(-2 * math.log(1 - rng.random())) * math.cos(2 * math.pi * rng.random())))


class Decided(Throw):
    """A decision with dice of its own, and a record of it: its chance, what it chose from, and what came of it. The dice
    are thrown also when it was told how to come out: what else hangs on them stays the same."""

    def __init__(self, record: dict, rng: random.Random, told=None, chances=None):
        super().__init__(rng)
        self.record, self.told, self.chances = record, told, chances
        self.record["outcome"] = False
        self.notes: list[str] = []  # the names of the notes that it made or changed
        self.gone: list[str] = []  # and of those that it took away
        self.name_of = lambda note: note if isinstance(note, str) else note.id

    def chance(self, p):
        if isinstance(self.chances, dict):  # how likely it is hangs on which kinds there can be: known when it picks one
            self.usual, self.fell = p, self.rng.random()
            return True
        p = p if self.chances is None else self.chances
        self.record["chance"] = round(min(1.0, max(0.0, p)), 4)
        happens = super().chance(p)
        return happens if self.told is None else self.told is not False

    def beyond(self, p):
        return self.chance(1 - p)

    def pick(self, options, weights=None, also=()):
        self.record["from"] = [*options, *(x for x in also if x not in options)]
        happens = True
        if isinstance(self.chances, dict):
            weights = self.of_each(options, weights or [1] * len(options))
            whole = sum(weights)
            self.record["chance"], happens = round(whole, 4), self.fell < whole if self.told is None else self.told is not False
        if weights is not None:
            whole = sum(weights) or 1
            self.record["odds"] = [round(w / whole, 4) for w in weights] + [0] * (len(self.record["from"]) - len(options))
        picked = super().pick(options, weights if weights and sum(weights) else None)
        if self.told is None or isinstance(self.told, bool):
            return picked if happens else None
        return self.told if self.told in self.record["from"] else None

    def of_each(self, kinds, weights) -> list[float]:
        """How likely each of these kinds is: as it was given, or else as it usually is here, as far as those leave room."""
        usual = [0.0 if k in self.chances else self.usual * w / sum(weights) for k, w in zip(kinds, weights)]
        room = 1 - sum(self.chances.get(k, 0) for k in kinds)
        return [self.chances.get(k, u * min(1.0, room / sum(usual)) if u else 0.0) for k, u in zip(kinds, usual)]

    def settle(self, outcome, *notes, gone=()):
        self.record["outcome"] = outcome
        self.notes += [self.name_of(n) for n in notes]
        self.gone += [self.name_of(n) for n in gone]

    def recorded(self, played) -> dict:
        """The record, of these notes that were played."""
        return {**self.record, "notes": [n for n in dict.fromkeys(self.notes) if n in played],
                "gone": [n for n in dict.fromkeys(self.gone) if n not in played]}


class Decisions:
    """The decisions of one performance, by name, all with one seed. `told`: how some of them are to come out. `again`: the
    seeds of some that are thrown for anew. `seeds`: a beat -> the seed that all there is thrown with, where that is another.

    `gone` makes it firm: nothing happens but what is told to. It says which notes each decision took away that is as it was, and
    `asked` is the one decision that is not. `moves`: what is decided -> the chance that it has instead of its usual one."""

    def __init__(self, seed: str, told: dict | None = None, again: dict | None = None, seeds: dict | None = None,
                 gone: dict | None = None, asked: str | None = None, moves: dict | None = None):
        self.seed, self.told, self.again, self.seeds, self.moves = seed, told or {}, again or {}, seeds or {}, moves or {}
        self.firm, self.gone, self.asked = gone is not None, gone or {}, asked or ""
        self.made: dict[str, Decided] = {}

    def seed_of(self, name: str, place: str, own: str | None = None) -> str:
        """`own`: a seed that dice of this kind have instead of the performance's (ambient/timing.py)."""
        there = self.seeds.get(beat_of(place), self.seed)
        return self.again.get(name) or (own if own and there == self.seed else there)

    def open(self, name: str) -> bool:
        """Whether a decision that is told nothing can come out in any way: where all else is firm, only the one asked about and
        those that it brings with it."""
        return not self.firm or name == self.asked or self.brought(self.asked, name)

    @staticmethod
    def brought(asked: str, name: str) -> bool:
        """Whether a decision is only how another is carried out: which held notes are filled for a density, or how many notes of
        a bar of the free line are played."""
        whose, what = name.rpartition(":")[::2]
        return what == "more" and asked.endswith(":density") or what == "thin" and asked == f"{whose}:free"

    def dice(self, name: str, place: str, own: str | None = None) -> Own:
        """Dice for what has this name, at that place."""
        return Own(f"{self.seed_of(name, place, own)} {name}")

    def throw(self, name: str, part: str, what: str, beat: float, place: str, own: str | None = None) -> Decided:
        told, seed = self.told.get(name, None if self.open(name) else False), self.seed_of(name, place, own)
        record = {"id": name, "part": part, "what": what, "beat": beat, **({"seed": seed} if seed != self.seed else {})}
        self.made[name] = made = Decided(record, self.dice(name, place, own), told, self.moves.get(what))
        return made


def beat_of(place: str) -> str:
    """The name of the beat that a place is in: 17.5@2 -> 17@2"""
    base, at, time = place.partition("@")
    whole, plus, more = base.partition("+")
    return (f"{whole}+{int(float(more))}" if plus else str(int(float(whole)))) + at + time
