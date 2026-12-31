"""Automatic changes share the downbeat with the musicians."""

from itertools import cycle
from math import log

import pytest

from ambient import evolve, link, tunes
from ambient.conductor import bpm
from ambient.engine import CONTROL, TIMED
from ambient.room import Room
from ambient.state import Invalid, MOODS, merge
from playing import Clock


def start(name="Mode Collapse", rate=.45, form=True, free=("shape.bright",)):
    state = merge(MOODS[name], {"evolve": {"rate": rate, "form": form},
                                "melody": {"line": True} if tunes.playing(MOODS[name]) else {},
                                "locks": [p for p in evolve.lockable() if p not in free]})
    room = Room(Clock(), state)
    room.rng.seed(3)
    room.performance.seed = 1
    room.play()
    return room


def through(room, last):
    """Irregular ticks, many spanning an entire beat. The old check after
    each tick could miss step zero altogether."""
    c, clock = room.conductor, room.engine
    changed = []
    for dt in cycle([.201, .31, .423, .15]):
        before = room.history_id
        room.tick()
        assert not room.error and not c.error, (room.error, c.error)
        if room.history_id != before:
            assert room.history_id == before + 1
            changed.append(c.bar)
        clock.t += dt
        if c.bar >= last:
            return changed
        assert clock.t < 1000


@pytest.mark.parametrize("rate,last,expected", [
    (0, 35, []), (.15, 129, [128]), (.30, 65, [64]), (.45, 65, [32, 64]),
    (.60, 49, [16, 32, 48]), (.75, 17, [4, 8, 12, 16]),
    (.88, 9, [2, 4, 6, 8]), (1, 6, [1, 2, 3, 4, 5, 6]),
])
def test_speed_counts_the_chart(rate, last, expected):
    room = start(rate=rate)
    assert through(room, last) == expected
    assert room.next_evolve is None
    assert all(h["by"] == "evolution" for h in room.history)
    # The synth gets the control at the same score time as the downbeat.
    notes = [n for n in room.engine.notes if n[1] == CONTROL]
    assert [n[0] for n in notes] == pytest.approx([.1 + bar * 1.2 for bar in expected])
    assert all(TIMED[n[3]] == "bright" for n in notes)


def test_uneven_sections_and_introductions():
    # The written parts are 16, 8 and 16 bars, played two to a bar.
    room = start("Down Yonder", .60)
    assert through(room, 29) == [8, 12, 20, 28]
    room = start("Mode Collapse, tango", 1)
    assert room.conductor.bar == -5
    assert through(room, 3) == [1, 2, 3]


def test_an_incoming_style_can_change_speed_on_the_same_downbeat():
    room = start("Mode Collapse, techno", free=("shape.bright", "harmony.loop"))
    form = room.performance.form
    assert through(room, 9) == []
    form.cue("dubstep")
    assert through(room, 15) == []
    # The conductor numbers bars in the new reading of the chart.
    assert through(room, 32) == [32]
    assert form.turn == 1 and form.bar == 0 and form.k == 1
    form.held = True
    assert through(room, 65) == [64]
    assert form.turn == 2 and form.bar == 1


def test_changing_the_speed_or_tempo_keeps_the_position_and_stop_cancels():
    room = start()
    assert through(room, 9) == []
    old = room.status()["evolving"]
    assert old["period"] == 38.4
    room.change({"evolve": {"rate": .60}})
    section = room.status()["evolving"]
    assert section["period"] == 19.2 and section["next_s"] < old["next_s"]
    room.change({"shape": {"tempo": .50}})
    assert room.status()["evolving"]["period"] == 28.8
    assert through(room, 20) == [16]
    room.change({"evolve": {"rate": 0}})
    assert through(room, 32) == []
    room.change({"evolve": {"rate": 1}})
    assert through(room, 33) == [33]
    room.stop()
    assert room.status()["evolving"]["next_s"] is None
    assert through(room, 35) == []


def test_every_step_uses_the_current_locks_and_melody_settings():
    room = start(rate=.75, free=("melody.line",))
    room.change({"evolve": {"melody": 1}})
    assert through(room, 5) == [4]
    assert room.state["melody"]["line"]["generation"] == 1
    room.change({"locks": {"melody.line": True}})
    assert through(room, 9) == []
    room.undo()
    assert room.state["melody"]["line"]["generation"] == 0


def test_plain_loops_and_free_play_have_a_count_too():
    room = start("Bluegrass")
    assert through(room, 37) == [18, 36]
    room = start("Dawn")
    assert room.status()["explain"]["evolve"]["rate"] == "Every 16 bars"
    assert through(room, 33) == [16, 32]


def test_the_timer_is_optional_and_manual_steps_still_work(monkeypatch):
    room = start()
    monkeypatch.setattr("ambient.room.time.monotonic", room.engine.time)
    room.change({"evolve": {"form": False}})
    room.tick()
    assert room.next_evolve is not None
    room.next_evolve = 1.3
    assert through(room, 5) == [2]
    url = room.link()
    saved, lost = link.read(url["preset"], url["settings"])
    assert not lost and not saved["evolve"]["form"]
    room.change({"evolve": {"rate": 0}})
    url = room.link()
    saved, lost = link.read(url["preset"], url["settings"])
    assert not lost and not saved["evolve"]["form"] and saved["evolve"]["rate"] == 0
    room.change({"evolve": {"rate": .45}})
    room.change({"evolve": {"form": True}})
    assert room.next_evolve is None
    assert through(room, 33) == [32]
    room.change({"evolve": {"rate": 0}})
    before = room.history_id
    room.evolve_now()
    assert room.history_id == before + 1
    with pytest.raises(Invalid):
        room.change({"evolve": {"form": "yes"}})


