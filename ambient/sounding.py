"""How a performance's notes are sounded: when each starts and how long it lasts, on which string, and the single notes
(web/notes.js) that make its sound.

The same notes always come out the same, and every edit of a performance (ambient/perform.py) is sounded anew as a whole.
What one note does to another here is physics, and it is all that the players are not asked about:

- The dobro has six strings, and a string holds one note: it rings until the string is picked again, or for RING_S. A slide,
  a hammer-on or a pull-off goes on from what its string holds, if that still sounds and is in reach; else it is picked.
- A voice that holds its notes plays a line one note at a time, and so does the bass: a note gives way to the next.
- Everything else rings for as long as it does.

That is so for every note by itself. If an articulation is asked for, the melody is played in strokes instead, and a single note
is all that comes of one (ambient/articulation.py).

A note says how its written length becomes a time (`sounds`): `share` of it, at least `least` seconds, and `tail` seconds more;
`swell`, a chord's: held as long as the chord, rising and falling with it; `ring`, on a string; `alone`, one at a time.
"""

import math
import zlib

from . import curves, samples
from .articulation import DAMP_S, Player
from .conductor import GRACE_S, SWUNG, clamp
from .state import Invalid
from .strings import Hand
from .timing import LATE, LOUD, PLACED, Places, Time

EPS = 1e-6
TAIL_S = 0.1  # a voice fades out in up to so long before its single note is over: one that the hand has stopped goes on for that, in silence
NEXT_S = 0.02  # as soon after an attack its player can make the next, when timing leaves them no more
PIECE = "swing", "strum", "spread"  # what of a note's timing belongs to the piece, whoever plays it


def swung(c: dict, swing: float, beat: float) -> float:
    """How late the swing makes a note that begins at a beat, in beats. One that comes just before the next sixteenth stays before it."""
    per, late = 2 if c["in_two"] else 4, SWUNG[c["metre"]]
    at, into = divmod((beat + EPS) % 1 * per, 1)
    return min(late[int(at)] * swing / 3, late[int(at + 1) % per] * swing / 3 + 0.75 * (1 - into)) / per


def sound(c: dict, shape: dict, seed: str, notes: list[dict], strings: tuple[int, ...] | None, time: Time, spec: dict,
          player: Player | None = None) -> tuple[list, list, list]:
    """The notes, each with when it starts; what the strings do; and the single notes. `shape`: the state's. `strings`: the
    open notes of the instrument that plays the melody, the highest first, if it is played by string. `time`, `spec`: what lies on
    the beats, and what was asked for (ambient/timing.py). `player`: who plays the melody in strokes, if that was asked for."""
    places, out = Places(c, spec, shape["swing"]), []
    for n in notes:
        part, beat = n["part"], n["beat"]
        timing, dynamics = ({k: x for k, x in n.get(which, {}).items() if k not in PLACED[which]} for which in PLACED)
        late = 0 if "swell" in n["sounds"] or "straight" in n["sounds"] else time.lasts(beat, swung(c, places.swings.get(part, 0), beat))
        if late > EPS:
            timing = {"swing": round(late, 6), **timing}
        timing |= places.late(n) | time.has(part, LATE, beat)
        dynamics |= places.loud(n) | time.has(part, LOUD, beat)
        out.append({**{k: x for k, x in n.items() if k != "dynamics"}, "start": round(time.at(beat) + sum(timing.values()), 6), "timing": timing,
                    **({"dynamics": dynamics} if dynamics else {})})
    in_turn(out)
    return Sounding(shape, seed, strings, player).whole(out, time)


