"""What the site says and serves, against what is here."""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import notes  # noqa: E402

from ambient import samples, sounds, tunes  # noqa: E402
from ambient.engine import orchestra  # noqa: E402


def text(path):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", (ROOT / path).read_text(encoding="utf-8")))


def test_every_tune_is_credited_where_people_read():
    for page in ("web/about.html", "README.md"):
        said = text(page).replace("*", "")
        for t in tunes.TUNES.values():
            assert t.name in said, (page, t.name)
            assert t.credit[0].lower() + t.credit[1:] in said, (page, t.credit)


def test_every_licence_text_is_listed_and_there():
    page = (ROOT / "licences" / "index.html").read_text(encoding="utf-8")
    linked = set(re.findall(r'href="([^":]+\.txt)"', page)) - {"LICENSE.txt"}  # (the program's own: the build puts it there)
    local = {p.relative_to(ROOT / "licences").as_posix() for p in (ROOT / "licences").rglob("*.txt")}
    # The add-on keeps its licences alongside its model in the published site.
    bundled = {"../" + p.relative_to(ROOT / "web").as_posix() for p in (ROOT / "web").glob("unravel-*/**/*.txt")}
    assert linked == local | bundled


def test_every_recording_is_there_with_its_terms():
    terms = (ROOT / "recordings" / "README.md").read_text(encoding="utf-8")
    for name in samples.SAMPLES:
        assert (ROOT / "recordings" / f"{name}.flac").is_file() and f"`{name}.flac`" in terms


def test_single_notes_have_every_voice_of_the_synth():
    voices, levels = notes.voices(), json.loads((ROOT / "tools" / "levels.json").read_text())
    assert set(voices) == set(levels)
    assert f"{len(voices)} in all" in (ROOT / "README.md").read_text(encoding="utf-8")
    code = notes.orchestra()
    numbers = {int(n) for m in re.finditer(r"^instr ([\d, ]+)", code, re.M) for n in m[1].split(",")}
    assert {v["instrument"] for v in voices.values()} <= numbers
    for part in ("pad", "bass", "melody", "pulse", "texture"):
        for voice, (number, *_) in sounds.LAYERS[part].items():
            here = {v["instrument"] for v in voices.values()}
            assert voice == "Off" or number in here or (part, voice) in sounds.FOR_BANDS and voice in voices, voice  # (or it is what a band makes of one)
    assert all(v["about"] for v in voices.values())


def test_the_orchestras_say_when_they_are_ready():
    for code in (orchestra(), notes.orchestra()):
        assert code.count('chnset 1, "ready"') == 1


def test_the_orchestra_knows_whose_each_instrument_is():
    """For a picture that tells the parts apart: the opcode Send looks it up by the instrument's number (giWhose), and it has to be the part whose level the instrument follows."""
    code, parts = orchestra(), re.findall(r'"(\w+)"', re.search(r"PARTS = \[(.*?)\]", (ROOT / "web" / "spectrum.js").read_text(encoding="utf-8"))[1])
    assert parts == ["melody", "pulse", "pad", "bass", "texture", "drums"]
    channels = re.search(r"CHANNELS = (\d+)", (ROOT / "web" / "engine.js").read_text(encoding="utf-8"))[1]
    assert f"\nnchnls = {channels} " in code and int(channels) == 2 + len(parts) / 2
    steps = [int(x) for x in re.search(r"giWhose ftgen 0, 0, -1000, -17, (.*)", code)[1].split(",")]
    whose = lambda n: [part for at, part in zip(steps[::2], steps[1::2]) if at <= n][-1]
    levels, checked = {"Mel": 0, "Pulse": 1, "Pad": 2, "Bass": 3, "Tex": 4}, 0
    for numbers, body in re.findall(r"^instr ([\d, ]+).*?\n(.*?)^endin", code, re.M | re.S):
        if not re.search(r"^ +Send ", body, re.M):
            continue
        follows = {-1} if "Lvl(" in body else {levels[x] for x in re.findall(r"\bgk(Mel|Pulse|Pad|Bass|Tex)\b", body)}
        for n in map(int, numbers.split(",")):
            assert {whose(n)} == ({n - 7} if n in (7, 8, 9) else follows), n  # (an electric guitar's amplifier: one for each part that has one)
            checked += 1
    assert checked > 90


def test_the_art_takes_every_kind_of_note():
    """Each kind of event that the conductor sends the page is one of the art's signals (web/art.js), but for the beat, which has its own."""
    sent = set(re.findall(r'self\.emit\([^"]*"(\w+)"', (ROOT / "ambient" / "conductor.py").read_text(encoding="utf-8")))
    table = re.search(r"const KINDS = \{(.*?)\n\};", (ROOT / "web" / "art.js").read_text(encoding="utf-8"), re.S)[1]
    assert sent - {"step"} == set(re.findall(r"(\w+): \[", table))
