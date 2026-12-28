"""The page's requests, answered in the page: what a web service would say, as calls (web/worker.js).

Each call says the time first: the score's seconds, and how far they run ahead of what is heard. Each answer is JSON,
with whichever of these there are:

- status, data: a request's answer (400 and up: data's `detail` says what was wrong).
- batch: what to pass to Csound (ambient/engine.py).
- wanted: recordings to fetch, {name: where its sound goes} (ambient/samples.py). `arrived` says one is in.
- keep: the settings and your own presets, to be given back at the next visit.

    python3 -m ambient.app > baked.json     what the page shows before Python has loaded (tools/build)
"""

import json
from urllib.parse import parse_qs, unquote, urlsplit

from . import evolve, explain, genres, music, samples, tunes
from .engine import Engine
from .presets import ASPECTS, BANDS, CREDITS, WHOLE
from .room import NOT_KEPT, STOP_FADE_S, Room
from .state import MOODS, Invalid


class Refused(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status = status


def options() -> dict:
    """Everything the page builds itself from: the controls, and the presets, calm to energetic, each with where it
    sits on the compass, which tune it plays, in which genre if not as it was written, and who made that; and the genres."""
    o, plays = explain.options(), {k: tunes.playing(m) for k, m in MOODS.items()}
    o["genres"] = [{"id": b.NAME, "name": b.NAME.capitalize(), "about": genres.GENRES[b.NAME].about} for b in BANDS]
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
        self.engine = Engine()
        self.room = Room(self.engine, last.get("state"), last.get("saved"), last.get("tuning", NOT_KEPT))
        self.version = self.room.version  # as last kept
        self.asked: set[str] = set()  # recordings the page has been asked for

    # From the page

    def request(self, now: float, latency: float, method: str, path: str, body: str | None = None) -> str:
        self.engine.clock(now, latency)
        try:
            out = {"status": 200, "data": self._answer(method, path, json.loads(body) if body else {})}
        except Refused as e:
            out = {"status": e.status, "data": {"detail": str(e)}}
        except (Invalid, ValueError) as e:
            out = {"status": 400, "data": {"detail": str(e)}}
        return self._reply(out)

    def tick(self, now: float, latency: float) -> str:
        self.engine.clock(now, latency)
        return self._reply({})

    def arrived(self, now: float, latency: float, name: str) -> str:
        """A recording is in Csound's tables: its voices play it from their next note."""
        self.engine.clock(now, latency)
        samples.LOADED.add(name)
        self.room.conductor.apply(self.room.state)
        return self._reply({})

    # Inside

    def _reply(self, out: dict) -> str:
        self.room.tick()
        batch = self.engine.take()
        if batch:
            out["batch"] = batch
        wanted = [n for n in samples.wanted(self.room.state["layers"]) if n not in self.asked]
        if wanted:
            self.asked.update(wanted)
            out["wanted"] = {n: samples.parts(n) for n in wanted}
        if self.room.version != self.version:
            self.version = self.room.version
            out["keep"] = {"state": self.room.state, "saved": self.room.saved, "tuning": self.room.tuning}
        return json.dumps(out, ensure_ascii=False)

    def _answer(self, method: str, path: str, body: dict) -> dict:
        room, url = self.room, urlsplit(path)
        parts = [unquote(p) for p in url.path.strip("/").split("/")][1:]  # without "api"
        match (method, *parts):
            case ("GET", "options"):
                return options()
            case ("GET", "status"):
                return room.status()
            case ("GET", "events"):  # notes and drum hits as scheduled, with the score time being heard
                return room.events(int(parse_qs(url.query).get("since", ["0"])[0]))
            case ("PATCH", "state"):
                return room.change(body)
            case ("POST", "preset", name):  # all of it, or only these aspects (key, harmony, melody, beat, sound)
                if name not in MOODS:
                    raise Refused(404, f"no preset {name!r}")
                return room.preset(name, body.get("aspects"))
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
            case ("POST", "surprise"):
                return room.surprise(body.get("aspects"))
            case ("POST", "evolve", "now"):
                return room.evolve_now()
            case ("POST", "evolve", "undo"):
                return room.undo()
            case ("POST", "play"):
                return room.play()
            case ("POST", "stop"):
                return room.stop(STOP_FADE_S)
            case ("POST", "sleep"):
                minutes = body.get("minutes")
                if isinstance(minutes, bool) or not isinstance(minutes, (int, float)) or not 0 <= minutes <= 240:
                    raise Refused(400, "minutes must be 0-240")
                return room.sleep(minutes)
        raise Refused(404, f"no {method} {url.path}")


if __name__ == "__main__":
    print(json.dumps({"options": options(), "status": App().room.status()}, ensure_ascii=False))
