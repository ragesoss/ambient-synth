"""The page's requests, answered in the page: what a web service would say, as calls (web/worker.js).

Each call says the time first: the score's seconds, and how far they run ahead of what is heard. The browser sends
both as decimal strings to avoid passing floats across the language boundary. Each answer is JSON,
with whichever of these there are:

- status, data: a request's answer (400 and up: data's `detail` says what was wrong).
- batch: what to pass to Csound (ambient/engine.py).
- score: the conductor's position after scheduling, independent of the picture's event reader.
- wanted: recordings to fetch, {name: where its sound goes} (ambient/samples.py). `arrived` says one is in.
- keep: the settings and your own presets, to be given back at the next visit.

    python3 -m ambient.app > baked.json     what the page shows before Python has loaded (tools/build)
"""

import base64
import json
from urllib.parse import parse_qs, unquote, urlsplit

from . import compose, dance, evolution_timing, evolve, explain, genres, harmony, metres, music, samples, tunes
from .engine import Engine
from .presets import ASPECTS, BANDS, CREDITS, FIRST, WHOLE
from .room import NOT_KEPT, STOP_FADE_S, Room
from .state import MOODS, Invalid, whole


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


def options() -> dict:
    """Everything the page builds itself from: the controls, and the presets, calm to energetic, each with where it
    sits on the compass, which tune it plays, in which genre if not as it was written, and who made that; and the genres and the metres."""
    o, plays = explain.options(), {k: tunes.playing(m) for k, m in MOODS.items()}
    o["techno"] = [s.NAME for s in dance.STYLES]
    o["evolveRates"] = evolution_timing.RATES
    o["genres"] = [{"id": b.NAME, "name": b.NAME[0].upper() + b.NAME[1:], "about": genres.GENRES[b.NAME].about, "metres": genres.GENRES[b.NAME].metres} for b in BANDS]
    o["metres"] = [{"id": m, "word": word, "name": f"{m}/4", "about": harmony.METRES[m]} for m, word in metres.WORDS.items()]  # a tune can be in any of them
    o["tunes"] = sorted(({"id": t, "beats": metres.by_genre(tunes.TUNES[t]), "eighths": metres.in_eighths(tunes.TUNES[t]), "in": {p.genre or "": k for k, p in plays.items() if p and p.of == t}} for t in tunes.TUNES if t not in tunes.OWN),
                        key=lambda t: t["id"] != FIRST)  # what each is called in each genre ("": as it was written)
    o["presets"] = sorted(({"id": k, "about": WHOLE[k][0], "pos": evolve.position(m), "tune": plays[k] and plays[k].of,
                            "genre": plays[k] and plays[k].genre, "credit": CREDITS.get(k),
                            "summary": f"{music.pretty(m['key'])} {music.describe_scale(m['key'], m['tones'])['name']}"
                                       + ("" if m["harmony"]["style"] == "Wander" else " · " + explain.progression_name(m))}
                           for k, m in MOODS.items()), key=lambda p: p["pos"][0])
    o["aspects"] = [{"id": k, "name": n} for k, (n, _) in ASPECTS.items()]
    return o


