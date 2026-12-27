"""The sound of a performance without a browser, by Csound's own program: Debian's `csound`, or any 6.18. Needs NumPy.

    from ambient.offline import render, write
    sound = render(performance, stems=True)   # {"mix": samples x 2, "stems": {"melody": ...}, "sample_rate": 48000}
    write("mix.wav", sound["mix"])

    python3 -m ambient.offline performance.json folder --stems

The same single notes as the page plays (web/notes.js), by the same instruments (tools/notes.py), each on the same sample. The
same events are always the same samples here too. They are not the browser's to the last bit: `renderer` tells them apart.
"""

import hashlib
import importlib.util
import json
import math
import struct
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

import numpy as np

from .. import curves, samples
from ..score import PARTS
from ..state import Invalid

ROOT = Path(__file__).resolve().parents[2]
BLOCK, PART = 128, 375  # samples to a block; the notes that begin in so many blocks are sent together (web/render.js)
AT_ONCE = 4  # programs


@lru_cache
def tools():
    """tools/notes.py, which writes the orchestra."""
    spec = importlib.util.spec_from_file_location("ambient_synth_notes", ROOT / "tools" / "notes.py")
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


@lru_cache
def voices() -> dict:
    """Every voice by its name, with its level."""
    levels = json.loads((ROOT / "tools" / "levels.json").read_text())
    return {name: {**v, "level": float(f"{10 ** (levels[name] / 20):.6g}")} for name, v in tools().voices().items()}


@lru_cache
def renderer() -> str:
    """Which renderer this is: a hash of all that the samples depend on, but for the program."""
    h = hashlib.sha256(b"offline " + tools().orchestra().encode() + json.dumps(voices(), sort_keys=True).encode())
    for path in sorted((ROOT / "recordings").glob("*.flac")):
        h.update(path.read_bytes())
    return h.hexdigest()[:12]


def render(performance: dict, *, stems=False, voices=None, sample_rate=48000, duration=None) -> dict:
    """A performance as sound. `stems`: True for each part's own, or which parts go together, {"band": ["pad", "bass"]}.
    `voices`: others to play the same notes with, {"Dobro": "Dobro (model)"}. The mix is the sum of its parts' sounds."""
    events = [{**e, "voice": (voices or {}).get(e["voice"], e["voice"])} for e in performance["events"]]
    there = [p for p in PARTS if any(e["part"] == p for e in events)]
    groups = {p: [p] for p in there} if stems is True else {k: [v] if isinstance(v, str) else list(v) for k, v in (stems or {}).items()}
    for name, parts in groups.items():
        if no := [p for p in parts if p not in PARTS]:
            raise Invalid(f"the stem {name} has no part {no[0]}: there are {', '.join(PARTS)}")
    lasts = max((e["start"] + e["duration"] for e in events), default=0) + 0.01 if duration is None else duration
    with ThreadPoolExecutor(AT_ONCE) as pool:
        own = dict(zip(there, pool.map(lambda part: play([e for e in events if e["part"] == part], lasts, sample_rate), there)))
    silence = np.zeros((max(1, round(lasts * sample_rate)), 2), np.float32)
    add = lambda parts: sum((own[p] for p in there if p in parts), silence)
    return {"mix": add(there), "stems": {name: add(parts) for name, parts in groups.items()}, "sample_rate": sample_rate, "renderer": renderer()}


