"""The page's requests and their answers (ambient/app.py), and what the page is asked to do."""

import json
from urllib.parse import quote

import pytest

from ambient import genres, samples, tunes
from ambient.app import App
from ambient.presets import ASPECTS, IN_GENRES
from ambient.state import MOODS, merge


class Page:
    def __init__(self, kept=None):
        self.app, self.now, self.batches, self.wanted, self.keep = App(kept), 0.0, [], {}, None

    def ask(self, method, path, **body):
        out = json.loads(self.app.request(self.now, 0.05, method, path, json.dumps(body) if body else None))
        return self.took(out)

    def took(self, out):
        self.batches += [out["batch"]] if "batch" in out else []
        self.wanted |= out.get("wanted", {})
        self.keep = out.get("keep", self.keep)
        return out

    def ok(self, method, path, **body):
        out = self.ask(method, path, **body)
        assert out["status"] == 200, out
        return out["data"]

    def listen(self, seconds):
        for _ in range(round(seconds / 0.2)):
            self.now += 0.2
            self.took(json.loads(self.app.tick(self.now, 0.05)))

    def notes(self):
        return [n for b in self.batches for n in b["notes"]]


@pytest.fixture
def page(monkeypatch):
    monkeypatch.setattr(samples, "LOADED", set())
    return Page()


def test_what_the_page_is_built_from(page):
    o = page.ok("GET", "/api/options")
    assert [x["id"] for x in o["families"]] == ["equal", "just"]
    assert [x["pitch"] for x in o["palette"]["2"]] == ["ET", "9/8", "10/9"]
    assert o["layers"]["melody"]["voices"][0]["id"] == "Off" and o["patterns"]["drums"][0]["id"] == "Off"
    assert [a["id"] for a in o["aspects"]] == ["key", "harmony", "melody", "beat", "sound"]
    assert {p["id"] for p in o["presets"] if p["tune"]} == {*tunes.TUNES, *tunes.ARRANGED}
    assert all(p["credit"] for p in o["presets"] if p["tune"])
    assert {t["id"]: set(t["in"]) for t in o["tunes"]} == {t: {"", *genres.GENRES} for t in tunes.TUNES}  # any tune in any genre
    for name in (name for t in o["tunes"] for name in t["in"].values()):
        assert page.ok("POST", f"/api/preset/{quote(name)}")["explain"]["tune"]["name"] == name
    s = page.ok("GET", "/api/status")
    assert s["playing"] is False and s["state"]["key"]


def test_the_page_can_choose_a_tune_and_then_a_genre_for_it(page):
    o = page.ok("GET", "/api/options")
    assert {g["id"]: g["about"] for g in o["genres"]} == {g.name: g.about for g in genres.GENRES.values()} and all(g["name"][0].isupper() for g in o["genres"])
    version = {(p["tune"], p["genre"]): p["id"] for p in o["presets"] if p["tune"]}
    for tune, t in tunes.TUNES.items():
        assert version[tune, None] == tune
        assert {g["id"] for g in o["genres"] if (tune, g["id"]) in version} == (set(genres.GENRES) if t.terms or t.open else set()), tune
    assert len(version) == len(tunes.TUNES) + len(tunes.ARRANGED) and {p["genre"] for p in o["presets"] if not p["tune"]} == {None}


def test_change_play_preset_surprise_stop(page):
    s = page.ok("PATCH", "/api/state", key="A", shape={"bright": 0.9})
    assert s["state"]["key"] == "A" and s["state"]["shape"]["bright"] == 0.9
    assert page.ask("PATCH", "/api/state", scale="grumpy")["status"] == 400
    assert page.ok("POST", "/api/play")["playing"] is True
    assert page.batches[-1]["start"] and page.batches[-1]["notes"]
    vol = s["state"]["volume"]
    m = page.ok("POST", "/api/preset/Deep")
    assert sorted(map(int, m["state"]["tones"])) == [0, 2, 3, 5, 7, 8, 10] and m["state"]["volume"] == vol
    assert m["explain"]["scale"]["name"] == "Natural minor (Aeolian)"
    assert page.ask("POST", "/api/preset/Nope")["status"] == 404
    assert page.ask("GET", "/api/nothing")["status"] == 404
    assert page.ok("POST", "/api/surprise")["version"] > m["version"]
    s = page.ok("POST", "/api/stop")
    assert s["playing"] is False and s["fading"] is True


