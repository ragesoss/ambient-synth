"""One written melody, including through the handoff from the editor to the band."""

import copy
import json
import random

import pytest

import shapes
from ambient import compose, evolve, link, mutations, perform, tunes, variation
from ambient.app import App
from ambient.engine import Engine
from ambient.room import Room
from ambient.state import DEFAULT, Invalid, merge, set_path, whole
from playing import Clock, play
from tools import melody_walk


def attached(name="Red Wing", **controls):
    return merge(whole(name), {"melody": {"line": True, "pull": 1, "density": 0.5}, "evolve": controls})


def test_rate_changes_the_pending_interval_without_restarting_it(monkeypatch):
    room = Room(Engine(), attached(rate=0.45, form=False))
    room.playing = True
    room._evolve_due(100)
    initial = room.evolve_period
    now = 100 + initial / 4
    monkeypatch.setattr("ambient.room.time.monotonic", lambda: now)
    room.change({"evolve": {"rate": 1}})
    assert room.evolve_period == pytest.approx(initial * evolve.interval_s(1) / evolve.interval_s(0.45))
    assert room.next_evolve == pytest.approx(now + room.evolve_period * .75)
    room.change({"evolve": {"rate": 0.45}})
    assert room.next_evolve == pytest.approx(100 + initial)
    room.change({"evolve": {"rate": 0}})
    assert room.next_evolve is room.evolve_period is None


def first_note(s):
    """A known edit at a known beat, so that we can ask what the lead played there."""
    base = s["melody"]["line"]
    score = variation.scores(s, base)[0]
    edit = mutations.mutate(score, seed=1, move="diatonic", site={"ids": ["0"]},
                            params={"direction": 1}, repeats="one", arrivals=False)
    assert edit["edit"], edit["reason"]
    return merge(s, {"melody": {"line": {**base, "patch": variation._difference(score, edit["tune"]), "generation": 1}}})


@pytest.mark.parametrize("name", ["Red Wing", "Mode Collapse", "Perplexity Waltz", "Mode Collapse in five"])
def test_the_player_gets_the_revision_even_after_the_chart_changes(name):
    base = attached(name)
    new = first_note(base)
    loop = copy.deepcopy(new["harmony"]["loop"])
    loop[0]["chord"] = 5
    changed = merge(new, {"harmony": {"loop": loop}})
    score = compose.tune(changed)
    assert score["notes"] == compose.tune(new)["notes"] != compose.tune(base)["notes"]
    assert score["chords"] != compose.tune(base)["chords"]
    assert sum(c["beats"] for c in score["chords"]) == score["beats"]
    heard = compose.phrase(changed, seed=9, fidelity=1)["events"][0]["why"]
    assert (heard["midi"], heard["by"]) == (score["notes"][0]["midi"], "tune")
    p = perform.perform(changed, seed=9, fidelity=1, moves={}, phrases=1, parts=["melody"])
    assert p["composition"]["melody"][0]["midi"] == p["notes"][0]["midi"] == heard["midi"]
    assert p["composition"]["credit"] == score["credit"]
    assert "melody varied" in score["credit"]["text"]
    assert score["credit"]["terms"] == compose.tune(base)["credit"]["terms"]
    free = merge(changed, {"key": "F#", "layers": {"melody": {"voice": "Felt"}}, "melody": {"pull": 0}})
    assert free["melody"]["line"] == changed["melody"]["line"]
    assert merge(free, {"melody": {"pull": 1}})["melody"]["line"] == changed["melody"]["line"]
    assert tunes.playing(changed).name == name and tunes.named(name).loop != loop


def test_mixed_and_melody_only_walks_report_the_whole_change():
    start = attached(melody=1, mix="full")
    expected = compose.evolve(start, seed=73, changes=8)
    assert [c["path"] for c in expected["changes"]] == [variation.LOCK]
    assert expected == compose.evolve(start, seed=73, changes=8, target={"energy": 1, "brightness": 0}, pull=1)
    assert compose.evolve(start, seed=73, locks=[variation.LOCK])["changes"] == []
    room = Room(Engine(), start)
    room.rng.seed("evolve 73")
    room.evolve_now()
    assert room.state == expected["state"]
    s = attached(melody=0.95, mix="full")
    locks = [k for k in evolve.lockable() if k not in ("harmony.loop", variation.LOCK)]
    for i in range(10):
        step = compose.evolve(s, seed=i, changes=2, locks=locks)
        if len(step["changes"]) == 2:
            break
    assert {c["path"] for c in step["changes"]} == {"harmony.loop", variation.LOCK}
    back = copy.deepcopy(step["state"])
    for c in step["changes"]:
        set_path(back, c["path"], c["from"])
    assert merge(DEFAULT, back) == s
    assert tunes.playing(step["state"]).name == "Red Wing"