def test_manual_override_supersedes_a_channel_already_sent_to_the_audio_thread():
    room = start(rate=1)
    assert through(room, 1) == [1]
    clock = room.engine
    assert clock.time() < next(n[0] for n in clock.notes if n[1] == CONTROL)
    clock.take()
    room.change({"volume": .55})
    assert "bright" not in clock.take()["set"]
    room.change({"shape": {"bright": .11}})
    controls = clock.take()["set"]
    assert controls["bright"] == .11 and controls["serial_bright"] == 1


@pytest.mark.parametrize("path,expected", [
    ("key", [32, 64]),
    ("tones", [16, 32, 48, 64]),
    ("shape.tempo", [16, 32, 48, 64]),
    ("beat.drums", list(range(4, 65, 4))),
])
def test_every_bar_still_waits_for_a_big_enough_boundary(path, expected):
    room = start(rate=1, free=(path,))
    assert through(room, 65) == expected


def test_a_big_step_toward_a_target_obeys_the_same_limits():
    room = start(rate=1, free=("layers.melody", "beat.bass", "shape.tempo", "key", "tones"))
    voice = room.state["layers"]["melody"]["voice"]
    room.change({"evolve": {"count": 1, "size": 1, "target": [1, 1], "pull": 1}})
    assert through(room, 3) == [1, 2, 3]
    assert all([i["path"] for i in h["items"]] == ["layers.melody"] for h in room.history)
    assert room.state["layers"]["melody"]["voice"] == voice
    assert through(room, 4) == [4]
    assert {i["path"] for i in room.history[-1]["items"]} == {"layers.melody", "beat.bass"}


@pytest.mark.parametrize("name,rate,first,bars", [
    ("Mode Collapse", 1, 16, 16), ("Mode Collapse", .45, 32, 32),
    ("Mode Collapse", .30, 64, 32), ("Down Yonder", .60, 8, 4),
])
def test_tempo_moves_evenly_in_beats_and_arrives_at_the_next_boundary(name, rate, first, bars):
    room = start(name, rate, free=("shape.tempo",))
    c = room.conductor
    old = c.tempo()
    begin = c.next_step + first * c.steps_in_bar() * c.step_s()
    assert through(room, first) == [first]
    goal = room.state["shape"]["tempo"]
    assert old != goal and room.sounding()["shape"]["tempo"] == old
    assert room.history_id == 1 and "BPM" in room.history[-1]["what"]
    url = room.link()
    saved, lost = link.read(url["preset"], url["settings"])
    assert not lost and saved["shape"]["tempo"] == pytest.approx(goal, abs=.0001)
    steps = bars * c.steps_in_bar()
    assert through(room, first + bars - 1) == []
    through(room, first + bars)
    notes = [n for n in room.engine.notes if n[1] == CONTROL]
    beat = [n for n in notes if TIMED[n[3]] == "beat"][:steps]
    echo = [n for n in notes if TIMED[n[3]] == "echo_s"][:steps]
    assert len(beat) == len(echo) == steps
    slope = (bpm(goal) - bpm(old)) / steps
    for i, (b, e) in enumerate(zip(beat, echo), 1):
        assert 60 / b[4] == pytest.approx(bpm(old) + i * slope)
        assert e[0] == b[0] and e[4] == pytest.approx(.75 * b[4])
    # The grid itself accelerates or slows. These are times on the audio clock.
    assert beat[-1][0] == pytest.approx(begin + 15 * log(bpm(goal) / bpm(old)) / slope)


def test_ramp_measures_the_arriving_techno_pass_after_the_switch_to_1x():
    room = start("Mode Collapse, techno", free=("shape.tempo", "harmony.loop"))
    room.change({"evolve": {"count": 1}})
    assert through(room, 9) == []
    room.performance.form.cue("dubstep")
    assert through(room, 32) == [32]
    assert room.performance.form.k == 1
    assert room.conductor.ramp.steps == 32 * 16


def test_tempo_in_flight_can_be_held_overridden_or_undone():
    room = start(rate=.45, free=("shape.tempo",))
    assert through(room, 38) == [32]
    room.change({"evolve": {"rate": 1}})
    assert through(room, 49) == []  # the whole pass is already spoken for
    heard = room.sounding()["shape"]["tempo"]
    assert room.state["shape"]["tempo"] < heard < 1
    room.engine.take()
    room.change({"volume": .51})
    assert "beat" not in room.engine.take()["set"]
    room.change({"evolve": {"rate": 0}})
    assert room.conductor.ramp is None
    assert through(room, 66) == []
    assert room.conductor.tempo() == heard

    room = start(rate=1, free=("shape.tempo",))
    through(room, 20)
    room.undo()
    assert room.conductor.tempo() == 1 and room.conductor.ramp is None
    assert through(room, 33) == [32]
    room.change({"shape": {"tempo": .25}})
    assert room.conductor.ramp is None and room.conductor.beat() == .8
    assert room.engine.take()["set"]["serial_beat"] == 2


def test_locking_mid_transition_keeps_one_undo_and_manual_steps_stay_immediate():
    room = start(rate=1, free=("shape.tempo",))
    through(room, 22)
    current = room.sounding()["shape"]["tempo"]
    room.change({"locks": {"shape.tempo": True}})
    assert through(room, 33) == []
    assert room.conductor.tempo() == current and len(room.history) == 1
    room.undo()
    assert room.conductor.tempo() == 1
    room.change({"locks": {"shape.tempo": False}})
    room.evolve_now()
    assert room.conductor.tempo() < 1 and room.conductor.ramp is None
