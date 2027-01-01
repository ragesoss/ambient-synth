"""The room: the settings, playing or not, the changes so far, and the sleep timer.

The page's requests change it (ambient/app.py). While it plays, the page says the time several times a second, and
tick() keeps the notes coming. Stopping fades (STOP_FADE_S from the Stop button, FADE_S from the sleep timer), then
stops the engine.
"""

import copy
import random
import time
from collections import deque
from dataclasses import replace
from itertools import count

from . import arrangement, evolution_timing, evolve, explain, genres, link, metres, musicxml, tunes
from .conductor import Conductor, bpm
from .music import FAMILIES, default_tones, slots_of
from .presets import ASPECTS
from .state import DEFAULT, MOODS, apply_values, family_of, get_path, merge, set_path, surprise, whole

FADE_S = 10.0  # Play fades in, the sleep timer fades out
TUNE_FADE_S = 0.5  # a tune is heard from its first note
STOP_FADE_S = 0.3  # the Stop button: at once, without a click
NOT_KEPT = "not kept"


class Room:
    def __init__(self, engine, state: dict | None = None, saved: dict | None = None, tuning: str | None = NOT_KEPT):
        """`state`, `saved`, `tuning`: the settings, the presets of your own and the tuning that you chose, from the last visit, as
        this room left them."""
        self.engine = engine
        self.state = _checked(state)
        if tuning == NOT_KEPT:  # by an earlier version. A genre's band was in equal temperament there, whatever its scale said
            if self._chosen() == "just":
                self.state = merge(self.state, {"family": "equal"})
            tuning = self._chosen()
        self.tuning = tuning if tuning in FAMILIES else None  # chosen by hand, and kept from preset to preset; None: each has its own
        self.version = 0
        self.playing = False
        self.release_at: float | None = None  # monotonic: when a fade out ends
        self.sleep_at: float | None = None
        self.error: str | None = None
        self.rng = random.Random()
        self.next_evolve: float | None = None  # monotonic
        self.history: deque = deque(maxlen=40)  # changes, yours and evolution's: {id, at, by, what, items, before, pos}
        self.history_id = 0
        self.evolve_period: float | None = None  # seconds between this change and the next
        self.saved = _checked_saved(saved)  # your own presets: name -> {parts, values}
        self._link: tuple = (None, 0, None)  # of which state, with how many scores of your own, and what it is
        self.conductor = Conductor(engine, self.rng)
        self.performance = arrangement.Playback(self.conductor)
        self.performance.apply(self.state)

    # Requests

    def sounding(self):
        c = self.conductor
        state = c.state if self.playing and self.performance.form else self.state
        if self.playing and c.tempo_queue:
            state = {**state, "shape": {**state["shape"], "tempo": c.heard_tempo()}}
        return state

    def status(self) -> dict:
        now = time.monotonic()
        state = self.sounding()
        timing = evolution_timing.musical(state)
        left, period = None, None
        if self.playing:
            if timing:
                left, period = timing.countdown(self.conductor)
            elif self.next_evolve is not None:
                left, period = max(0, self.next_evolve - now), self.evolve_period
        return {
            "state": state,
            "arrangement": self.performance.form.status() if self.performance.form else None,
            "playing": self.playing,
            "fading": not self.playing and self.release_at is not None,
            "sleep_s": None if self.sleep_at is None else max(0, round(self.sleep_at - now)),
            "version": self.version,
            "edition": self.conductor.edition,
            "error": self.error or self.engine.error or (self.conductor.error and f"conductor: {self.conductor.error}"),
            "evolving": {
                "next_bar": self.playing and self.conductor.next_bar,
                "next_s": None if left is None else round(left),
                "period": None if period is None else round(period, 1),
                "speeds": timing.labels if timing else None,
                "speed": timing.index if timing else None,
                "history": [{"id": h["id"], "what": h["what"], "items": h["items"], "by": h["by"],
                             "ago": round(now - h["at"])}
                            for h in list(self.history)[-10:]][::-1],
                "trail": [h["pos"] for h in list(self.history)[-24:]],
            },
            "own": [{"id": name, "beats": metres.by_genre(tunes.TUNES[name]), "eighths": metres.in_eighths(tunes.TUNES[name]), "in": {"": name, **{g: f"{name}, {g}" for g in genres.GENRES}}, **t["says"]} for name, t in tunes.OWN.items()],
            "link": self.link(),
            "saved": [{"name": k, "parts": v["parts"]} for k, v in self.saved.items()],
            "explain": explain.describe(state, self.conductor if self.engine.running else None,
                                        self.engine.time()),
        }

    def events(self, since: int) -> dict:
        """What has been scheduled since `since`, and the score time being
        heard now, so the page can draw each event as it sounds."""
        audible = self.engine.time() - self.engine.latency() if self.engine.running else None
        evs = [e for e in self.conductor.events if e["seq"] > since] if self.engine.running else []
        return {"audible": audible, "seq": self.conductor.seq, "events": evs}

    def change(self, change: dict) -> dict:
        new = merge(self.state, change)
        before = self.state
        if self.playing and self.conductor.tempo_queue and "tempo" not in change.get("shape", {}):
            # Hold the heard tempo if the listener switches Evolve off or
            # locks it partway through. Keep that gesture a single Undo.
            if not new["evolve"]["rate"] or "shape.tempo" in new["locks"]:
                held = self.conductor.heard_tempo()
                new["shape"]["tempo"] = held
                before = {**before, "shape": {**before["shape"], "tempo": held}}
        if self.playing and self.performance.form and "locks" in change:
            # Locking a voice or pattern on the Wheel chooses the one on
            # stage, even when the band is between two arrangements.
            for path in set(new["locks"]) - set(self.state["locks"]):
                if path.startswith(("beat.", "layers.", "shape.")) and get_path(new, path) == get_path(self.state, path):
                    set_path(new, path, get_path(self.sounding(), path))
        self._record(before, new, "you")
        self._set(new)
        if "family" in change:
            self.tuning = self._chosen()
        return self.status()

    def preset(self, name: str, aspects: list[str] | None = None, saved: bool = False, keep_line: bool = False) -> dict:
        """A preset (or one of yours, `saved`), all of it or only some
        aspects of it (the key, harmony, melody, beat, sound): the rest of
        the settings, and anything locked, stay as they are. KeyError if
        there is no such preset."""
        aspects = self._aspects(aspects)
        if saved:
            values = {p: v for p, v in self.saved[name]["values"].items() if p in self._paths(aspects)}
        else:
            source = whole(name)
            values = {p: get_path(source, p) for p in self._paths(aspects)}
            if "tones" in values and self.tuning not in (None, family_of(values["tones"])):  # the tuning that you chose stays
                values["tones"] = default_tones(slots_of(values["tones"]), self.tuning)
        if keep_line and "melody.line" in values and values.get("melody.style") == "Tune":
            # A single undo restores the previous tune and its edits together.
            values["melody.line"] = True
        new = apply_values(self.state, values)
        self._record(self.state, new, "you", f"{'Yours' if saved else 'Preset'}: {name}{self._which(aspects)}")
        self._set(new)
        return self.status()

    def link(self) -> dict | None:
        """A link to what is set (ambient/link.py), for the page's address."""
        if self._link[0] is not self.state or self._link[1] != len(tunes.OWN):
            self._link = self.state, len(tunes.OWN), link.of(self.state)
        return self._link[2]

    def follow(self, name: str | None, settings: dict) -> dict:
        """What a link is to. As with a preset, what is locked stays as it is, and so does the tuning that you chose, if the link
        does not say. The answer says how many of its settings are not known here (`lost`)."""
        if not isinstance(settings, dict):
            raise ValueError("settings must be an object")
        its, lost = link.read(name, settings, self.state)
        values = {p: get_path(its, p) for p in (*self._paths(list(ASPECTS)), "adaptive", *(("evolve",) if "evolve" in settings else ()))}
        if self.tuning not in (None, family_of(values["tones"])) and "tuning" not in settings and values["tones"] == link.read(name, {})[0]["tones"]:
            values["tones"] = default_tones(slots_of(values["tones"]), self.tuning)
        new = apply_values(self.state, values)
        self._record(self.state, new, "you", f"Link: {name or 'settings'}")
        self._set(new)
        return {**self.status(), "lost": lost}

    def save(self, name: str) -> dict:
        """The whole sound now (its key and every part) as a preset of your own."""
        paths = self._paths(list(ASPECTS))
        self.saved[name] = {"parts": list(ASPECTS),
                            "values": {p: copy.deepcopy(get_path(self.state, p)) for p in paths}}
        self.version += 1
        return self.status()

    def delete_saved(self, name: str) -> dict:
        self.saved.pop(name, None)
        self.version += 1
        return self.status()

    def bring(self, data: bytes, file: str = "", part: int | None = None, instead: str | None = None) -> dict:
        """A score of somebody's own (MusicXML) as a tune among the others. `part`: who has the melody in it. `instead`: the tune of theirs
        that this one takes the place of. The answer says what it is called here."""
        it = musicxml.read(data, file, part)
        if instead in tunes.OWN:
            self._forget(instead)
        same = lambda name: name in tunes.OWN and [n[:3] for n in tunes.OWN[name]["notes"]] == [[n.t, n.dur, n.midi] for n in it.tune.melody.notes]
        taken = lambda name: name.lower() in {n.lower() for n in (*MOODS, *tunes.TUNES, *tunes.ARRANGED)} or any(name.endswith(f", {g}") for g in genres.GENRES) or any(name.endswith(f" in {w}") for w in metres.WORDS.values())
        name = next(n for n in (it.tune.name if i == 1 else f"{it.tune.name} {i}" for i in count(1)) if same(n) or not taken(n))
        tunes.bring(replace(it.tune, name=name), {**it.says, "parts": it.parts, "part": it.part})
        self.version += 1
        return {**self.status(), "brought": name}

    def forget(self, name: str) -> dict:
        """A tune of somebody's own is taken away. If it plays, its chords go on without it."""
        self._forget(name)
        self._set(self.state)
        return self.status()

    def _forget(self, name):
        """No saved or undoable edits from an old import may reappear on its replacement."""
        def belongs(line):
            return line and (t := tunes.named(line["source"])) and t.of == name

        if belongs(self.state["melody"]["line"]):
            self.state = merge(self.state, {"melody": {"line": None}})
        for entry in self.history:
            if belongs(entry["before"]["melody"]["line"]):
                entry["before"] = merge(entry["before"], {"melody": {"line": None}})
        for saved in self.saved.values():
            if belongs(saved["values"].get("melody.line")):
                saved["values"]["melody.line"] = None
        tunes.forget(name)

    def surprise(self, aspects: list[str] | None = None) -> dict:
        """Something new for these aspects (all: everything), the rest kept."""
        aspects = self._aspects(aspects)
        fresh = surprise(self.state, self.rng, self.tuning)
        new = apply_values(self.state, {p: get_path(fresh, p) for p in self._paths(aspects)})
        self._record(self.state, new, "you", f"Surprise me{self._which(aspects)}")
        self._set(new)
        return self.status()

    @staticmethod
    def _aspects(aspects: list[str] | None) -> list[str]:
        if aspects is None:
            return list(ASPECTS)
        bad = [a for a in aspects if a not in ASPECTS]
        if bad or not aspects:
            raise ValueError(f"aspects are some of {', '.join(ASPECTS)}")
        return [a for a in ASPECTS if a in aspects]

    @staticmethod
    def _paths(aspects: list[str]) -> list[str]:
        return [p for a in aspects for p in ASPECTS[a][1]]

    @staticmethod
    def _which(aspects: list[str]) -> str:
        return "" if len(aspects) == len(ASPECTS) else " (" + ", ".join(ASPECTS[a][0].lower() for a in aspects) + ")"

    def evolve_now(self) -> dict:
        """One evolution step now, whatever the rate."""
        self._evolve()
        return self.status()

    def edit_melody(self, reset=False):
        from . import variation
        before = self.state
        new, text = variation.change(before, self.rng, before["evolve"]["size"], reset=reset)
        if new is None:
            raise ValueError(text)
        if before != new:
            self._record(before, new, "you", items=[(variation.LOCK, text)])
            self._set(new)
        return self.status()

    def undo(self) -> dict:
        """Back to before the last change, yours or evolution's (locks and
        evolution settings stay)."""
        if self.history:
            h = self.history.pop()
            s = copy.deepcopy(h["before"])
            s["locks"], s["evolve"] = list(self.state["locks"]), dict(self.state["evolve"])
            retuned = family_of(s["tones"]) != family_of(self.state["tones"])
            self._set(s)
            if retuned:
                self.tuning = self._chosen()
        return self.status()

    def play(self) -> dict:
        self.error = None
        if not self.engine.running:
            self.engine.start()
            self.conductor.reset()
            self.performance.apply(self.state, restart=True)
        self.engine.set("fade_s", TUNE_FADE_S if tunes.playing(self.state) else FADE_S)
        self.engine.set("fade", 1.0)
        self.playing, self.release_at = True, None
        self.version += 1
        return self.status()

    def stop(self, fade_s: float = FADE_S) -> dict:
        if not fade_s:
            # A stopped audio clock cannot play out a fade or a tail.
            self.playing = False
            self._release()
        elif self.playing or self.release_at:
            self.engine.set("fade_s", fade_s)
            self.engine.set("fade", 0.0)
            self.playing = False
            # the fade is on the output, so silence comes when it ends
            end = time.monotonic() + fade_s + 0.5
            self.release_at = min(self.release_at or end, end)
        self.sleep_at = None
        self.version += 1
        return self.status()

    def sleep(self, minutes: float) -> dict:
        self.sleep_at = time.monotonic() + minutes * 60 if minutes > 0 else None
        self.version += 1
        return self.status()

    # Inside

    def _chosen(self) -> str | None:
        """The tuning of what there is, if its chords do not come in it by themselves (a genre's come in equal temperament, the rest in
        just intonation): then somebody chose it."""
        now, tune = family_of(self.state["tones"]), tunes.playing(self.state)
        return now if now != ("equal" if tune and tune.genre else "just") else None

    def _set(self, state: dict) -> None:
        old, rate = self.state["evolve"]["rate"], state["evolve"]["rate"]
        if state["evolve"]["form"] != self.state["evolve"]["form"]:
            self.next_evolve = self.evolve_period = None
        elif rate != old:
            if not rate or not old:
                self.next_evolve = self.evolve_period = None
            elif self.next_evolve is not None:
                # Keep the fraction of the current interval already heard,
                # including its random timing. The next step still lands on a bar.
                now = time.monotonic()
                ratio = evolve.interval_s(rate) / evolve.interval_s(old)
                self.next_evolve = now + max(0, self.next_evolve - now) * ratio
                self.evolve_period *= ratio
        self.state = state
        self.performance.apply(state)
        self.version += 1

    def _evolve(self, boundary=None) -> None:
        before = self.state
        ev = before["evolve"]
        new, items = evolve.step_detailed(before, self.rng, ev["size"], evolve.changes_at_once(ev.get("count", 0.0)),
                                          ev.get("target"), ev.get("pull", 0.5),
                                          boundary=boundary or evolution_timing.Boundary.TOP,
                                          changing_tempo=boundary is not None and self.conductor.changing_tempo())
        if new is not None:
            if boundary is not None and before["shape"]["tempo"] != new["shape"]["tempo"]:
                # Keep the destination in history and links. The conductor
                # takes the band there over the incoming section or pass.
                self.conductor.move_tempo(new["shape"]["tempo"])
            self._record(before, new, "evolution", items=items)
            self._set(new)

    def _record(self, before: dict, new: dict, by: str, what: str | None = None, items=None) -> None:
        """Into the history (the strip, the list, Undo): what changed, and who
        changed it. A slider dragged by hand is one change, not dozens: a
        change to the same settings within a few seconds joins the last."""
        now = time.monotonic()
        last = self.history[-1] if self.history else None
        hid = None
        if items is None:
            items = evolve.diff(before, new)
            if not items:
                return
            if (by == "you" and what is None and last and last["by"] == "you" and last["what_given"] is None
                    and now - last["at"] < 4 and {p for p, _ in items} == {i["path"] for i in last["items"]}):
                items = evolve.diff(last["before"], new)
                before, hid = last["before"], last["id"]  # the same change, still going
                self.history.pop()
                if not items:
                    return
        if hid is None:
            self.history_id += 1
            hid = self.history_id
        # Show musicians BPM in the player. The composition API keeps its
        # original, reproducible descriptions of slider positions.
        tempo = f"Tempo {bpm(before['shape']['tempo']):.0f} → {bpm(new['shape']['tempo']):.0f} BPM"
        items = [(path, tempo if path == "shape.tempo" else text) for path, text in items]
        self.history.append({"id": hid, "at": now, "before": before, "by": by, "what_given": what,
                             "what": what or "; ".join(text for _, text in items),
                             "items": [{"path": p, "text": text} for p, text in items],
                             "pos": evolve.position(new)})

    def _evolve_due(self, now: float, downbeat=False) -> None:
        """Check the optional timer. Only the conductor can start a step."""
        rate = self.state["evolve"]["rate"]
        if not self.playing or rate <= 0 or self.state["evolve"]["form"]:
            self.next_evolve = self.evolve_period = None
            return
        if self.next_evolve is not None:
            if not downbeat or now < self.next_evolve:
                return
            self._evolve()
        self.evolve_period = evolve.interval_s(rate) * self.rng.uniform(0.7, 1.3)
        self.next_evolve = now + self.evolve_period

    def _before_bar(self):
        """The last chance to change this bar before any player plans it.
        A tick can span a downbeat without ever stopping on step zero."""
        c = self.conductor
        if not self.playing or not self.state["evolve"]["rate"]:
            return
        try:
            timing = evolution_timing.musical(c.after_bar or c.state)
            texture = c.state["layers"]["texture"]["voice"]
            if timing:
                boundary = timing.boundary(c.bar + 1)
                if boundary is not None:
                    self._evolve(boundary)
            else:
                self._evolve_due(time.monotonic(), downbeat=True)
            if texture != c.state["layers"]["texture"]["voice"]:
                c.sync_texture(c.next_step)
        except Exception as e:
            self.error = f"evolution: {e}"

    def tick(self) -> None:
        """What is due: the next notes, a change by itself, the end of a fade or of the sleep timer."""
        now = time.monotonic()
        if self.sleep_at is not None and now >= self.sleep_at:
            self.stop()
        self._evolve_due(now)
        if self.engine.running:
            try:
                self.conductor.tick(self._before_bar)
            except Exception as e:  # keep playing what is scheduled
                self.error = f"conductor: {e}"
        if self.release_at is not None and now >= self.release_at:
            self._release()
            self.version += 1

    def _release(self) -> None:
        self.conductor.silence_texture()
        self.engine.stop()
        self.release_at = None


def _checked(state: dict | None) -> dict:
    """Settings from the last visit, or the first ones if they no longer fit."""
    try:
        return merge(DEFAULT, state or {})
    except Exception:
        return merge(DEFAULT, {})


def _checked_saved(saved: dict | None) -> dict:
    """Presets of your own from the last visit, each checked against today's settings: one that no longer fits is
    dropped."""
    out = {}
    for name, p in (saved if isinstance(saved, dict) else {}).items():
        try:
            new = merge(DEFAULT, apply_values(dict(DEFAULT, locks=[]), p["values"]))
            out[name] = {"parts": list(ASPECTS), "values": {k: get_path(new, k) for k in p["values"]}}
        except Exception:
            pass
    return out
