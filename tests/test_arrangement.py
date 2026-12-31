"""The band can change style without editing the listener's tune."""

import random
from copy import deepcopy

import pytest

from ambient import arrangement, dance, tunes, variation
from ambient.room import Room
from ambient.state import MOODS, merge
from playing import Clock


def playing(preset="Mode Collapse, techno", edit=False):
    state = merge(MOODS[preset], {"melody": {"line": True}, "evolve": {"rate": 0}})
    if edit:
        state, _ = variation.change(state, random.Random(2), 0.75)
    room = Room(Clock(), state)
    room.performance.seed = 1
    room.play()
    return room


def bars(room, n):
    c, clock = room.conductor, room.engine
    for _ in range(n):
        old = c.bar
        for i in range(25):
            room.tick()
            clock.t += 0.15
            assert not c.error and not room.error, (c.error, room.error)
            if c.bar != old:
                break
        else:
            pytest.fail("The band never got to the next bar")
        if f := room.performance.form:
            assert c.chart_bar() == (f.bar, f.cuts[-1])
            assert c.band.k == f.k == tunes.playing(c.state).k


def test_the_band_explores_all_seven_styles_without_an_edit_or_clock_change():
    room = playing(edit=True)
    state, link, version = deepcopy(room.state), room.link(), room.version
    assert state["melody"]["line"]["generation"] == 1
    c, form = room.conductor, room.performance.form
    visits, speeds, downbeats = [], [], []
    for _ in range(66):
        bars(room, 1)
        if not visits or form.current != visits[-1]:
            assert form.bar in form.cuts
            visits.append(form.current)
        if not speeds or speeds[-1] != form.k:
            assert form.bar == 0
            speeds.append(form.k)
        assert c.state["melody"] == state["melody"]
        assert c.state["shape"]["tempo"] == state["shape"]["tempo"]
        assert c.state["layers"]["texture"]["voice"] == "Off"
        beat = next(e for e in reversed(c.events) if e["kind"] == "step" and e["k"] == 0)
        assert beat["in_two"] == (form.k == 2)
        for e in c.events:
            if e.get("line", {}).get("bar") == c.bar and e["t"] >= beat["t"]:
                assert e["line"]["in_two"] == beat["in_two"]
        downbeats.append(beat["t"])
    assert set(visits[:7]) == set(dance.STYLES)
    assert speeds == [2, 1, 2]
    # Step event times for the Wheel are rounded to tenths of a millisecond.
    assert downbeats == [round(downbeats[0] + i * 240 / 136, 4) for i in range(len(downbeats))]
    assert room.state == state and room.link() == link and room.version == version and not room.history


def test_hats_then_chords_then_the_rhythm_section_then_the_lead():
    room = playing()
    f, c = room.performance.form, room.conductor
    a, b = dance.GARAGE, dance.TRAP
    f.cue(b.NAME)
    bars(room, 7)
    assert f.bar == 6 and c.hats == b and c.state["beat"] == room.state["beat"]
    assert c.state["shape"]["swing"] == pytest.approx(0.75 * a.swing + 0.25 * b.swing)
    bars(room, 1)
    assert c.state["beat"]["chords"] == b.pattern
    assert c.state["layers"]["pad"]["voice"] == b.pad[0]
    assert c.state["beat"]["drums"] == c.state["beat"]["bass"] == a.pattern
    f.cue("future bass")  # the current pickup is already committed
    assert f.status()["next"] == "future bass"
    bars(room, 1)
    assert c.state["beat"]["drums"] == c.state["beat"]["bass"] == b.pattern
    assert c.state["layers"]["melody"]["voice"] == a.lead[0]
    bars(room, 1)
    assert c.state["layers"]["melody"]["voice"] == b.lead[0]
    assert c.state["shape"]["drive"] == b.drive
    bars(room, 7)
    assert f.current == dance.FUTURE and f.k == 1 and f.bar == 0


def test_hold_a_hybrid_across_the_top_and_resume_in_place():
    room = playing()
    f = room.performance.form
    f.cue("future bass")
    bars(room, 8)
    f.held = True
    hybrid = deepcopy(room.sounding())
    bars(room, 11)
    assert f.turn == 1 and f.bar == 2 and f.k == 2
    assert room.sounding() == hybrid
    f.held = False
    bars(room, 5)
    assert room.sounding() == hybrid
    bars(room, 1)
    assert f.bar == 8 and f.current == dance.FUTURE and f.k == 2
    with pytest.raises(ValueError):
        f.cue("tango")


def test_manual_settings_and_a_temporary_chart_lock():
    room = playing()
    room.change({"locks": {"beat.drums": True, "harmony.loop": True},
                 "shape": {"drive": 0.29}, "layers": {"bass": {"level": 0.24}}})
    f = room.performance.form
    bars(room, 10)
    f.cue("dubstep")
    bars(room, 7)
    assert f.bar == 0 and f.current == dance.DUBSTEP and f.k == 2
    assert room.sounding()["beat"]["drums"] == dance.GARAGE.pattern and not room.conductor.hats
    assert room.sounding()["shape"]["drive"] == 0.29
    assert room.sounding()["layers"]["bass"] == {"voice": "Wobble", "level": 0.24}
    room.change({"locks": {"harmony.loop": False}})
    bars(room, 9)
    f.cue("future bass")
    bars(room, 7)
    assert f.bar == 0 and f.k == 1


def test_changing_bands_in_the_middle_of_a_chart():
    room = playing("Mode Collapse, trap")
    bars(room, 5)
    assert room.conductor.bar == 4
    room.preset("Mode Collapse, techno", keep_line=True)
    assert room.performance.form.bar == room.conductor.bar == 4
    bars(room, 4)
    assert room.performance.form.current != dance.GARAGE
    room.preset("Mode Collapse, UK garage", keep_line=True)
    c = room.conductor
    assert room.performance.form is c.before_bar is c.hats is None
    bars(room, 12)
    assert c.state == room.state


def test_locking_a_part_selects_the_voice_and_pattern_on_stage():
    room = playing()
    f = room.performance.form
    f.cue("trap")
    bars(room, 10)
    room.change({"locks": {"layers.bass": True, "beat.bass": True}})
    f.cue("dubstep")
    bars(room, 8)
    assert f.current == dance.DUBSTEP and f.k == 1
    assert room.sounding()["beat"]["bass"] == dance.TRAP.pattern
    assert room.sounding()["layers"]["bass"]["voice"] == dance.TRAP.bass[0]
    assert room.sounding()["beat"]["drums"] == dance.DUBSTEP.pattern


def test_sections_use_whole_backing_bars_and_keep_short_endings_attached():
    for name, state in MOODS.items():
        if not name.endswith(", techno"):
            continue
        tune = tunes.playing(state)
        for k in (1, 2):
            m = tune.melody
            cuts = arrangement.sections(m, k)
            assert cuts[0] == 0 and cuts[-1] * k == m.bars
            assert all(b - a >= 4 for a, b in zip(cuts, cuts[1:]))
            assert {x * k for x in cuts[:-1]} <= {a for a, _ in [*m.part_bars(), *m.phrases()]}