def test_compatible_substitutions_splits_and_joins_with_a_paused_line():
    start = first_note(attached())
    s, rng = start, random.Random(3)
    sizes = set()
    for _ in range(45):
        new, items = evolve.step_detailed(s, rng, 0.7, 38)
        assert new["melody"]["line"] == start["melody"]["line"]
        assert new["melody"]["style"] == "Tune" and tunes.playing(new).name == "Red Wing"
        sizes.add(len(new["harmony"]["loop"]) - len(s["harmony"]["loop"]))
        assert variation.fits(new["harmony"], tunes.named("Red Wing"))
        s = new
    assert {-1, 0, 1} <= sizes


def test_a_private_score_and_its_edits_stay_local_and_are_forgotten():
    tunes.bring(shapes.SHAPES["Air"], {"bars": 8})
    try:
        r = Room(Engine(), attached("Air"))
        r.rng.seed(7)
        r.edit_melody()
        r.save("mine")
        assert not r.link()
        loop = copy.deepcopy(r.state["harmony"]["loop"])
        loop[0]["chord"] = 5
        r.change({"harmony": {"loop": loop}})
        assert not r.link()
        r.forget("Air")
        assert r.state["melody"]["line"] is None and r.saved["mine"]["values"]["melody.line"] is None
        assert all(not item["before"]["melody"]["line"] for item in r.history)
        assert not tunes.playing(r.state)
        settings = r.link()["settings"]
        assert "Air" not in json.dumps(link._unpacked(settings["set"]))
    finally:
        tunes.forget("Air")


def test_one_edit_at_a_time_two_rooms_links_saving_and_recovery():
    app, other = App(), App()
    r = app.room
    r.rng.seed(7)
    r.preset("Mode Collapse")
    other.room.preset("Mode Collapse")
    original = compose.tune(r.state)
    r.edit_melody()
    first = r.state
    r.edit_melody()
    second = r.state
    assert compose.tune(other.room.state) == original != compose.tune(first) != compose.tune(second)
    assert len(r.history) == 3
    r.save("take two")
    kept = json.loads(app.request(0, 0, "GET", "/api/melody"))
    assert kept["data"] == {"generation": 2, "original": original, "current": compose.tune(second)}
    fresh = App(json.dumps(kept["keep"])).room
    assert fresh.state == second
    fresh.preset("Dawn")
    fresh.preset("take two", saved=True)
    assert fresh.state["melody"] == second["melody"]
    l = r.link()
    other.room.follow(l["preset"], l["settings"])
    assert other.room.state["melody"] == second["melody"]
    r.undo()
    assert r.state == first
    r.change({"evolve": {"attachment": .7, "melody": .5}})
    r.edit_melody(reset=True)
    assert compose.tune(r.state) == original
    r.undo()
    assert r.state["melody"] == first["melody"] and r.state["evolve"]["attachment"] == .7
    r.change({"locks": {variation.LOCK: True}})
    for reset in (False, True):
        with pytest.raises(Invalid, match="Unlock"):
            r.edit_melody(reset=reset)
    with pytest.raises(Invalid, match="metre"):
        r.change({"harmony": {"metre": 5}})
    r.change({"locks": {variation.LOCK: False}})
    r.change({"harmony": {"metre": 5}})
    assert r.state["melody"]["line"] is None
    r.undo()
    assert r.state["melody"] == first["melody"]


