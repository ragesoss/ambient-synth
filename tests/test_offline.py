"""The sound without a browser (ambient/offline). Needs NumPy and the program csound; else it is passed over."""

import json
import shutil
import subprocess
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest  # noqa: E402

np = pytest.importorskip("numpy")
if not shutil.which("csound"):
    pytest.skip("needs csound", allow_module_level=True)

from ambient.offline import play, render, voices  # noqa: E402
from ambient.perform import compare, perform, vary  # noqa: E402
from ambient.state import MOODS, Invalid  # noqa: E402


@pytest.mark.parametrize("name", ["Solventless Hop", "Cherokee Shuffle", "Techno"])
def test_only_the_samples_that_it_says_are_different(name):
    one = perform(MOODS[name], seed=1, phrases=1)
    sound = render(one, stems=True)
    assert np.array_equal(sound["mix"], render(json.loads(json.dumps(one)))["mix"]) and 0.05 < np.abs(sound["mix"]).max() < 1
    assert np.array_equal(sound["mix"], sum(sound["stems"].values())) and list(sound["stems"]) == [p for p in ("melody", "pad", "bass", "pulse", "drums", "texture") if p in one["musicians"]]
    note = next(n for n in one["notes"] if n["part"] == "melody" and n["beat"] >= 4)
    for x in ({"omit": note["id"]}, {"change": note["id"], "gain": note["gain"] / 2}, {"insert": {"part": "melody", "midi": note["midi"], "beat": 2.25, "beats": 0.25}}):
        other = vary(one, interventions=x)
        differ = np.flatnonzero((render(other, duration=len(sound["mix"]) / 48000)["mix"] != sound["mix"]).any(axis=1)) / 48000
        said = compare(one, other)["sound"]
        assert len(differ) > 1000 and all(((t0 - 3e-5 <= differ) & (differ <= t1 + 0.003)).any() for t0, t1 in said)
        assert np.all(np.any([(t0 - 3e-5 <= differ) & (differ <= t1 + 0.003) for t0, t1 in said], axis=0))


def test_every_voice_sounds_and_at_other_rates_too():
    notes = [{"voice": name, "frequency": 220, "start": i / 2, "duration": 0.4} for i, name in enumerate(voices())]
    for rate in (48000, 44100):
        sound = play(notes, len(notes) / 2, rate)
        for i, n in enumerate(notes):
            its = np.abs(sound[i * rate // 2:(i + 1) * rate // 2])
            assert 0.01 < its.max() < 1.5 and its[-rate // 20:].max() == 0, n["voice"]


def test_a_note_is_the_same_wherever_it_is():
    note = {"voice": "Dobro", "frequency": 200, "duration": 0.5, "seed": 3}
    alone = play([note], 1)
    later = play([{**note, "start": 7.01}, {**note, "voice": "Banjo", "start": 6.9}, {**note, "voice": "Banjo", "start": 6.9, "seed": 4}], 9)
    other = play([{**note, "voice": "Banjo", "start": 6.9}, {**note, "voice": "Banjo", "start": 6.9, "seed": 4}], 9)
    assert np.abs(later[336480:336480 + 24000] - other[336480:336480 + 24000] - alone[:24000]).max() < 1e-6


def test_the_recorded_instruments_are_the_browsers_to_the_last_bit():
    known, table = json.loads((ROOT / "tests" / "notes.json").read_text()), voices()  # (tests/notes.cjs)
    recorded = [name for name in table if "recording" in table[name]]
    sound = play([{"voice": v, "frequency": 220, "start": i, "duration": 0.8, "gain": 0.5, "pan": 0.25, "seed": 7} for i, v in enumerate(recorded)], len(recorded))
    assert len(recorded) == 7 and {v: zlib.crc32(sound[48000 * i:48000 * (i + 1), 0].tobytes()) for i, v in enumerate(recorded)} == {v: known[v] for v in recorded}


def test_the_files(tmp_path):
    one = perform(MOODS["Cherokee Shuffle"], seed=1, phrases=1, parts=["melody", "bass"])
    (tmp_path / "one.json").write_text(json.dumps(one))
    subprocess.run([sys.executable, "-m", "ambient.offline", tmp_path / "one.json", tmp_path / "out", "--stems"], cwd=ROOT, check=True, stdout=subprocess.DEVNULL)
    assert sorted(p.name for p in (tmp_path / "out").iterdir()) == ["bass.wav", "melody.wav", "mix.wav"]
    data = (tmp_path / "out" / "mix.wav").read_bytes()
    assert data[:4] == b"RIFF" and int.from_bytes(data[4:8], "little") == len(data) - 8 and np.array_equal(np.frombuffer(data[46:], "<f4").reshape(-1, 2), render(one)["mix"])


def test_what_makes_no_sense_is_refused():
    with pytest.raises(Invalid, match="the stem all has no part kazoo"):
        render(perform(MOODS["Dawn"], seed=1, phrases=1), stems={"all": ["kazoo"]})
