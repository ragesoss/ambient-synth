"""What musicians sound while they play (ambient/offline/stream.py). Needs NumPy, and Csound with its library; else it is passed over."""

import ctypes.util
import shutil

import pytest

np = pytest.importorskip("numpy")
if not shutil.which("csound") or not (ctypes.util.find_library("csound64") or ctypes.util.find_library("CsoundLib64")):
    pytest.skip("needs csound and its library", allow_module_level=True)

from test_changes import TUNE  # noqa: E402
from test_ensemble import HOP  # noqa: E402
from test_material import BAND, SLIDES  # noqa: E402

from ambient.ensemble import musician  # noqa: E402
from ambient.offline import play, render  # noqa: E402
from ambient.offline.stream import SAME, Stream  # noqa: E402
from ambient.perform import perform, vary  # noqa: E402
from ambient.state import MOODS, Invalid  # noqa: E402
from turns import a_few  # noqa: E402

BY_HAND = {"hammer": 0.5, "ring": 2, "vibrato": 0.2, "slideIn": {"leaves": [-0.1, 0.05]}}
PLANS = {
    "a banjo and its band": (HOP, ["melody", "pad", "bass"]),
    "strokes": (perform(BAND, seed=1, phrases=2, tune=SLIDES, parts=["melody", "bass"], articulation=BY_HAND, moves={"fill": 0.5}), ["melody", "bass"]),
    "a bow": (perform(MOODS["Mode Collapse"], seed=1, phrases=2, parts=["melody"], articulation={}), ["melody"]),
    "all that is slow": (perform(MOODS["Dawn"], seed=1, phrases=1), ["melody", "pad", "bass", "texture"]),
    "a flute": (vary(TUNE, interventions={"change": "melody", "voice": "Flute"}), ["melody"]),
    "brass": (vary(TUNE, interventions={"change": "melody", "voice": "Brass"}), ["melody"])}  # (it has the shape of its length)


def listen(player, sound, partner=(), changes=(), step=0.01):
    """All that sounds while somebody plays, step by step, and all that is said of it. `partner`: when somebody else plays a beat; `changes`: what
    the plan is to become, and when."""
    heard, t, partner, changes, last = [], 0.0, list(partner), list(changes), 0.0
    while not player.ended() or t < last:
        t = round(t + step, 6)
        while partner and partner[0] <= t:
            player.observe({"who": "partner", "at": partner.pop(0)})
        events = player.advance(t)["events"]
        if changes and changes[0][0] <= t:
            events += player.vary(**changes.pop(0)[1])["events"]
        sound.add(events)
        heard.append(sound.read(t))
        last = max([last, *(e["start"] + e["duration"] for e in events if "gone" not in e)])
    join = lambda these: np.concatenate(these)
    return {"mix": join([x["mix"] for x in heard]), "stems": {k: join([x["stems"][k] for x in heard]) for k in heard[0]["stems"]}}, t


def same(a, b):
    return a.shape == b.shape and np.abs(a - b).max() <= SAME


@a_few("name", PLANS, 2)
def test_what_is_heard_step_by_step_is_the_sound_of_the_whole(name):
    """Though somebody waits, follows, and has notes held for longer or cut; and what was read never becomes another (that would be refused)."""
    plan, plays = PLANS[name]
    beat = 60 / plan["composition"]["tempo"]
    partner, late = [], 0.0
    for i in range(int(plan["duration"] / beat)):  # slower than the plan, with three pauses, and beats left out
        late += {8: 0.45, 24: 0.4, 36: 2.5}.get(i, 0) * beat
        partner += [1.06 * i * beat + late] if i % 7 != 5 else []
    own = {"waits": {"partner": {"most": 1, "at": "bar"}}, "follows": {"partner": {"phase": 0.3, "tempo": 0.1}}, "reaction": 0.1}
    player = musician(plan, seed=1, name="band", plays=plays, knows={"partner": 1}, **own)
    heard, t = listen(player, Stream(stems=True), partner)
    record = player.record()
    whole = render(record, stems=True, duration=t)
    assert same(heard["mix"], whole["mix"]) and all(same(heard["stems"][part], whole["stems"][part]) for part in whole["stems"]) and np.abs(heard["mix"]).max() > 0.05
    assert sum(r["what"] == "waits" for r in record["reactions"]) >= 1 and any("meant" in e for e in record["events"])


def test_with_other_voices_in_other_steps_and_as_it_changes():
    using = {"Dobro": "Dobro (string)", "Upright": "Upright (model)"}
    player = musician(TUNE, seed=1, name="band", plays=["melody", "bass"], waits={"partner": 1})
    changes = [(4.013, {"interventions": {"change": "chord:12", "to": "Bm"}, "propagate": True}), (7, {"interventions": {"moves": {"fill": 1}}})]
    heard, t = listen(player, Stream(voices=using, stems={"lead": "melody", "both": ["melody", "bass"], "none": ["drums"]}, sample_rate=44100), changes=changes, step=0.0373)
    whole = render(player.record(), voices=using, stems={"lead": "melody"}, sample_rate=44100, duration=t)
    assert same(heard["mix"], whole["mix"]) and same(heard["stems"]["lead"], whole["stems"]["lead"]) and same(heard["stems"]["both"], heard["mix"]) and not heard["stems"]["none"].any()
    assert len(player.plans) == 3