def test_the_notes_keep_coming_a_little_ahead_of_the_clock(page):
    page.ok("POST", "/api/preset/Techno")
    page.ok("POST", "/api/play")
    page.listen(10)
    at = [n[0] for n in page.notes()]
    assert len(at) > 50 and max(at) > 10 and max(at) < 13


def test_a_future_step_cannot_strand_the_score_or_reset_the_form(page):
    page.ok("POST", "/api/preset/Golden Land o' Dreams, techno")
    page.ok("POST", "/api/play")
    page.listen(12)
    c = page.app.room.conductor
    # An out-of-range step left on the grid, even with a healthy clock.
    c.next_step = 1000
    seq, bar, step = c.seq, c.bar, c.step
    assert c.next_step > 999
    page.batches.clear()
    page.listen(1)
    events = page.ok("GET", f"/api/events?since={seq}")["events"]
    first = next(e for e in events if e["kind"] == "step")
    assert first["k"] == step and first["bar"] == bar + (step == 0)
    assert page.notes() and all(12 <= n[0] < 15 for n in page.notes())
    assert c.next_step < 15 and not page.app.room.error and not c.error


def test_ipad_clock_words_cannot_schedule_notes_or_move_the_grid(page):
    page.ok("POST", "/api/preset/Golden Land o' Dreams, techno")
    page.now = .2
    page.ok("POST", "/api/play")
    page.listen(226)
    engine, c = page.app.engine, page.app.room.conductor
    before = engine.time(), c.next_step, c.seq, engine.latency()
    # The six score readings from the iPad, before subtracting the Play time.
    for word in (1534734980, 1878332364, -2107397287, -469583091, -160345446, 148892199):
        out = json.loads(page.app.tick(word, .05))
        assert (engine.time(), c.next_step, c.seq, engine.latency()) == before
        assert not out.get("batch", {}).get("notes")
    page.batches.clear()
    page.listen(1)
    assert engine.rejected == 6 and c.seq > before[2] and page.notes()
    assert all(226 <= n[0] < 229 for n in page.notes())


def test_browser_clock_as_text_is_precise_and_a_real_pause_can_be_long(page, monkeypatch):
    monkeypatch.setattr("ambient.engine.time.monotonic", lambda: page.now)
    app = App()
    app.request("0.2", "0.03", "POST", "/api/play")
    page.now = 226.5
    for n in (127, 217, 223, 227, 233, 239):
        at = (226 * 375 + n - 42) / 375 + 42 / 375
        reply = json.loads(app.tick(str(at), "0.003125"))
        assert reply["score"]["now"] == at - .2
        assert app.engine.latency() == .003125
    assert app.engine.rejected == 0
    for bad in ("nan", "inf", "undefined", "-123456789"):
        app.tick(bad, "0.02")
        assert app.engine.time() == at - .2
    app.tick("227.5", "1878332364")
    assert app.engine.time() == 227.5 - .2 and app.engine.latency() == .003125


def test_a_missed_clock_read_cannot_poison_the_next_step(page):
    page.ok("POST", "/api/play")
    page.listen(2)
    c = page.app.room.conductor
    c.next_step = float("nan")
    seq = c.seq
    page.listen(1)
    assert c.seq > seq and 3 < c.next_step < 5


def test_realign_checks_the_live_sequence_and_keeps_the_music(page):
    page.ok("POST", "/api/preset/Golden Land o' Dreams, techno")
    page.ok("POST", "/api/play")
    page.listen(3)
    r = page.app.room
    c = r.conductor
    seq, step, history, state = c.seq, c.step, r.history_id, r.state
    # Simulate a responsive worker receiving the same time repeatedly.
    for _ in range(10):
        assert json.loads(page.app.tick(page.now, .05))["score"]["seq"] == seq
    out = page.ask("POST", "/api/realign", seq=seq)
    assert out["score"]["seq"] > seq and out["batch"]["notes"]
    assert c.events[0]["seq"] > seq and next(e["k"] for e in c.events if e["kind"] == "step") == step
    assert r.history_id == history and r.state is state and r.playing
    # A delayed retry cannot duplicate notes or start a stopped performance.
    after = c.seq
    assert "batch" not in page.ask("POST", "/api/realign", seq=seq)
    page.ok("POST", "/api/stop", stalled=True)
    assert not page.ok("POST", "/api/realign", seq=after)["playing"]
    assert c.seq == after