class App:
    def __init__(self, kept: str | None = None):
        """`kept`: what the last visit was given to keep."""
        try:
            last = json.loads(kept or "{}")
            last = last if isinstance(last, dict) else {}
        except ValueError:
            last = {}
        for kept_tune in last.get("tunes") or []:  # before the room, whose settings may play one
            try:
                tunes.bring_back(kept_tune)
            except Exception:  # not as this version keeps them
                continue
        self.engine = Engine()
        self.room = Room(self.engine, last.get("state"), last.get("saved"), last.get("tuning", NOT_KEPT))
        self.version = self.room.version  # as last kept
        self.asked: set[str] = set()  # recordings the page has been asked for

    # From the page

    def request(self, now: float | str, latency: float | str, method: str, path: str, body: str | None = None) -> str:
        self.engine.clock(now, latency)
        try:
            out = {"status": 200, "data": self._answer(method, path, json.loads(body) if body else {})}
        except Refused as e:
            out = {"status": e.status, "data": {"detail": str(e)}}
        except (Invalid, ValueError) as e:
            out = {"status": 400, "data": {"detail": str(e)}}
        return self._reply(out)

    def tick(self, now: float | str, latency: float | str) -> str:
        self.engine.clock(now, latency)
        return self._reply({})

    def arrived(self, now: float | str, latency: float | str, name: str) -> str:
        """A recording is in Csound's tables: its voices play it from their next note."""
        self.engine.clock(now, latency)
        samples.LOADED.add(name)
        self.room.performance.apply(self.room.state)
        return self._reply({})

    def fresh_audio(self, now: float | str, latency: float | str) -> str:
        """Same room, new Csound instance. Its recording tables are empty."""
        if self.engine.running:
            raise RuntimeError("cannot replace the sound during a performance")
        self.engine.clock(now, latency)
        samples.LOADED.clear()
        self.asked.clear()
        return self._reply({})

    # Inside

    def _reply(self, out: dict) -> str:
        self.room.tick()
        if self.room.playing:
            c = self.room.conductor
            out["score"] = {"seq": c.seq, "now": self.engine.time(), "next": c.next_step,
                            "bar": c.bar, "step": c.step, "rejected": self.engine.rejected}
        batch = self.engine.take()
        if batch:
            out["batch"] = batch
        state = self.room.sounding()
        wanted = [n for n in samples.wanted(state["layers"], genres.besides(state)) if n not in self.asked]
        if wanted:
            self.asked.update(wanted)
            out["wanted"] = {n: samples.parts(n) for n in wanted}
        if self.room.version != self.version:
            self.version = self.room.version
            out["keep"] = {"state": self.room.state, "saved": self.room.saved, "tuning": self.room.tuning, "tunes": list(tunes.OWN.values())}
        return json.dumps(out, ensure_ascii=False)

    def _answer(self, method: str, path: str, body: dict) -> dict:
        room, url = self.room, urlsplit(path)
        parts = [unquote(p) for p in url.path.strip("/").split("/")][1:]  # without "api"
        match (method, *parts):
            case ("GET", "options"):
                return options()
            case ("GET", "status"):
                return room.status()
            case ("GET", "melody"):
                state = room.sounding()
                m = state["melody"]
                current = compose.tune(state) if m["style"] == "Tune" else None
                if not current:
                    return None
                generation = m["line"]["generation"] if m["line"] else 0
                original = None
                if generation:
                    source = tunes.reading(tunes.named(m["line"]["source"]), state["harmony"]["loop"])
                    original = compose._written(state, source, source.melody)
                    # Fit both lines by the same amount. A single new low note
                    # can move the whole performance up an octave.
                    shift = current["notes"][0]["midi"] - tunes.playing(state).melody.notes[0].midi
                    for note in original["notes"]:
                        note["midi"] += shift
                return {"current": current, "original": original, "generation": generation}
            case ("GET", "events"):  # notes and drum hits as scheduled, with the score time being heard
                return room.events(int(parse_qs(url.query).get("since", ["0"])[0]))
            case ("PATCH", "state"):
                return room.change(body)
            case ("POST", "arrangement"):
                form = room.performance.form
                if not form:
                    raise Invalid("Choose a varying arrangement first.")
                if "next" in body:
                    form.cue(body["next"])
                elif type(body.get("held")) is bool:
                    form.held = body["held"]
                else:
                    raise Invalid("Choose a style or hold the current arrangement.")
                return room.status()
            case ("POST", "preset", name):  # all of it, or only these aspects (key, harmony, melody, beat, sound)
                if whole(name) is None:
                    raise Refused(404, f"no preset {name!r}")
                return room.preset(name, body.get("aspects"), keep_line=body.get("keepLine") is True)
            case ("POST", "link"):  # what somebody's link is to (ambient/link.py): {preset: a name or null, settings}
                name = body.get("preset")
                if name is not None and (not isinstance(name, str) or whole(name) is None):
                    raise Refused(404, f"no preset {name!r}")
                return room.follow(name, body.get("settings") or {})
            case ("POST", "saved"):
                name = str(body.get("name", "")).strip()[:40]
                if not name:
                    raise Refused(400, "a name")
                return room.save(name)
            case ("POST", "saved", name):  # one of yours
                if name not in room.saved:
                    raise Refused(404, f"no preset of yours called {name!r}")
                return room.preset(name, body.get("aspects"), saved=True)
            case ("DELETE", "saved", name):
                return room.delete_saved(name)
            case ("POST", "tunes"):  # a score of somebody's own (ambient/musicxml.py): {file, data: its bytes in base64, part, instead}
                try:
                    data = base64.b64decode(body.get("data") or "", validate=True)
                except (ValueError, TypeError):
                    raise Refused(400, "a file, in base64") from None
                return room.bring(data, str(body.get("file") or ""), body.get("part"), body.get("instead"))
            case ("DELETE", "tunes", name):
                if name not in tunes.OWN:
                    raise Refused(404, f"no tune of yours called {name!r}")
                return room.forget(name)
            case ("POST", "surprise"):
                return room.surprise(body.get("aspects"))
            case ("POST", "evolve", "now"):
                return room.evolve_now()
            case ("POST", "evolve", "melody"):
                return room.edit_melody()
            case ("POST", "evolve", "reset"):
                return room.edit_melody(reset=True)
            case ("POST", "evolve", "undo"):
                return room.undo()
            case ("POST", "play"):
                return room.play()
            case ("POST", "realign"):
                # Another request might already have advanced the music, or
                # the listener might have stopped it while this was in flight.
                if room.playing and self.engine.running and body.get("seq") == room.conductor.seq:
                    room.conductor.realign(self.engine.time())
                return room.status()
            case ("POST", "stop"):
                return room.stop(0 if body.get("stalled") else STOP_FADE_S)
            case ("POST", "sleep"):
                minutes = body.get("minutes")
                if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or not 0 <= minutes <= 240:
                    raise Refused(400, "minutes must be 0-240")
                return room.sleep(minutes)
        raise Refused(404, f"no {method} {url.path}")


if __name__ == "__main__":
    print(json.dumps({"options": options(), "status": App().room.status()}, ensure_ascii=False))
