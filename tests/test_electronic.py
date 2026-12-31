"""The same tune, seven ways, as the conductor and performance export play it."""

import random

import pytest

from ambient import compose, dance, link, tunes, variation
from ambient.conductor import Conductor, bpm
from ambient.perform import perform
from ambient.state import MOODS, Invalid, merge
from playing import Clock


@pytest.mark.parametrize("style", dance.STYLES, ids=lambda s: s.NAME)
def test_the_first_pass_keeps_the_line_and_follows_the_chart(style):
    for title in ("Mode Collapse", "Chatbot Psychosis", "Em's Dash"):
        state = MOODS[f"{title}, {style.NAME}"]
        original, arranged = tunes.TUNES[title], tunes.playing(state)
        assert arranged.genre == style.NAME and arranged.metre == 4
        assert bpm(state["shape"]["tempo"]) == pytest.approx(style.bpm)
        assert [n.midi % 12 for n in arranged.melody.melody] == [n.midi % 12 for n in original.melody.melody]
        p = perform(state, seed=1, phrases=1, fidelity=1)
        notes = p["notes"]
        assert len({n["id"] for n in notes}) == len(notes)
        assert {n["part"] for n in notes} == {"drums", "bass", "pad", "melody"}
        melody = [(n["beat"], n["midi"]) for n in notes if n["part"] == "melody"]
        assert melody == [(n.t, n.midi) for n in arranged.melody.melody if n.t < 16]
        chords = {c["id"]: c for c in p["composition"]["chords"]}
        for n in notes:
            if n["part"] == "bass":
                chord = chords[n["chord"]]
                assert n["midi"] % 12 in chord["pitches"]
                # Em's Dash opens with two bars of the same chord. A bass note may ring across them.
                for other in chords.values():
                    if n["beat"] < other["beat"] < n["beat"] + n["beats"]:
                        assert other["pitches"] == chord["pitches"]


def test_each_groove_has_its_own_drums_and_bass():
    def groove(style):
        notes = perform(at_speed(MOODS["Mode Collapse, " + style.NAME], 1), seed=1, phrases=1)["notes"]
        return tuple(n["id"] for n in notes if n["part"] in ("drums", "bass") and n["beat"] < 8)

    patterns = {s.NAME: groove(s) for s in dance.STYLES}
    assert len(set(patterns.values())) == 7
    for house in ("electro house", "bass house"):
        assert [n for n in patterns[house] if n.endswith(":kick")] == [f"drums:{i}:kick" for i in range(8)]
    assert "drums:1.875:hat" in patterns["trap"]
    assert "drums:7.875:hat" in patterns["trap"]
    assert "drums:1.75:kick" in patterns["UK garage"]


def test_an_unsigned_chart_cannot_opt_into_a_new_band():
    # The Bluegrass preset shares its chords with Solventless Hop in these arrangements.
    assert tunes.playing(MOODS["Bluegrass"]) is None
    assert tunes.playing(MOODS["Solventless Hop, dubstep"]).genre == "dubstep"
    assert MOODS["Trap"]["beat"]["drums"] == "Trap"
    assert MOODS["Mode Collapse, trap"]["beat"]["drums"] == "Trap rolls"


def at_speed(state, speed):
    return merge(state, {"harmony": {"chart_speed": speed}})


@pytest.mark.parametrize("style", dance.STYLES, ids=lambda s: s.NAME)
def test_twice_the_chart_in_the_same_eight_bars(style):
    preset = MOODS["Mode Collapse, " + style.NAME]
    default = 1 if style in (dance.DUBSTEP, dance.FUTURE) else 2
    assert tunes.playing(preset).k == default
    normal, fast = at_speed(preset, 1), at_speed(preset, 2)
    assert at_speed(normal, 2) == fast
    assert at_speed(fast, 1) == normal
    assert fast["shape"] == normal["shape"] and fast["beat"] == normal["beat"]
    one, two = compose.tune(normal), compose.tune(fast)
    assert two["duration"] * 2 == pytest.approx(one["duration"])
    assert two["notes"] == one["notes"] and two["chords"] == one["chords"]
    assert two["tempo"] == one["tempo"] * 2
    a = perform(normal, seed=4, phrases=2, fidelity=1)
    b = perform(fast, seed=4, phrases=4, fidelity=1)
    assert a["duration"] == b["duration"]
    for part in ("drums", "bass", "pad"):
        def attacks(take):
            return {(n["start"], n["voice"]) for n in take["notes"] if n["part"] == part}
        assert attacks(a) == attacks(b)
    assert link.of(preset) == {"preset": two["name"], "settings": {}}
    assert link.of(at_speed(preset, 3 - default))["settings"] == {"chart": str(3 - default)}
    assert link.read(two["name"], {"chart": "1"}) == (normal, 0)
    assert link.read(two["name"], {"chart": "2"}) == (fast, 0)


def test_live_speed_change_keeps_the_drum_clock_and_waits_for_the_downbeat():
    normal = at_speed(MOODS["Chatbot Psychosis, UK garage"], 1)
    clock = Clock()
    c = Conductor(clock, random.Random(2))
    c.apply(normal)
    clock.start()
    c.reset()
    for k in range(7):
        c.do_step(k * c.step_s(), k)
    fast = at_speed(normal, 2)
    c.apply(fast)
    c.apply(merge(fast, {"volume": 0.3}))
    assert c.next_bar and c.band.k == 1 and c.state["harmony"] == normal["harmony"]
    for k in range(7, 17):
        c.do_step(k * c.step_s(), k % 16)
    assert c.bar == 1 and c.steps == 17 and c.band.k == 2 and not c.next_bar
    assert c.state["harmony"] == fast["harmony"] and c.state["volume"] == 0.3
    assert [e["k"] for e in c.events if e["kind"] == "step"] == [*range(16), 0]
    c.apply(normal)
    c.apply(fast)  # Undo before the pending change can sound.
    for k in range(17, 33):
        c.do_step(k * c.step_s(), k % 16)
    assert c.band.k == 2 and c.bar == 2 and c.after_bar is None


def test_chart_speed_preserves_evolved_notes_and_chords_through_a_link():
    state = merge(at_speed(MOODS["Chatbot Psychosis, trap"], 1), {"melody": {"line": True}})
    state, _ = variation.change(state, random.Random(2), 0.75)
    loop = state["harmony"]["loop"]
    state = merge(state, {"harmony": {"loop": [{**loop[0], "chord": 5}, *loop[1:]]}})
    fast = at_speed(state, 2)
    assert fast["melody"] == state["melody"] and at_speed(fast, 1) == state
    assert variation.scores(fast, fast["melody"]["line"]) == variation.scores(state, state["melody"]["line"])
    fast, _ = variation.change(fast, random.Random(5), 0.6)
    url = link.of(fast)
    assert link.read(url["preset"], url["settings"]) == (fast, 0)
    assert tunes.playing(fast).k == 2 and fast["melody"]["line"]["generation"] == 2
    with pytest.raises(Invalid):
        at_speed(MOODS["Mode Collapse"], 2)
