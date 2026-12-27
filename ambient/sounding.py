"""How a performance's notes are sounded: when each starts and how long it lasts, on which string, and the single notes
(web/notes.js) that make its sound.

The same notes always come out the same, and every edit of a performance (ambient/perform.py) is sounded anew as a whole.
What one note does to another here is physics, and it is all that the players are not asked about:

- The dobro has six strings, and a string holds one note: it rings until the string is picked again, or for RING_S. A slide,
  a hammer-on or a pull-off goes on from what its string holds, if that still sounds and is in reach; else it is picked.
- A voice that holds its notes plays a line one note at a time, and so does the bass: a note gives way to the next.
- Everything else rings for as long as it does.

A note says how its written length becomes a time (`sounds`): `share` of it, at least `least` seconds, and `tail` seconds more;
`swell`, a chord's: held as long as the chord, rising and falling with it; `ring`, on a string; `alone`, one at a time.
"""

import zlib

from .conductor import GRACE_S, SWUNG, clamp
from .strings import Hand
from .timing import LATE, LOUD, PLACED, Places, Time

EPS = 1e-6
DAMP_S = 0.04  # a string's note dies away in this time under the hand, or under the next pick
NEXT_S = 0.02  # as soon after an attack its player can make the next, when timing leaves them no more


def swung(c: dict, swing: float, beat: float) -> float:
    """How late the swing makes a note that begins at a beat, in beats."""
    per = 2 if c["in_two"] else 4
    return SWUNG[c["metre"]][int((beat + EPS) % 1 * per)] * swing / 3 / per


def sound(c: dict, shape: dict, seed: str, notes: list[dict], strings: tuple[int, ...] | None, time: Time, spec: dict) -> tuple[list, list, list]:
    """The notes, each with when it starts; what the strings do; and the single notes. `shape`: the state's. `strings`: the
    open notes of the instrument that plays the melody, the highest first, if it is played by string. `time`, `spec`: what lies on
    the beats, and what was asked for (ambient/timing.py)."""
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
    out.sort(key=lambda n: (n["start"], n["part"], n["id"]))
    played = [n for n in out if not n.get("missed")]
    after, single, picks = one_at_a_time(played), {}, []
    for n in played:
        if "ring" not in n["sounds"]:
            single[n["id"]] = event(n, shape, seed, **held(n, after.get(n["id"]), time))
    if strings:
        picks = on_strings([n for n in played if "ring" in n["sounds"]], Hand(strings), time, shape, seed, single)
    events = []
    for n in played:
        if n.get("how") == "slide-in" and n["start"] >= GRACE_S:  # just before it, from as far below as it says
            events.append(event({**n, "id": n["id"] + ":grace", "frequency": n["frequency"] * 2 ** (-n["bend"] / 12)}, shape, seed,
                                start=n["start"] - GRACE_S, duration=GRACE_S * 1.2, gain=0.6 * n["gain"], note=n["id"]))
        events.append(single[n["id"]])
    events.sort(key=lambda e: e["start"])
    return out, picks, events


def in_turn(notes: list[dict]) -> None:
    """Nobody plays before the beginning, or an attack before the one that comes before it: it has to wait."""
    attacks: dict[tuple, list[dict]] = {}
    for n in notes:
        if not n.get("missed"):
            attacks.setdefault((n["part"], n["beat"]), []).append(n)
    before = None, 0.0, False
    for part, beat in sorted(attacks):
        group = attacks[part, beat]
        at, free = min(n["start"] for n in group), any(k not in ("swing", "strum", "spread") for n in group for k in n["timing"])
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
    out = length(n, time.lasts(n["beat"], beats, n["part"]))
    if after:
        swing = after["timing"].get("swing", 0) - n["timing"].get("swing", 0)
        meant, comes = time.lasts(n["beat"], after["beat"] - n["beat"]) + swing, after["start"] - n["start"]
        if comes < meant - 1e-4 and (lasts := comes + max(0.0, out["duration"] - meant)) < out["duration"]:
            return out | {"duration": lasts, "cut": after["id"]}
    return out | cut


def length(n: dict, held: float) -> dict:
    """How long a note lasts that is held for so many seconds, and how it swells and dies away."""
    how = n["sounds"]
    if "swell" in how:  # a chord's
        release = clamp(0.5 * held, 0.3, 10)
        return {"duration": held + release, "attack": clamp(0.35 * held * how["swell"], 0.03, 7), "release": release}
    out = {"duration": max(how.get("least", 0), how.get("share", 0) * held) + how.get("tail", 0)}
    return out | {k: how[k] for k in ("attack", "release") if k in how}


def event(n: dict, shape: dict, seed: str, duration: float, start: float | None = None, gain: float | None = None, note=None, **more) -> dict:
    """A single note, as web/notes.js takes it, and whose it is."""
    gain = n["gain"] if gain is None else gain
    if "dynamics" in n:
        gain = min(100, gain * 10 ** (sum(n["dynamics"].values()) / 20))
    return {
        "id": n["id"], "note": note or n["id"], "part": n["part"], "voice": n["voice"],
        **({"frequency": round(n["frequency"], 6)} if n.get("frequency") else {}), "start": round(n["start"] if start is None else start, 6),
        "duration": round(max(0.01, duration), 6), "gain": round(gain, 6), "pan": 0,
        **{k: round(x, 6) if isinstance(x, float) else x for k, x in more.items()},
        "brightness": shape["bright"], "motion": shape["motion"], "seed": 1 + zlib.crc32(f"{seed} {n['id']}".encode()) % 10 ** 9}


def on_strings(notes: list[dict], hand: Hand, time: Time, shape: dict, seed: str, single: dict) -> list[dict]:
    """The notes played by string, in order: each gets its string and its fret (if it has none yet) and its single note.
    Returns what each pick sounds: its string, the notes that come of it, until when, and what ended it."""
    picks, held = [], {}  # string -> the pick that it holds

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
        rings = min(n["sounds"]["ring"], time.lasts(n["beat"], n["beats"], n["part"])) if "damped" in n["sounds"] else n["sounds"]["ring"]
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