def play(notes: list[dict], duration: float, rate: int = 48000) -> np.ndarray:
    """Single notes, as web/notes.js takes them, as samples, left and right."""
    frames = max(1, round(duration * rate))
    lines = [line(n, rate) for n in notes]
    table = voices()
    code = orchestra({table[n["voice"]]["recording"] for n in notes if "recording" in table[n["voice"]]}, rate)
    with tempfile.TemporaryDirectory() as folder:
        for name, text in (("notes.orc", code), ("notes.sco", "\n".join([*lines, f"e {frames / rate + 0.1}", ""]))):
            (Path(folder) / name).write_text(text)
        run = subprocess.run(["csound", "-d", "-m0", "-h", "-f", "-o", "out.raw", "notes.orc", "notes.sco"], cwd=folder, stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if run.returncode:
            raise RuntimeError("csound: " + run.stdout.decode(errors="replace")[-2000:])
        sound = np.fromfile(Path(folder) / "out.raw", "<f4").reshape(-1, 3)
    if not np.array_equal(sound[::BLOCK, 2][:3], [1, 2, 3]):
        raise RuntimeError("csound lost count of its blocks")
    return sound[BLOCK:BLOCK + frames, :2].copy()


def orchestra(recordings, rate: int) -> str:
    """Csound code: all voices, with these recordings."""
    return tools().orchestra().replace("sr = 48000", f"sr = {rate}", 1) + "".join(map(recording, sorted(recordings)))


def recording(name: str) -> str:
    """Csound code: a recording's samples in their tables."""
    at = samples.parts(name)
    return "".join(f'giRoom{n} ftgen {n}, 0, -{length}, -1, "{ROOT / "recordings" / name}.flac", {start / 48000!r}, 0, 1\n' for n, start, length in at)


def span(n: dict, rate: int, length: str = "duration") -> tuple[int, int]:
    """The sample that a note begins with, and how many it has: whole blocks."""
    return math.floor(n.get("start", 0) * rate + 0.5), max(1, math.floor(n[length] * rate / BLOCK + 0.5)) * BLOCK


def line(n: dict, rate: int, block: int | None = None) -> str:
    """The line that asks for a note (web/notes.js, `check` and `score`). It begins a block later than it is to: a note is sent
    before it begins. `block`: at once, for the note to begin in that block."""
    v = voices()[n["voice"]]
    start, frames = span(n, rate)
    meant = span(n, rate, "meant")[1] if "meant" in n else frames
    frame, seconds = start + BLOCK, meant / rate
    attack, release = n.get("attack", min(0.004 if v["kind"] == "bass" else 0.3, seconds / 4)), n.get("release", min(0.05 if v["kind"] == "bass" else 0.6, seconds / 3))
    hz, level = curves.points(n, "frequency", 440)[0][1], v["level"]
    string = [hz, level, *tools().strung(n, hz, v), 0] if v["kind"] == "string" else None
    values = {"held": [hz, level, attack, release, 0, 0], "texture": [hz, level, attack, release, 0, 0], "bass": [hz, level, attack, release, 0, 0.5],
              "stab": [hz, level, 0, max(seconds - 0.02, 0.01), 0, 0], "drum": [level, max(seconds - 0.01, 0.01), hz, 0, 0, 0], "string": string}.get(v["kind"], [hz, level, 0, 0, 0, 0])
    loud, pan = curves.points(n, "gain", 1), n.get("pan", 0)
    gain = loud[0][1] if len(loud) == 1 else 1
    sent, block = (frame // BLOCK // PART * PART * BLOCK / rate, frame // BLOCK) if block is None else (0, block)
    side = lambda pan: math.sin((1 + pan) * math.pi / 4)
    fields = [3, sent, 0.01, block + 1, v["instrument"], frames / rate, *values, frame % BLOCK, gain * side(-pan), gain * side(pan),
              curves.points(n, "brightness", 0.5)[0][1], n.get("motion", 0.5), n.get("seed", 1), 0, *curves.values(n), 0 if meant == frames else seconds]
    return "i " + " ".join(repr(x if type(x) is int else float(x)) for x in fields)  # (NumPy's numbers too)


def write(path, sound: np.ndarray, rate: int = 48000) -> None:
    """A sound as a WAV file, its samples as they are (32-bit floats)."""
    data = np.asarray(sound, "<f4")
    channels = 1 if data.ndim == 1 else data.shape[1]
    body = data.tobytes()
    head = struct.pack("<4sI4s4sIHHIIHHH4sI", b"RIFF", 38 + len(body), b"WAVE", b"fmt ", 18, 3, channels, rate, 4 * channels * rate,
                       4 * channels, 32, 0, b"data", len(body))
    Path(path).write_bytes(head + body)