def test_nothing_sounds_until_play(page):
    page.ok("POST", "/api/preset/Cedar Point Reel")
    page.listen(2)
    assert not page.notes() and not page.ok("GET", "/api/status")["playing"]
    assert set(page.wanted) >= {"guitar"}  # but its recordings are asked for


def test_a_recording_is_asked_for_once_and_then_played(page):
    page.ok("POST", "/api/preset/Cognitive Surrender")
    assert set(page.wanted) >= {"dobro", "upright"}
    asked = page.wanted
    page.wanted = {}
    page.ok("POST", "/api/play")
    page.listen(4)
    assert not page.wanted and not any(n[1] >= 200 for n in page.notes())
    json.loads(page.app.arrived(page.now, 0.05, "dobro"))
    page.batches.clear()
    page.listen(8)
    assert any(int(n[1]) == samples.STRUNG + samples.INDEX["dobro"] for n in page.notes())
    assert all(len(p) == 3 for parts in asked.values() for p in parts)


def test_fresh_audio_reloads_recordings_and_starts_at_the_new_clock(page, monkeypatch):
    monkeypatch.setattr("ambient.room.time.monotonic", lambda: page.now)
    page.ok("POST", "/api/preset/Cognitive Surrender")
    page.ok("PATCH", "/api/state", key="Bb", evolve={"rate": 0})
    page.app.arrived(page.now, 0.05, "dobro")
    page.ok("POST", "/api/play")
    page.listen(12)
    page.ok("POST", "/api/stop")
    with pytest.raises(RuntimeError):
        page.app.fresh_audio(0, 0)
    page.listen(5)
    assert samples.LOADED == {"dobro"}
    page.now = 0
    result = json.loads(page.app.fresh_audio(page.now, 0))
    assert not samples.LOADED
    assert set(result["wanted"]) >= {"dobro", "upright"}
    page.batches.clear()
    assert page.ok("POST", "/api/play")["state"]["key"] == "Bb"
    assert page.batches[0]["start"] and min(n[0] for n in page.notes()) < 1
    assert not any(n[1] >= 200 for n in page.notes())


def test_a_stalled_clock_needs_no_more_ticks_to_release_the_engine(page):
    page.ok("POST", "/api/preset/Golden Land o' Dreams, techno")
    page.ok("PATCH", "/api/state", key="Bb", evolve={"rate": 0})
    page.ok("POST", "/api/play")
    page.listen(4)
    before = page.ok("GET", "/api/status")
    stopped = page.ok("POST", "/api/stop", stalled=True)
    assert page.batches[-1]["stop"] and not stopped["playing"] and not stopped["fading"]
    page.now = 0
    page.app.fresh_audio(0, 0)
    page.batches.clear()
    again = page.ok("POST", "/api/play")
    assert again["state"] == before["state"]
    assert page.batches[0]["start"] and min(n[0] for n in page.notes()) < 1


def test_settings_are_kept_for_the_next_visit(page):
    page.ok("PATCH", "/api/state", key="Bb")
    page.ok("POST", "/api/saved", name="Mine")
    again = Page(json.dumps(page.keep))
    s = again.ok("GET", "/api/status")
    assert s["state"]["key"] == "Bb" and [y["name"] for y in s["saved"]] == ["Mine"]
    for broken in ("", "{", "[]", '{"state": {"key": "H"}}', '{"state": 3, "saved": 4}'):
        assert Page(broken).ok("GET", "/api/status")["state"]["key"]


def test_tones_can_be_edited_one_by_one(page):
    s = page.ok("PATCH", "/api/state", scale="major")
    tones = dict(s["state"]["tones"])
    del tones["11"]
    tones["10"] = ["9/5", "16/9"]
    s = page.ok("PATCH", "/api/state", tones=tones)
    assert s["explain"]["scale"]["name"] == "Mixolydian"
    assert s["explain"]["scale"]["tuning"] == "just intonation, your ratios"
    s = page.ok("PATCH", "/api/state", scale="dorian", family="equal")
    assert s["state"]["tones"]["3"] == ["ET"] and s["explain"]["scale"]["tuning"] == "equal temperament"
    assert page.ask("PATCH", "/api/state", tones={"4": ["6/5"]})["status"] == 400