class Sounding:
    """What the strings do, and the single notes, for notes that have their starts already. They can be given a few at a time, in the
    order in which they come: what a string holds, or a hand, goes on from what was before."""

    def __init__(self, shape: dict, seed: str, strings: tuple[int, ...] | None, player: Player | None):
        self.shape, self.seed, self.player, self.hand = shape, seed, player, Hand(strings) if strings and not player else None
        self.held: dict[int, dict] = {}  # string -> the pick that it holds
        self.single: dict[str, dict] = {}  # what is played otherwise: a note -> its single note

    def whole(self, notes: list[dict], time, after: dict | None = None) -> tuple[list, list, list]:
        """All of them at once: they, what the strings do, and the single notes. `time` says how long what they are meant to last is: `lasts`."""
        out = sorted(notes, key=turn)
        played = [n for n in out if not n.get("missed")]
        return out, *self.play(played, time, one_at_a_time(played) if after is None else after)

    def play(self, notes: list[dict], time, after: dict) -> tuple[list, list]:
        """`after`: the next of each, where one is played at a time. What the strings do with these; and the single notes that come of them or,
        because they go on, of those before."""
        picks, events, player, shape, seed = [], [], self.player, self.shape, self.seed
        if player:
            picks, events = in_strokes([n for n in notes if player.plays(n)], player, after, time, shape, seed)
            notes = [n for n in notes if not player.plays(n)]
        events += self.single.values()
        for n in notes:
            if "ring" not in n["sounds"]:
                self.single[n["id"]] = event(n, shape, seed, **held(n, after.get(n["id"]), time))
        if self.hand:
            picks = on_strings([n for n in notes if "ring" in n["sounds"]], self.hand, self.held, time, shape, seed, self.single)
        for n in notes:
            if n.get("how") == "slide-in" and n["start"] >= GRACE_S:  # just before it, from as far below as it says
                events.append(event({**n, "id": n["id"] + ":grace", "frequency": n["frequency"] * 2 ** (-n["bend"] / 12)}, shape, seed,
                                    start=n["start"] - GRACE_S, duration=GRACE_S * 1.2, gain=0.6 * n["gain"], note=n["id"]))
            events.append(self.single[n["id"]])
        events.sort(key=lambda e: e["start"])
        return picks, events

    def settle(self) -> set[str]:
        """Of what is over nothing becomes any more: that is forgotten. The names of the others."""
        self.single = {i: self.single[i] for i in (pick["notes"][-1]["id"] for pick in self.held.values())}
        if self.player:
            self.player.strokes = self.player.still()
        return {*self.single, *(s.name for s in (self.player.strokes if self.player else ()))}


def turn(n: dict) -> tuple:
    return n["start"], n["part"], n["id"]


def in_turn(notes: list[dict]) -> None:
    """Nobody plays before the beginning, or an attack before the one that comes before it: it has to wait."""
    attacks: dict[tuple, list[dict]] = {}
    for n in notes:
        if not n.get("missed"):
            attacks.setdefault((n["part"], n["beat"]), []).append(n)
    before = None, 0.0, False
    for part, beat in sorted(attacks):
        group = attacks[part, beat]
        at, free = min(n["start"] for n in group), any(k not in PIECE for n in group for k in n["timing"])
        last = before[1] + NEXT_S if before[0] == part else 0.0
        if at < 0 or before[0] == part and at < before[1] and (free or before[2]):
            for n in group:
                n["timing"]["wait"] = round(last - at, 6)
                n["start"] = round(n["start"] + last - at, 6)
            at, free = last, True
        before = part, at, free


def one_at_a_time(notes: list[dict]) -> dict:
    """The notes of a line that is played one note at a time: note -> its next."""
    out = {}
    for part in ("melody", "bass"):
        line = [n for n in notes if n["part"] == part and "alone" in n["sounds"]]
        line.sort(key=lambda n: n["beat"])
        for i, n in enumerate(line):
            after = next((x for x in line[i + 1:] if x["beat"] > n["beat"] + EPS), None)
            if after:
                out[n["id"]] = after
    return out