def test_the_view_distinguishes_a_written_edit_from_fitting_the_whole_line_to_the_player():
    s = attached("Mode Collapse")
    line = s["melody"]["line"]
    current, original = variation.scores(s, line)
    current = copy.deepcopy(current)
    current["notes"][2]["midi"] = 42  # the fiddle takes everything one octave higher
    patch = variation._difference(original, current)
    app = App()
    app.room.change(merge(s, {"melody": {"line": {**line, "generation": 1, "patch": patch}}}))
    data = json.loads(app.request(0, 0, "GET", "/api/melody"))["data"]
    here, ghost = data["current"]["notes"], data["original"]["notes"]
    assert here[0]["midi"] != compose.tune(s)["notes"][0]["midi"]
    assert [i for i, (a, b) in enumerate(zip(here, ghost)) if a["midi"] != b["midi"]] == [2]


def test_no_legal_edit_has_no_history(monkeypatch):
    r = Room(Engine(), attached())
    monkeypatch.setattr(mutations, "mutate", lambda *a, **k: {"edit": None, "reason": "no free site"})
    with pytest.raises(ValueError, match="no free site"):
        r.edit_melody()
    assert not r.history and r.state["melody"]["line"]["generation"] == 0


def test_no_bindings_to_stale_or_invalid_differences(monkeypatch):
    s = first_note(attached())
    line = s["melody"]["line"]
    for bad in ({"version": "early"}, {"source": "Dawn"}, {"generation": -2}, {"patch": None},
                {"patch": "[[],[],[],[]]"}, {"patch": "[]"}, {"patch": "x" * (variation.LIMIT + 1)}):
        with pytest.raises(Invalid):
            merge(s, {"melody": {"line": {**line, **bad}}})
    with pytest.raises(Invalid):
        merge(DEFAULT, {"melody": {"line": True}})
    code = link._packed({"melody": {"line": {**line, "version": "unknown"}}})
    back, lost = link.read("Red Wing", {"set": code})
    assert lost == 1 and not back["melody"]["line"]
    monkeypatch.setattr(link, "LONGEST", 30)
    assert link.of(s) is None


@pytest.mark.parametrize("name", ["Red Wing", "Mode Collapse", "Perplexity Waltz"])
def test_the_wheel_tracks_the_played_score_including_edited_notes_and_bars_in_two(name):
    state = first_note(attached(name))
    score = compose.tune(state)
    c, _ = play(state, 10)
    heard = [e["line"] for e in c.events if e["kind"] == "melody"]
    assert len(heard) >= 3
    k = 2 if score["in_two"] else 1
    for n, written in zip(heard, score["notes"]):
        assert n["edition"] == c.edition and n["by"] == "tune"
        assert (n["bar"] * score["metre"] + n["k"] / 4) * k == pytest.approx(written["beat"])
        assert n["length"] * k / 4 == pytest.approx(written["beats"])
        assert n["midi"] == written["midi"]


def test_the_lead_distinguishes_the_added_string_of_a_double_stop():
    state = attached("Red Wing")
    score = compose.tune(state)
    c, _ = play(state, score["duration"])
    heard = [e["line"] for e in c.events if e["kind"] == "melody"]
    assert any(n["how"] == "double" for n in score["notes"])
    assert len(heard) >= len(score["notes"])
    for played, written in zip(heard, score["notes"]):
        assert played.get("double", False) == (written["how"] == "double")


def test_the_wheel_only_takes_the_lead_and_recognises_free_play():
    free = merge(attached(), {"melody": {"pull": 0}})
    c, _ = play(free, 12)
    assert {e["line"]["by"] for e in c.events if e["kind"] == "melody"} == {"free"}
    last = c.seq
    c.reset()
    assert not c.events and c.seq == last
    for name in ["Red Wing", "Red Wing, dub"]:
        state = attached(name)
        c, _ = play(state, 12)
        assert any("line" in e for e in c.events)
        assert all(e["kind"] == "melody" and e["line"]["bar"] >= 0 for e in c.events if "line" in e)
        c, _ = play(merge(state, {"layers": {"melody": {"voice": "Off"}}}), 12)
        assert not any("line" in e for e in c.events)