def tuning(answer):
    return answer["explain"]["scale"]["family"]


def test_a_genre_opens_in_equal_temperament_and_the_rest_in_just_intonation(page):
    for name in MOODS:
        s = page.ok("POST", f"/api/preset/{quote(name)}")
        assert tuning(s) == ("equal" if name in IN_GENRES else "just"), name
        assert len(s["explain"]["preset_match"][name]) == len(ASPECTS)


def test_a_tune_in_a_genre_has_a_credit_and_is_known_until_something_is_changed(page):
    """Whether or not it is one of the presets."""
    for name in ("Mode Collapse, dub", "Solventless Hop, dub", "Cedar Point Reel, tango", "Perplexity Waltz"):
        t = page.ok("POST", f"/api/preset/{quote(name)}")["explain"]["tune"]
        assert t["name"] == name and t["all"] and t["credit"]["text"]
    t = page.ok("PATCH", "/api/state", shape={"bright": 0.01})["explain"]["tune"]
    assert t["name"] == name and not t["all"]
    assert page.ok("POST", "/api/preset/Dawn")["explain"]["tune"] is None


def test_the_tuning_is_switched_and_what_you_chose_stays_from_preset_to_preset(page):
    choose = lambda name, *aspects: page.ok("POST", f"/api/preset/{quote(name)}", **({"aspects": list(aspects)} if aspects else {}))
    genre, plain = "Mode Collapse, tango", "Dawn"
    for one, its, other in ((genre, "equal", "just"), (plain, "just", "equal")):
        s = choose(one)
        its_tones = s["state"]["tones"]
        assert tuning(s) == its
        s = page.ok("PATCH", "/api/state", family=other)
        assert tuning(s) == other and s["state"]["tones"].keys() == its_tones.keys()
        assert {**s["state"], "tones": 0} == {**choose(one)["state"], "tones": 0}  # nothing else changes ...
        for name in (genre, plain, "Mode Collapse, dub", "Mode Collapse", one):  # ... and it stays: also over one that has it anyway
            assert tuning(choose(name)) == other, name
        assert tuning(page.ok("PATCH", "/api/state", scale="dorian")) == other
        assert tuning(page.ok("POST", "/api/surprise")) == other
        choose(one)
        s = page.ok("PATCH", "/api/state", family=its)  # back to its own: every preset has its own again
        assert s["state"]["tones"] == its_tones
        assert tuning(choose(genre)) == "equal" and tuning(choose(plain)) == "just"
    choose(genre)
    assert tuning(choose(plain, "beat", "sound")) == "equal" and tuning(choose(plain, "harmony")) == "just"
    # a change undone is no choice
    choose(genre)
    page.ok("PATCH", "/api/state", family="just")
    assert tuning(page.ok("POST", "/api/evolve/undo")) == "equal" and tuning(choose("Mode Collapse, dub")) == "equal"


def test_the_tuning_that_you_chose_is_kept_for_the_next_visit(page):
    page.ok("POST", "/api/preset/Dawn")
    page.ok("PATCH", "/api/state", family="equal")
    page.ok("POST", f"/api/preset/{quote('Mode Collapse, dub')}")
    again = Page(json.dumps(page.keep))
    assert tuning(again.ok("POST", "/api/preset/Dawn")) == "equal"
    # an earlier version kept no choice. Its genres sounded in equal temperament, whatever their scale said; equal temperament elsewhere was chosen
    dub, dawn = MOODS["Mode Collapse, dub"], MOODS["Dawn"]
    for state, now, then in ((merge(dub, {"family": "just"}), "equal", "just"), (merge(dawn, {"family": "equal"}), "equal", "equal"), (dawn, "just", "just")):
        earlier = Page(json.dumps({"state": state, "saved": {}}))
        assert tuning(earlier.ok("GET", "/api/status")) == now and tuning(earlier.ok("POST", "/api/preset/Drift")) == then


def test_the_written_melody_is_independent_of_what_the_lead_plays(page):
    assert page.ok("GET", "/api/melody") is None
    s = page.ok("POST", "/api/preset/Red%20Wing")
    read = page.ok("GET", "/api/melody")
    assert read["generation"] == 0 and read["current"]["name"] == "Red Wing"
    assert read["current"]["in_two"] and len(read["current"]["phrases"]) == 8
    assert page.ok("GET", "/api/status")["version"] == s["version"]
    page.ok("PATCH", "/api/state", melody={"pull": 0, "density": 1})
    assert page.ok("GET", "/api/melody")["current"]["notes"] == read["current"]["notes"]
    page.ok("PATCH", "/api/state", melody={"style": "Phrases"})
    assert page.ok("GET", "/api/melody") is None