class Partner:
    """It hears only sound, and plays on each beat as it takes that to be (ensemble.md)."""

    def __init__(self, beat):
        self.beat, self.next, self.before = beat, 0.0, 1.0

    def hears(self, sound, t):
        loud = np.abs(sound).max()
        if loud > 1.5 * self.before + 0.01:
            late = (t - self.next + self.beat / 2) % self.beat - self.beat / 2
            if abs(late) < self.beat / 6:
                self.next += 0.25 * late
                self.beat += 0.05 * late
        self.before = max(loud, 0.9 * self.before)
        if t < self.next:
            return []
        self.next += self.beat
        return [{"who": "partner", "at": t}]


def test_two_who_hear_each_other_one_of_them_only_the_sound():
    """The partner begins slower than the plan; the player, who follows, comes to meet it. Who does not follow draws it to its own tempo."""
    def tempos(**how):
        player, sound, partner, heard, t = musician(HOP, seed=1, plays="melody", knows={"partner": 1}, **how), Stream(), Partner(0.4), [], 0.0
        while not player.ended():
            t = round(t + 0.01, 6)
            sound.add(player.advance(t, heard)["events"])
            heard = partner.hears(sound.read(t)["mix"], t)
        clock = player.record()["musicians"]["melody"]["clock"]
        return [60 * 8 / (b - a) for a, b in zip(clock[::8], clock[8::8])], partner.beat
    alone, drawn = tempos()
    assert alone == pytest.approx([160] * len(alone), abs=0.01) and drawn == pytest.approx(0.375, abs=0.003)
    both, between = tempos(follows={"partner": {"phase": 0.25, "tempo": 0.1}})
    assert max(both[1:]) < 155 and between > 0.385


def test_what_a_program_plays_itself_goes_into_the_same_sound():
    """As single notes with an `id` and a `part`, and nothing else that they do not need; from the moment on that it has heard."""
    player, sound, own, heard, t = musician(HOP, seed=1, plays="melody"), Stream(stems=True), [], [], 0.0
    while t < 6:
        t = round(t + 0.02, 6)
        sound.add(player.advance(t)["events"])
        heard.append(sound.read(t))
        if len(own) * 0.75 <= t:
            own.append({"id": f"mine:{len(own)}", "part": "bass", "voice": "Upright", "frequency": 98, "start": t, "duration": 0.6})
            sound.add(own[-1:])
    whole = render({"events": [*player.record()["events"], *own]}, stems=True, duration=t)
    assert len(own) == 9 and all(same(np.concatenate([x["stems"][part] for x in heard]), whole["stems"][part]) for part in ("melody", "bass")) and same(np.concatenate([x["mix"] for x in heard]), whole["mix"])


# A note that sounds

NOTE = {"id": "a", "part": "melody", "voice": "Vibes", "frequency": 440, "start": 0.1, "duration": 0.5, "gain": 0.3}


@pytest.mark.parametrize("voice, meant", [("Brass", {"meant": 0.5}), ("Dobro", {}), ("Strings", {"meant": 0.5})])
def test_a_note_can_be_held_for_longer_while_it_sounds(voice, meant):
    n, sound = {**NOTE, "voice": voice}, Stream()
    sound.add([n])
    before = sound.read(0.15)["mix"]
    sound.add([longer := {**n, "duration": 1.2, **meant}])
    whole = np.concatenate([before, sound.read(0.4)["mix"], sound.read(2)["mix"]])
    assert same(whole, play([longer], 2)) and np.abs(whole[45000:50000]).max() > 1e-3 and not sound.notes
    assert same(whole[:19000], play([{**n, "duration": 1.2}], 2)[:19000]) == (not meant), "it keeps the shape that it began with"


@pytest.mark.parametrize("does, says", [
    (lambda s: s.add([{**NOTE, "duration": 1.2}]), "a begins at 0.1, and what sounds until 0.4 has been read already: that cannot become another"),
    (lambda s: s.add([{**NOTE, "gain": 0.2}]), "that cannot become another"),
    (lambda s: s.add([{**NOTE, "start": 0.5}]), "that cannot become another"),
    (lambda s: s.add([{**NOTE, "id": "b", "start": 0.39}]), "b begins at 0.39, and what sounds until 0.4 has been read already"),
    (lambda s: s.add([{"id": "a", "gone": True}]), "a has sounded already, until 0.4: it cannot be gone"),
    (lambda s: s.read(0.3), "what sounds until 0.4 has been read already: it does not go back to 0.3"),
    (lambda s: s.add([{**NOTE, "id": "b", "start": 1, "voice": "Kazoo"}]), "there is no voice Kazoo: there are Bell"),
    (lambda s: s.add([{**NOTE, "id": "b", "start": 1, "voice": "Dobro"}]), "Flute fades out more slowly than Dobro: it cannot stand in for it here, only in the whole"),
    (lambda s: s.add([{**NOTE, "id": "b", "start": 1, "voice": "Banjo"}]), "Warm fades out more slowly than Banjo"),
    (lambda s: Stream(stems={"all": ["kazoo"]}), "the stem all has no part kazoo")])
def test_what_would_change_what_was_read_is_refused(does, says):
    sound = Stream(voices={"Dobro": "Flute", "Banjo": "Warm"})
    sound.add([NOTE, {**NOTE, "id": "later", "start": 0.6}])
    first = sound.read(0.4)["mix"]
    with pytest.raises(Invalid) as e:
        does(sound)
    assert says in str(e.value)
    sound.add([{"id": "later", "gone": True}, {"id": "never", "gone": True}])  # and it goes on as if nothing had been said
    assert same(np.concatenate([first, sound.read(1)["mix"]]), play([NOTE], 1))