def held(n: dict, after: dict | None, time: Time) -> dict:
    """How long a note is held, how it swells and dies away, and what cuts it: the next of its line, if that comes before it is over,
    or sooner than it was meant to."""
    beats, cut = n["beats"], {}
    if after and n["beat"] + beats > after["beat"] + 1e-4:
        beats, cut = after["beat"] - n["beat"], {"cut": after["id"]}
    out = length(n, beats, time)
    if after and after.get("holds"):  # it will go on from this one, and has not begun
        return out | {"duration": max(out["duration"], after["start"] - n["start"])}
    if after:
        comes = after["start"] - n["start"]
        if comes < meant(n, after, time) - 1e-4:
            own, next_, by = time.planned(n, after)  # they go on together for as long as they were meant to
            lasts = comes + max(0.0, length(own, beats, by)["duration"] - meant(own, next_, by))
            if lasts < out["duration"]:
                return out | {"duration": lasts, "cut": after["id"]}
    return out | cut


def meant(n: dict, after: dict, time) -> float:
    """How long after a note the next is meant to come."""
    return time.lasts(n["beat"], after["beat"] - n["beat"]) + after["timing"].get("swing", 0) - n["timing"].get("swing", 0)


def at_least(n: dict, lasts: float) -> float:
    """How long a note lasts that became another as it sounded: at least until then (`still`)."""
    return max(lasts, n["still"] - n["start"]) if "still" in n else lasts


def length(n: dict, beats: float, time) -> dict:
    """How long a note lasts that is held for so many beats, and how it swells and dies away."""
    how, held = n["sounds"], at_least(n, time.lasts(n["beat"], beats, n["part"], n["sounds"].get("share", 1.0)))
    if "swell" in how:  # a chord's: it swells for as long as it is expected to be held (`swells`: when it began, if that is another time now)
        release, expected = clamp(0.5 * held, 0.3, 10), time.expected(n["beat"], n.get("swells", beats), n["part"])
        return {"duration": held + release, "attack": clamp(0.35 * expected * how["swell"], 0.03, 7), "release": release}
    out = {"duration": max(how.get("least", 0), held if "share" in how else 0) + how.get("tail", 0)}
    return out | {k: how[k] for k in ("attack", "release") if k in how}


def loud(n: dict, gain: float) -> float:
    return min(100, gain * 10 ** (sum(n["dynamics"].values()) / 20)) if "dynamics" in n else gain


def event(n: dict, shape: dict, seed: str, duration: float, start: float | None = None, gain: float | None = None, note=None, **more) -> dict:
    """A single note, as web/notes.js takes it, and whose it is."""
    gain = loud(n, n["gain"] if gain is None else gain)
    return {
        "id": n["id"], "note": note or n["id"], "part": n["part"], "voice": n["voice"], **({"string": n["string"]} if "string" in n else {}),
        **({"frequency": round(n["frequency"], 6)} if n.get("frequency") else {}), "start": round(n["start"] if start is None else start, 6),
        "duration": round(max(0.01, duration), 6), "gain": round(gain, 6), "pan": 0,
        **{k: round(x, 6) if isinstance(x, float) else x for k, x in more.items()},
        "brightness": shape["bright"], "motion": shape["motion"], "seed": 1 + zlib.crc32(f"{seed} {n['id']}".encode()) % 10 ** 9}