@pytest.mark.parametrize("name", ["Red Wing", "Red Wing, dub"])
def test_an_edit_and_undo_just_before_the_repeat_leave_the_scheduled_notes_alone(name):
    clock = Clock()
    r = Room(clock, attached(name))
    r.rng.seed(42)
    r.play()
    c = r.conductor
    steps = c.steps_in_bar()
    total = tunes.playing(r.state).melody.bars // c.laid_in()
    c.bar = total - 2
    for k in range(steps - 1):
        c.do_step(k * c.step_s(), k)
    prior, scheduled, edition = c.breaker, list(clock.notes), r.status()["edition"]
    r.edit_melody()
    assert c.next_bar and c.breaker is prior and clock.notes == scheduled
    assert r.status()["evolving"]["next_bar"]
    c.do_step((steps - 1) * c.step_s(), steps - 1)
    c.do_step(steps * c.step_s(), 0)
    assert c.bar == total and c.breaker is not prior and not c.next_bar
    steps_heard = [e["edition"] for e in c.events if e["kind"] == "step"]
    assert steps_heard[:-1] == [edition] * steps
    assert steps_heard[-1] == r.status()["edition"] != edition
    assert all(e["line"]["edition"] == (edition if e["line"]["bar"] < total else c.edition)
               for e in c.events if "line" in e)
    revised = c.breaker
    r.undo()
    assert c.next_bar and c.breaker is revised
    for k in range(1, steps + 1):
        c.do_step((steps + k) * c.step_s(), k % steps)
    assert c.bar == total + 1 and c.breaker is not revised and not c.next_bar


def test_crooked_walk_fork_and_observation_do_not_need_performance_dice():
    score = {"key": "C", "bars": [3, 4, 5], "notes": [[-.5, .5, 59], [0, 2, 60], [2, 1, 64], [3, 2, 62],
                                                        [6, 1, 60], [7, 3, 62], [10, 1.5, 60]], "name": "Test"}
    run = melody_walk.walk(score, 8, seed=42, chords="both", fork=4, every=2, mix="full")
    fork = run["fork"]
    assert run["summary"]["accepted"] == 8 and fork["summary"]["accepted"] == 4
    assert fork["checkpoints"]["4"] == run["checkpoints"]["4"]
    assert fork["checkpoints"]["8"] != run["checkpoints"]["8"]
    obs = melody_walk.observation(run["checkpoints"]["8"], True)
    assert set(obs) == {"notes", "chords"} and all(len(n) == 3 for n in obs["notes"])
    fixed = melody_walk.walk(score, 3, chords="only")
    assert fixed["checkpoints"]["0"]["notes"] == fixed["checkpoints"]["3"]["notes"]
    assert fixed["checkpoints"]["3"]["chords"] != fixed["checkpoints"]["0"]["chords"]


def test_choosing_a_tune_keeps_the_line_and_undo_restores_the_previous_edition():
    app = App()
    room = app.room
    room.preset("Mode Collapse", keep_line=True)
    room.change({"evolve": {"rate": .66, "melody": .55}})
    room.rng.seed(7)
    room.edit_melody()
    before = room.state
    assert before["melody"]["line"]["generation"] == 1
    response = json.loads(app.request(0, 0, "POST", "/api/preset/Red%20Wing%2C%20dub", '{"keepLine":true}'))
    assert response["status"] == 200
    assert room.state["melody"]["line"]["source"] == "Red Wing, dub"
    assert room.state["melody"]["line"]["generation"] == 0
    assert room.state["evolve"] == before["evolve"]
    room.undo()
    assert room.state == before


def test_an_old_link_with_a_split_chord_keeps_its_edited_melody():
    name = "Mode Collapse, ambient"
    state = first_note(attached(name))
    # Previous releases distinguished an arrangement from its source by repeating its first chord.
    loop = tunes.unsigned(state["harmony"]["loop"])
    half = {**loop[0], "beats": loop[0]["beats"] / 2}
    old = [half, half, *loop[1:]]
    base = whole(name)
    earlier = {**base, "harmony": {**base["harmony"], "loop": old}}
    t = tunes.named(name)
    assert tunes.playing(earlier) is t
    line = {**state["melody"]["line"], "version": variation._edition(t, earlier)[1]}
    restored, lost = link.read(name, {"set": link._packed({"melody": {"line": line}})})
    assert not lost and restored["melody"]["line"] == state["melody"]["line"]
    assert tunes.playing(restored).melody == tunes.playing(state).melody