def test_events_follow_the_music(page):
    page.ok("PATCH", "/api/state", beat={"drums": "House"}, shape={"tempo": 0.7})
    page.ok("POST", "/api/play")
    page.listen(1)
    e = page.ok("GET", "/api/events?since=0")
    assert {"step", "drum"} <= {x["kind"] for x in e["events"]} and e["audible"] is not None
    assert next(x["bar"] for x in e["events"] if x["kind"] == "step") == 0
    page.listen(1)
    later = page.ok("GET", f"/api/events?since={e['seq']}")
    assert later["events"] and all(x["seq"] > e["seq"] for x in later["events"])
    assert any(x["bar"] == 1 for x in later["events"] if x["kind"] == "step")


def test_your_changes_are_in_the_history_and_undo_covers_them(page):
    before = page.ok("GET", "/api/status")["state"]
    for x in (0.5, 0.6, 0.7):  # a slider dragged: one change
        s = page.ok("PATCH", "/api/state", shape={"bright": x})
    h = s["evolving"]["history"]
    assert len(h) == 1 and h[0]["by"] == "you" and h[0]["items"][0]["path"] == "shape.bright"
    assert page.ok("PATCH", "/api/state", key="F#")["evolving"]["history"][0]["what"].startswith("Key:")
    s = page.ok("POST", "/api/preset/Deep")
    assert s["evolving"]["history"][0]["what"] == "Preset: Deep" and len(s["evolving"]["history"]) == 3
    assert page.ok("POST", "/api/evolve/undo")["state"]["key"] == "F#"
    page.ok("POST", "/api/evolve/undo")
    s = page.ok("POST", "/api/evolve/undo")
    assert s["state"]["shape"]["bright"] == before["shape"]["bright"] and not s["evolving"]["history"]
    s = page.ok("PATCH", "/api/state", evolve={"rate": 0.2}, locks={"key": True})  # not music: not a change
    assert not s["evolving"]["history"]


def test_presets_whole_or_only_some_aspects_and_your_own(page):
    before = page.ok("PATCH", "/api/state", key="F#")["state"]
    s = page.ok("POST", "/api/preset/Rock band", aspects=["beat"])
    assert s["state"]["beat"]["drums"] == "Rock" and s["state"]["key"] == "F#"
    assert s["state"]["layers"] == before["layers"] and s["state"]["harmony"] == before["harmony"]
    s = page.ok("POST", "/api/preset/Rock band", aspects=["harmony", "sound"])
    assert s["state"]["key"] == "F#" and s["explain"]["preset_match"]["Rock band"] == ["harmony", "beat", "sound"]
    s = page.ok("POST", "/api/preset/Rock band")  # all of it: the key too
    assert s["state"]["key"] == "G" and len(s["explain"]["preset_match"]["Rock band"]) == 5
    assert page.ask("POST", "/api/preset/Rock band", aspects=["tempo"])["status"] == 400
    page.ok("POST", "/api/saved", name="My rock")
    page.ok("POST", "/api/preset/Dawn")
    s = page.ok("POST", "/api/saved/My rock", aspects=["beat"])
    assert s["state"]["beat"]["drums"] == "Rock" and s["state"]["key"] == "E"  # Dawn's key stays
    assert page.ok("DELETE", "/api/saved/My rock")["saved"] == []


def test_a_tune_begins_from_its_top(page):
    page.ok("POST", "/api/preset/Dawn")
    page.ok("POST", "/api/play")
    page.listen(7)
    before = page.ok("GET", "/api/events?since=0")["seq"]
    s = page.ok("POST", "/api/preset/Mode Collapse")
    assert s["state"]["harmony"]["metre"] == 3
    page.listen(3)
    since = page.ok("GET", f"/api/events?since={before}")["events"]
    steps = [e["k"] for e in since if e["kind"] == "step"]
    assert steps[:14] == [*range(12), 0, 1]
    assert since[0]["t"] - (page.now - 3) < 1.2  # after what had been sent ahead