def on_strings(notes: list[dict], hand: Hand, held: dict, time: Time, shape: dict, seed: str, single: dict) -> list[dict]:
    """The notes played by string, in order: each gets its string and its fret (if it has none yet) and its single note. `held`: string ->
    the pick that it holds. Returns what each pick sounds: its string, the notes that come of it, until when, and what ended it."""
    picks = []

    def stop(k: int, at: float, by: str) -> None:
        pick = held.pop(k, None)
        if pick and at < pick["until"]:
            cut(pick, at, by)
            pick |= {"until": round(at, 6), "ended": by}

    def cut(pick: dict, at: float, by: str) -> None:  # its last note's sound
        e = single[pick["notes"][-1]["id"]]
        if at + DAMP_S < e["start"] + e["duration"]:
            e |= {"duration": round(max(0.01, at + DAMP_S - e["start"]), 6), "cut": by}

    for n in notes:
        at, how, k = n["start"], n["how"], n.get("string", 0) - 1
        for i in [i for i, pick in held.items() if pick["until"] <= at]:  # it has died away
            del held[i], hand.held[i]
        if k >= 0 and hand.on(k, n["midi"]):  # where it was played before
            on = hand.goes_on(k, at, n["midi"], how)
            hand.put(k, n["midi"], how)
        else:
            k, on = hand.take(at, n["midi"], how)
            n["string"] = k + 1
        n["fret"] = fret = n["midi"] - hand.strings[k]
        rings = min(n["sounds"]["ring"], at_least(n, time.lasts(n["beat"], n["beats"], n["part"]))) if "damped" in n["sounds"] else n["sounds"]["ring"]
        single[n["id"]] = event(n, shape, seed, rings + (DAMP_S if "damped" in n["sounds"] else 0))
        own = {"id": n["id"], "at": at, "fret": fret, **({"from": fret - n["bend"]} if how == "slide-in" else {})}
        if on and k in held:
            cut(held[k], at, n["id"])
            held[k]["notes"].append(own | {"how": how})
        else:
            stop(k, at, n["id"])
            held[k] = {"id": n["id"], "part": n["part"], "string": k + 1, "at": at, "until": 0, "notes": [own], "ended": "rang out"}
            picks.append(held[k])
        held[k] |= {"until": round(at + rings, 6), "ended": "damped" if "damped" in n["sounds"] and rings < n["sounds"]["ring"] else "rang out"}
        hand.held[k] = (n["midi"], hand.held[k][1] if on and k in hand.held else at)
    return picks


def in_strokes(notes: list[dict], player: Player, after: dict, time: Time, shape: dict, seed: str) -> tuple[list, list]:
    """The notes that are played by hand: what the hands do, and a single note for each stroke."""
    def lasts(n: dict) -> tuple[float, str]:
        """How long a note sounds if the hand does nothing more, s, and what ends it then."""
        if not player.strung:
            how = held(n, after.get(n["id"]), time)
            return how["duration"], how.get("cut", "over")
        sounds, written = n["sounds"], long(n)
        asked = sounds.get("share") == 1 or "damped" in sounds  # its length is
        rings = player.ring or sounds.get("ring") or (math.inf if asked else length(n, n["beats"], time)["duration"])
        return (written, "damped") if asked and written < rings else (rings, "rang out")

    def long(n: dict) -> float:
        return at_least(n, time.lasts(n["beat"], n["beats"], n["part"]))

    def expected(n: dict) -> float:
        return time.expected(n["beat"], n.get("written", n["beats"]), n["part"])

    gestures, events = [], []
    for s in player.play(notes, lasts, expected):
        n, gesture = s.notes[0], s.gesture(player.on(s))
        of_string = {k: gesture[k] for k in ("open", "pick") if k in gesture}
        gestures.append(gesture)
        e = event({**n, "id": s.name}, shape, seed, s.until - s.at + (TAIL_S if s.damp else 0), s.at, note=n["id"],
                  **of_string, **({"cut": s.ended} if s.ended not in ("rang out", "damped", "over") else {}))
        e |= {"frequency": s.frequency(player.hz(s)), "gain": s.gain(player.loud(s, lambda n: loud(n, n["gain"])))}
        if bright := s.brightness(0.5 if ("melody", n["voice"]) in samples.VOICES else shape["bright"]):  # (0.5: as it was recorded)
            e["brightness"] = bright
        if gesture["vibrato"]:  # (one that is not left for another note goes on to the end)
            e["vibrato"] = [{k: round(v[k] - s.at if k in ("from", "until") else v[k], 6) for k in ("depth", "rate", "from", "over", "until")
                             if k != "until" or v[k] < s.until} for v in gesture["vibrato"]]
        if len(s.notes) > 1:
            e["notes"] = [x["id"] for x in s.notes]
        if len(curves.values(e)) - 4 > curves.MOST:
            raise Invalid(f"what comes of {s.name} changes too often for one single note: its curves can have {curves.MOST // 2} points")
        events.append(e)
    return gestures, events
